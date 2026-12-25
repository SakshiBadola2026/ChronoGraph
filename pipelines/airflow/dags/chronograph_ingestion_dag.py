"""Apache Airflow DAG for ChronoGraph Week 1 ingestion and triple extraction.

Task flow:
    collect_sources -> validate_snapshot -> normalize_events -> extract_triples

Note: Airflow schedulers run on Linux/Docker. Keep business logic inside
`scripts/` and `pipelines/` so every step also runs standalone on Windows.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator

# Ensure ChronoGraph root is importable when Airflow loads this DAG file
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def task_collect_sources() -> None:
    """Pull Python Discourse discussions, GitHub PRs, and GitHub Issues."""
    from scripts.collect_data import main as collect_main

    collect_main()


def task_validate_snapshot() -> None:
    """Verify required JSON fields, unique IDs, and manifest counts."""
    from scripts.validate_data import main as validate_main

    exit_code = validate_main()
    if exit_code != 0:
        raise RuntimeError("Snapshot validation failed.")


def task_normalize_events() -> str:
    """Unify all three sources into data/normalized_events.json."""
    from pipelines.ingestion import run_normalization

    out_path = run_normalization()
    return str(out_path)


def task_extract_triples() -> str:
    """Extract (Entity)->[RELATION]->(Entity) triples using LlamaIndex + Ollama."""
    from pipelines.extract_triples import run_extraction

    out_path = run_extraction(limit=50)
    return str(out_path)


def task_inject_neo4j() -> dict:
    """Inject extracted triples into Neo4j with strict node and edge timestamps."""
    from pipelines.neo4j_graph import inject_triples_to_neo4j

    return inject_triples_to_neo4j()


default_args = {
    "owner": "chronograph",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="chronograph_week1_ingestion_and_extraction",
    description="Pull engineering history, normalize events, extract temporal triples, and load Neo4j.",
    default_args=default_args,
    start_date=datetime(2026, 12, 1),
    schedule="@daily",
    catchup=False,
    tags=["chronograph", "graphrag", "ingestion", "neo4j"],
) as dag:
    collect_op = PythonOperator(
        task_id="collect_sources",
        python_callable=task_collect_sources,
    )
    validate_op = PythonOperator(
        task_id="validate_snapshot",
        python_callable=task_validate_snapshot,
    )
    normalize_op = PythonOperator(
        task_id="normalize_events",
        python_callable=task_normalize_events,
    )
    extract_op = PythonOperator(
        task_id="extract_triples",
        python_callable=task_extract_triples,
    )
    neo4j_op = PythonOperator(
        task_id="inject_neo4j",
        python_callable=task_inject_neo4j,
    )

    collect_op >> validate_op >> normalize_op >> extract_op >> neo4j_op
