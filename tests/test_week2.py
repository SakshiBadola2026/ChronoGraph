"""Unit tests for ChronoGraph Week 2 Neo4j temporal graph & FastAPI API."""

import unittest

from fastapi.testclient import TestClient

from backend.app import app
from pipelines.neo4j_graph import (
    build_upsert_cypher,
    parse_timestamp_metadata,
    prepare_temporal_records,
    sanitize_entity_type,
    sanitize_relation,
)


class TestWeek2Neo4jAndApi(unittest.TestCase):
    def test_parse_timestamp_metadata(self):
        iso_str, epoch, year = parse_timestamp_metadata("2023-05-04T18:22:11.398Z")
        self.assertEqual(iso_str, "2023-05-04T18:22:11Z")
        self.assertEqual(year, 2023)
        self.assertGreater(epoch, 1680000000)

    def test_sanitize_relation_and_entity_type(self):
        self.assertEqual(sanitize_relation("committed_code"), "COMMITTED_CODE")
        with self.assertRaises(ValueError):
            sanitize_relation("DROP_TABLE")
        self.assertEqual(sanitize_entity_type("Person"), "Person")
        self.assertEqual(sanitize_entity_type("UnknownThing"), "Technology")

    def test_prepare_temporal_records_adds_strict_timestamps(self):
        sample = [
            {
                "subject": "brandtbucher",
                "subject_type": "Person",
                "relation": "COMMITTED_CODE",
                "object": "JIT Compiler",
                "object_type": "Technology",
                "timestamp": "2023-12-25T07:17:38Z",
                "event_id": "pr_113465",
                "source_id": "pr_113465",
                "source_type": "github_pr",
                "author": "brandtbucher",
                "evidence_quote": "A copy-and-patch JIT compiler",
                "url": "https://github.com/python/cpython/pull/113465",
            }
        ]
        prepared = prepare_temporal_records(sample)
        self.assertEqual(len(prepared), 1)
        rec = prepared[0]
        self.assertEqual(rec["year"], 2023)
        self.assertEqual(rec["timestamp_iso"], "2023-12-25T07:17:38Z")
        self.assertIsInstance(rec["timestamp_epoch"], int)

    def test_upsert_cypher_enforces_node_and_edge_timestamps(self):
        cypher = build_upsert_cypher("COMMITTED_CODE", "Person", "Technology")
        self.assertIn("s.first_seen = datetime($timestamp_iso)", cypher)
        self.assertIn("s.last_seen = datetime($timestamp_iso)", cypher)
        self.assertIn("o.timestamp = datetime($timestamp_iso)", cypher)
        self.assertIn("r.timestamp = datetime($timestamp_iso)", cypher)
        self.assertIn("ev:SourceEvent", cypher)

    def test_fastapi_health_and_graph_endpoints(self):
        client = TestClient(app)
        health = client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")

        graph = client.get("/api/graph?q=PEP%20703&until=2023-12-31")
        self.assertEqual(graph.status_code, 200)
        payload = graph.json()
        self.assertIn("nodes", payload)
        self.assertIn("edges", payload)
        for edge in payload["edges"]:
            self.assertLessEqual(edge["timestamp"][:4], "2023")


if __name__ == "__main__":
    unittest.main()
