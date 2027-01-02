from copy import deepcopy
from unittest import TestCase
import json
from energy_graph.experiments import evaluate
from energy_graph.cases_v2 import CASES_V2
from energy_graph.line_matching import diagnostic_copy


class MatchingTests(TestCase):
    def setUp(self):
        self.case = CASES_V2["dev-pse-lomza-v2"]
        self.g = deepcopy(self.case["gold"])
        for n in self.g["entities"]:
            if n["type"] == "Line":
                n["name"] = "Linia " + n["id"]

    def changes(self):
        return diagnostic_copy(self.case, self.g)[1]

    def test_separate_result(self):
        self.g["relationships"].reverse()
        before = deepcopy(self.g)
        self.assertEqual(len(self.changes()), 2)
        self.assertEqual(before, self.g)
        r = evaluate(dict(case_id=self.case["id"], draft=json.dumps(self.g)))
        self.assertEqual(r["metrics"]["relationships"]["tp"], 0)
        self.assertEqual(r["endpoint_score"]["tp"], 4)

    def test_wrong_and_missing(self):
        e = self.g["relationships"][0]
        e["target"] = "oltarzew"
        self.assertEqual(len(self.changes()), 1)
        e["target"] = "unknown"
        self.assertEqual(len(self.changes()), 1)
        self.g["relationships"].pop(0)
        self.assertEqual(len(self.changes()), 1)

    def test_duplicate_and_parallel(self):
        edges = self.g["relationships"]
        edges.append(edges[0].copy())
        self.assertEqual(len(self.changes()), 1)
        edges.pop()
        edges[2]["target"] = edges[0]["target"]
        self.assertFalse(self.changes())

    def test_proper_names_are_preserved(self):
        case = CASES_V2["dev-pse-swepol-v2"]
        g = deepcopy(case["gold"])
        g["entities"][0]["name"] = "Zła nazwa"
        self.assertFalse(diagnostic_copy(case,g)[1])

