"""Inject extracted temporal triples into Neo4j with strict node & edge timestamps.

Reads:
- data/extracted_triples.json
- data/normalized_events.json (optional event titles for provenance nodes)

Usage:
    python pipelines/neo4j_graph.py --inject --audit
    python pipelines/neo4j_graph.py --audit
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from neo4j import GraphDatabase

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = ROOT_DIR / "data"

ALLOWED_RELATIONS = {
    "ADVOCATED_FOR",
    "ARGUED_AGAINST",
    "COMMITTED_CODE",
    "REVIEWED",
    "REPORTED_ISSUE",
    "REPLACES",
}

ALLOWED_ENTITY_TYPES = {"Person", "Technology", "Proposal", "Issue"}


def load_env_file(env_path: Path | None = None) -> None:
    """Load simple KEY=VALUE lines from .env without overriding OS environment variables."""
    target = env_path or (ROOT_DIR / ".env")
    if not target.exists():
        return
    for raw_line in target.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def get_neo4j_config() -> tuple[str, str, str, str]:
    """Read Neo4j Bolt URI, credentials, and database name cleanly from environment."""
    load_env_file()
    uri = os.environ.get("NEO4J_URI", "bolt://127.0.0.1:7687")
    user = os.environ.get("NEO4J_USERNAME", "neo4j")
    password = os.environ.get("NEO4J_PASSWORD", "chronograph123")
    database = os.environ.get("NEO4J_DATABASE", "neo4j")
    return uri, user, password, database


def parse_timestamp_metadata(raw_ts: str) -> tuple[str, int, int]:
    """Return normalized UTC ISO string, Unix epoch seconds, and integer year."""
    cleaned = (raw_ts or "").strip()
    if cleaned.endswith("Z"):
        iso_for_parse = cleaned[:-1] + "+00:00"
    else:
        iso_for_parse = cleaned
    dt = datetime.fromisoformat(iso_for_parse)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt_utc = dt.astimezone(timezone.utc)
    iso_str = dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    return iso_str, int(dt_utc.timestamp()), dt_utc.year


def sanitize_relation(raw_rel: str) -> str:
    """Ensure only known ontology relationship labels are injected into Cypher."""
    rel = (raw_rel or "").strip().upper()
    if rel not in ALLOWED_RELATIONS:
        raise ValueError(f"Unsupported relation type: {raw_rel!r}")
    return rel


def sanitize_entity_type(raw_type: str | None) -> str:
    """Ensure Neo4j node secondary label belongs to our known ontology."""
    cleaned = (raw_type or "Technology").strip()
    return cleaned if cleaned in ALLOWED_ENTITY_TYPES else "Technology"


def prepare_temporal_records(
    triples: list[dict[str, Any]],
    events_by_id: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Attach strict timestamp fields (ISO, epoch, year) to every triple payload."""
    prepared: list[dict[str, Any]] = []
    lookup = events_by_id or {}

    for item in triples:
        ts_iso, ts_epoch, year = parse_timestamp_metadata(item["timestamp"])
        rel = sanitize_relation(item["relation"])
        subj_type = sanitize_entity_type(item.get("subject_type"))
        obj_type = sanitize_entity_type(item.get("object_type"))
        ev = lookup.get(item.get("event_id", ""), {})

        prepared.append({
            "subject": item["subject"].strip(),
            "subject_type": subj_type,
            "relation": rel,
            "object": item["object"].strip(),
            "object_type": obj_type,
            "timestamp_iso": ts_iso,
            "timestamp_epoch": ts_epoch,
            "year": year,
            "event_id": item["event_id"],
            "source_id": item.get("source_id") or item["event_id"],
            "source_type": item.get("source_type") or "dev_discussion",
            "author": item.get("author") or "Unknown",
            "evidence_quote": (item.get("evidence_quote") or "").strip(),
            "url": item.get("url") or "",
            "event_title": (ev.get("title") or item.get("source_id") or item["event_id"]),
        })

    return prepared


def connect_driver(uri: str | None = None, user: str | None = None, password: str | None = None):
    """Create and verify an official Neo4j Python Bolt driver."""
    cfg_uri, cfg_user, cfg_pass, _ = get_neo4j_config()
    driver = GraphDatabase.driver(uri or cfg_uri, auth=(user or cfg_user, password or cfg_pass))
    try:
        driver.verify_connectivity()
    except Exception:
        driver.close()
        raise
    return driver


def ensure_constraints(driver, database: str = "neo4j") -> None:
    """Create uniqueness constraints and timestamp indexes on Entity and SourceEvent nodes."""
    statements = [
        "CREATE CONSTRAINT entity_name_unique IF NOT EXISTS FOR (n:Entity) REQUIRE n.name IS UNIQUE",
        "CREATE CONSTRAINT source_event_unique IF NOT EXISTS FOR (e:SourceEvent) REQUIRE e.event_id IS UNIQUE",
        "CREATE INDEX entity_timestamp_idx IF NOT EXISTS FOR (n:Entity) ON (n.timestamp)",
    ]
    with driver.session(database=database) as session:
        for stmt in statements:
            session.run(stmt)


def build_upsert_cypher(relation: str, subject_type: str, object_type: str) -> str:
    """Build parameterized Cypher ensuring strict datetime timestamps on both nodes & edges."""
    rel = sanitize_relation(relation)
    s_label = sanitize_entity_type(subject_type)
    o_label = sanitize_entity_type(object_type)

    return f"""
    MERGE (s:Entity {{name: $subject}})
    ON CREATE SET
        s.entity_type = $subject_type,
        s.first_seen = datetime($timestamp_iso),
        s.last_seen = datetime($timestamp_iso),
        s.first_seen_iso = $timestamp_iso,
        s.last_seen_iso = $timestamp_iso,
        s.timestamp = datetime($timestamp_iso),
        s.timestamp_iso = $timestamp_iso,
        s.timestamp_epoch = $timestamp_epoch
    ON MATCH SET
        s.entity_type = COALESCE(s.entity_type, $subject_type),
        s.first_seen = CASE WHEN datetime($timestamp_iso) < s.first_seen THEN datetime($timestamp_iso) ELSE s.first_seen END,
        s.last_seen = CASE WHEN datetime($timestamp_iso) > s.last_seen THEN datetime($timestamp_iso) ELSE s.last_seen END,
        s.first_seen_iso = CASE WHEN $timestamp_epoch < s.timestamp_epoch THEN $timestamp_iso ELSE s.first_seen_iso END,
        s.last_seen_iso = CASE WHEN $timestamp_iso > s.last_seen_iso THEN $timestamp_iso ELSE s.last_seen_iso END,
        s.timestamp = CASE WHEN datetime($timestamp_iso) < s.timestamp THEN datetime($timestamp_iso) ELSE s.timestamp END,
        s.timestamp_iso = s.first_seen_iso,
        s.timestamp_epoch = CASE WHEN $timestamp_epoch < s.timestamp_epoch THEN $timestamp_epoch ELSE s.timestamp_epoch END
    SET s:{s_label}

    MERGE (o:Entity {{name: $object}})
    ON CREATE SET
        o.entity_type = $object_type,
        o.first_seen = datetime($timestamp_iso),
        o.last_seen = datetime($timestamp_iso),
        o.first_seen_iso = $timestamp_iso,
        o.last_seen_iso = $timestamp_iso,
        o.timestamp = datetime($timestamp_iso),
        o.timestamp_iso = $timestamp_iso,
        o.timestamp_epoch = $timestamp_epoch
    ON MATCH SET
        o.entity_type = COALESCE(o.entity_type, $object_type),
        o.first_seen = CASE WHEN datetime($timestamp_iso) < o.first_seen THEN datetime($timestamp_iso) ELSE o.first_seen END,
        o.last_seen = CASE WHEN datetime($timestamp_iso) > o.last_seen THEN datetime($timestamp_iso) ELSE o.last_seen END,
        o.first_seen_iso = CASE WHEN $timestamp_epoch < o.timestamp_epoch THEN $timestamp_iso ELSE o.first_seen_iso END,
        o.last_seen_iso = CASE WHEN $timestamp_iso > o.last_seen_iso THEN $timestamp_iso ELSE o.last_seen_iso END,
        o.timestamp = CASE WHEN datetime($timestamp_iso) < o.timestamp THEN datetime($timestamp_iso) ELSE o.timestamp END,
        o.timestamp_iso = o.first_seen_iso,
        o.timestamp_epoch = CASE WHEN $timestamp_epoch < o.timestamp_epoch THEN $timestamp_epoch ELSE o.timestamp_epoch END
    SET o:{o_label}

    MERGE (ev:SourceEvent {{event_id: $event_id}})
    SET ev.source_id = $source_id,
        ev.source_type = $source_type,
        ev.author = $author,
        ev.title = $event_title,
        ev.url = $url,
        ev.timestamp = datetime($timestamp_iso),
        ev.timestamp_iso = $timestamp_iso,
        ev.timestamp_epoch = $timestamp_epoch,
        ev.year = $year

    MERGE (s)-[r:{rel} {{event_id: $event_id}}]->(o)
    SET r.relation = $relation,
        r.timestamp = datetime($timestamp_iso),
        r.timestamp_iso = $timestamp_iso,
        r.timestamp_epoch = $timestamp_epoch,
        r.year = $year,
        r.source_id = $source_id,
        r.source_type = $source_type,
        r.author = $author,
        r.evidence_quote = $evidence_quote,
        r.url = $url

    MERGE (s)-[p:EVIDENCED_BY {{event_id: $event_id}}]->(ev)
    SET p.timestamp = datetime($timestamp_iso),
        p.timestamp_iso = $timestamp_iso,
        p.timestamp_epoch = $timestamp_epoch
    """


def inject_triples_to_neo4j(
    data_dir: Path = DEFAULT_DATA_DIR,
    clear_existing: bool = False,
) -> dict[str, Any]:
    """Read extracted_triples.json and inject timestamped nodes & edges into Neo4j."""
    triples_path = data_dir / "extracted_triples.json"
    if not triples_path.exists():
        raise FileNotFoundError(f"Missing {triples_path}. Run `python pipelines/extract_triples.py` first.")

    triples = json.loads(triples_path.read_text(encoding="utf-8"))
    events_path = data_dir / "normalized_events.json"
    events_by_id: dict[str, dict[str, Any]] = {}
    if events_path.exists():
        for ev in json.loads(events_path.read_text(encoding="utf-8")):
            events_by_id[ev["event_id"]] = ev

    records = prepare_temporal_records(triples, events_by_id)
    uri, user, password, database = get_neo4j_config()

    with connect_driver(uri, user, password) as driver:
        if clear_existing:
            with driver.session(database=database) as session:
                session.run("MATCH (n) DETACH DELETE n")
        ensure_constraints(driver, database=database)

        with driver.session(database=database) as session:
            for rec in records:
                cypher = build_upsert_cypher(rec["relation"], rec["subject_type"], rec["object_type"])
                session.run(cypher, **rec)

        audit = run_graph_audit(driver, database=database)
        audit["injected_triples"] = len(records)
        return audit


def query_temporal_subgraph(
    driver,
    database: str = "neo4j",
    until_iso: str = "",
    entity: str = "",
    keywords: list[str] | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """Query Neo4j for chronological edges ordered by timestamp with node date spans."""
    cypher = """
    MATCH (s:Entity)-[r]->(o:Entity)
    WHERE type(r) <> 'EVIDENCED_BY'
      AND ($until_iso = "" OR r.timestamp <= datetime($until_iso))
      AND ($entity = "" OR toLower(s.name) = toLower($entity) OR toLower(o.name) = toLower($entity))
    RETURN s.name AS subject,
           s.entity_type AS subject_type,
           s.first_seen_iso AS subject_first_seen,
           s.last_seen_iso AS subject_last_seen,
           type(r) AS relation,
           o.name AS object,
           o.entity_type AS object_type,
           o.first_seen_iso AS object_first_seen,
           o.last_seen_iso AS object_last_seen,
           r.timestamp_iso AS timestamp,
           r.timestamp_epoch AS timestamp_epoch,
           r.event_id AS event_id,
           r.source_id AS source_id,
           r.source_type AS source_type,
           r.author AS author,
           r.evidence_quote AS evidence_quote,
           r.url AS url
    ORDER BY r.timestamp ASC
    LIMIT $limit
    """
    with driver.session(database=database) as session:
        rows = [dict(record) for record in session.run(cypher, until_iso=until_iso, entity=entity, limit=limit)]

    if keywords:
        lower_kw = [k.lower() for k in keywords if len(k) >= 2]
        filtered = [
            row for row in rows
            if any(
                kw in f"{row['subject']} {row['relation']} {row['object']} {row['evidence_quote']}".lower()
                for kw in lower_kw
            )
        ]
        if filtered:
            rows = filtered

    nodes_map: dict[str, dict[str, Any]] = {}
    for row in rows:
        nodes_map.setdefault(row["subject"], {
            "id": row["subject"],
            "label": row["subject"],
            "entity_type": row["subject_type"] or "Person",
            "first_seen": row["subject_first_seen"],
            "last_seen": row["subject_last_seen"],
        })
        nodes_map.setdefault(row["object"], {
            "id": row["object"],
            "label": row["object"],
            "entity_type": row["object_type"] or "Technology",
            "first_seen": row["object_first_seen"],
            "last_seen": row["object_last_seen"],
        })

    return {
        "nodes": list(nodes_map.values()),
        "edges": rows,
    }


def run_graph_audit(driver, database: str = "neo4j") -> dict[str, Any]:
    """Run Week 2 Cypher checks verifying strict node/edge timestamps and topology."""
    with driver.session(database=database) as session:
        entity_count = session.run("MATCH (n:Entity) RETURN count(n) AS c").single()["c"]
        event_count = session.run("MATCH (e:SourceEvent) RETURN count(e) AS c").single()["c"]
        edge_count = session.run(
            "MATCH (:Entity)-[r]->(:Entity) WHERE type(r) <> 'EVIDENCED_BY' RETURN count(r) AS c"
        ).single()["c"]
        nodes_missing_ts = session.run(
            "MATCH (n) WHERE n.timestamp IS NULL RETURN count(n) AS c"
        ).single()["c"]
        edges_missing_ts = session.run(
            "MATCH ()-[r]->() WHERE r.timestamp IS NULL RETURN count(r) AS c"
        ).single()["c"]
        by_relation = {
            row["rel"]: row["c"]
            for row in session.run(
                "MATCH (:Entity)-[r]->(:Entity) RETURN type(r) AS rel, count(r) AS c ORDER BY c DESC"
            )
        }
        by_year = {
            str(row["y"]): row["c"]
            for row in session.run(
                "MATCH (:Entity)-[r]->(:Entity) RETURN r.year AS y, count(r) AS c ORDER BY y ASC"
            )
        }

    return {
        "entity_nodes": entity_count,
        "source_event_nodes": event_count,
        "knowledge_edges": edge_count,
        "nodes_missing_timestamp": nodes_missing_ts,
        "edges_missing_timestamp": edges_missing_ts,
        "by_relation": by_relation,
        "by_year": by_year,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--inject", action="store_true", help="Inject extracted triples into Neo4j")
    parser.add_argument("--clear", action="store_true", help="Clear existing Neo4j graph before injecting")
    parser.add_argument("--audit", action="store_true", help="Print temporal Cypher audit summary")
    args = parser.parse_args()

    if not args.inject and not args.audit:
        args.inject = True
        args.audit = True

    if args.inject:
        summary = inject_triples_to_neo4j(data_dir=args.data_dir, clear_existing=args.clear)
        print("Neo4j Injection Summary:", json.dumps(summary, indent=2))
    elif args.audit:
        uri, user, password, database = get_neo4j_config()
        with connect_driver(uri, user, password) as driver:
            summary = run_graph_audit(driver, database=database)
            print("Neo4j Audit Summary:", json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
