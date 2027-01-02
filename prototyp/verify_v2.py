"""Verify the stored V2 responses without Ollama or Neo4j."""
from pathlib import Path
from collections import Counter
import json
from energy_graph.experiments import evaluate, CASES_V2


def verify():
    root = Path(__file__).resolve().parents[1] / "seria_v2"
    seen = Counter()
    for path in sorted(root.glob("*_dev-pse-*.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        key = (row["model"], row["case_id"])
        if row["case_id"] not in CASES_V2 or seen[key]:
            raise ValueError(f"Unknown or duplicate result: {key}")
        if evaluate(row)["metrics"] != row["metrics"]:
            raise ValueError(f"Metrics differ: {path.name}")
        seen[key] += 1
    expected = {"Regex · V2"} | {f"{m} · {v}" for m in ("qwen3:4b","qwen3:8b","llama3.2:3b") for v in ("base","few")}
    if set(seen) != {(m, case) for m in expected for case in CASES_V2}:
        raise ValueError("Incomplete V2 series")
    print(f"OK: {len(seen)} wyników V2")


if __name__ == "__main__":
    verify()
