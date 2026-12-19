"""Normalize ChronoGraph raw JSON sources into one chronological event list.

Reads:
- data/dev_discussions.json
- data/github_prs.json
- data/jira_tickets.json

Writes:
- data/normalized_events.json

Run directly on Windows/Linux/macOS:
    python pipelines/ingestion.py
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = ROOT_DIR / "data"


def to_utc_iso(raw_ts: str | None) -> str:
    """Convert timestamps (including Jira '+0000' offsets) into UTC ISO format."""
    if not raw_ts:
        return ""
    ts = raw_ts.strip()
    if ts.endswith("Z"):
        return ts
    # Convert '+0000' / '-0700' into '+00:00' / '-07:00' so Python fromisoformat parses it
    if len(ts) >= 5 and ts[-5] in ("+", "-") and ts[-4:].isdigit():
        ts = ts[:-2] + ":" + ts[-2:]
    try:
        dt = datetime.fromisoformat(ts)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return raw_ts


def _read_json(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_sources(data_dir: Path = DEFAULT_DATA_DIR) -> list[dict[str, Any]]:
    """Combine discussions, PRs, PR comments, Jira tickets, and Jira comments."""
    events: list[dict[str, Any]] = []

    # 1. Mailing list discussions (dev@kafka.apache.org)
    for d in _read_json(data_dir / "dev_discussions.json"):
        events.append({
            "event_id": d["msg_id"],
            "source_id": d["msg_id"],
            "source_type": "dev_discussion",
            "author": d.get("author") or "Unknown",
            "timestamp": to_utc_iso(d.get("timestamp")),
            "title": d.get("subject") or "",
            "text": (d.get("text") or "").strip(),
            "linked_jira": d.get("linked_jira") or [],
            "linked_kips": d.get("linked_kips") or [],
            "url": d.get("url") or "",
        })

    # 2. GitHub Pull Requests and their review comments
    for pr in _read_json(data_dir / "github_prs.json"):
        pr_id = pr["pr_id"]
        pr_text = f"{pr.get('title', '')}\n\n{pr.get('description', '')}".strip()
        events.append({
            "event_id": pr_id,
            "source_id": pr_id,
            "source_type": "github_pr",
            "author": pr.get("author") or "Unknown",
            "timestamp": to_utc_iso(pr.get("timestamp")),
            "title": pr.get("title") or pr_id,
            "text": pr_text,
            "linked_jira": pr.get("linked_jira") or [],
            "linked_kips": pr.get("linked_kips") or [],
            "url": pr.get("url") or "",
        })

        for idx, c in enumerate(pr.get("review_comments") or [], start=1):
            body = (c.get("body") or "").strip()
            if not body:
                continue
            events.append({
                "event_id": f"{pr_id}_comment_{idx}",
                "source_id": pr_id,
                "source_type": "github_pr_comment",
                "author": c.get("author") or "Unknown",
                "timestamp": to_utc_iso(c.get("timestamp")),
                "title": f"Comment on {pr.get('title', pr_id)}",
                "text": body,
                "linked_jira": pr.get("linked_jira") or [],
                "linked_kips": pr.get("linked_kips") or [],
                "url": pr.get("url") or "",
            })

    # 3. Jira tickets and their comment threads
    for ticket in _read_json(data_dir / "jira_tickets.json"):
        tid = ticket["ticket_id"]
        ticket_text = f"[{tid}] {ticket.get('title', '')}\n\n{ticket.get('description', '')}".strip()
        events.append({
            "event_id": tid,
            "source_id": tid,
            "source_type": "jira_ticket",
            "author": ticket.get("reporter") or "Unknown",
            "timestamp": to_utc_iso(ticket.get("created_at")),
            "title": ticket.get("title") or tid,
            "text": ticket_text,
            "linked_jira": [tid],
            "linked_kips": ticket.get("linked_kips") or [],
            "url": ticket.get("url") or "",
        })

        for idx, c in enumerate(ticket.get("comments") or [], start=1):
            body = (c.get("body") or "").strip()
            if not body:
                continue
            events.append({
                "event_id": f"{tid}_comment_{idx}",
                "source_id": tid,
                "source_type": "jira_comment",
                "author": c.get("author") or "Unknown",
                "timestamp": to_utc_iso(c.get("timestamp")),
                "title": f"Comment on {tid}: {ticket.get('title', '')}",
                "text": body,
                "linked_jira": [tid],
                "linked_kips": ticket.get("linked_kips") or [],
                "url": ticket.get("url") or "",
            })

    # Keep only valid timestamped records and sort oldest -> newest
    events = [e for e in events if e["timestamp"] and e["text"]]
    events.sort(key=lambda item: item["timestamp"])
    return events


def run_normalization(data_dir: Path = DEFAULT_DATA_DIR) -> Path:
    """Normalize all raw JSON files and write data/normalized_events.json."""
    events = normalize_sources(data_dir)
    out_path = data_dir / "normalized_events.json"
    out_path.write_text(json.dumps(events, indent=2), encoding="utf-8")

    counts: dict[str, int] = {}
    for ev in events:
        counts[ev["source_type"]] = counts.get(ev["source_type"], 0) + 1

    print(f"Normalized {len(events)} chronological events -> {out_path}")
    for source_type, total in sorted(counts.items()):
        print(f"  - {source_type}: {total}")
    return out_path


if __name__ == "__main__":
    run_normalization()
