// Displays live Neo4j timestamp integrity & LLM quote-grounding audit metrics
export default function AuditPanel({ audit }) {
  if (!audit) {
    return (
      <div className="empty-box" style={{ height: "240px" }}>
        <p className="empty-title">Audit Metrics Loading</p>
        <p className="empty-desc">
          Start the FastAPI backend to inspect live Neo4j timestamp integrity and quote-grounding
          checks.
        </p>
      </div>
    );
  }

  const acc = audit.extraction_accuracy || {};
  const byRel = Object.entries(audit.by_relation || {}).filter(([k]) => k !== "EVIDENCED_BY");
  const maxRel = Math.max(...byRel.map(([, v]) => v), 1);
  const byYear = Object.entries(audit.by_year || {});

  return (
    <div className="graph-stack">
      <div className="audit-banner">
        <div>
          <span className="panel-label">Graph &amp; Extraction Audit</span>
          <p className="audit-subtitle">
            {audit.neo4j_connected
              ? `Connected to live Neo4j (${audit.uri || "bolt://127.0.0.1:7687"})`
              : "Snapshot verification mode (start Neo4j for live Bolt inspection)"}
          </p>
        </div>
        <span className="status-pill">
          <span className="status-dot" />
          {audit.nodes_missing_timestamp === 0 && audit.edges_missing_timestamp === 0
            ? "100% Timestamped"
            : "Timestamp Check"}
        </span>
      </div>

      <div className="audit-grid">
        <div className="audit-card">
          <span className="audit-metric-label">Entity &amp; Source Nodes</span>
          <strong className="audit-metric-value">
            {audit.entity_nodes ?? 0} + {audit.source_event_nodes ?? 0}
          </strong>
          <span className="audit-metric-note">Every node stores first_seen &amp; last_seen</span>
        </div>

        <div className="audit-card">
          <span className="audit-metric-label">Missing Timestamps</span>
          <strong className="audit-metric-value" style={{ color: "#047857" }}>
            {(audit.nodes_missing_timestamp ?? 0) + (audit.edges_missing_timestamp ?? 0)}
          </strong>
          <span className="audit-metric-note">Verified across all nodes &amp; edges</span>
        </div>

        <div className="audit-card">
          <span className="audit-metric-label">Quote Grounding Accuracy</span>
          <strong className="audit-metric-value" style={{ color: "#4338ca" }}>
            {acc.grounding_accuracy_pct ?? 0}%
          </strong>
          <span className="audit-metric-note">
            {acc.quote_grounded_count ?? 0}/{acc.total_triples ?? 0} triples grounded ·{" "}
            {acc.hallucination_count ?? 0} hallucinated
          </span>
        </div>

        <div className="audit-card">
          <span className="audit-metric-label">Graph Timeline Span</span>
          <strong className="audit-metric-value">
            {byYear.map(([yr, cnt]) => `${yr} (${cnt})`).join(" · ") || "—"}
          </strong>
          <span className="audit-metric-note">Chronological distribution of edges</span>
        </div>
      </div>

      <div className="graph-box">
        <span className="panel-label">Relationship Breakdown</span>
        <div className="audit-bars">
          {byRel.map(([rel, count]) => (
            <div key={rel} className="audit-bar-row">
              <span className="audit-bar-name mono">{rel}</span>
              <div className="audit-bar-track">
                <div
                  className="audit-bar-fill"
                  style={{ width: `${Math.round((count / maxRel) * 100)}%` }}
                />
              </div>
              <span className="audit-bar-count mono">{count}</span>
            </div>
          ))}
        </div>
      </div>

      {audit.sample_cypher && (
        <div className="graph-box">
          <span className="panel-label">Verification Cypher Query</span>
          <pre className="cypher-pre mono">{audit.sample_cypher}</pre>
        </div>
      )}
    </div>
  );
}
