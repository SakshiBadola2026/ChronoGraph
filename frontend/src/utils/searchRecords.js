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
  const [manifest, discussions, prs, issues, triples] = await Promise.all([
    fetchJson("/data/manifest.json", {}),
    fetchJson("/data/dev_discussions.json", []),
    fetchJson("/data/github_prs.json", []),
    fetchJson("/data/github_issues.json", []),
    fetchJson("/data/extracted_triples.json", []),
  ]);

  const records = [];

  for (const d of discussions) {
    records.push({
      id: d.msg_id,
      sourceType: "dev_discussion",
      author: d.author || "Unknown",
      timestamp: d.timestamp || "",
      title: d.subject || "Python Forum thread",
      snippet: (d.text || "").slice(0, 320),
      url: d.url || "",
      linkedPeps: d.linked_peps || [],
      linkedRefs: d.linked_refs || [],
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
      linkedPeps: pr.linked_peps || [],
      linkedRefs: pr.linked_refs || [],
    });
  }

  for (const iss of issues) {
    const comments = (iss.comments || []).map((c) => c.body || "").join(" ");
    records.push({
      id: iss.issue_id,
      sourceType: "github_issue",
      author: iss.author || "Unknown",
      timestamp: iss.created_at || "",
      title: iss.title || iss.issue_id,
      snippet: `${iss.description || ""} ${comments}`.trim().slice(0, 320),
      url: iss.url || "",
      linkedPeps: iss.linked_peps || [],
      linkedRefs: [iss.issue_id],
    });
  }

  const counts = manifest.counts || {};
  const stats = {
    devDiscussions: counts.dev_discussions ?? discussions.length,
    githubPrs: counts.github_prs ?? prs.length,
    githubIssues: counts.github_issues ?? issues.length,
    sampleQuestions: manifest.example_forensic_questions || [
      "Why did Python decide to make the GIL optional in PEP 703 (free-threaded Python 3.13/3.14)?",
      "Who drove PEP 703 free-threading and PEP 744 JIT compiler changes in CPython?",
      "What concerns were raised about free-threaded Python, C extensions, and thread race conditions?",
    ],
  };

  return { stats, records, triples };
}

// Search records by keyword and group matches into a chronological phase-by-phase report
export function searchChronology(records, triples, question) {
  const keywords = question
    .toLowerCase()
    .replace(/[^a-z0-9-\s]/g, " ")
    .split(/\s+/)
    .filter((word) => word.length >= 2 && !STOP_WORDS.has(word));

  const scored = [];
  for (const item of records) {
    const titleLower = item.title.toLowerCase();
    const fullText = `${titleLower} ${item.snippet.toLowerCase()} ${item.linkedPeps.join(" ").toLowerCase()} ${item.linkedRefs.join(" ").toLowerCase()}`;

    let score = 0;
    for (const word of keywords) {
      if (titleLower.includes(word)) score += 3;
      else if (fullText.includes(word)) score += 1;
    }

    if (score > 0) {
      scored.push({ item, score });
    }
  }

  // Pick top 12 highest-scoring matches, then sort them oldest -> newest
  scored.sort((a, b) => b.score - a.score);
  const topMatches = scored.slice(0, 12).map((entry) => entry.item);
  topMatches.sort((a, b) => a.timestamp.localeCompare(b.timestamp));

  if (topMatches.length === 0) {
    return {
      answer:
        `No matching engineering records were found for "${question}".\n\n` +
        `Try querying topics like PEP 703, free-threading, GIL, PEP 744, JIT, or CPython.`,
      citations: [],
      triples: [],
    };
  }

  // Group matched records by year so the narrative reads as a multi-phase timeline
  const byYear = {};
  for (const item of topMatches) {
    const year = item.timestamp ? item.timestamp.slice(0, 4) : "Undated";
    if (!byYear[year]) byYear[year] = [];
    byYear[year].push(item);
  }

  const contributors = [...new Set(topMatches.map((m) => m.author))].slice(0, 5);
  const firstDate = topMatches[0].timestamp ? topMatches[0].timestamp.slice(0, 10) : "start";
  const lastDate = topMatches[topMatches.length - 1].timestamp
    ? topMatches[topMatches.length - 1].timestamp.slice(0, 10)
    : "end";

  const sections = [];
  for (const year of Object.keys(byYear).sort()) {
    const group = byYear[year];
    const itemsText = group
      .map((item) => {
        const date = item.timestamp ? item.timestamp.slice(0, 10) : "Unknown";
        const kind = item.sourceType.replace("_", " ");
        return `  • ${date} (${kind}) ${item.author}: "${item.title}" [${item.id}]`;
      })
      .join("\n");
    sections.push(`${year} (${group.length} records):\n${itemsText}`);
  }

  const answer =
    `Chronological Forensics Report (${topMatches.length} records, ${firstDate} to ${lastDate})\n` +
    `Key contributors: ${contributors.join(", ")}\n\n` +
    sections.join("\n\n") +
    `\n\nClick any citation tag below or inspect the Knowledge Graph tab to trace individual relationships.`;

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
