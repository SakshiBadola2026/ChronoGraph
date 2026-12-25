# ChronoGraph Data & Neo4j Graph Pipelines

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
python pipelines/extract_triples.py --limit 9
```

Pass `--resume --limit 8` to append additional batches without overwriting existing triples.

## 3. Inject Temporal Knowledge Graph into Neo4j
Loads `data/extracted_triples.json` into Neo4j (`bolt://127.0.0.1:7687`) with strict `datetime(...)` timestamps (`timestamp`, `first_seen`, `last_seen`) on every `:Entity`, `:SourceEvent`, and relationship edge:

```powershell
python pipelines/neo4j_graph.py --inject --audit
```

See [cypher/week2_graph_audit.cypher](../cypher/week2_graph_audit.cypher) for Cypher verification queries.

## 4. Apache Airflow + Neo4j Orchestration
The full 5-stage workflow (`collect_sources -> validate_snapshot -> normalize_events -> extract_triples -> inject_neo4j`) is defined in `pipelines/airflow/dags/chronograph_ingestion_dag.py` with Docker Compose configuration in `pipelines/airflow/docker-compose.yml`:

```powershell
docker compose -f pipelines/airflow/docker-compose.yml up
```
