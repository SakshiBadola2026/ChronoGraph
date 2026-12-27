import { useState } from "react";

const LOG_FILTERS = [
  { id: "all", label: "All Sources" },
  { id: "dev_discussion", label: "Python Forum" },
  { id: "github_pr", label: "GitHub PR" },
  { id: "github_issue", label: "GitHub Issue" },
];

const SHORT_LABEL = {
  dev_discussion: "Forum",
  github_pr: "PR",
  github_issue: "Issue",
};

const BADGE_CLASS = {
  dev_discussion: "stat-amber",
  github_pr: "stat-violet",
  github_issue: "stat-sky",
};

// Searchable event table across all indexed records, with CSV import/export
export default function LogsExplorer({ records }) {
  const [searchText, setSearchText] = useState("");
  const [sourceFilter, setSourceFilter] = useState("all");
  const [uploadedLogs, setUploadedLogs] = useState(null);

  const activeRows = uploadedLogs || records;
  const queryLower = searchText.trim().toLowerCase();

  const filteredRows = activeRows.filter((row) => {
    if (!uploadedLogs && sourceFilter !== "all" && row.sourceType !== sourceFilter) {
      return false;
    }
    if (!queryLower) return true;
    const text = `${row.timestamp} ${row.author} ${row.title} ${row.id} ${(row.linkedPeps || []).join(" ")}`.toLowerCase();
    return text.includes(queryLower);
  });

  function handleCsvUpload(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (ev) => {
      const lines = String(ev.target?.result || "").trim().split(/\r?\n/).slice(1);
      const parsed = lines
        .map((line) => line.split(","))
        .filter((cols) => cols.length >= 4)
        .map((cols, idx) => ({
          id: `csv_${idx + 1}`,
          timestamp: cols[0].trim(),
          author: cols[1].trim(),
          sourceType: "csv_log",
          sourceLabel: cols[2].trim(),
          title: cols[3].trim(),
          status: (cols[4] || "OK").trim(),
          linkedPeps: [],
        }));
      if (parsed.length > 0) setUploadedLogs(parsed);
    };
    reader.readAsText(file);
  }

  function handleExportCsv() {
    const header = "Timestamp,Source,Author,Title,ID";
    const escape = (val) => `"${String(val || "").replace(/"/g, '""')}"`;
    const body = filteredRows
      .slice(0, 200)
      .map((r) =>
        [
          escape((r.timestamp || "").slice(0, 10)),
          escape(r.sourceLabel || SHORT_LABEL[r.sourceType] || r.sourceType),
          escape(r.author),
          escape(r.title),
          escape(r.id),
        ].join(",")
      );
    const blob = new Blob([[header, ...body].join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "chronograph-events.csv";
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="graph-stack">
      <div className="audit-banner">
        <div>
          <span className="panel-label">Indexed Event Stream</span>
          <p className="audit-subtitle">
            {uploadedLogs
              ? `Previewing ${uploadedLogs.length} uploaded CSV log row(s).`
              : `Search all ${records.length} Python Forum, PR, and Issue records.`}
          </p>
        </div>
        <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
          <label className="cypher-toggle" style={{ display: "inline-block" }}>
            Upload CSV
            <input type="file" accept=".csv" onChange={handleCsvUpload} style={{ display: "none" }} />
          </label>
          {uploadedLogs && (
            <button type="button" onClick={() => setUploadedLogs(null)} className="clear-btn">
              Reset Dataset
            </button>
          )}
          <button type="button" onClick={handleExportCsv} className="cypher-toggle">
            Export CSV
          </button>
        </div>
      </div>

      <div className="logs-toolbar">
        <input
          type="search"
          value={searchText}
          onChange={(e) => setSearchText(e.target.value)}
          placeholder="Search author, PEP-703, JIT, title..."
          className="logs-search-input"
        />
        {!uploadedLogs &&
          LOG_FILTERS.map((f) => (
            <button
              key={f.id}
              type="button"
              onClick={() => setSourceFilter(f.id)}
              className={`filter-btn ${sourceFilter === f.id ? "filter-btn-active" : ""}`}
            >
              {f.label}
            </button>
          ))}
      </div>

      <div className="logs-table-wrap">
        <table className="logs-table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Source</th>
              <th>Author</th>
              <th>Title / Event</th>
            </tr>
          </thead>
          <tbody>
            {filteredRows.slice(0, 60).map((row) => (
              <tr key={row.id}>
                <td className="mono">{(row.timestamp || "").slice(0, 10)}</td>
                <td>
                  <span className={`source-badge ${BADGE_CLASS[row.sourceType] || "stat-cyan"}`}>
                    {row.sourceLabel || SHORT_LABEL[row.sourceType] || row.sourceType}
                  </span>
                </td>
                <td className="logs-author">{row.author}</td>
                <td>
                  {row.url ? (
                    <a href={row.url} target="_blank" rel="noreferrer" className="logs-link">
                      {row.title}
                    </a>
                  ) : (
                    row.title
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="graph-tip">
        Showing {Math.min(filteredRows.length, 60)} of {filteredRows.length} matching records
      </p>
    </div>
  );
}
