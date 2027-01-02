"""Versioned development cases. Score raw, readable predictions before edits."""
from contextlib import closing, contextmanager
import sqlite3
from collections import Counter
import json
from pathlib import Path
from time import perf_counter

from fastapi import APIRouter, HTTPException
import httpx
import ollama
from pydantic import BaseModel

from .documentary_extractor import extract_documentary_json
from .pilot import ALIASES, CASE_ID
from .cases import CASES
from .cases_v2 import CASES_V2
from .line_matching import diagnostic_copy

from .validation import validate_draft

ALL_CASES = CASES | CASES_V2

router = APIRouter(prefix="/api/experiments")
PARAMETERS = ("voltage_kv", "length_km", "power_mw", "reactive_power_mvar", "rated_power_mva")


V2_PARAMETERS = PARAMETERS + ("hv_kv", "lv_kv", "circuits", "length_qualifier", "planned")


def facts(draft, parameters=PARAMETERS):
    names = {}
    groups = {k: Counter() for k in ("entities", "relationships", "attributes")}
    for entity in draft["entities"]:
        name = " ".join(entity["name"].casefold().split())
        if entity["type"] == "Station":
            name = ALIASES.get(name, name)
        key = (entity["type"], name)
        if entity["id"] in names:
            raise ValueError("Powtórzone ID")
        names[entity["id"]] = key
        groups["entities"][key] += 1
        for field in parameters:
            value = entity.get("attributes", {}).get(field)
            if value is not None:
                groups["attributes"][(*key, field, repr(value) if isinstance(value, bool) else value)] += 1
    for edge in draft["relationships"]:
        start = names.get(edge["source"], ("?", edge["source"]))
        end = names.get(edge["target"], ("?", edge["target"]))
        key = (*start, edge["type"], *end)
        groups["relationships"][key] += 1
        if "planned" in parameters and edge.get("attributes", {}).get("planned") is not None:
            groups["attributes"][(*key, "planned", repr(edge["attributes"]["planned"]))] += 1
    return groups


def score(expected, predicted):
    tp = (expected & predicted).total()
    extra, missed = predicted - expected, expected - predicted
    fp, fn = extra.total(), missed.total()
    def labels(counter):
        return [" · ".join(map(str, key)) for key in counter.elements()]
    return dict(tp=tp, fp=fp, fn=fn, extra=labels(extra), missed=labels(missed),
                precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/(tp+fn) if tp+fn else None,
                f1=2*tp/(2*tp+fp+fn) if tp+fp+fn else None)


def evaluate(run):
    result = {**run, "metrics": None}
    try:
        draft = json.loads(run["draft"])
        case = ALL_CASES[run.get("case_id", CASE_ID)]
        legacy = case["id"] in CASES
        params = PARAMETERS if legacy else V2_PARAMETERS
        report, _ = validate_draft(draft, case["text"], "qwen", legacy=legacy, semantic=False)
        result["report"] = report.model_dump()
        if not legacy:
            current, _ = validate_draft(draft, case["text"], "qwen")
            result["semantic_issues"] = [i.model_dump() for i in current.issues if i.code.startswith("M")]
        if any(i.code in ("S01", "S02") for i in report.issues):
            return result
        predicted = facts(draft, params)
        result["source_mismatches"] = sum(
            item.get("evidence", {}).get("source_id", "input") != "input"
            for item in draft["entities"] + draft["relationships"]
        )
        result["metrics"] = {k: score(v, predicted[k]) for k, v in facts(case["gold"], params).items()}
        if not legacy:
            copy, changes = diagnostic_copy(case, draft)
            result["line_matches"] = changes
            result["endpoint_score"] = score(
                facts(case["gold"], params)["relationships"],
                facts(copy, params)["relationships"],
            )
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        result["error"] = "Nie można jednoznacznie odczytać grafu. Wynik bez oceny."
    return result


def models():
    try:
        client = ollama.Client(host="http://127.0.0.1:11434", timeout=4, trust_env=False)
        return [m.model for m in client.list().models if m.model and "cloud" not in m.model.lower()]
    except (ConnectionError, httpx.HTTPError, ollama.ResponseError):
        return []


DB = Path(__file__).resolve().parents[1] / "experiments.sqlite3"


@contextmanager
def archive():
    with closing(sqlite3.connect(DB, timeout=10)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP,
            case_id TEXT NOT NULL, model TEXT NOT NULL, elapsed_ms REAL NOT NULL, draft TEXT NOT NULL
        )""")
        yield db


def history():
    path = Path(__file__).with_name("pilot_result.json")
    results = []
    if path.exists():
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved["case_id"] == CASE_ID:
            results.append(evaluate(saved))
    with archive() as db:
        db.row_factory = sqlite3.Row
        for row in db.execute("SELECT * FROM runs ORDER BY id"):
            if row["case_id"] in ALL_CASES:
                results.append(evaluate(dict(row)))
    return results


@router.get("")
def pilot(version: str = "v1"):
    if version not in ("v1", "v2"):
        raise HTTPException(422, "Nieznana wersja.")
    legacy = version == "v1"
    dataset = CASES if legacy else CASES_V2
    cases = []
    for case in dataset.values():
        _, reference = validate_draft(case["gold"], case["text"], "qwen", legacy=legacy)
        cases.append({**case, "reference": reference})
    results = [r for r in history() if r["case_id"] in dataset]
    return {**cases[0], "cases": cases, "results": results, "models": models(),
            "version": version, "parameters": PARAMETERS if legacy else V2_PARAMETERS, "baseline": results[0] if results and "id" not in results[0] else None}


class RunRequest(BaseModel):
    model: str
    case_id: str = CASE_ID


@router.post("")
def run_experiment(request: RunRequest):
    if request.case_id not in ALL_CASES:
        raise HTTPException(404, "Brak przykładu.")
    if request.model not in models():
        raise HTTPException(422, "Sprawdź, czy model jest dostępny w lokalnej Ollamie.")
    start = perf_counter()
    try:
        raw = extract_documentary_json(ALL_CASES[request.case_id]["text"], request.model,
                                       legacy=request.case_id in CASES)
    except (ConnectionError, httpx.HTTPError, ollama.ResponseError, ValueError):
        raise HTTPException(503, "Ekstrakcja nie powiodła się. Sprawdź model i Ollamę.") from None
    ms = round((perf_counter()-start)*1000, 2)
    with archive() as db:
        db.row_factory = sqlite3.Row
        row = db.execute("""INSERT INTO runs (case_id, model, elapsed_ms, draft)
                            VALUES (?, ?, ?, ?) RETURNING *""",
                         (request.case_id, request.model, ms, raw)).fetchone()
    return evaluate(dict(row))
