# ChronoGraph Data & Extraction Pipelines

## 1. Normalize Sources (`data/normalized_events.json`)
Unifies `dev_discussions.json`, `github_prs.json`, and `github_issues.json` (plus PR and Issue comments) into a single chronologically sorted event stream:

```powershell
python pipelines/ingestion.py
```

## 2. Extract Temporal Triples with LlamaIndex + Ollama (`data/extracted_triples.json`)
Uses a local LLM via Ollama (`qwen2.5:1.5b`) and LlamaIndex structured JSON prompting to extract `(Entity)->[RELATION]->(Entity)` triples with timestamps, source citations, entity canonicalization, and verbatim quote validation:

```powershell
pip install -r requirements.txt
ollama serve
python pipelines/extract_triples.py --limit 6
```

Pass `--limit 0` to extract across all normalized events.

## 3. Apache Airflow Orchestration
The full workflow (`collect_sources -> validate_snapshot -> normalize_events -> extract_triples`) is defined in `pipelines/airflow/dags/chronograph_ingestion_dag.py` with a local Docker Compose definition in `pipelines/airflow/docker-compose.yml`:

```powershell
docker compose -f pipelines/airflow/docker-compose.yml up
```
