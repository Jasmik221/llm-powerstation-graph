import json
import unittest
from copy import deepcopy
from unittest.mock import patch
from fastapi.testclient import TestClient
from energy_graph.api import app
from energy_graph.experiments import evaluate
from energy_graph.pilot import GOLD


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        storage = patch("energy_graph.experiments.DB", ":memory:")
        storage.start()
        self.addCleanup(storage.stop)
        self.graph = deepcopy(GOLD)

    def result(self):
        return evaluate({"draft": json.dumps(self.graph)})

    def test_alias_and_ids(self):
        self.graph["entities"][2].update(name="Alytus (Olita)", id="other")
        self.graph["relationships"][1]["target"] = "other"
        self.assertEqual([m["f1"] for m in self.result()["metrics"].values()], [1,1,1])

    def test_missing_and_wrong(self):
        self.graph["relationships"].pop()
        self.graph["entities"][0]["attributes"]["voltage_kv"] = 110
        scores = self.result()["metrics"]
        self.assertEqual(scores["relationships"]["precision"], 1)
        self.assertEqual(scores["relationships"]["recall"], .5)
        self.assertAlmostEqual(scores["relationships"]["f1"], 2/3)
        self.assertEqual(scores["attributes"]["f1"], 0)

    def test_direction_and_duplicates(self):
        self.graph["relationships"][0].update(source="elk", target="line")
        self.graph["relationships"].append(self.graph["relationships"][1])
        m = self.result()["metrics"]["relationships"]
        self.assertEqual((m["tp"],m["fp"],m["fn"]), (1,2,1))

    def test_bad_output(self):
        self.assertIsNone(evaluate({"draft":"{"})["metrics"])
        self.graph["entities"][1]["evidence"]["source_id"] = "elk"
        self.assertEqual(self.result()["source_mismatches"], 1)

    def test_reference_cases(self):
        self.assertEqual(len(CASES), 6)
        for case in CASES.values():
            with self.subTest(case=case["id"]):
                report, _ = validate_draft(case["gold"],case["text"],"qwen")
                self.assertNotEqual(report.status, "INVALID")
                result = evaluate(dict(case_id=case["id"], draft=json.dumps(case["gold"])))
                for metric in result["metrics"].values():
                    self.assertEqual((metric["fp"],metric["fn"]), (0,0))

    @patch("energy_graph.experiments.models",return_value=["demo"])
    @patch("energy_graph.experiments.extract_documentary_json")
    def test_archive(self, extract, models):
        case = CASES["dev-pse-jamki-v1"]
        extract.return_value = json.dumps(case["gold"])
        client = TestClient(app)
        with TemporaryDirectory() as path, patch("energy_graph.experiments.DB", Path(path)/"test.db"):
            for uid, code in (("bad",404),(case["id"],200)):
                response = client.post("/api/experiments",json={"model":"demo","case_id":uid})
                self.assertEqual(response.status_code,code)
            extract.assert_called_once_with(case["text"],"demo",legacy=True)
            saved = client.get("/api/experiments").json()["results"][-1]
            self.assertEqual(saved, response.json())
            self.assertEqual(saved["metrics"]["relationships"]["tp"],1)

    @patch("energy_graph.experiments.models",return_value=["demo"])
    @patch("energy_graph.experiments.extract_documentary_json", return_value=json.dumps(GOLD))
    def test_run(self, extract, models):
        client = TestClient(app)
        self.assertEqual(client.post("/api/experiments",json={"model":"other"}).status_code,422)
        result = client.post("/api/experiments",json={"model":"demo"}).json()
        self.assertEqual(result["metrics"]["entities"]["tp"],3)
        extract.assert_called_once()
from tempfile import TemporaryDirectory
from pathlib import Path
from energy_graph.cases import CASES
from energy_graph.validation import validate_draft
