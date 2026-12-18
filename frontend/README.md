# ChronoGraph Frontend

A clean **Next.js + Tailwind CSS** forensics chat and timeline explorer connected directly to the Apache Kafka dataset saved in `../data/`.

## How to Run

```powershell
cd frontend
npm install
npm run dev
```

Then open **http://localhost:3000** in your browser.

## Architecture Overview

- `src/types.ts` — Shared TypeScript interfaces (`EvidenceItem`, `ChatMessage`, `DataStats`).
- `src/app/layout.tsx` — Root HTML wrapper for the Next.js App Router.
- `src/app/globals.css` — Loads Tailwind CSS v4 (`@import "tailwindcss";`).
- `src/app/page.tsx` — Split-screen UI (`useState`, `useEffect`, and `fetch("/api/chat")`):
  - **Left column:** Chat conversation, sample prompts, and query input form.
  - **Right column:** **Timeline Evidence** tab + **Knowledge Graph** explorer tab.
- `src/components/ChatMessage.tsx` — Renders each chat bubble and clickable `[citation]` buttons.
- `src/components/EvidenceCard.tsx` — Renders each matched `Dev Mail`, `GitHub PR`, or `Jira Ticket` card.
- `src/app/api/chat/route.ts` — Next.js API route (`GET` reads `../data/manifest.json`; `POST` searches `../data/*.json` and returns chronological matches).
