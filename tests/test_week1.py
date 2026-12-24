"""Unit tests for ChronoGraph data, ingestion, and triple-extraction helpers."""

import unittest
from pathlib import Path

from pipelines.extract_triples import (
    _parse_llm_json,
    canonicalize_entity,
    is_quote_grounded,
    normalize_relation,
    select_events_for_extraction,
)
from pipelines.ingestion import normalize_sources, to_utc_iso
from scripts.validate_data import validate_snapshot

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"


class TestWeek1Pipelines(unittest.TestCase):
    def test_to_utc_iso_formats(self):
        self.assertEqual(to_utc_iso("2024-08-06T08:44:30Z"), "2024-08-06T08:44:30Z")
        self.assertEqual(to_utc_iso("2024-08-06T09:30:00.000+0000"), "2024-08-06T09:30:00Z")
        self.assertEqual(to_utc_iso("2024-08-06T02:30:00-0700"), "2024-08-06T09:30:00Z")
        self.assertEqual(to_utc_iso(None), "")

    def test_canonicalize_entity(self):
        self.assertEqual(canonicalize_entity("gil", "Technology"), "Global Interpreter Lock (GIL)")
        self.assertEqual(canonicalize_entity("nogil", "Technology"), "Free-Threaded Python")
        self.assertEqual(canonicalize_entity("jit", "Technology"), "JIT Compiler")
        self.assertEqual(
            canonicalize_entity("PEP 0703: Making the GIL Optional", "Proposal"),
            "PEP-703",
        )
        self.assertEqual(canonicalize_entity("gh-116938", "Issue"), "issue_116938")
        self.assertEqual(
            canonicalize_entity("Add GitHub Action for checking free-threaded build", "Technology"),
            "Free-Threaded Python",
        )

    def test_quote_grounding_rejects_greetings_and_hallucinations(self):
        source = "Accepting PEP 703 makes CPython free-threaded so multiple threads can execute Python code in parallel."
        self.assertFalse(is_quote_grounded("Hi all,", source))
        self.assertFalse(is_quote_grounded("short", source))
        self.assertFalse(is_quote_grounded("Kubernetes cluster upgraded successfully", source))
        self.assertTrue(is_quote_grounded("Accepting PEP 703 makes CPython free-threaded", source))

    def test_relation_normalization_and_fenced_json(self):
        self.assertEqual(normalize_relation("proposed"), "ADVOCATED_FOR")
        self.assertEqual(normalize_relation("COMMITTED_CODE"), "COMMITTED_CODE")
        self.assertIsNone(normalize_relation("LIKES_PIZZA"))

        raw = """```json
        {"triples": [{"subject": "Brett Cannon", "relation": "ADVOCATED_FOR", "object": "PEP-703", "evidence_quote": "Accepting PEP 703 makes CPython free-threaded"}]}
        ```"""
        parsed = _parse_llm_json(raw)
        self.assertEqual(len(parsed.triples), 1)
        self.assertEqual(parsed.triples[0].object, "PEP-703")

    def test_interleaved_event_selection(self):
        sample = [
            {"event_id": "d1", "source_type": "dev_discussion", "title": "PEP 703 feedback", "timestamp": "2024-06-01T00:00:00Z"},
            {"event_id": "d2", "source_type": "dev_discussion", "title": "PEP 744 JIT", "timestamp": "2024-06-02T00:00:00Z"},
            {"event_id": "p1", "source_type": "github_pr", "title": "Py_GIL_DISABLED PR", "timestamp": "2024-07-01T00:00:00Z"},
            {"event_id": "i1", "source_type": "github_issue", "title": "Free-threading issue", "timestamp": "2024-08-01T00:00:00Z"},
        ]
        selected = select_events_for_extraction(sample, limit=3)
        self.assertEqual([s["source_type"] for s in selected], ["dev_discussion", "github_pr", "github_issue"])

    def test_snapshot_and_normalization(self):
        errors, counts = validate_snapshot(DATA_DIR)
        self.assertEqual(errors, [])
        self.assertGreater(counts["dev_discussions"], 0)
        self.assertGreater(counts["github_prs"], 0)
        self.assertGreater(counts["github_issues"], 0)

        events = normalize_sources(DATA_DIR)
        self.assertGreater(len(events), 100)
        timestamps = [e["timestamp"] for e in events]
        self.assertEqual(timestamps, sorted(timestamps))


if __name__ == "__main__":
    unittest.main()
