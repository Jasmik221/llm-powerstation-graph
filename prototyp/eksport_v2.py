"""Eksportuj wzorce i kontrakt schematu V2 bez uruchamiania LLM."""
import json
from pathlib import Path
from energy_graph.cases_v2 import CASES_V2
from energy_graph.extraction_models import ALLOWED_PATTERNS, DocumentaryGraph
from energy_graph.documentary_extractor import SYSTEM_PROMPT
from energy_graph.experiments import V2_PARAMETERS
from energy_graph.validation import validate_draft


def export(dest):
    dest.mkdir(exist_ok=True, parents=True)

    def save(name, value):
        (dest / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    save("schema.json", DocumentaryGraph.model_json_schema())
    save("patterns.json", sorted(ALLOWED_PATTERNS))
    save("parameters.json", V2_PARAMETERS)
    (dest / "system.txt").write_text(SYSTEM_PROMPT,encoding="utf-8")
    summary = []
    for case in CASES_V2.values():
        gold = case["gold"]
        DocumentaryGraph.model_validate(gold)
        report, _ = validate_draft(gold, case["text"], "qwen")
        if report.status == "INVALID":
            raise ValueError(report.model_dump_json())
        save(case["id"]+".json", {**case, "validation":report.model_dump()})
        summary.append(dict(id=case["id"], title=case["title"], source=case["source"],
                            entities=len(gold["entities"]), relationships=len(gold["relationships"]),
                            status=report.status))
    save("index.json",summary)
    print(len(summary),sum(x["entities"] for x in summary),sum(x["relationships"] for x in summary))


if __name__ == "__main__":
    export(Path(__file__).resolve().parents[1] / "pilot_v2")

