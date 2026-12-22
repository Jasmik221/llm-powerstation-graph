import json
from math import isfinite
from pathlib import Path
from time import perf_counter
from typing import Literal

import httpx
import ollama
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from uuid import UUID
from pydantic import BaseModel, Field, StrictBool

from .experiments import router as experiments_router
from .documentary_extractor import extract_documentary_json
from .parser import parse_records
from .neo4j_repository import connection_status, save_graph, RepositoryError, list_graphs, read_graph
from .neo4j_repository import query_graph
from .validation import validate_draft
from .validation_models import ValidationReport

app = FastAPI(title="EnergyGraph")
app.include_router(experiments_router)


class ParseRequest(BaseModel):
    description: str
    method: Literal["regex", "qwen"] = "regex"


class DraftRequest(ParseRequest):
    draft: str


def reject_constant(value):
    raise ValueError(f"Niedozwolona liczba: {value}")


def finite_number(value):
    number = float(value)
    if not isfinite(number):
        reject_constant(value)
    return number


class SaveRequest(DraftRequest):
    name: str = Field(min_length=1, max_length=200)
    extraction_id: UUID
    approved: StrictBool
    accept_warnings: StrictBool = False
    edited: StrictBool = False
    elapsed_ms: float = Field(ge=0, allow_inf_nan=False)


def inspect_draft(request, raw):
    preview = None
    try:
        draft = json.loads(raw, parse_constant=reject_constant, parse_float=finite_number)
    except (ValueError, RecursionError) as exc:
        report = ValidationReport()
        report.add("S00", "graf", f"Niepoprawny JSON: {exc}")
    else:
        report, preview = validate_draft(draft, request.description, request.method)

    return report, preview


def evaluate(request, raw, start):
    report, preview = inspect_draft(request, raw)
    invalid = report.status == "INVALID"
    payload = {
        "ok": not invalid, "method": request.method, "draft": raw,
        "elapsed_ms": round((perf_counter() - start) * 1000, 2),
        "report": report.model_dump(),
    }
    if invalid:
        payload["error"] = "\n".join(i.message for i in report.issues if i.severity == "error")
        payload["preview"] = preview
    else:
        payload["graph"] = preview
    return JSONResponse(payload, status_code=422 if invalid else 200)


@app.post("/api/validate")
def validate(request: DraftRequest):
    return evaluate(request, request.draft, perf_counter())


@app.post("/api/parse")
def parse(request: ParseRequest):
    start = perf_counter()

    def respond(status: int, error: str):
        return JSONResponse({
            "ok": False, "method": request.method, "error": error,
            "elapsed_ms": round((perf_counter() - start) * 1000, 2),
        }, status_code=status)

    try:
        if request.method == "qwen":
            raw = extract_documentary_json(request.description)
        else:
            raw = json.dumps(parse_records(request.description), ensure_ascii=False)
        return evaluate(request, raw, start)
    except ValueError as exc:
        report = ValidationReport()
        report.add("S00", "description", str(exc))
        return JSONResponse({"ok": False, "error": str(exc), "report": report.model_dump(),
                             "method": request.method, "elapsed_ms": round((perf_counter() - start) * 1000, 2)},
                            status_code=422)
    except httpx.TimeoutException:
        return respond(504, error="Przekroczono czas oczekiwania na odpowiedź modelu.")
    except (ConnectionError, httpx.RequestError):
        return respond(503, error="Brak połączenia z Ollamą. Uruchom ollama serve.")
    except ollama.ResponseError as exc:
        if exc.status_code == 404:
            return respond(503, error="Brak modelu. Uruchom ollama pull qwen3:8b.")
        return respond(502, error=f"Błąd Ollamy: {exc.error}")


@app.get("/api/graphs")
def history():
    try:
        return {"items": list_graphs()}
    except RepositoryError as exc:
        return JSONResponse({"error": str(exc)}, status_code=503)


@app.get("/api/graphs/{extraction_id}")
def saved_result(extraction_id: UUID):
    try:
        result = read_graph(extraction_id)
    except RepositoryError as exc:
        return JSONResponse({"error": str(exc)}, status_code=503)
    if result is None:
        return JSONResponse({"error": "Nie znaleziono zapisanego grafu."}, status_code=404)
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


@app.get("/api/graphs/{extraction_id}/query")
def analyze_graph(extraction_id: UUID,
                  kind: Literal["contains", "supplies", "ends", "voltage", "bus_voltage"],
                  target: str = "", voltage: float | None = None):
    if kind in ("voltage", "bus_voltage"):
        if voltage is None or not isfinite(voltage) or voltage <= 0:
            return JSONResponse({"error": "Podaj dodatnie napięcie w kV."}, status_code=422)
    elif not target.strip():
        return JSONResponse({"error": "Wybierz element grafu."}, status_code=422)
    try:
        return {"items": query_graph(extraction_id, kind, target, voltage)}
    except RepositoryError as exc:
        return JSONResponse({"error": str(exc)}, status_code=503)


@app.post("/api/graphs")
def approve_graph(request: SaveRequest):
    if not request.approved or not request.name.strip():
        return JSONResponse({"error": "Podaj nazwę i zatwierdź graf."}, status_code=422)
    report, graph = inspect_draft(request, request.draft)
    if report.status == "INVALID" or not graph or not graph["nodes"]:
        return JSONResponse({"error": "Popraw błędy lub uzupełnij pusty graf.",
                             "report": report.model_dump()}, status_code=422)
    if report.status == "INCOMPLETE" and not request.accept_warnings:
        return JSONResponse({"error": "Potwierdź ostrzeżenia.", "report": report.model_dump()},
                            status_code=422)
    try:
        return save_graph(request, graph, report)
    except RepositoryError as exc:
        return JSONResponse({"error": str(exc)}, status_code=503)


@app.get("/api/neo4j/status")
def neo4j_status():
    return connection_status()


app.mount("/", StaticFiles(directory=Path(__file__).with_name("static"), html=True))
