import json
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from energy_graph.api import app


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.text = "Linia L1 łączy stacje Alfa i Beta."
        self.evidence = {"quote": self.text}
        self.draft = {
            "entities": [
                {"id": name, "name": name, "type": kind, "evidence": self.evidence}
                for name, kind in [("L1", "Line"), ("Alfa", "Station"), ("Beta", "Station")]
            ],
            "relationships": [
                {"source": "L1", "target": name, "type": "CONNECTS", "evidence": self.evidence}
                for name in ("Alfa", "Beta")
            ],
        }

    def check(self, draft):
        return self.client.post("/api/validate", json={
            "method": "qwen", "description": self.text, "draft": json.dumps(draft),
        }).json()

    @patch("energy_graph.api.extract_documentary_json")
    def test_correct_draft_without_model_retry(self, extract):
        self.draft["relationships"][0]["target"] = "X"
        extract.return_value = json.dumps(self.draft)
        result = self.client.post("/api/parse", json={"description": self.text, "method": "qwen"})
        self.assertEqual(result.status_code, 422)
        body = result.json()
        self.assertNotIn("graph", body)
        self.assertEqual(len(body["preview"]["relationships"]), 1)
        fixed = json.loads(body["draft"])
        fixed["relationships"][0]["target"] = "Alfa"
        self.assertEqual(self.check(fixed)["report"]["status"], "VALID")
        extract.assert_called_once()

    def test_all_categories(self):
        nodes = self.draft["entities"]
        nodes.append(nodes[1])
        nodes[0]["attributes"] = {"length_km": -2}
        nodes[0]["evidence"] = {"quote": "Inna linia."}
        self.draft["relationships"][0]["type"] = "CONTAINS"
        report = self.check(self.draft)["report"]
        self.assertEqual(report["status"], "INVALID")
        self.assertEqual({i["code"] for i in report["issues"]}, {"S01", "D01", "E01", "T03", "T02"})

    def test_incomplete(self):
        self.draft["relationships"].pop()
        report = self.check(self.draft)["report"]
        self.assertEqual(report["status"], "INCOMPLETE")
        self.assertEqual(report["issues"][0]["severity"], "warning")

    def test_invalid_json(self):
        for raw in ("{", "1e999", "null"):
            result = self.client.post("/api/validate", json={"description": self.text, "draft": raw})
            self.assertEqual(result.status_code, 422)
            self.assertEqual(result.json()["draft"], raw)

    def test_regex_partial_preview(self):
        result = self.client.post("/api/parse", json={
            "description": "Szyna A ma napięcie 110 kV. Szyna A ma napięcie 110 kV. Szyna B ma napięcie 0 kV."
        }).json()
        self.assertEqual(len(result["preview"]["nodes"]), 1)
        self.assertEqual([i["code"] for i in result["report"]["issues"]], ["S01", "D01"])
