"""One development example. Score raw, structurally readable predictions before edits."""
from collections import Counter
import json
from pathlib import Path
from time import perf_counter

from fastapi import APIRouter, HTTPException
import httpx
import ollama
from pydantic import BaseModel

from .documentary_extractor import extract_documentary_json
from .pilot import ALIASES, CASE_ID, GOLD, SOURCE, TEXT
from .validation import validate_draft

router = APIRouter(prefix="/api/experiments")
PARAMETERS = ("voltage_kv", "length_km", "power_mw", "reactive_power_mvar", "rated_power_mva")


def facts(draft):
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
        for field in PARAMETERS:
            value = entity.get("attributes", {}).get(field)
            if value is not None:
                groups["attributes"][(*key, field, repr(value) if isinstance(value, bool) else value)] += 1
    for edge in draft["relationships"]:
        start = names.get(edge["source"], ("?", edge["source"]))
        end = names.get(edge["target"], ("?", edge["target"]))
        groups["relationships"][(*start, edge["type"], *end)] += 1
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
        report, _ = validate_draft(draft, TEXT, "qwen")
        result["report"] = report.model_dump()
        if any(i.code in ("S01", "S02") for i in report.issues):
            return result
        predicted = facts(draft)
        result["source_mismatches"] = sum(
            item.get("evidence", {}).get("source_id", "input") != "input"
            for item in draft["entities"] + draft["relationships"]
        )
        result["metrics"] = {k: score(v, predicted[k]) for k, v in facts(GOLD).items()}
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        result["error"] = "Nie można jednoznacznie odczytać grafu. Wynik bez oceny."
    return result


def models():
    try:
        client = ollama.Client(host="http://127.0.0.1:11434", timeout=4, trust_env=False)
        return [m.model for m in client.list().models if m.model and "cloud" not in m.model.lower()]
    except (ConnectionError, httpx.HTTPError, ollama.ResponseError):
        return []


@router.get("")
def pilot():
    path = Path(__file__).with_name("pilot_result.json")
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    _, reference = validate_draft(GOLD, TEXT, "qwen")
    return dict(id=CASE_ID, text=TEXT, source=SOURCE, gold=GOLD, models=models(), reference=reference,
                parameters=PARAMETERS, baseline=evaluate(saved) if saved and saved["case_id"] == CASE_ID else None)


class RunRequest(BaseModel):
    model: str


@router.post("")
def run_experiment(request: RunRequest):
    if request.model not in models():
        raise HTTPException(422, "Sprawdź, czy model jest dostępny w lokalnej Ollamie.")
    start = perf_counter()
    try:
        raw = extract_documentary_json(TEXT, request.model)
    except (ConnectionError, httpx.HTTPError, ollama.ResponseError, ValueError):
        raise HTTPException(503, "Ekstrakcja nie powiodła się. Sprawdź model i Ollamę.") from None
    return evaluate(dict(case_id=CASE_ID, model=request.model, draft=raw,
                         elapsed_ms=round((perf_counter()-start)*1000, 2)))
