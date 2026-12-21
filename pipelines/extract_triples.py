"""Extract temporal (Entity)->[RELATION]->(Entity) triples using LlamaIndex + Ollama.

Reads:
- data/normalized_events.json (produced by pipelines/ingestion.py)

Writes:
- data/extracted_triples.json

Usage:
    python pipelines/extract_triples.py --limit 6
    python pipelines/extract_triples.py --resume --limit 12
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Literal

from llama_index.core.prompts import PromptTemplate
from llama_index.llms.ollama import Ollama
from pydantic import BaseModel, Field, ValidationError

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = ROOT_DIR / "data"

EntityType = Literal["Person", "Technology", "Proposal", "Issue"]
RelationType = Literal[
    "ADVOCATED_FOR",
    "ARGUED_AGAINST",
    "COMMITTED_CODE",
    "REVIEWED",
    "REPORTED_ISSUE",
    "REPLACES",
]

RELATION_ALIASES = {
    "PROPOSED": "ADVOCATED_FOR",
    "SUPPORTS": "ADVOCATED_FOR",
    "RECOMMENDED": "ADVOCATED_FOR",
    "CREATED": "ADVOCATED_FOR",
    "OPPOSED": "ARGUED_AGAINST",
    "REJECTED": "ARGUED_AGAINST",
    "IMPLEMENTED": "COMMITTED_CODE",
    "FIXED": "COMMITTED_CODE",
    "MERGED": "COMMITTED_CODE",
    "COMMENTED_ON": "REVIEWED",
    "DISCUSSED": "REVIEWED",
    "QUESTIONED": "REVIEWED",
    "REPORTED": "REPORTED_ISSUE",
    "REPLACED": "REPLACES",
    "DEPRECATED": "REPLACES",
}

PERSON_RELATIONS = {
    "ADVOCATED_FOR",
    "ARGUED_AGAINST",
    "COMMITTED_CODE",
    "REVIEWED",
    "REPORTED_ISSUE",
}

# Map common spelling variations to one clean node name
ENTITY_ALIASES = {
    "gil": "Global Interpreter Lock (GIL)",
    "the gil": "Global Interpreter Lock (GIL)",
    "global interpreter lock": "Global Interpreter Lock (GIL)",
    "global interpreter lock (gil)": "Global Interpreter Lock (GIL)",
    "nogil": "Free-Threaded Python",
    "no-gil": "Free-Threaded Python",
    "free-threading": "Free-Threaded Python",
    "free-threaded": "Free-Threaded Python",
    "free-threaded python": "Free-Threaded Python",
    "py_gil_disabled": "Free-Threaded Python",
    "jit": "JIT Compiler",
    "jit compiler": "JIT Compiler",
    "copy-and-patch": "JIT Compiler",
    "copy-and-patch jit": "JIT Compiler",
    "subinterpreters": "Subinterpreters",
    "per-interpreter gil": "Subinterpreters",
    "cpython": "CPython",
    "python 3.13": "Python 3.13",
    "python 3.14": "Python 3.14",
    "c-api": "C Extensions",
    "c extensions": "C Extensions",
}

EXTRACTION_TEMPLATE = PromptTemplate(
    """Extract 0 to 3 factual relationships from this Python engineering event.

Entity types: Person, Technology, Proposal, Issue
Allowed relations:
- ADVOCATED_FOR: Person supports, proposes, or approves a Technology or Proposal
- ARGUED_AGAINST: Person opposes or raises a concern about a Technology or Proposal
- COMMITTED_CODE: Person writes, fixes, or merges code for a Technology, Proposal, or Issue
- REVIEWED: Person reviews or asks technical questions about a Proposal, Technology, or Issue
- REPORTED_ISSUE: Person reports a bug, crash, or race condition on a Technology or Issue
- REPLACES: Technology or Proposal replaces or makes another Technology optional

Examples:
- Author "David Foster", source_type "dev_discussion", title "Re: PEP 703" ->
  subject="David Foster", subject_type="Person", relation="REVIEWED", object="PEP-703", object_type="Proposal", evidence_quote="PEP 703: Making the Global Interpreter Lock Optional"
- Author "colesbury", source_type "github_issue", text "The steering council has accepted PEP 703" ->
  subject="colesbury", subject_type="Person", relation="REPORTED_ISSUE", object="PEP-703", object_type="Proposal", evidence_quote="The steering council has accepted PEP 703"
- Author "Sam Gross", source_type "dev_discussion", text "I am concerned about single-threaded overhead in C extensions" ->
  subject="Sam Gross", subject_type="Person", relation="ARGUED_AGAINST", object="C Extensions", object_type="Technology", evidence_quote="single-threaded overhead in C extensions"
- Author "mpage", source_type "github_pr", title "Make collections.deque thread-safe in free-threaded builds" ->
  subject="mpage", subject_type="Person", relation="COMMITTED_CODE", object="Free-Threaded Python", object_type="Technology", evidence_quote="Make collections.deque thread-safe in free-threaded builds"

Rules:
1. Choose the relation accurately: use COMMITTED_CODE for github_pr code/fixes, REPORTED_ISSUE for github_issue bug/tracking tickets, ADVOCATED_FOR when supporting/accepting a feature, and ARGUED_AGAINST only when actually criticizing, opposing, or warning about a risk.
2. `subject` MUST be a Person (usually Author: `{author}`) and `object` MUST be a Technology (Free-Threaded Python, JIT Compiler, Global Interpreter Lock (GIL), C Extensions), Proposal (like PEP-703 or PEP-744), or Issue.
3. `evidence_quote` MUST be an exact phrase (4+ words) copied verbatim from Title or Text.
4. Return ONLY valid JSON matching:
{"triples": [{"subject": "...", "subject_type": "...", "relation": "...", "object": "...", "object_type": "...", "evidence_quote": "..."}]}

Source ID: {source_id} | Type: {source_type} | Author: {author} | Date: {timestamp}
Title: {title}
Text:
{text}
"""
)


class RawTriple(BaseModel):
    subject: str = Field(min_length=1)
    subject_type: str | None = None
    relation: str = Field(min_length=1)
    object: str = Field(min_length=1)
    object_type: str | None = None
    evidence_quote: str = Field(min_length=3)


class ExtractionBatch(BaseModel):
    triples: list[RawTriple] = Field(default_factory=list)


def infer_entity_type(name: str, raw_type: str | None, event_author: str) -> EntityType:
    """Resolve explicit or missing entity types cleanly."""
    if raw_type in ("Person", "Technology", "Proposal", "Issue"):
        return raw_type  # type: ignore[return-value]
    lowered = name.lower()
    if lowered.startswith("pep-") or lowered.startswith("pep "):
        return "Proposal"
    if lowered.startswith("issue_") or lowered.startswith("gh-") or lowered.startswith("#"):
        return "Issue"
    if lowered == event_author.lower() or (raw_type or "").lower() in ("author", "engineer", "user"):
        return "Person"
    return "Technology"


def normalize_relation(raw_rel: str) -> RelationType | None:
    """Map model output relations into our canonical ontology."""
    cleaned = re.sub(r"[\s-]+", "_", raw_rel.strip().upper())
    allowed = {
        "ADVOCATED_FOR",
        "ARGUED_AGAINST",
        "COMMITTED_CODE",
        "REVIEWED",
        "REPORTED_ISSUE",
        "REPLACES",
    }
    if cleaned in allowed:
        return cleaned  # type: ignore[return-value]
    return RELATION_ALIASES.get(cleaned)  # type: ignore[return-value]


def canonicalize_entity(name: str, entity_type: str) -> str:
    """Normalize aliases, PEP IDs, and issue IDs so graph nodes merge cleanly."""
    clean = re.sub(r"\s+", " ", name.strip().strip('"\''))
    lowered = clean.lower()
    if lowered in ENTITY_ALIASES:
        return ENTITY_ALIASES[lowered]

    pep_match = re.search(r"\bpep[\s_-]*0*(\d+)\b", lowered)
    if pep_match and (entity_type == "Proposal" or lowered.startswith("pep")):
        return f"PEP-{int(pep_match.group(1))}"

    issue_match = re.search(r"(?:\bissue_|#|gh-)(\d{4,6})\b", lowered)
    if issue_match and entity_type == "Issue":
        return f"issue_{issue_match.group(1)}"

    return clean


def is_quote_grounded(quote: str, source_text: str) -> bool:
    """Verify the cited quote exists in the source text and is substantive."""
    norm_quote = re.sub(r"\s+", " ", quote.lower()).strip()
    norm_source = re.sub(r"\s+", " ", source_text.lower()).strip()
    if not norm_quote or len(norm_quote) < 16 or len(norm_quote.split()) < 4:
        return False
    if norm_quote in norm_source:
        return True

    quote_words = [w for w in re.findall(r"[a-z0-9-]+", norm_quote) if len(w) >= 3]
    if not quote_words:
        return False
    hits = sum(1 for w in quote_words if w in norm_source)
    return (hits / len(quote_words)) >= 0.7


def _parse_llm_json(raw_output: str) -> ExtractionBatch:
    """Parse JSON safely even if a small local model adds markdown fences."""
    cleaned = raw_output.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    return ExtractionBatch.model_validate_json(cleaned)


def select_events_for_extraction(
    events: list[dict[str, Any]],
    limit: int | None,
) -> list[dict[str, Any]]:
    """Interleave forum discussions, PRs, and GitHub Issues so all 3 sources are covered."""
    key_terms = ("pep 703", "pep-703", "pep 744", "free-thread", "nogil", "gil", "jit")

    def sort_key(ev: dict[str, Any]) -> tuple[int, str]:
        title_l = (ev.get("title") or "").lower()
        return (0 if any(k in title_l for k in key_terms) else 1, ev.get("timestamp", ""))

    buckets = {
        "dev_discussion": sorted([e for e in events if e.get("source_type") == "dev_discussion"], key=sort_key),
        "github_pr": sorted([e for e in events if e.get("source_type") == "github_pr"], key=sort_key),
        "github_issue": sorted([e for e in events if e.get("source_type") == "github_issue"], key=sort_key),
    }

    ordered: list[dict[str, Any]] = []
    max_len = max((len(v) for v in buckets.values()), default=0)
    for idx in range(max_len):
        for stype in ("dev_discussion", "github_pr", "github_issue"):
            if idx < len(buckets[stype]):
                ordered.append(buckets[stype][idx])

    primary_ids = {e["event_id"] for e in ordered}
    comments = sorted([e for e in events if e["event_id"] not in primary_ids], key=sort_key)
    ordered.extend(comments)
    return ordered[:limit] if limit else ordered


def extract_triples_from_event(llm: Ollama, event: dict[str, Any]) -> list[dict[str, Any]]:
    """Run the LlamaIndex prompt on one event and return validated temporal triples."""
    title = event.get("title") or ""
    raw_text = re.sub(r"<!--.*?-->", " ", event.get("text") or "", flags=re.DOTALL)
    body = re.sub(r"\s+", " ", raw_text).strip()[:750]
    prompt = EXTRACTION_TEMPLATE.format(
        source_id=event["source_id"],
        source_type=event["source_type"],
        author=event["author"],
        timestamp=event["timestamp"],
        title=title,
        text=body,
    )

    response = llm.complete(prompt)
    parsed = _parse_llm_json(response.text)
    full_source_text = f"{title}\n{event.get('text', '')}"

    validated: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()

    for triple in parsed.triples:
        rel = normalize_relation(triple.relation)
        if not rel:
            continue
        subj_type = infer_entity_type(triple.subject, triple.subject_type, event["author"])
        obj_type = infer_entity_type(triple.object, triple.object_type, event["author"])
        subj = canonicalize_entity(triple.subject, subj_type)
        obj = canonicalize_entity(triple.object, obj_type)
        if not subj or not obj or subj.lower() == obj.lower():
            continue
        if rel in PERSON_RELATIONS and (subj_type != "Person" or obj_type == "Person"):
            continue
        if not is_quote_grounded(triple.evidence_quote, full_source_text):
            continue

        dedup_key = (subj.lower(), rel, obj.lower())
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        validated.append({
            "subject": subj,
            "subject_type": subj_type,
            "relation": rel,
            "object": obj,
            "object_type": obj_type,
            "timestamp": event["timestamp"],
            "event_id": event["event_id"],
            "source_id": event["source_id"],
            "source_type": event["source_type"],
            "author": event["author"],
            "evidence_quote": triple.evidence_quote.strip(),
            "url": event.get("url", ""),
        })

    return validated


def print_triple_summary(triples: list[dict[str, Any]]) -> None:
    """Print breakdown by relation and source type for quick quality auditing."""
    by_rel: dict[str, int] = {}
    by_src: dict[str, int] = {}
    for t in triples:
        by_rel[t["relation"]] = by_rel.get(t["relation"], 0) + 1
        by_src[t["source_type"]] = by_src.get(t["source_type"], 0) + 1
    print("  By relation:", dict(sorted(by_rel.items())))
    print("  By source:", dict(sorted(by_src.items())))


def run_extraction(
    data_dir: Path = DEFAULT_DATA_DIR,
    model: str = "qwen2.5:1.5b",
    base_url: str = "http://127.0.0.1:11434",
    limit: int | None = 6,
    resume: bool = False,
) -> Path:
    """Load normalized_events.json, extract grounded triples via Ollama, and save."""
    in_path = data_dir / "normalized_events.json"
    out_path = data_dir / "extracted_triples.json"
    if not in_path.exists():
        raise FileNotFoundError(
            f"Missing {in_path}. Run `python pipelines/ingestion.py` first."
        )

    events = json.loads(in_path.read_text(encoding="utf-8"))
    all_triples: list[dict[str, Any]] = []
    processed_events: set[str] = set()

    if resume and out_path.exists():
        all_triples = json.loads(out_path.read_text(encoding="utf-8"))
        processed_events = {t["event_id"] for t in all_triples}

    candidates = [e for e in select_events_for_extraction(events, limit=None) if e["event_id"] not in processed_events]
    selected = candidates[:limit] if limit else candidates

    llm = Ollama(
        model=model,
        base_url=base_url,
        context_window=1536,
        keep_alive="15m",
        additional_kwargs={"num_ctx": 1536, "num_predict": 240},
        request_timeout=180.0,
        json_mode=True,
        temperature=0.0,
    )

    failed_events = 0

    for idx, event in enumerate(selected, start=1):
        try:
            triples = extract_triples_from_event(llm, event)
            all_triples.extend(triples)
            print(
                f"[{idx}/{len(selected)}] {event['event_id']} ({event['source_type']}, "
                f"{event['timestamp'][:10]}) -> {len(triples)} triple(s)",
                flush=True,
            )
            sorted_snapshot = sorted(all_triples, key=lambda t: t["timestamp"])
            out_path.write_text(json.dumps(sorted_snapshot, indent=2), encoding="utf-8")
        except (ValidationError, ValueError, Exception) as exc:
            failed_events += 1
            print(
                f"[{idx}/{len(selected)}] {event['event_id']} skipped ({exc})",
                flush=True,
            )

    all_triples.sort(key=lambda t: t["timestamp"])
    out_path.write_text(json.dumps(all_triples, indent=2), encoding="utf-8")
    print(
        f"\nSaved {len(all_triples)} grounded triples (processed {len(selected)}, "
        f"skipped: {failed_events}) -> {out_path}"
    )
    print_triple_summary(all_triples)
    if selected and failed_events == len(selected):
        raise RuntimeError(
            "All extraction calls failed. Check Ollama server status and model memory settings."
        )
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--model", default="qwen2.5:1.5b", help="Local Ollama model name")
    parser.add_argument("--base-url", default="http://127.0.0.1:11434")
    parser.add_argument(
        "--limit",
        type=int,
        default=6,
        help="Number of events to process in this run (use 0 for all remaining events)",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Keep existing extracted_triples.json entries and process only unseen events",
    )
    args = parser.parse_args()

    limit = None if args.limit == 0 else args.limit
    run_extraction(
        data_dir=args.data_dir,
        model=args.model,
        base_url=args.base_url,
        limit=limit,
        resume=args.resume,
    )


if __name__ == "__main__":
    main()
