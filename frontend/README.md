# ChronoGraph Frontend (React + Simple CSS)

A clean, readable **React + Vite + plain CSS** light-themed forensics explorer connected to the JSON datasets in `../data/`.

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
- `src/index.css` — Plain CSS stylesheet with light theme colors, cards, timeline rail, and histogram styles.
- `src/App.jsx` — Main split-screen React component using `useState` and `useEffect`.
- `src/components/ChatMessage.jsx` — Renders each user/assistant chat bubble and clickable citation chips.
- `src/components/EvidenceCard.jsx` — Renders each matched `Python Forum`, `GitHub PR`, or `GitHub Issue` card.
- `src/components/TimelineHistogram.jsx` — Quarterly activity bar chart for filtering events over time.
- `src/components/GraphPreview.jsx` — Color-coded, clickable SVG Knowledge Graph preview + triple cards.
- `src/utils/searchRecords.js` — Plain JavaScript helper to load `/data/*.json` and sort matching results oldest → newest.
- `vite.config.js` — Runs Vite on port `3000` and serves `../data/*.json` at `/data/`.
