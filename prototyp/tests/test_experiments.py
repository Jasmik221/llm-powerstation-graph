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

    @patch("energy_graph.experiments.models",return_value=["demo"])
    @patch("energy_graph.experiments.extract_documentary_json", return_value=json.dumps(GOLD))
    def test_run(self, extract, models):
        client = TestClient(app)
        self.assertEqual(client.post("/api/experiments",json={"model":"other"}).status_code,422)
        result = client.post("/api/experiments",json={"model":"demo"}).json()
        self.assertEqual(result["metrics"]["entities"]["tp"],3)
        extract.assert_called_once()
