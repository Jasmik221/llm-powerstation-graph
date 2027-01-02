from collections import defaultdict
from math import isfinite

from pydantic import ValidationError

from .documentary_extractor import _validate_evidence
from .extraction_models import (
    ALLOWED_PATTERNS, V1_PATTERNS, ExtractedEntity, ExtractedRelationship,
)
from .models import Bus, Line, Load, NetworkGraph
from .validation_models import ValidationReport
from .semantic import check_semantics


def schema_errors(report, exc, prefix=""):
    for issue in exc.errors(include_input=False):
        loc = ".".join(map(str, issue["loc"]))
        path = ".".join(filter(None, (prefix, loc))) or "graf"
        message = issue["msg"].removeprefix("Value error, ")
        code = "S02"
        if "evidence" in issue["loc"]:
            code = "E02"
        elif issue["type"] == "greater_than":
            code, message = "D01", "Wartość musi być dodatnia."
        elif issue["type"] == "missing":
            message = "Brak wymaganego pola."
        elif issue["type"] == "extra_forbidden":
            message = "Nieznane pole w schemacie."
        report.add(code, path, message)


def check_record(item, path, text, report):
    evidence = item.evidence
    try:
        _validate_evidence(evidence, text)
    except ValueError as exc:
        report.add("E01", path + ".evidence.quote", str(exc))
    if evidence.status == "INFERRED":
        if not evidence.reason.strip() or not evidence.quote.strip():
            report.add("E02", path + ".evidence", "Wpisz cytat i uzasadnienie wniosku.")
        else:
            report.add("E03", path + ".evidence", "Sprawdź wniosek modelu.", warning=True)
    for key, value in item.attributes.items():
        if isinstance(value, float) and not isfinite(value):
            report.add("D02", path + ".attributes." + key, "Wartość musi być skończona.")
        elif key in {"voltage_kv", "length_km", "rated_power_mva", "hv_kv", "lv_kv", "circuits"} and value is not None and value <= 0:
            report.add("D01", path + ".attributes." + key, "Wartość musi być dodatnia.")

        elif key == "circuits" and value is not None and not isinstance(value, int):
            report.add("D03", path + ".attributes.circuits", "Liczba torów musi być całkowita.")
    hv, lv = item.attributes.get("hv_kv"), item.attributes.get("lv_kv")
    if hv is not None and lv is not None and hv <= lv:
        report.add("D04", path + ".attributes.hv_kv", "Napięcie górne musi przekraczać dolne.")


def validate_document(draft, text, report, patterns=ALLOWED_PATTERNS, semantic=True):
    relations = []
    nodes = {}
    paths = {}
    edges = []
    seen = set()
    ends = defaultdict(set)
    for group, model in (("entities", ExtractedEntity), ("relationships", ExtractedRelationship)):
        if not isinstance(draft.get(group), list):
            report.add("S02", group, "Wymagana jest lista.")
            continue
        for i, record in enumerate(draft[group]):
            path = f"{group}[{i}]"
            try:
                item = model.model_validate(record, extra="forbid")
            except ValidationError as exc:
                schema_errors(report, exc, path)
                continue
            check_record(item, path, text, report)
            if group == "entities":
                if not item.id.strip() or not item.name.strip():
                    if not item.id.strip():
                        report.add("S02", path + ".id", "Podaj identyfikator.")
                    if not item.name.strip():
                        report.add("S02", path + ".name", "Podaj nazwę.")
                elif item.id in nodes:
                    report.add("S01", path + ".id", f"Powtórzony identyfikator {item.id}.")
                else:
                    nodes[item.id] = item
                    paths[item.id] = path
                continue

            source, target = item.source, item.target
            key = (source, item.type, target)
            if source not in nodes or target not in nodes:
                missing = [v for v in (source, target) if v not in nodes]
                report.add("T01", path, "Brak poprawnego węzła: " + ", ".join(missing))
                continue
            if key in seen or source == target:
                report.add("T04", path, "Powtórzona relacja lub pętla własna.")
                continue
            seen.add(key)
            pattern = (nodes[source].type, item.type, nodes[target].type)
            if pattern not in patterns:
                report.add("T03", path, "Niedozwolony wzorzec relacji: " + " / ".join(pattern))
            elif item.type == "CONNECTS":
                ends[source].add(target)
            edges.append(item)
            if pattern in patterns:
                relations.append((path, item))

    if semantic:
        check_semantics(nodes, paths, relations, text, report)
    if draft.get("entities") == []:
        report.add("S03", "entities", "Graf jest pusty. Sprawdź opis.", warning=True)
    for node in nodes.values():
        if node.type == "Line" and len(ends[node.id]) < 2:
            report.add("T02", paths[node.id], f"Linia {node.name} ma mniej niż dwa znane końce.",
                       warning=True)
    # Preview includes only records that can be drawn. The full draft stays editable.
    return {
        "nodes": [
            {"id": e.id, "type": e.type, "name": e.name, "properties": e.attributes,
             "evidence": e.evidence.model_dump()}
            for e in nodes.values()
        ],
        "relationships": [
            {"from": r.source, "to": r.target, "type": r.type, "properties": r.attributes,
             "evidence": r.evidence.model_dump()}
            for r in edges
        ],
    }


def validate_network(draft, report):
    records = {"buses": [], "lines": [], "loads": []}
    ids = set()
    buses = set()
    for group, model in (("buses", Bus), ("lines", Line), ("loads", Load)):
        if not isinstance(draft.get(group), list):
            report.add("S02", group, "Wymagana jest lista.")
            continue
        for i, record in enumerate(draft[group]):
            path = f"{group}[{i}]"
            try:
                item = model.model_validate(record, strict=True, extra="forbid")
            except ValidationError as exc:
                schema_errors(report, exc, path)
                continue
            if not item.id.strip():
                report.add("S02", path + ".id", "Podaj identyfikator.")
                continue
            if item.id in ids:
                report.add("S01", path + ".id", f"Powtórzony identyfikator {item.id}.")
                continue
            ids.add(item.id)
            if group == "buses":
                buses.add(item.id)
            elif group == "lines":
                if item.from_bus == item.to_bus:
                    report.add("T04", path, "Linia musi łączyć dwie różne szyny.")
                    continue
                if not {item.from_bus, item.to_bus} <= buses:
                    report.add("T01", path, f"Linia {item.id} wskazuje niezdefiniowaną szynę.")
                    continue
            elif item.bus not in buses:
                report.add("T01", path, f"Odbiór {item.id} wskazuje niezdefiniowaną szynę.")
                continue
            records[group].append(item)
    if not ids and not report.issues:
        report.add("S03", "buses", "Graf jest pusty.", warning=True)
    return NetworkGraph(**records).as_property_graph()


def validate_draft(draft, text, method, *, legacy=False, semantic=True):
    report = ValidationReport()
    if not text.strip():
        report.add("S02", "description", "Opis jest pusty.")
    if not isinstance(draft, dict):
        report.add("S02", "graf", "Graf musi być obiektem JSON.")
        return report, None
    fields = {"buses", "lines", "loads"} if method == "regex" else {"entities", "relationships"}
    for field in draft.keys() - fields:
        report.add("S02", field, "Nieznane pole w schemacie.")
    preview = validate_network(draft, report) if method == "regex" else validate_document(
        draft, text, report, V1_PATTERNS if legacy else ALLOWED_PATTERNS, semantic and not legacy
    )
    return report, preview
