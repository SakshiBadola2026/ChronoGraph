"""Unit tests for Temporal Cypher routing, follow-up history, summarization, and audit API."""

import unittest

from fastapi.testclient import TestClient

from backend.app import app
from backend.temporal_rag import (
    build_temporal_cypher_plan,
    evaluate_extraction_accuracy,
    resolve_followup_query,
    summarize_graph_phases,
)


class TestTemporalGraphRag(unittest.TestCase):
    def test_followup_resolution_carries_topic_from_history(self):
        history = [
            {"role": "user", "content": "Why did Python decide to make the GIL optional in PEP 703?"},
            {"role": "assistant", "content": "Chronological Forensics Report on PEP-703 free-threading."},
        ]
        resolved, topic = resolve_followup_query("What concerns were raised about it?", history)
        self.assertEqual(topic, "PEP-703")
        self.assertIn("PEP-703", resolved)

    def test_build_temporal_cypher_plan_parses_year_and_relations(self):
        plan = build_temporal_cypher_plan("What concerns were raised in 2024 about PEP 703?")
        self.assertEqual(plan["params"]["start_iso"], "2024-01-01T00:00:00Z")
        self.assertEqual(plan["params"]["end_iso"], "2024-12-31T23:59:59Z")
        self.assertIn("ARGUED_AGAINST", plan["params"]["relations"])
        self.assertIn("ORDER BY r.timestamp ASC", plan["cypher"])

    def test_summarize_graph_phases_groups_by_year(self):
        citations = [
            {"author": "Sam Gross", "timestamp": "2023-05-04T18:22:11Z"},
            {"author": "Brandt Bucher", "timestamp": "2024-04-12T00:33:50Z"},
        ]
        triples = [{"object": "PEP-703", "timestamp": "2023-05-04T18:22:11Z"}]
        summaries = summarize_graph_phases(citations, triples)
        self.assertIn("2023", summaries)
        self.assertIn("2024", summaries)
        self.assertIn("Sam Gross", summaries["2023"])

    def test_extraction_accuracy_and_fastapi_ask_and_audit(self):
        acc = evaluate_extraction_accuracy()
        self.assertGreater(acc["total_triples"], 0)
        self.assertEqual(acc["hallucination_count"], 0)
        self.assertEqual(acc["grounding_accuracy_pct"], 100.0)

        client = TestClient(app)
        ask_resp = client.post(
            "/api/ask",
            json={
                "question": "Why did Python decide to make the GIL optional in PEP 703?",
                "history": [],
            },
        )
        self.assertEqual(ask_resp.status_code, 200)
        body = ask_resp.json()
        self.assertIn("cypher_query", body)
        self.assertGreater(len(body["citations"]), 0)

        audit_resp = client.get("/api/audit")
        self.assertEqual(audit_resp.status_code, 200)
        audit_data = audit_resp.json()
        self.assertEqual(audit_data["nodes_missing_timestamp"], 0)
        self.assertEqual(audit_data["edges_missing_timestamp"], 0)


if __name__ == "__main__":
    unittest.main()
