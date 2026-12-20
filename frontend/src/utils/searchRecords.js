// Plain JavaScript helper functions to load and search the JSON files in data/

const STOP_WORDS = new Set([
  "why", "did", "what", "were", "was", "when", "who", "how", "from", "to",
  "the", "and", "for", "with", "about", "our", "we", "in", "on", "of", "a", "an",
]);

async function fetchJson(url, fallback) {
  try {
    const res = await fetch(url);
    if (!res.ok) return fallback;
    return await res.json();
  } catch {
    return fallback;
  }
}

// Load manifest stats, all 3 engineering sources, and any extracted graph triples
export async function loadChronoGraphData() {
  const [manifest, discussions, prs, jiras, triples] = await Promise.all([
    fetchJson("/data/manifest.json", {}),
    fetchJson("/data/dev_discussions.json", []),
    fetchJson("/data/github_prs.json", []),
    fetchJson("/data/jira_tickets.json", []),
    fetchJson("/data/extracted_triples.json", []),
  ]);

  const records = [];

  for (const d of discussions) {
    records.push({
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
    const comments = (pr.review_comments || []).map((c) => c.body || "").join(" ");
    records.push({
      id: pr.pr_id,
      sourceType: "github_pr",
      author: pr.author || "Unknown",
      timestamp: pr.timestamp || "",
      title: pr.title || pr.pr_id,
      snippet: `${pr.description || ""} ${comments}`.trim().slice(0, 320),
      url: pr.url || "",
      linkedJira: pr.linked_jira || [],
      linkedKips: pr.linked_kips || [],
    });
  }

  for (const j of jiras) {
    const comments = (j.comments || []).map((c) => c.body || "").join(" ");
    records.push({
      id: j.ticket_id,
      sourceType: "jira_ticket",
      author: j.reporter || "Unknown",
      timestamp: j.created_at || "",
      title: j.title || j.ticket_id,
      snippet: `${j.description || ""} ${comments}`.trim().slice(0, 320),
      url: j.url || "",
      linkedJira: [j.ticket_id],
      linkedKips: j.linked_kips || [],
    });
  }

  const counts = manifest.counts || {};
  const stats = {
    devDiscussions: counts.dev_discussions ?? discussions.length,
    githubPrs: counts.github_prs ?? prs.length,
    jiraTickets: counts.jira_tickets ?? jiras.length,
    sampleQuestions: manifest.example_forensic_questions || [
      "Why did Apache Kafka migrate from ZooKeeper to KRaft (KIP-500 / KIP-833), and what were the main engineering concerns?",
      "Who drove the KRaft controller and metadata migration changes across 2022-2024?",
      "What engineering trade-offs were discussed around Kafka Tiered Storage (KIP-405) and Consumer Rebalance (KIP-848)?",
    ],
  };

  return { stats, records, triples };
}

// Search records by keyword and sort top matches chronologically (oldest -> newest)
export function searchChronology(records, triples, question) {
  const keywords = question
    .toLowerCase()
    .replace(/[^a-z0-9-\s]/g, " ")
    .split(/\s+/)
    .filter((word) => word.length >= 2 && !STOP_WORDS.has(word));

  const scored = [];
  for (const item of records) {
    const titleLower = item.title.toLowerCase();
    const fullText = `${titleLower} ${item.snippet.toLowerCase()} ${item.linkedKips.join(" ").toLowerCase()} ${item.linkedJira.join(" ").toLowerCase()}`;

    let score = 0;
    for (const word of keywords) {
      if (titleLower.includes(word)) score += 3;
      else if (fullText.includes(word)) score += 1;
    }

    if (score > 0) {
      scored.push({ item, score });
    }
  }

  // Pick top 10 highest-scoring matches, then sort them oldest -> newest
  scored.sort((a, b) => b.score - a.score);
  const topMatches = scored.slice(0, 10).map((entry) => entry.item);
  topMatches.sort((a, b) => a.timestamp.localeCompare(b.timestamp));

  if (topMatches.length === 0) {
    return {
      answer:
        `No matching engineering records were found for "${question}".\n\n` +
        `Try querying specific architectures, proposals, or components such as KRaft, ZooKeeper, KIP-848, KIP-405, or rebalance.`,
      citations: [],
      triples: [],
    };
  }

  const lines = topMatches.map((item) => {
    const date = item.timestamp ? item.timestamp.slice(0, 10) : "Unknown date";
    const sourceLabel = item.sourceType.replace("_", " ");
    return `• ${date} — ${item.author} (${sourceLabel}): "${item.title}" [${item.id}]`;
  });

  const firstDate = topMatches[0].timestamp ? topMatches[0].timestamp.slice(0, 10) : "start";
  const lastDate = topMatches[topMatches.length - 1].timestamp
    ? topMatches[topMatches.length - 1].timestamp.slice(0, 10)
    : "end";

  const answer =
    `Chronological Forensics Report (${topMatches.length} records, ${firstDate} to ${lastDate}):\n\n` +
    lines.join("\n") +
    `\n\nSelect any citation below to inspect the source record in the timeline panel.`;

  // Also return extracted graph triples linked to these sources or keywords
  const matchedIds = new Set(topMatches.map((c) => c.id));
  const matchedTriples = triples
    .filter((t) => {
      if (matchedIds.has(t.source_id)) return true;
      const text = `${t.subject} ${t.relation} ${t.object}`.toLowerCase();
      return keywords.some((word) => text.includes(word));
    })
    .sort((a, b) => a.timestamp.localeCompare(b.timestamp))
    .slice(0, 12);

  return { answer, citations: topMatches, triples: matchedTriples };
}
