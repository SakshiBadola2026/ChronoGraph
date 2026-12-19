"""Extract temporal (Entity)->[RELATION]->(Entity) triples using LlamaIndex + Ollama.

Reads:
- data/normalized_events.json (produced by pipelines/ingestion.py)

Writes:
- data/extracted_triples.json

Usage:
    python pipelines/extract_triples.py --limit 10
    python pipelines/extract_triples.py --model llama3.2:3b --limit 20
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

EntityType = Literal["Person", "Technology", "Proposal", "Ticket"]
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

# Map common spelling variations to a single clean node name
ENTITY_ALIASES = {
    "zk": "ZooKeeper",
    "zookeeper": "ZooKeeper",
    "apache zookeeper": "ZooKeeper",
    "kraft": "KRaft",
    "k-raft": "KRaft",
    "kafka raft": "KRaft",
    "kafka": "Apache Kafka",
    "apache kafka": "Apache Kafka",
    "tiered storage": "Tiered Storage",
    "remote storage": "Tiered Storage",
    "consumer rebalance": "Consumer Rebalance Protocol",
}

EXTRACTION_TEMPLATE = PromptTemplate(
    """You are an information extraction system building a temporal engineering knowledge graph.
Read the single engineering event below and extract ONLY explicit, factual relationships stated in the text.

Allowed entity types:
- Person (an engineer or author)
- Technology (a system, protocol, or component like ZooKeeper, KRaft, Tiered Storage, Yammer Metrics, KafkaMetrics, LeaderEndPoint)
- Proposal (a Kafka Improvement Proposal like KIP-500, KIP-833, KIP-848, KIP-405, KIP-714)
- Ticket (a Jira key like KAFKA-13916)

Allowed relation types (use ONLY these exact names):
- ADVOCATED_FOR: Person recommends, supports, or proposes a Technology or Proposal
- ARGUED_AGAINST: Person opposes, warns against, or raises a concrete concern about a Technology or Proposal
- COMMITTED_CODE: Person implements, refactors, fixes, or submits code/PR for a Technology, Proposal, or Ticket
- REVIEWED: Person reviews or asks technical questions about a Proposal, Technology, or Ticket
- REPORTED_ISSUE: Person reports a bug, regression, or blocker on a Technology or Ticket
- REPLACES: One Technology or Proposal replaces or deprecates another Technology

Rules:
1. Extract 0 to 4 triples maximum. If the message is trivial or unclear, return {"triples": []}.
2. Use the exact author name provided below when referring to the writer of this message.
3. Every triple MUST include an exact short verbatim `evidence_quote` copied from the text.
4. Do NOT invent facts, dates, or people not present in the event.

Return ONLY valid JSON matching this schema:
{
  "triples": [
    {
      "subject": "string",
      "subject_type": "Person | Technology | Proposal | Ticket",
      "relation": "ADVOCATED_FOR | ARGUED_AGAINST | COMMITTED_CODE | REVIEWED | REPORTED_ISSUE | REPLACES",
      "object": "string",
      "object_type": "Person | Technology | Proposal | Ticket",
      "evidence_quote": "exact short quote from text"
    }
  ]
}

Event metadata:
- Source ID: {source_id}
- Source Type: {source_type}
- Author: {author}
- Timestamp: {timestamp}
- Title: {title}

Event text:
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
    if raw_type in ("Person", "Technology", "Proposal", "Ticket"):
        return raw_type  # type: ignore[return-value]
    lowered = name.lower()
    if lowered.startswith("kip-"):
        return "Proposal"
    if lowered.startswith("kafka-"):
        return "Ticket"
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
    """Normalize aliases, KIP IDs, and Jira keys so graph nodes merge cleanly."""
    clean = re.sub(r"\s+", " ", name.strip().strip('"\''))
    lowered = clean.lower()
    if lowered in ENTITY_ALIASES:
        return ENTITY_ALIASES[lowered]

    kip_match = re.fullmatch(r"kip[\s_-]*(\d+)", lowered)
    if kip_match:
        return f"KIP-{kip_match.group(1)}"

    kafka_match = re.fullmatch(r"kafka[\s_-]*(\d+)", lowered)
    if kafka_match:
        return f"KAFKA-{kafka_match.group(1)}"

    if entity_type == "Proposal" and lowered.startswith("kip-"):
        return clean.upper()
    if entity_type == "Ticket" and lowered.startswith("kafka-"):
        return clean.upper()
    return clean


def is_quote_grounded(quote: str, source_text: str) -> bool:
    """Verify the cited quote exists in the source text to prevent hallucinations."""
    norm_quote = re.sub(r"\s+", " ", quote.lower()).strip()
    norm_source = re.sub(r"\s+", " ", source_text.lower()).strip()
    if not norm_quote or len(norm_quote) < 4:
        return False
    if norm_quote in norm_source:
        return True

    # Allow minor punctuation edits if at least 70% of meaningful words match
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
    """Prioritize rich architectural debates (dev discussions, PRs, Jira issues) first."""
    priority_order = {
        "dev_discussion": 0,
        "github_pr": 1,
        "jira_ticket": 2,
        "github_pr_comment": 3,
        "jira_comment": 4,
    }
    ranked = sorted(
        events,
        key=lambda ev: (
            0 if any(k in (ev.get("title") or "").lower() for k in ("kraft", "zookeeper", "kip-848", "kip-405", "kip-714")) else 1,
            priority_order.get(ev.get("source_type", ""), 9),
            ev.get("timestamp", ""),
        ),
    )
    return ranked[:limit] if limit else ranked


def extract_triples_from_event(llm: Ollama, event: dict[str, Any]) -> list[dict[str, Any]]:
    """Run the LlamaIndex prompt on one event and return validated temporal triples."""
    title = event.get("title") or ""
    body = (event.get("text") or "")[:900]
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


def run_extraction(
    data_dir: Path = DEFAULT_DATA_DIR,
    model: str = "qwen2.5:1.5b",
    base_url: str = "http://127.0.0.1:11434",
    limit: int | None = 15,
) -> Path:
    """Load normalized_events.json, extract grounded triples via Ollama, and save."""
    in_path = data_dir / "normalized_events.json"
    if not in_path.exists():
        raise FileNotFoundError(
            f"Missing {in_path}. Run `python pipelines/ingestion.py` first."
        )

    events = json.loads(in_path.read_text(encoding="utf-8"))
    selected = select_events_for_extraction(events, limit=limit)

    llm = Ollama(
        model=model,
        base_url=base_url,
        context_window=2048,
        keep_alive="15m",
        additional_kwargs={"num_ctx": 2048, "num_predict": 350},
        request_timeout=180.0,
        json_mode=True,
        temperature=0.0,
    )

    all_triples: list[dict[str, Any]] = []
    failed_events = 0

    for idx, event in enumerate(selected, start=1):
        try:
            triples = extract_triples_from_event(llm, event)
            all_triples.extend(triples)
            print(
                f"[{idx}/{len(selected)}] {event['event_id']} "
                f"({event['timestamp'][:10]}) -> {len(triples)} triple(s)",
                flush=True,
            )
        except (ValidationError, ValueError, Exception) as exc:
            failed_events += 1
            print(
                f"[{idx}/{len(selected)}] {event['event_id']} skipped ({exc})",
                flush=True,
            )

    # Sort extracted triples chronologically for temporal GraphRAG loading
    all_triples.sort(key=lambda t: t["timestamp"])

    out_path = data_dir / "extracted_triples.json"
    out_path.write_text(json.dumps(all_triples, indent=2), encoding="utf-8")
    print(
        f"\nExtracted {len(all_triples)} grounded triples from {len(selected)} events "
        f"(skipped: {failed_events}) -> {out_path}"
    )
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
        default=15,
        help="Number of top events to process (use 0 for all events)",
    )
    args = parser.parse_args()

    limit = None if args.limit == 0 else args.limit
    run_extraction(
        data_dir=args.data_dir,
        model=args.model,
        base_url=args.base_url,
        limit=limit,
    )


if __name__ == "__main__":
    main()
