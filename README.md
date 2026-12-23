# ChronoGraph — Temporal GraphRAG for Enterprise Forensics

ChronoGraph turns historical engineering discussions, GitHub Pull Requests, and GitHub Issues into a chronological timeline and temporal Knowledge Graph `(Entity)-[RELATION {timestamp}]->(Entity)`.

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
    F --> UI["React + Vite + Plain Light CSS\n(Timeline, Histogram & SVG Graph)"]
```

## Repository Layout

- `scripts/collect_data.py` — Collects public Python 3.13/3.14 history (`discuss.python.org`, GitHub PRs, GitHub Issues) into `data/`.
- `scripts/validate_data.py` — Offline validator verifying JSON schemas, unique IDs, and `manifest.json` counts.
- `pipelines/ingestion.py` — Normalizes all three sources and nested comments into `data/normalized_events.json`.
- `pipelines/extract_triples.py` — Uses LlamaIndex + local Ollama to extract quote-grounded `(Entity)->[RELATION]->(Entity)` triples into `data/extracted_triples.json`.
- `pipelines/airflow/` — Apache Airflow DAG (`dags/chronograph_ingestion_dag.py`) and `docker-compose.yml`.
- `frontend/` — Student-friendly React + Vite + plain light-mode CSS forensics UI (`http://localhost:3000/`).
- `tests/test_week1.py` — Unit tests for ingestion, canonicalization, quote grounding, and snapshot validation.

## Requirements

- Python 3.10 or newer
- Node.js 18+ and npm (for `frontend/`)
- Ollama (for local triple extraction)
- Internet access only when refreshing `data/` via `scripts/collect_data.py`

## Quickstart

### 1. Collect & Validate Data

```powershell
python scripts/collect_data.py
python scripts/validate_data.py
```

### 2. Normalize Events & Extract Knowledge Triples

```powershell
pip install -r requirements.txt
python pipelines/ingestion.py
ollama serve
python pipelines/extract_triples.py --limit 12
```

Pass `--resume` to add batches incrementally without overwriting existing triples.

### 3. Launch the Light-Mode React UI

```powershell
.\start_dev.ps1
```

Or manually:

```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:3000** in your browser.

### 4. Run Tests

```powershell
python -m unittest discover -s tests -v
```
