import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from energy_graph.api import app


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_default_regex(self):
        result = self.client.post("/api/parse", json={"description": "Szyna B1 ma napięcie 110 kV."})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["graph"]["nodes"][0]["id"], "B1")
        self.assertGreaterEqual(result.json()["elapsed_ms"], 0)

    @patch("energy_graph.documentary_extractor.Client")
    def test_documentary_evidence(self, client):
        response = SimpleNamespace(content="""{
            "entities":[
                {"id":"A","type":"Station","name":"Alfa","evidence":{"quote":"Stacja Alfa ma szynę B1."}},
                {"id":"B1","type":"Bus","name":"B1","evidence":{"quote":"Stacja Alfa ma szynę B1."}}
            ],
            "relationships":[{"source":"A","target":"B1","type":"CONTAINS",
                              "evidence":{"quote":"Stacja Alfa ma szynę B1."}}]
        }""")
        client.return_value.chat.return_value = SimpleNamespace(message=response)
        payload = {"method": "qwen", "description": "Stacja Alfa ma szynę B1."}
        result = self.client.post("/api/parse", json=payload).json()
        rel = result["graph"]["relationships"][0]
        self.assertEqual((rel["from"], rel["to"]), ("A", "B1"))
        self.assertEqual(rel["evidence"]["quote"], payload["description"])
        payload["description"] = "Stacja Beta."
        invalid = self.client.post("/api/parse", json=payload)
        self.assertEqual(invalid.status_code, 422)
        self.assertNotIn("graph", invalid.json())

    @patch("energy_graph.api.extract_documentary_json", side_effect=ConnectionError)
    def test_offline(self, extract):
        result = self.client.post("/api/parse", json={"method": "qwen", "description": "Stacja A."})
        self.assertEqual(result.status_code, 503)
        self.assertIn("ollama serve", result.json()["error"])
