"""Temporal GraphRAG routing, follow-up context tracking, summarization, and audit helpers."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from pipelines.extract_triples import infer_entity_type, is_quote_grounded, normalize_relation
from pipelines.neo4j_graph import (
    DEFAULT_DATA_DIR,
    connect_driver,
    get_neo4j_config,
    parse_timestamp_metadata,
    run_graph_audit,
)

STOP_WORDS = {
    "why", "did", "what", "were", "was", "when", "who", "how", "from", "to",
    "the", "and", "for", "with", "about", "our", "we", "in", "on", "of", "a", "an",
    "that", "this", "it", "they", "them", "these", "those", "any", "raised",
}

FOLLOWUP_MARKERS = (" it", " this", " that", " they", " them", "next", "afterward", "later", "concerns", "opposed")

TOPIC_PATTERNS = [
    ("PEP-703", ("pep 703", "pep-703", "gil", "free-thread", "nogil")),
    ("PEP-744", ("pep 744", "pep-744", "jit", "copy-and-patch")),
    ("PEP-779", ("pep 779", "pep-779", "supported status")),
    ("PEP-684", ("pep 684", "pep-684", "subinterpreter")),
    ("C Extensions", ("c extension", "c-api", "limited api")),
]

PHASE_TITLES = {
    "2023": "Proposal & Architecture Consensus",
    "2024": "Implementation & JIT Experimental Rollout",
    "2025": "Thread-Safety Hardening & PEP 779 Stabilization",
}


def resolve_followup_query(
    question: str,
    history: list[dict[str, Any]] | None = None,
) -> tuple[str, str | None]:
    """Carry topic entities forward when the user asks a conversational follow-up."""
    q_clean = question.strip()
    if not history:
        return q_clean, None

    lowered = f" {q_clean.lower()} "
    has_topic = any(any(kw in lowered for kw in terms) for _, terms in TOPIC_PATTERNS)
    looks_like_followup = any(marker in lowered for marker in FOLLOWUP_MARKERS) or len(q_clean.split()) <= 6
    if has_topic or not looks_like_followup:
        return q_clean, None

    recent_text = " ".join((msg.get("content") or "") for msg in history[-4:]).lower()
    inferred: list[str] = []
    for label, terms in TOPIC_PATTERNS:
        if any(term in recent_text for term in terms):
            inferred.append(label)

    if not inferred:
        return q_clean, None

    context_label = ", ".join(inferred[:2])
    return f"{q_clean} ({context_label})", context_label


def build_temporal_cypher_plan(query: str) -> dict[str, Any]:
    """Translate a natural-language question into a chronological Neo4j Cypher query plan."""
    lowered = query.lower()
    years = re.findall(r"\b(202[3-5])\b", lowered)
    start_iso = ""
    end_iso = ""

    if "before 2025" in lowered or "until 2024" in lowered:
        end_iso = "2024-12-31T23:59:59Z"
    elif "before 2024" in lowered or "until 2023" in lowered:
        end_iso = "2023-12-31T23:59:59Z"
    elif ("after 2023" in lowered or "since 2024" in lowered) and len(years) == 1:
        start_iso = "2024-01-01T00:00:00Z"
    elif len(years) == 1:
        year = years[0]
        start_iso = f"{year}-01-01T00:00:00Z"
        end_iso = f"{year}-12-31T23:59:59Z"
    elif len(years) >= 2:
        y_min, y_max = min(years), max(years)
        start_iso = f"{y_min}-01-01T00:00:00Z"
        end_iso = f"{y_max}-12-31T23:59:59Z"

    relations: list[str] = []
    if any(w in lowered for w in ("concern", "oppos", "against", "risk", "problem", "crash", "bug", "compat")):
        relations.extend(["ARGUED_AGAINST", "REPORTED_ISSUE", "REVIEWED"])
    if any(w in lowered for w in ("commit", "code", "implement", "build", "fix", "pr", "drove")):
        relations.extend(["COMMITTED_CODE", "ADVOCATED_FOR"])
    if any(w in lowered for w in ("why", "propos", "accept", "decide", "replace")):
        relations.extend(["ADVOCATED_FOR", "REPLACES", "REVIEWED"])
    relations = list(dict.fromkeys(relations))

    keywords = [
        w for w in re.sub(r"[^a-z0-9-\s]", " ", lowered).split()
        if len(w) >= 2 and w not in STOP_WORDS
    ]

    cypher = (
        "MATCH (s:Entity)-[r]->(o:Entity)\n"
        "WHERE type(r) <> 'EVIDENCED_BY'\n"
        "  AND ($start_iso = '' OR r.timestamp >= datetime($start_iso))\n"
        "  AND ($end_iso = '' OR r.timestamp <= datetime($end_iso))\n"
        "  AND (size($relations) = 0 OR type(r) IN $relations)\n"
        "RETURN s.name AS subject, s.entity_type AS subject_type,\n"
        "       type(r) AS relation, o.name AS object, o.entity_type AS object_type,\n"
        "       r.timestamp_iso AS timestamp, r.timestamp_epoch AS timestamp_epoch,\n"
        "       r.event_id AS event_id, r.source_id AS source_id, r.source_type AS source_type,\n"
        "       r.author AS author, r.evidence_quote AS evidence_quote, r.url AS url\n"
        "ORDER BY r.timestamp ASC\n"
        "LIMIT $limit"
    )

    return {
        "cypher": cypher,
        "params": {
            "start_iso": start_iso,
            "end_iso": end_iso,
            "relations": relations,
            "keywords": keywords,
        },
    }


def _load_primary_records(data_dir: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    source_labels = {
        "dev_discussions.json": ("dev_discussion", "msg_id", "subject", "text", "timestamp"),
        "github_prs.json": ("github_pr", "pr_id", "title", "description", "timestamp"),
        "github_issues.json": ("github_issue", "issue_id", "title", "description", "created_at"),
    }
    for filename, (stype, id_key, title_key, body_key, ts_key) in source_labels.items():
        path = data_dir / filename
        if not path.exists():
            continue
        for item in json.loads(path.read_text(encoding="utf-8")):
            body = item.get(body_key) or ""
            comments = item.get("review_comments") or item.get("comments") or []
            if comments:
                body = body + " " + " ".join(c.get("body") or "" for c in comments)
            snippet = re.sub(r"<!--[\s\S]*?-->", " ", body)
            snippet = re.sub(r"[#*`>]", "", snippet)
            snippet = re.sub(r"\s+", " ", snippet).strip()[:320]
            records.append({
                "id": item[id_key],
                "sourceType": stype,
                "author": item.get("author") or "Unknown",
                "timestamp": item.get(ts_key) or "",
                "title": item.get(title_key) or item[id_key],
                "snippet": snippet,
                "url": item.get("url") or "",
                "linkedPeps": item.get("linked_peps") or [],
                "linkedRefs": item.get("linked_refs") or ([item[id_key]] if stype == "github_issue" else []),
            })
    return records


def _select_balanced_citations(records: list[dict[str, Any]], keywords: list[str], start_iso: str, end_iso: str) -> list[dict[str, Any]]:
    scored: list[tuple[int, dict[str, Any]]] = []
    for item in records:
        ts = item["timestamp"]
        if start_iso and ts < start_iso[:10]:
            continue
        if end_iso and ts[:10] > end_iso[:10]:
            continue

        title_l = item["title"].lower()
        full_l = f"{title_l} {item['snippet'].lower()} {' '.join(item['linkedPeps']).lower()}"
        score = sum(3 if kw in title_l else (1 if kw in full_l else 0) for kw in keywords)
        if score > 0:
            scored.append((score, item))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    buckets = {"dev_discussion": [], "github_pr": [], "github_issue": []}
    for _, item in scored:
        buckets[item["sourceType"]].append(item)

    chosen: list[dict[str, Any]] = []
    picked_ids: set[str] = set()
    for stype, quota in (("dev_discussion", 5), ("github_pr", 4), ("github_issue", 4)):
        for item in buckets[stype][:quota]:
            if len(chosen) < 12 and item["id"] not in picked_ids:
                chosen.append(item)
                picked_ids.add(item["id"])

    for _, item in scored:
        if len(chosen) >= 12:
            break
        if item["id"] not in picked_ids:
            chosen.append(item)
            picked_ids.add(item["id"])

    chosen.sort(key=lambda row: row["timestamp"])
    return chosen


def summarize_graph_phases(citations: list[dict[str, Any]], triples: list[dict[str, Any]]) -> dict[str, str]:
    """Build concise per-year phase summaries from the matched records and triples."""
    years = sorted({(c["timestamp"][:4]) for c in citations if c.get("timestamp")})
    summaries: dict[str, str] = {}

    for year in years:
        yr_citations = [c for c in citations if c["timestamp"].startswith(year)]
        yr_triples = [t for t in triples if (t.get("timestamp") or "").startswith(year)]
        authors = list(dict.fromkeys(c["author"] for c in yr_citations))[:3]
        targets = list(dict.fromkeys(t["object"] for t in yr_triples))[:3]
        label = PHASE_TITLES.get(year, f"{year} Evolution")
        focus = f" focusing on {', '.join(targets)}" if targets else ""
        summaries[year] = (
            f"{label}: {len(yr_citations)} record(s) with contributions from {', '.join(authors)}{focus}."
        )
    return summaries


def evaluate_extraction_accuracy(data_dir: Path = DEFAULT_DATA_DIR) -> dict[str, Any]:
    """Verify every extracted triple against normalized source text, timestamps, and ontology."""
    triples_path = data_dir / "extracted_triples.json"
    events_path = data_dir / "normalized_events.json"
    if not triples_path.exists():
        return {
            "total_triples": 0,
            "quote_grounded_count": 0,
            "timestamp_complete_count": 0,
            "valid_relation_count": 0,
            "hallucination_count": 0,
            "grounding_accuracy_pct": 0.0,
        }

    triples = json.loads(triples_path.read_text(encoding="utf-8"))
    events_by_id: dict[str, dict[str, Any]] = {}
    if events_path.exists():
        for ev in json.loads(events_path.read_text(encoding="utf-8")):
            events_by_id[ev["event_id"]] = ev

    grounded = 0
    timestamp_ok = 0
    relation_ok = 0

    for t in triples:
        ev = events_by_id.get(t.get("event_id", ""), {})
        source_text = f"{ev.get('title', '')}\n{ev.get('text', '')}"
        if source_text.strip() and is_quote_grounded(t.get("evidence_quote", ""), source_text):
            grounded += 1
        try:
            parse_timestamp_metadata(t.get("timestamp", ""))
            timestamp_ok += 1
        except Exception:
            pass
        if normalize_relation(t.get("relation", "")) is not None and infer_entity_type(t.get("subject", ""), t.get("subject_type"), t.get("author", "")):
            relation_ok += 1

    total = len(triples)
    accuracy = round((grounded / total) * 100.0, 1) if total else 0.0
    return {
        "total_triples": total,
        "quote_grounded_count": grounded,
        "timestamp_complete_count": timestamp_ok,
        "valid_relation_count": relation_ok,
        "hallucination_count": total - grounded,
        "grounding_accuracy_pct": accuracy,
    }


def answer_temporal_question(
    question: str,
    history: list[dict[str, Any]] | None = None,
    data_dir: Path = DEFAULT_DATA_DIR,
) -> dict[str, Any]:
    """Answer a question via follow-up resolution, Neo4j Cypher query, and phase synthesis."""
    effective_query, resolved_topic = resolve_followup_query(question, history)
    plan = build_temporal_cypher_plan(effective_query)
    params = plan["params"]
    keywords = params["keywords"]

    backend_used = "snapshot"
    graph_edges: list[dict[str, Any]] = []

    uri, user, password, database = get_neo4j_config()
    try:
        with connect_driver(uri, user, password) as driver:
            with driver.session(database=database) as session:
                rows = [
                    dict(rec)
                    for rec in session.run(
                        plan["cypher"],
                        start_iso=params["start_iso"],
                        end_iso=params["end_iso"],
                        relations=params["relations"],
                        limit=30,
                    )
                ]
            backend_used = "neo4j"
    except Exception:
        triples_path = data_dir / "extracted_triples.json"
        rows = json.loads(triples_path.read_text(encoding="utf-8")) if triples_path.exists() else []
        if params["start_iso"]:
            rows = [r for r in rows if r["timestamp"] >= params["start_iso"][:10]]
        if params["end_iso"]:
            rows = [r for r in rows if r["timestamp"][:10] <= params["end_iso"][:10]]
        if params["relations"]:
            rows = [r for r in rows if r["relation"] in params["relations"]]

    if keywords:
        matched = [
            r for r in rows
            if any(
                kw in f"{r['subject']} {r['relation']} {r['object']} {r.get('evidence_quote', '')}".lower()
                for kw in keywords
            )
        ]
        graph_edges = matched if matched else rows
    else:
        graph_edges = rows

    records = _load_primary_records(data_dir)
    citations = _select_balanced_citations(records, keywords, params["start_iso"], params["end_iso"])
    phase_summaries = summarize_graph_phases(citations, graph_edges)

    if not citations:
        return {
            "answer": (
                f'No matching engineering records were found for "{question}".\n\n'
                "Try asking about PEP 703, Free-Threaded Python, PEP 744 JIT, or C extensions."
            ),
            "citations": [],
            "triples": graph_edges[:12],
            "cypher_query": plan["cypher"],
            "cypher_params": params,
            "phase_summaries": {},
            "resolved_from_history": resolved_topic,
            "backend": backend_used,
        }

    source_labels = {
        "dev_discussion": "Python Forum",
        "github_pr": "GitHub PR",
        "github_issue": "GitHub Issue",
    }
    by_year: dict[str, list[dict[str, Any]]] = {}
    for c in citations:
        by_year.setdefault(c["timestamp"][:4], []).append(c)

    contributors = list(dict.fromkeys(c["author"] for c in citations))[:5]
    first_date = citations[0]["timestamp"][:10]
    last_date = citations[-1]["timestamp"][:10]

    sections: list[str] = []
    for year in sorted(by_year.keys()):
        group = by_year[year]
        bullets = "\n".join(
            f"• {item['timestamp'][:10]} · {source_labels.get(item['sourceType'], item['sourceType'])} · {item['author']}: \"{item['title']}\""
            for item in group
        )
        summary_line = phase_summaries.get(year, "")
        sections.append(f"{year} ({group_len(group)} records):\nSummary: {summary_line}\n{bullets}")

    answer = (
        f"Chronological Forensics Report ({len(citations)} records, {first_date} to {last_date})\n"
        f"Key contributors: {', '.join(contributors)}\n\n"
        + "\n\n".join(sections)
        + "\n\nClick any citation tag below or inspect the Vis.js Knowledge Graph and Audit tabs."
    )

    return {
        "answer": answer,
        "citations": citations,
        "triples": graph_edges[:12],
        "cypher_query": plan["cypher"],
        "cypher_params": params,
        "phase_summaries": phase_summaries,
        "resolved_from_history": resolved_topic,
        "backend": backend_used,
    }


def group_len(items: list[Any]) -> int:
    return len(items)
