import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from energy_graph.api import app
from energy_graph.neo4j_repository import RepositoryError, _details


class HistoryTests(unittest.TestCase):
    client = TestClient(app)

    @patch("energy_graph.api.list_graphs")
    def test_empty_and_offline(self, listing):
        listing.return_value = []
        self.assertEqual(self.client.get("/api/graphs").json(), {"items": []})
        listing.side_effect = RepositoryError("Brak połączenia")
        self.assertEqual(self.client.get("/api/graphs").status_code, 503)

    @patch("energy_graph.api.extract_documentary_json")
    @patch("energy_graph.api.read_graph")
    def test_read_without_model(self, read, extract):
        path = "/api/graphs/" + str(uuid4())
        read.return_value = None
        self.assertEqual(self.client.get(path).status_code, 404)
        read.return_value = {"description": "Stacja A", "graph": {"nodes": []}}
        self.assertEqual(self.client.get(path).json(), read.return_value)
        extract.assert_not_called()

    @patch("energy_graph.api.query_graph")
    def test_only_supported_queries(self, query):
        uid = uuid4()
        path = f"/api/graphs/{uid}/query"
        for args in ({"kind":"other"}, {"kind":"voltage", "voltage":-1},
                     {"kind":"contains"}, {"kind":"bus_voltage", "voltage":"nan"}):
            self.assertEqual(self.client.get(path, params=args).status_code, 422)
        query.assert_not_called()
        query.return_value = [{"name": "B1"}]
        result = self.client.get(path, params={"kind":"contains", "target":"A"})
        self.assertEqual(result.json()["items"], query.return_value)
        query.assert_called_once_with(uid, "contains", "A", None)

    @patch("energy_graph.api.query_graph", return_value=[])
    def test_empty_query(self, query):
        uid = uuid4()
        result = self.client.get(f"/api/graphs/{uid}/query?kind=voltage&voltage=110")
        query.assert_called_once_with(uid, "voltage", "", 110)
        self.assertEqual(result.json(), {"items": []})

    def test_evidence(self):
        self.assertEqual(_details({"attributes_json": "{}"}), {"properties": {}})
        record = _details({"attributes_json": '{"voltage_kv":110}', "quote": "110 kV",
                           "status": "EXPLICIT", "source_id": "input"})
        self.assertEqual(record["properties"]["voltage_kv"], 110)
        self.assertEqual(record["evidence"]["quote"], "110 kV")
