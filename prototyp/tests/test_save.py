import json
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from energy_graph.api import app
from energy_graph.neo4j_repository import RepositoryError


class SaveTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.data = dict(name="Test", description="Szyna B1 ma napięcie 110 kV.",
                         extraction_id=str(uuid4()), approved=True, elapsed_ms=12)
        self.data["draft"] = self.client.post("/api/parse", json=self.data).json()["draft"]
        mock = patch("energy_graph.api.save_graph", return_value={"ok": True})
        self.save = mock.start()
        self.addCleanup(mock.stop)

    def send(self, **changes):
        return self.client.post("/api/graphs", json={**self.data, **changes})

    def test_server_rechecks_input(self):
        for change in (dict(approved=False), dict(name=" "), dict(draft="{"),
                       dict(draft=self.data["draft"].replace("110", "-110")),
                       dict(draft='{"buses":[],"lines":[],"loads":[]}', accept_warnings=True)):
            self.assertEqual(self.send(**change).status_code, 422)
        self.save.assert_not_called()
        self.assertEqual(self.send().status_code, 200)
        self.assertEqual(self.save.call_args.args[1]["nodes"][0]["id"], "B1")

    def test_warning_requires_consent(self):
        text = "Linia L1."
        entity = dict(id="L1", name="L1", type="Line", evidence=dict(quote=text))
        self.data.update(method="qwen", description=text,
                         draft=json.dumps(dict(entities=[entity], relationships=[])))
        self.assertEqual(self.send().status_code, 422)
        self.save.assert_not_called()
        self.assertEqual(self.send(accept_warnings=True).status_code, 200)
        self.assertEqual(self.save.call_args.args[2].status, "INCOMPLETE")

    def test_unavailable_database(self):
        self.save.side_effect = RepositoryError("Brak połączenia")
        self.assertEqual(self.send().status_code, 503)
