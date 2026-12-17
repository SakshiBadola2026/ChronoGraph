import fs from "node:fs";
import path from "node:path";
import { NextResponse } from "next/server";
import type { DataStats, EvidenceItem } from "@/types";

// Raw JSON shapes saved by scripts/collect_data.py inside ../data/
interface RawDiscussion {
  msg_id: string;
  author?: string;
  timestamp?: string;
  subject?: string;
  text?: string;
  linked_jira?: string[];
  linked_kips?: string[];
  url?: string;
}

interface RawPr {
  pr_id: string;
  author?: string;
  timestamp?: string;
  title?: string;
  description?: string;
  linked_jira?: string[];
  linked_kips?: string[];
  review_comments?: Array<{ author?: string; body?: string }>;
  url?: string;
}

interface RawJira {
  ticket_id: string;
  reporter?: string;
  created_at?: string;
  title?: string;
  description?: string;
  linked_kips?: string[];
  comments?: Array<{ author?: string; body?: string }>;
  url?: string;
}

interface RawManifest {
  project?: string;
  counts?: {
    dev_discussions?: number;
    github_prs?: number;
    jira_tickets?: number;
    total_records?: number;
  };
  example_forensic_questions?: string[];
}

// Common words ignored when matching a user's question against records
const STOP_WORDS = new Set([
  "why", "did", "what", "were", "was", "when", "who", "how", "from", "to",
  "the", "and", "for", "with", "about", "our", "we", "in", "on", "of", "a", "an",
]);

function getDataFolder(): string {
  // When running `npm run dev` inside frontend/, ../data is ChronoGraph/data
  const parentData = path.resolve(process.cwd(), "..", "data");
  if (fs.existsSync(parentData)) return parentData;
  return path.resolve(process.cwd(), "data");
}

function readJsonFile<T>(filePath: string, fallback: T): T {
  if (!fs.existsSync(filePath)) return fallback;
  return JSON.parse(fs.readFileSync(filePath, "utf-8")) as T;
}

// Convert all 3 JSON files into one simple array so we can search them uniformly
function loadAllRecords(): EvidenceItem[] {
  const dataDir = getDataFolder();

  const discussions = readJsonFile<RawDiscussion[]>(
    path.join(dataDir, "dev_discussions.json"),
    []
  );
  const prs = readJsonFile<RawPr[]>(path.join(dataDir, "github_prs.json"), []);
  const jiras = readJsonFile<RawJira[]>(
    path.join(dataDir, "jira_tickets.json"),
    []
  );

  const items: EvidenceItem[] = [];

  for (const d of discussions) {
    items.push({
      id: d.msg_id,
      sourceType: "dev_discussion",
      author: d.author || "Unknown",
      timestamp: d.timestamp || "",
      title: d.subject || "Dev mailing list thread",
      snippet: (d.text || "").slice(0, 320),
      url: d.url || "",
      linkedJira: d.linked_jira || [],
      linkedKips: d.linked_kips || [],
    });
  }

  for (const pr of prs) {
    const commentText = (pr.review_comments || []).map((c) => c.body || "").join(" ");
    items.push({
      id: pr.pr_id,
      sourceType: "github_pr",
      author: pr.author || "Unknown",
      timestamp: pr.timestamp || "",
      title: pr.title || pr.pr_id,
      snippet: `${pr.description || ""} ${commentText}`.trim().slice(0, 320),
      url: pr.url || "",
      linkedJira: pr.linked_jira || [],
      linkedKips: pr.linked_kips || [],
    });
  }

  for (const j of jiras) {
    const commentText = (j.comments || []).map((c) => c.body || "").join(" ");
    items.push({
      id: j.ticket_id,
      sourceType: "jira_ticket",
      author: j.reporter || "Unknown",
      timestamp: j.created_at || "",
      title: j.title || j.ticket_id,
      snippet: `${j.description || ""} ${commentText}`.trim().slice(0, 320),
      url: j.url || "",
      linkedJira: [j.ticket_id],
      linkedKips: j.linked_kips || [],
    });
  }

  return items;
}

// GET /api/chat -> returns dataset counts & starter questions for the UI header
export async function GET() {
  const dataDir = getDataFolder();
  const manifest = readJsonFile<RawManifest>(path.join(dataDir, "manifest.json"), {});

  const stats: DataStats = {
    project: manifest.project || "Apache Kafka (Real Public Data)",
    devDiscussions: manifest.counts?.dev_discussions ?? 0,
    githubPrs: manifest.counts?.github_prs ?? 0,
    jiraTickets: manifest.counts?.jira_tickets ?? 0,
    totalRecords: manifest.counts?.total_records ?? 0,
    sampleQuestions: manifest.example_forensic_questions || [
      "Why did Apache Kafka migrate from ZooKeeper to KRaft (KIP-500 / KIP-833)?",
      "What was discussed in KIP-848 consumer rebalance?",
      "What trade-offs came up around Tiered Storage (KIP-405)?",
    ],
  };

  return NextResponse.json(stats);
}

// POST /api/chat -> searches ../data/*.json and returns chronological matches
// TODO (Week 3): Replace this keyword matcher with Neo4j Cypher + LLM GraphRAG!
export async function POST(request: Request) {
  const body = (await request.json()) as { question?: string };
  const question = (body.question || "").trim();

  if (!question) {
    return NextResponse.json({ error: "Please enter a question." }, { status: 400 });
  }

  // Pull meaningful search keywords (keeping IDs like KIP-848 or KAFKA-13916 intact)
  const keywords = question
    .toLowerCase()
    .replace(/[^a-z0-9-\s]/g, " ")
    .split(/\s+/)
    .filter((word) => word.length >= 2 && !STOP_WORDS.has(word));

  const records = loadAllRecords();

  // Score each record by how many keywords match in its title or text
  const scored = records
    .map((item) => {
      const titleLower = item.title.toLowerCase();
      const fullLower = `${titleLower} ${item.snippet.toLowerCase()} ${item.linkedKips.join(" ").toLowerCase()} ${item.linkedJira.join(" ").toLowerCase()}`;

      let score = 0;
      for (const word of keywords) {
        if (titleLower.includes(word)) score += 3;
        else if (fullLower.includes(word)) score += 1;
      }
      return { item, score };
    })
    .filter((entry) => entry.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, 10)
    .map((entry) => entry.item);

  // Sort the top matches oldest -> newest so the user sees how events unfolded over time
  scored.sort((a, b) => a.timestamp.localeCompare(b.timestamp));

  if (scored.length === 0) {
    return NextResponse.json({
      answer:
        `No matching engineering records were found for "${question}".\n\n` +
        `Try querying specific architectures, proposals, or components such as KRaft, ZooKeeper, KIP-848, KIP-405, or rebalance.`,
      citations: [],
    });
  }

  // Build a clear chronological forensic summary referencing the matched records
  const timelineLines = scored.map((item) => {
    const date = item.timestamp ? item.timestamp.slice(0, 10) : "Unknown date";
    const sourceLabel = item.sourceType.replace("_", " ");
    return `• ${date} — ${item.author} (${sourceLabel}): "${item.title}" [${item.id}]`;
  });

  const firstDate = scored[0].timestamp ? scored[0].timestamp.slice(0, 10) : "start";
  const lastDate = scored[scored.length - 1].timestamp
    ? scored[scored.length - 1].timestamp.slice(0, 10)
    : "end";

  const answer =
    `Chronological Forensics Report (${scored.length} records, ${firstDate} to ${lastDate}):\n\n` +
    timelineLines.join("\n") +
    `\n\nSelect any citation below to inspect the source record in the timeline panel.`;

  return NextResponse.json({
    answer,
    citations: scored,
  });
}
