# ChronoGraph Frontend (React + Vis.js + Simple CSS)

A clean, readable **React + Vite + Vis.js (`vis-network`) + plain CSS** light-themed forensics explorer connected to `../data/` and the FastAPI Neo4j API (`/api/graph`).

## How to Run

```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:3000** in your browser.

## File Guide

- `index.html` — Root HTML page mounting React into `#root`.
- `src/main.jsx` — Standard React entry point (`createRoot`).
- `src/index.css` — Plain CSS stylesheet with light theme colors, cards, timeline rail, Vis.js container, and histogram styles.
- `src/App.jsx` — Main split-screen React component querying Neo4j subgraph data (`/api/graph`) alongside local chronological search.
- `src/components/ChatMessage.jsx` — Renders each user/assistant chat bubble and clickable citation chips.
- `src/components/EvidenceCard.jsx` — Renders each matched `Python Forum`, `GitHub PR`, or `GitHub Issue` card.
- `src/components/TimelineHistogram.jsx` — Quarterly activity bar chart for filtering events over time.
- `src/components/GraphPreview.jsx` — Interactive **Vis.js (`vis-network`)** subgraph visualizer with node/edge timestamp tooltips, `All Dates / 2023 / 2024 / 2025` time-window filters, and grounded triple cards.
- `src/components/EntityDirectory.jsx` — Filterable entity grid showing Neo4j node types, first/last seen spans, and concern tags.
- `src/components/LogsExplorer.jsx` — Searchable event stream table across all records with CSV upload and export.
- `src/components/AuditPanel.jsx` — Displays live Neo4j timestamp completeness, quote-grounding accuracy, and relationship/year breakdowns.
- `src/utils/searchRecords.js` — Helper to load `/data/*.json`, query `/api/ask`, `/api/graph`, and `/api/audit`, and balance matching results across all 3 sources.
- `vite.config.js` — Runs Vite on port `3000`, serves `../data/*.json`, and proxies `/api` to FastAPI (`http://127.0.0.1:8000`).
