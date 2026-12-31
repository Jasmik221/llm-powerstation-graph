from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path

from dotenv import dotenv_values
from neo4j import GraphDatabase, READ_ACCESS, WRITE_ACCESS
from neo4j.exceptions import AuthError, DriverError, Neo4jError


class RepositoryError(Exception):
    pass


@contextmanager
def database_session(access=READ_ACCESS):
    config = dotenv_values(Path(__file__).resolve().parents[1] / ".env", interpolate=False)
    if not all(config.get("NEO4J_" + key) for key in ("URI", "USERNAME", "PASSWORD", "DATABASE")):
        raise RepositoryError("Uzupełnij .env")
    try:
        with GraphDatabase.driver(
            config["NEO4J_URI"],
            auth=(config["NEO4J_USERNAME"], config["NEO4J_PASSWORD"]),
            connection_timeout=4, connection_acquisition_timeout=6,
            max_transaction_retry_time=4,
        ) as driver:
            with driver.session(database=config["NEO4J_DATABASE"], default_access_mode=access) as session:
                yield session
    except AuthError:
        raise RepositoryError("Sprawdź dane logowania") from None
    except Neo4jError:
        raise RepositoryError("Sprawdź bazę i uprawnienia") from None
    except (DriverError, OSError, ValueError):
        raise RepositoryError("Brak połączenia") from None
    except OverflowError:
        raise RepositoryError("Liczba przekracza zakres Neo4j") from None


def connection_status() -> dict:
    try:
        with database_session() as session:
            session.run("RETURN 1 AS ok").single(strict=True)
        return {"ok": True, "message": "Połączono"}
    except RepositoryError as exc:
        return {"ok": False, "message": str(exc)}


def _properties(item):
    attrs = item.get("properties", {})
    # Keep arbitrary model keys separate from IDs and provenance.
    props = {"attributes_json": json.dumps(attrs, ensure_ascii=False)}
    for key in ("vn_kv", "voltage_kv", "length_km", "rated_power_mva",
                "power_mw", "p_mw", "reactive_power_mvar", "planned", "circuits",
                "length_qualifier", "hv_kv", "lv_kv"):
        if key in attrs:
            props[key] = attrs[key]
    return {**props, **item.get("evidence", {})}


def _write_graph(tx, doc, meta, nodes, edges):
    row = tx.run("""
        MERGE (d:EnergyDocument {id: $doc.id})
        ON CREATE SET d:Document, d += $doc, d.created_at = datetime()
        MERGE (e:EnergyExtraction {id: $meta.id})
        ON CREATE SET e:Extraction, e += $meta, e.created_at = datetime()
        MERGE (d)-[:HAS_EXTRACTION]->(e)
        RETURN e.fingerprint AS fingerprint, e.complete AS complete
    """, doc=doc, meta=meta).single(strict=True)
    if row["fingerprint"] != meta["fingerprint"]:
        raise RepositoryError("Identyfikator zapisu jest już zajęty. Ponów analizę.")
    if row["complete"]:
        return
    count = tx.run("""
        MATCH (e:EnergyExtraction {id: $id})
        UNWIND $nodes AS n
        CREATE (v:EnergyEntity:$(n.kind) {
            id:$id + ':' + n.id, local_id:n.id, name:n.name, extraction_id:$id
        })
        SET v += n.props
        CREATE (e)-[:HAS_ENTITY]->(v)
        RETURN count(v) AS total
    """, id=meta["id"], nodes=nodes).single(strict=True)["total"]
    linked = tx.run("""
        UNWIND $edges AS edge
        MATCH (a:EnergyEntity {extraction_id:$id, local_id:edge.src}),
              (b:EnergyEntity {extraction_id:$id, local_id:edge.dst})
        CREATE (a)-[r:$(edge.kind)]->(b)
        SET r += edge.props, r.extraction_id = $id
        RETURN count(r) AS total
    """, id=meta["id"], edges=edges).single(strict=True)["total"]
    if (count, linked) != (len(nodes), len(edges)):
        raise RepositoryError("Niepełny zapis grafu. Wycofano transakcję.")
    tx.run("MATCH (e:EnergyExtraction {id:$id}) SET e.complete=true", id=meta["id"]).consume()


def save_graph(request, graph, report):
    name = request.name.strip()
    doc_id = sha256((name + "\0" + request.description).encode()).hexdigest()
    doc = dict(id=doc_id, name=name, text=request.description)
    nodes = [dict(id=n["id"], name=n.get("name", n["id"]), kind=str(n["type"]),
                  props=_properties(n)) for n in graph["nodes"]]
    edges = [dict(src=r["from"], dst=r["to"], kind=str(r["type"]), props=_properties(r))
             for r in graph["relationships"]]
    meta = dict(id=str(request.extraction_id), method=request.method,
                model="qwen3:8b" if request.method == "qwen" else "regex",
                elapsed_ms=request.elapsed_ms, validation_status=report.status,
                report_json=report.model_dump_json(), approved=True,
                warnings_accepted=request.accept_warnings, edited=request.edited,
                node_count=len(nodes), relationship_count=len(edges),
                fingerprint=sha256(request.model_dump_json().encode()).hexdigest())
    with database_session(WRITE_ACCESS) as session:
        session.execute_write(_write_graph, doc, meta, nodes, edges)
    return {"ok": True, "extraction_id": meta["id"], "document_id": doc_id,
            "nodes": len(nodes), "relationships": len(edges)}


_METADATA = """
    d.name AS name, d.id AS document_id, e.id AS extraction_id,
    e.model AS model, e.edited AS edited, e.elapsed_ms AS elapsed_ms,
    toString(e.created_at.epochMillis) AS created_ms,
    e.validation_status AS status, e.node_count AS node_count,
    e.relationship_count AS relationship_count
"""


def list_graphs():
    with database_session() as session:
        return session.run("""
            MATCH (d:EnergyDocument)-[:HAS_EXTRACTION]->(e:EnergyExtraction {complete:true})
            WITH d,e ORDER BY e.created_at DESC, e.id
            RETURN """ + _METADATA).data()


def _details(props):
    result = {"properties": json.loads(props["attributes_json"])}
    if "quote" in props:
        result["evidence"] = {key: props.get(key) for key in ("source_id", "quote", "status", "reason")}
    return result


def _read_graph(tx, uid):
    row = tx.run("""
        MATCH (d:EnergyDocument)-[:HAS_EXTRACTION]->(e:EnergyExtraction {id:$id, complete:true})
        RETURN d.text AS description, e.report_json AS report_json, """ + _METADATA,
        id=uid).single()
    if row is None:
        return None
    result = row.data()
    result["report"] = json.loads(result.pop("report_json"))
    nodes = []
    for rec in tx.run("""
        MATCH (:EnergyExtraction {id:$id})-[:HAS_ENTITY]->(n:EnergyEntity {extraction_id:$id})
        RETURN n, head([label IN labels(n) WHERE label <> 'EnergyEntity']) AS kind
        ORDER BY n.local_id
    """, id=uid):
        n = rec["n"]
        nodes.append(dict(id=n["local_id"], type=rec["kind"], name=n["name"], **_details(n)))
    edges = [{"from": rec["src"], "to": rec["dst"], "type": rec["kind"], **_details(rec["r"])}
             for rec in tx.run("""
        MATCH (a:EnergyEntity {extraction_id:$id})-[r {extraction_id:$id}]->(b:EnergyEntity {extraction_id:$id})
        RETURN a.local_id AS src, b.local_id AS dst, type(r) AS kind, r
        ORDER BY src, kind, dst
    """, id=uid)]
    ids = {n["id"] for n in nodes}
    if (len(ids) != len(nodes) or len(nodes) != result["node_count"]
            or len(edges) != result["relationship_count"]
            or any(r["from"] not in ids or r["to"] not in ids for r in edges)):
        raise RepositoryError("Zapis jest niespójny. Sprawdź dane w Neo4j.")
    result["graph"] = {"nodes": nodes, "relationships": edges}
    return result


def read_graph(uid):
    with database_session() as session:
        return session.execute_read(_read_graph, str(uid))


# Only these fixed, read-only patterns are used. Bind all user data as parameters.
_PATTERNS = {
    "contains": "MATCH (a:Station {local_id:$target})-[r:CONTAINS]->(n)",
    "supplies": "MATCH (a:Station {local_id:$target})<-[r:SUPPLIES]-(n:PowerSource)",
    "ends": "MATCH (a:Line {local_id:$target})-[r:CONNECTS|FROM_BUS|TO_BUS]-(n)",
    "voltage": "MATCH (n:Station) WHERE $voltage IN [n.voltage_kv,n.hv_kv,n.lv_kv] WITH e, n, null AS a, null AS r",
    "bus_voltage": "MATCH (n:Bus) WHERE coalesce(n.vn_kv,n.voltage_kv)=$voltage WITH e, n, null AS a, null AS r",
}


def query_graph(uid, kind, target, voltage):
    pattern = _PATTERNS[kind]
    query = """
        MATCH (e:EnergyExtraction {id:$id, complete:true})
        """ + pattern + """
        WITH e, a, r, n
        WHERE n.extraction_id=$id AND (e)-[:HAS_ENTITY]->(n)
          AND (r IS NULL OR (a.extraction_id=$id AND r.extraction_id=$id
                             AND (e)-[:HAS_ENTITY]->(a)))
        RETURN n.local_id AS id, n.name AS name, type(r) AS relation,
               CASE WHEN r IS NULL THEN n.quote ELSE r.quote END AS quote
        ORDER BY name, id
    """
    with database_session() as session:
        return session.run(query, id=str(uid), target=target, voltage=voltage).data()
