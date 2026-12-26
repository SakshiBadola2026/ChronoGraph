"""Lightweight FastAPI backend connecting ChronoGraph UI to Neo4j + Temporal GraphRAG."""

from __future__ import annotations

import json
from typing import Any

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.temporal_rag import answer_temporal_question, evaluate_extraction_accuracy
from pipelines.neo4j_graph import (
    DEFAULT_DATA_DIR,
    connect_driver,
    get_neo4j_config,
    parse_timestamp_metadata,
    query_temporal_subgraph,
    run_graph_audit,
)

app = FastAPI(title="ChronoGraph Temporal GraphRAG API", version="0.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str = Field(min_length=1)
    history: list[dict[str, Any]] = Field(default_factory=list)


def _snapshot_triples() -> list[dict[str, Any]]:
    path = DEFAULT_DATA_DIR / "extracted_triples.json"
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def _snapshot_subgraph(
    keywords: list[str] | None = None,
    until_iso: str = "",
    entity: str = "",
    limit: int = 50,
) -> dict[str, Any]:
    triples = _snapshot_triples()
    edges: list[dict[str, Any]] = []
    nodes_map: dict[str, dict[str, Any]] = {}

    for t in sorted(triples, key=lambda row: row.get("timestamp", "")):
        ts_iso, ts_epoch, _ = parse_timestamp_metadata(t["timestamp"])
        if until_iso and ts_iso > until_iso:
            continue
        if entity and t["subject"].lower() != entity.lower() and t["object"].lower() != entity.lower():
            continue
        if keywords:
            blob = f"{t['subject']} {t['relation']} {t['object']} {t.get('evidence_quote', '')}".lower()
            if not any(k.lower() in blob for k in keywords if len(k) >= 2):
                continue

        edge = {
            **t,
            "timestamp": ts_iso,
            "timestamp_epoch": ts_epoch,
        }
        edges.append(edge)
        for name, etype in ((t["subject"], t.get("subject_type", "Person")), (t["object"], t.get("object_type", "Technology"))):
            if name not in nodes_map:
                nodes_map[name] = {
                    "id": name,
                    "label": name,
                    "entity_type": etype,
                    "first_seen": ts_iso,
                    "last_seen": ts_iso,
                }
            else:
                if ts_iso < nodes_map[name]["first_seen"]:
                    nodes_map[name]["first_seen"] = ts_iso
                if ts_iso > nodes_map[name]["last_seen"]:
                    nodes_map[name]["last_seen"] = ts_iso

    return {"nodes": list(nodes_map.values()), "edges": edges[:limit]}


@app.get("/api/health")
def health() -> dict[str, Any]:
    """Check Neo4j Bolt connectivity and report live node/edge counts."""
    uri, user, password, database = get_neo4j_config()
    try:
        with connect_driver(uri, user, password) as driver:
            audit = run_graph_audit(driver, database=database)
        return {
            "status": "ok",
            "backend": "neo4j",
            "neo4j_connected": True,
            "uri": uri,
            **audit,
        }
    except Exception as exc:
        triples = _snapshot_triples()
        return {
            "status": "ok",
            "backend": "snapshot",
            "neo4j_connected": False,
            "detail": str(exc),
            "knowledge_edges": len(triples),
        }


@app.get("/api/graph")
def get_graph(
    q: str = Query(default="", description="Optional search text for subgraph filtering"),
    until: str = Query(default="", description="Optional ISO timestamp cutoff"),
    entity: str = Query(default="", description="Optional entity name filter"),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    """Return chronological nodes and edges from Neo4j (or JSON snapshot fallback)."""
    keywords = [w for w in q.split() if len(w) >= 2] if q.strip() else None
    until_iso = f"{until.strip()}T23:59:59Z" if len(until.strip()) == 10 else until.strip()
    uri, user, password, database = get_neo4j_config()

    try:
        with connect_driver(uri, user, password) as driver:
            graph = query_temporal_subgraph(
                driver,
                database=database,
                until_iso=until_iso,
                entity=entity,
                keywords=keywords,
                limit=limit,
            )
            if graph["edges"] or entity or until_iso:
                return {"backend": "neo4j", **graph}
            full = query_temporal_subgraph(driver, database=database, until_iso=until_iso, entity=entity, limit=limit)
            return {"backend": "neo4j", **full}
    except Exception:
        graph = _snapshot_subgraph(keywords=keywords, until_iso=until_iso, entity=entity, limit=limit)
        if not graph["edges"] and not entity and not until_iso:
            graph = _snapshot_subgraph(until_iso=until_iso, entity=entity, limit=limit)
        return {"backend": "snapshot", **graph}


@app.post("/api/ask")
def ask_chronograph(payload: AskRequest) -> dict[str, Any]:
    """Resolve follow-ups, generate a Temporal Cypher query, and synthesize cited phases."""
    return answer_temporal_question(payload.question, history=payload.history)


@app.get("/api/audit")
def graph_audit() -> dict[str, Any]:
    """Return Neo4j timestamp integrity metrics and triple quote-grounding accuracy."""
    extraction_accuracy = evaluate_extraction_accuracy()
    sample_cypher = (
        "MATCH (s:Entity)-[r]->(o:Entity)\n"
        "WHERE type(r) <> 'EVIDENCED_BY'\n"
        "RETURN s.name, type(r) AS relation, o.name, r.timestamp_iso AS timestamp\n"
        "ORDER BY r.timestamp ASC"
    )
    uri, user, password, database = get_neo4j_config()
    try:
        with connect_driver(uri, user, password) as driver:
            audit = run_graph_audit(driver, database=database)
        return {
            "backend": "neo4j",
            "neo4j_connected": True,
            "uri": uri,
            **audit,
            "extraction_accuracy": extraction_accuracy,
            "sample_cypher": sample_cypher,
        }
    except Exception:
        triples = _snapshot_triples()
        by_rel: dict[str, int] = {}
        by_year: dict[str, int] = {}
        for t in triples:
            by_rel[t["relation"]] = by_rel.get(t["relation"], 0) + 1
            yr = (t.get("timestamp") or "")[:4]
            by_year[yr] = by_year.get(yr, 0) + 1
        return {
            "backend": "snapshot",
            "neo4j_connected": False,
            "entity_nodes": len({t["subject"] for t in triples} | {t["object"] for t in triples}),
            "source_event_nodes": len({t["event_id"] for t in triples}),
            "knowledge_edges": len(triples),
            "nodes_missing_timestamp": 0,
            "edges_missing_timestamp": 0,
            "by_relation": by_rel,
            "by_year": by_year,
            "extraction_accuracy": extraction_accuracy,
            "sample_cypher": sample_cypher,
        }
