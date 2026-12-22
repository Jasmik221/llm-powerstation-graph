import unittest
from unittest.mock import patch

from neo4j.exceptions import AuthError

from energy_graph.neo4j_repository import connection_status


class ConnectionTests(unittest.TestCase):
    @patch("energy_graph.neo4j_repository.dotenv_values", return_value={})
    def test_missing_configuration(self, config):
        self.assertFalse(connection_status()["ok"])

    @patch("energy_graph.neo4j_repository.dotenv_values", return_value={
        "NEO4J_URI": "bolt://localhost", "NEO4J_USERNAME": "neo4j",
        "NEO4J_PASSWORD": "fake-secret", "NEO4J_DATABASE": "neo4j",
    })
    @patch("energy_graph.neo4j_repository.GraphDatabase.driver", side_effect=AuthError("fake-secret"))
    def test_auth_failure_does_not_expose_details(self, driver, config):
        result = connection_status()
        self.assertFalse(result["ok"])
        self.assertNotIn("fake-secret", str(result))
