// High-contrast light-theme colors per relationship type
const RELATION_COLORS = {
  ADVOCATED_FOR: { stroke: "#059669", text: "#047857", label: "Advocated" },
  ARGUED_AGAINST: { stroke: "#e11d48", text: "#be123c", label: "Concern / Opposed" },
  COMMITTED_CODE: { stroke: "#7c3aed", text: "#6d28d9", label: "Code Commit" },
  REVIEWED: { stroke: "#d97706", text: "#b45309", label: "Reviewed" },
  REPORTED_ISSUE: { stroke: "#0284c7", text: "#0369a1", label: "Reported Issue" },
  REPLACES: { stroke: "#0891b2", text: "#0e7490", label: "Replaces" },
  DISCUSSED: { stroke: "#4f46e5", text: "#4338ca", label: "Discussed" },
};

// Pure React SVG interactive node-link graph + extracted triple list
export default function GraphPreview({
  triples,
  citations,
  selectedEntity,
  onSelectEntity,
}) {
  const allEdges =
    triples.length > 0
      ? triples.slice(0, 7).map((t) => ({
          subject: t.subject,
          relation: t.relation,
          object: t.object,
          date: t.timestamp.slice(0, 10),
          quote: t.evidence_quote,
          sourceId: t.source_id,
        }))
      : citations.slice(0, 5).map((c) => ({
          subject: c.author,
          relation: c.sourceType === "github_pr" ? "COMMITTED_CODE" : "DISCUSSED",
          object: (c.linkedPeps && c.linkedPeps[0]) || c.id,
          date: c.timestamp.slice(0, 10),
          quote: c.title,
          sourceId: c.id,
        }));

  if (allEdges.length === 0) {
    return (
      <div className="empty-box" style={{ height: "100%" }}>
        <div className="graph-empty-icon">
          <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={1.7}
              d="M7 12a3 3 0 100-6 3 3 0 000 6zm10 6a3 3 0 100-6 3 3 0 000 6zM17 6a3 3 0 100-6 3 3 0 000 6zM9.6 7.8l4.8-2.6M9.6 10.2l4.8 3.6"
            />
          </svg>
        </div>
        <h3 className="empty-title">Temporal Knowledge Graph</h3>
        <p className="empty-desc">
          Run any forensic query on the left to visualize engineer-to-technology relationships and
          extracted triples across time.
        </p>
      </div>
    );
  }

  const edges = selectedEntity
    ? allEdges.filter((e) => e.subject === selectedEntity || e.object === selectedEntity)
    : allEdges;

  const leftNodes = [...new Set(allEdges.map((e) => e.subject))];
  const rightNodes = [...new Set(allEdges.map((e) => e.object))];
  const rowCount = Math.max(leftNodes.length, rightNodes.length, 1);
  const svgHeight = Math.max(220, rowCount * 52 + 28);

  function getY(index, total) {
    const step = svgHeight / (total + 1);
    return Math.round(step * (index + 1));
  }

  const usedRelations = [...new Set(allEdges.map((e) => e.relation))];

  return (
    <div className="graph-stack">
      <div className="graph-box">
        <div className="graph-header">
          <span className="panel-label">Subgraph Topology</span>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            {selectedEntity && (
              <button
                type="button"
                onClick={() => onSelectEntity(null)}
                className="active-chip"
              >
                Node: {selectedEntity} ×
              </button>
            )}
            <span className="graph-mode">
              {triples.length > 0 ? "LLM-Extracted Triples" : "Source Link Preview"}
            </span>
          </div>
        </div>

        {/* Relation Color Legend */}
        <div className="legend-row">
          {usedRelations.map((rel) => {
            const c = RELATION_COLORS[rel] || RELATION_COLORS.DISCUSSED;
            return (
              <span key={rel} className="legend-item">
                <span className="legend-dot" style={{ backgroundColor: c.stroke }} />
                {c.label}
              </span>
            );
          })}
        </div>

        <div className="graph-canvas">
          <svg viewBox={`0 0 460 ${svgHeight}`} className="graph-svg">
            <defs>
              <marker
                id="cg-arrow"
                viewBox="0 0 10 10"
                refX="8"
                refY="5"
                markerWidth="5"
                markerHeight="5"
                orient="auto-start-reverse"
              >
                <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748b" opacity="0.65" />
              </marker>
            </defs>
            {allEdges.map((edge, idx) => {
              const y1 = getY(leftNodes.indexOf(edge.subject), leftNodes.length);
              const y2 = getY(rightNodes.indexOf(edge.object), rightNodes.length);
              const color = RELATION_COLORS[edge.relation] || RELATION_COLORS.DISCUSSED;
              const isDimmed =
                selectedEntity &&
                edge.subject !== selectedEntity &&
                edge.object !== selectedEntity;

              const t = [0.34, 0.52, 0.68][idx % 3];
              const midX = Math.round(140 + 180 * t);
              const midY = Math.round(y1 + (y2 - y1) * t);

              return (
                <g key={`${edge.sourceId}_${idx}`} opacity={isDimmed ? 0.2 : 1}>
                  <path
                    d={`M 140 ${y1} C 195 ${y1}, 265 ${y2}, 316 ${y2}`}
                    fill="none"
                    stroke={color.stroke}
                    strokeOpacity={0.78}
                    strokeWidth="2.2"
                    markerEnd="url(#cg-arrow)"
                  />
                <rect
                  x={midX - 44}
                  y={midY - 8}
                  width="88"
                  height="15"
                  rx="4"
                  fill="#ffffff"
                  stroke={color.stroke}
                  strokeOpacity={0.6}
                />
                <text
                  x={midX}
                  y={midY + 2}
                  textAnchor="middle"
                  fill={color.text}
                  fontSize="8"
                  fontWeight="600"
                  fontFamily="JetBrains Mono, monospace"
                >
                  {edge.relation.slice(0, 15)}
                </text>
              </g>
            );
          })}

          {/* Left clickable nodes: Engineers / Subjects */}
          {leftNodes.map((label, idx) => {
            const y = getY(idx, leftNodes.length);
            const active = selectedEntity === label;
            return (
              <g
                key={`L_${label}`}
                style={{ cursor: "pointer" }}
                onClick={() => onSelectEntity(active ? null : label)}
              >
                <rect
                  x="8"
                  y={y - 14}
                  width="132"
                  height="28"
                  rx="8"
                  fill={active ? "#e0e7ff" : "#eef2ff"}
                  stroke={active ? "#0284c7" : "#4f46e5"}
                  strokeWidth={active ? "2" : "1.2"}
                />
                <text
                  x="74"
                  y={y + 4}
                  textAnchor="middle"
                  fill="#1e1b4b"
                  fontSize="10"
                  fontWeight="600"
                >
                  {label.length > 18 ? label.slice(0, 17) + "…" : label}
                </text>
              </g>
            );
          })}

          {/* Right clickable nodes: Technologies / KIPs / Tickets */}
          {rightNodes.map((label, idx) => {
            const y = getY(idx, rightNodes.length);
            const active = selectedEntity === label;
            return (
              <g
                key={`R_${label}`}
                style={{ cursor: "pointer" }}
                onClick={() => onSelectEntity(active ? null : label)}
              >
                <rect
                  x="320"
                  y={y - 14}
                  width="132"
                  height="28"
                  rx="8"
                  fill={active ? "#cffafe" : "#ecfeff"}
                  stroke={active ? "#4f46e5" : "#0891b2"}
                  strokeWidth={active ? "2" : "1.2"}
                />
                <text
                  x="386"
                  y={y + 4}
                  textAnchor="middle"
                  fill="#164e63"
                  fontSize="10"
                  fontWeight="600"
                >
                  {label.length > 18 ? label.slice(0, 17) + "…" : label}
                </text>
              </g>
            );
          })}
        </svg>
        </div>
        <p className="graph-tip">
          Tip: Click any node to filter matching triples and timeline evidence
        </p>
      </div>

      <div className="triple-list">
        {edges.map((edge, idx) => {
          const color = RELATION_COLORS[edge.relation] || RELATION_COLORS.DISCUSSED;
          return (
            <div key={`${edge.sourceId}_card_${idx}`} className="triple-card">
              <div className="triple-top mono">
                <div>
                  <span className="triple-subj">({edge.subject})</span>{" "}
                  <span style={{ color: color.text, fontWeight: 600 }}>
                    -[{edge.relation}]-&gt;
                  </span>{" "}
                  <span className="triple-obj">({edge.object})</span>
                </div>
                <span className="triple-date">{edge.date}</span>
              </div>
              <p className="triple-quote">
                &ldquo;{edge.quote}&rdquo; <span>[{edge.sourceId}]</span>
              </p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
