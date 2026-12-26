# ChronoGraph — Temporal GraphRAG for Enterprise Forensics

ChronoGraph turns historical engineering discussions, GitHub Pull Requests, and GitHub Issues into a chronological timeline and a **Neo4j Temporal Knowledge Graph** `(Entity)-[RELATION {timestamp}]->(Entity)` visualized interactively with **Vis.js**.

**Dataset Focus:** Real **Python 3.13 & 3.14** engineering history (`2023–2025`), tracing how CPython decided to make the Global Interpreter Lock optional (`PEP 703` free-threaded Python) and added an experimental `PEP 744` JIT compiler.

## Architecture

```mermaid
flowchart LR
    A["discuss.python.org\n(Python Core Forum Threads)"] --> N["pipelines/ingestion.py\n(Chronological Events)"]
    B["python/cpython GitHub PRs\n(PRs + Review Comments)"] --> N
    C["python/cpython GitHub Issues\n(Feature Epics + Bugs)"] --> N
    N --> D["Airflow DAG\n(chronograph_ingestion_dag.py)"]
    N --> E["LlamaIndex + Ollama\n(pipelines/extract_triples.py)"]
    E --> F["data/extracted_triples.json\n(Timestamped + Quote-Grounded)"]
    F --> G["Neo4j 5 Community\n(pipelines/neo4j_graph.py)"]
    G --> API["FastAPI Graph API\n(backend/app.py)"]
    API --> UI["React + Vis.js + Plain Light CSS\n(Timeline, Histogram & Vis.js Graph)"]
```

## Repository Layout

- `scripts/collect_data.py` — Collects public `2023–2025` Python 3.13/3.14 history (`discuss.python.org`, GitHub PRs, GitHub Issues) into `data/`.
- `scripts/validate_data.py` — Offline validator verifying JSON schemas, unique IDs, and `manifest.json` counts.
- `pipelines/ingestion.py` — Normalizes all three sources and nested comments into `data/normalized_events.json`.
- `pipelines/extract_triples.py` — Uses LlamaIndex + local Ollama to extract quote-grounded `(Entity)->[RELATION]->(Entity)` triples into `data/extracted_triples.json`.
- `pipelines/neo4j_graph.py` — Deploys constraints and injects extracted triples into Neo4j with strict `timestamp`, `first_seen`, and `last_seen` properties on every node and edge.
- `cypher/week2_graph_audit.cypher` — Cypher audit queries checking timestamp completeness and PEP evolution trajectories.
- `backend/temporal_rag.py` — Temporal Cypher router, conversational follow-up resolver, per-year phase summarizer, and quote-grounding accuracy evaluator.
- `backend/app.py` — FastAPI backend (`/api/health`, `/api/ask`, `/api/graph`, `/api/audit`) querying Neo4j with chronological filters.
- `pipelines/airflow/` — Apache Airflow DAG (`dags/chronograph_ingestion_dag.py`) and `docker-compose.yml` (Neo4j + Airflow).
- `frontend/` — Student-friendly React + Vite + Vis.js (`vis-network`) + plain light-mode CSS UI (`http://localhost:3000/`) with Timeline, Knowledge Graph, and Graph Audit views.
- `tests/` — Unit and API tests (`test_week1.py`, `test_week2.py`, `test_temporal_rag.py`).

## Requirements

- Python 3.10+ (`pip install -r requirements.txt`)
- Node.js 18+ and npm (for `frontend/`)
- JDK 21 + Neo4j 5 Community (or Docker Compose / Neo4j Aura)
- Ollama (for local triple extraction)

## Quickstart

### 1. Collect, Validate, Normalize & Extract Triples

```powershell
pip install -r requirements.txt
python scripts/collect_data.py
python scripts/validate_data.py
python pipelines/ingestion.py
python pipelines/extract_triples.py --resume --limit 8
```

### 2. Start Neo4j & Inject the Temporal Graph

```powershell
.\start_neo4j.ps1
# In a second terminal:
python pipelines/neo4j_graph.py --inject --audit
```

Or using Docker Compose (Neo4j + Airflow):

```powershell
docker compose -f pipelines/airflow/docker-compose.yml up -d
```

### 3. Launch the FastAPI Graph API & Vis.js React UI

```powershell
.\start_dev.ps1
```

Open **http://localhost:3000** in your browser (Neo4j Browser is also available at **http://127.0.0.1:7474**).

### 4. Run Tests

```powershell
python -B -m unittest discover -s tests -v
```
