"""Normalize ChronoGraph raw JSON sources into one chronological event list.

Reads:
- data/dev_discussions.json
- data/github_prs.json
- data/github_issues.json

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
    """Convert timestamps (including '+0000' offsets) into UTC ISO format."""
    if not raw_ts:
        return ""
    ts = raw_ts.strip()
    if ts.endswith("Z"):
        return ts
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
    """Combine discussions, PRs, PR comments, GitHub Issues, and Issue comments."""
    events: list[dict[str, Any]] = []

    # 1. Python Discourse forum discussions (discuss.python.org)
    for d in _read_json(data_dir / "dev_discussions.json"):
        events.append({
            "event_id": d["msg_id"],
            "source_id": d["msg_id"],
            "source_type": "dev_discussion",
            "author": d.get("author") or "Unknown",
            "timestamp": to_utc_iso(d.get("timestamp")),
            "title": d.get("subject") or "",
            "text": (d.get("text") or "").strip(),
            "linked_peps": d.get("linked_peps") or [],
            "linked_refs": d.get("linked_refs") or [],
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
            "linked_peps": pr.get("linked_peps") or [],
            "linked_refs": pr.get("linked_refs") or [],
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
                "linked_peps": pr.get("linked_peps") or [],
                "linked_refs": pr.get("linked_refs") or [],
                "url": pr.get("url") or "",
            })

    # 3. GitHub Issues and their comment threads
    for issue in _read_json(data_dir / "github_issues.json"):
        iid = issue["issue_id"]
        issue_text = f"[#{issue.get('issue_number', iid)}] {issue.get('title', '')}\n\n{issue.get('description', '')}".strip()
        events.append({
            "event_id": iid,
            "source_id": iid,
            "source_type": "github_issue",
            "author": issue.get("author") or "Unknown",
            "timestamp": to_utc_iso(issue.get("created_at")),
            "title": issue.get("title") or iid,
            "text": issue_text,
            "linked_peps": issue.get("linked_peps") or [],
            "linked_refs": [iid],
            "url": issue.get("url") or "",
        })

        for idx, c in enumerate(issue.get("comments") or [], start=1):
            body = (c.get("body") or "").strip()
            if not body:
                continue
            events.append({
                "event_id": f"{iid}_comment_{idx}",
                "source_id": iid,
                "source_type": "github_issue_comment",
                "author": c.get("author") or "Unknown",
                "timestamp": to_utc_iso(c.get("timestamp")),
                "title": f"Comment on #{issue.get('issue_number', iid)}: {issue.get('title', '')}",
                "text": body,
                "linked_peps": issue.get("linked_peps") or [],
                "linked_refs": [iid],
                "url": issue.get("url") or "",
            })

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
    print("Source breakdown:", counts)
    return out_path


if __name__ == "__main__":
    run_normalization()
