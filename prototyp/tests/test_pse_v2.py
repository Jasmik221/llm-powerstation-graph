import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient
from energy_graph.api import app
from energy_graph.cases_v2 import CASES_V2
from energy_graph.experiments import evaluate
from energy_graph.extraction_models import DocumentaryGraph
from energy_graph.neo4j_repository import _properties
from energy_graph.validation import validate_draft


def fetch(slug):
    return deepcopy(CASES_V2[f"dev-pse-{slug}-v2"])


def scored(case):
    return evaluate(dict(case_id=case["id"], draft=json.dumps(case["gold"])))


class PseV2(unittest.TestCase):
    def test_references(self):
        self.assertEqual(len(CASES_V2), 6)
        for slug, count in dict(litpol=2,swepol=2,dobrzen=1,lomza=4,polaniec=3,jamki=1).items():
            with self.subTest(slug=slug):
                c = fetch(slug)
                graph = DocumentaryGraph.model_validate(c["gold"])
                self.assertEqual(len(graph.relationships), count)
                result = scored(c)
                self.assertEqual(result["report"]["status"], "INCOMPLETE" if slug=="dobrzen" else "VALID")
                for metric in result["metrics"].values():
                    self.assertEqual(metric["fp"] + metric["fn"], 0)

    def test_line_tap(self):
        c = fetch("dobrzen")
        self.assertEqual({i["code"] for i in scored(c)["report"]["issues"]}, {"T02"})
        report, _ = validate_draft(c["gold"], c["text"], "qwen", legacy=True)
        self.assertIn("T03", [i.code for i in report.issues])
        link = c["gold"]["relationships"][0]
        link["source"],link["target"] = link["target"],link["source"]
        self.assertEqual(scored(c)["metrics"]["relationships"]["fn"], 1)
        link["target"]=link["source"]
        self.assertIn("T04", [i["code"] for i in scored(c)["report"]["issues"]])

    def test_measurements(self):
        c = fetch("swepol")
        attrs = c["gold"]["entities"][0]["attributes"]
        self.assertEqual(_properties({"properties":attrs})["power_mw"], 600)
        del attrs["length_qualifier"]
        del attrs["power_mw"]
        self.assertEqual(scored(c)["metrics"]["attributes"]["fn"], 2)
        c = fetch("polaniec")
        c["gold"]["entities"][1]["attributes"]["hv_kv"]=100
        self.assertIn("D04",[i["code"] for i in scored(c)["report"]["issues"]])
        c = fetch("jamki")
        c["gold"]["relationships"][0]["attributes"].clear()
        self.assertEqual(scored(c)["metrics"]["attributes"]["fn"], 1)

    @patch("energy_graph.experiments.models",return_value=["demo"])
    @patch("energy_graph.experiments.extract_documentary_json")
    def test_version_selection(self, extract, models):
        c = fetch("lomza")
        extract.return_value = json.dumps(c["gold"])
        client = TestClient(app)
        url = "/api/experiments"
        with TemporaryDirectory() as folder, patch("energy_graph.experiments.DB",Path(folder)/"runs.db"):
            self.assertEqual(client.get(url+"?version=unknown").status_code,422)
            saved=client.post(url,json={"case_id":c["id"],"model":"demo"}).json()
            extract.assert_called_once_with(c["text"],"demo",legacy=False)
            v2=client.get(url+"?version=v2").json()
            self.assertEqual(len(v2["cases"]),6)
            self.assertEqual(v2["results"],[saved])
            self.assertNotIn(saved, client.get(url+"?version=v1").json()["results"])

