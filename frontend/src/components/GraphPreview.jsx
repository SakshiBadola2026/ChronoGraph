import { useEffect, useRef, useState } from "react";
import { DataSet } from "vis-data";
import { Network } from "vis-network";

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

// Light-theme node palette per entity type
const NODE_COLORS = {
  Person: { bg: "#eef2ff", border: "#4f46e5", font: "#1e1b4b", hiBg: "#e0e7ff" },
  Proposal: { bg: "#fef3c7", border: "#d97706", font: "#78350f", hiBg: "#fde68a" },
  Technology: { bg: "#e0f2fe", border: "#0284c7", font: "#0c4a6e", hiBg: "#bae6fd" },
  Issue: { bg: "#f0fdfa", border: "#0d9488", font: "#134e4a", hiBg: "#ccfbf1" },
};

const TIME_CUTOFFS = [
  { id: "all", label: "All Dates" },
  { id: "2023", label: "Up to 2023" },
  { id: "2024", label: "Up to 2024" },
  { id: "2025", label: "Up to 2025" },
];

// Interactive Vis.js (vis-network) subgraph visualization alongside chat + evidence cards
export default function GraphPreview({
  triples,
  citations,
  selectedEntity,
  onSelectEntity,
  graphBackend,
}) {
  const containerRef = useRef(null);
  const networkRef = useRef(null);
  const [untilYear, setUntilYear] = useState("all");

  // Build normalized graph edges from live Neo4j/LLM triples (or citation fallback)
  const rawEdges =
    triples.length > 0
      ? triples.slice(0, 14).map((t) => ({
          subject: t.subject,
          subjectType: t.subject_type || "Person",
          relation: t.relation,
          object: t.object,
          objectType: t.object_type || "Technology",
          date: (t.timestamp || "").slice(0, 10),
          quote: t.evidence_quote,
          sourceId: t.source_id,
        }))
      : citations.slice(0, 6).map((c) => ({
          subject: c.author,
          subjectType: "Person",
          relation: c.sourceType === "github_pr" ? "COMMITTED_CODE" : "DISCUSSED",
          object: (c.linkedPeps && c.linkedPeps[0]) || c.id,
          objectType: c.linkedPeps && c.linkedPeps[0] ? "Proposal" : "Issue",
          date: (c.timestamp || "").slice(0, 10),
          quote: c.title,
          sourceId: c.id,
        }));

  // Chronological year cutoff filter (shows how the Knowledge Graph grows over time)
  const timeFilteredEdges =
    untilYear === "all"
      ? rawEdges
      : rawEdges.filter((e) => !e.date || e.date.slice(0, 4) <= untilYear);

  const visibleEdges = selectedEntity
    ? timeFilteredEdges.filter(
        (e) => e.subject === selectedEntity || e.object === selectedEntity
      )
    : timeFilteredEdges;

  // Render live interactive Vis.js network whenever subgraph or selected entity changes
  useEffect(() => {
    if (!containerRef.current || timeFilteredEdges.length === 0) return;

    const nodeMeta = new Map();
    for (const edge of timeFilteredEdges) {
      for (const [name, etype] of [
        [edge.subject, edge.subjectType],
        [edge.object, edge.objectType],
      ]) {
        if (!nodeMeta.has(name)) {
          nodeMeta.set(name, {
            type: etype,
            firstSeen: edge.date,
            lastSeen: edge.date,
          });
        } else {
          const entry = nodeMeta.get(name);
          if (edge.date && edge.date < entry.firstSeen) entry.firstSeen = edge.date;
          if (edge.date && edge.date > entry.lastSeen) entry.lastSeen = edge.date;
        }
      }
    }

    const visNodes = new DataSet(
      Array.from(nodeMeta.entries()).map(([name, meta]) => {
        const palette = NODE_COLORS[meta.type] || NODE_COLORS.Technology;
        const isSelected = selectedEntity === name;
        const isConnected =
          !selectedEntity ||
          timeFilteredEdges.some(
            (e) =>
              (e.subject === selectedEntity || e.object === selectedEntity) &&
              (e.subject === name || e.object === name)
          );

        return {
          id: name,
          label: name.length > 22 ? name.slice(0, 20) + "…" : name,
          title: `${name} (${meta.type})\nFirst seen: ${meta.firstSeen}\nLast seen: ${meta.lastSeen}`,
          shape: "box",
          margin: { top: 8, bottom: 8, left: 11, right: 11 },
          borderWidth: isSelected ? 2.5 : 1.5,
          opacity: isConnected ? 1 : 0.28,
          color: {
            background: isSelected ? palette.hiBg : palette.bg,
            border: palette.border,
            highlight: { background: palette.hiBg, border: palette.border },
            hover: { background: palette.hiBg, border: palette.border },
          },
          font: {
            color: palette.font,
            face: "Inter, system-ui, sans-serif",
            size: 12,
            bold: isSelected,
          },
        };
      })
    );

    const visEdges = new DataSet(
      timeFilteredEdges.map((edge, idx) => {
        const color = RELATION_COLORS[edge.relation] || RELATION_COLORS.DISCUSSED;
        const isDimmed =
          selectedEntity &&
          edge.subject !== selectedEntity &&
          edge.object !== selectedEntity;

        return {
          id: `${edge.sourceId}_${idx}`,
          from: edge.subject,
          to: edge.object,
          label: `${edge.relation}\n${edge.date}`,
          title: `${edge.subject} -[${edge.relation}]-> ${edge.object}\nDate: ${edge.date}\n"${edge.quote}"`,
          arrows: { to: { enabled: true, scaleFactor: 0.75 } },
          width: isDimmed ? 1 : 2.2,
          color: {
            color: isDimmed ? "#cbd5e1" : color.stroke,
            highlight: color.stroke,
            hover: color.stroke,
          },
          font: {
            color: isDimmed ? "#94a3b8" : color.text,
            size: 9,
            face: "JetBrains Mono, monospace",
            strokeWidth: 3,
            strokeColor: "#ffffff",
            align: "middle",
          },
          smooth: {
            enabled: true,
            type: "curvedCW",
            roundness: 0.14 + (idx % 3) * 0.08,
          },
        };
      })
    );

    const network = new Network(
      containerRef.current,
      { nodes: visNodes, edges: visEdges },
      {
        autoResize: true,
        height: "310px",
        interaction: {
          hover: true,
          tooltipDelay: 120,
          navigationButtons: false,
          zoomView: true,
        },
        physics: {
          enabled: true,
          solver: "forceAtlas2Based",
          forceAtlas2Based: {
            gravitationalConstant: -46,
            springLength: 145,
            springConstant: 0.06,
            avoidOverlap: 0.75,
          },
          stabilization: { iterations: 120, fit: true },
        },
      }
    );

    network.on("click", (params) => {
      if (params.nodes && params.nodes.length > 0) {
        const clickedId = params.nodes[0];
        onSelectEntity(selectedEntity === clickedId ? null : clickedId);
      }
    });

    networkRef.current = network;
    return () => {
      network.destroy();
      networkRef.current = null;
    };
  }, [triples, citations, selectedEntity, untilYear]);

  if (rawEdges.length === 0) {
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
          Run any forensic query on the left to visualize the interactive Vis.js + Neo4j subgraph
          and timestamped relationships.
        </p>
      </div>
    );
  }

  const usedRelations = [...new Set(timeFilteredEdges.map((e) => e.relation))];

  return (
    <div className="graph-stack">
      <div className="graph-box">
        <div className="graph-header">
          <span className="panel-label">Vis.js Temporal Subgraph</span>
          <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap" }}>
            {selectedEntity && (
              <button
                type="button"
                onClick={() => onSelectEntity(null)}
                className="active-chip"
              >
                Node: {selectedEntity} ×
              </button>
            )}
            <button
              type="button"
              onClick={() => networkRef.current?.fit({ animation: true })}
              className="clear-btn"
            >
              Fit View
            </button>
            <span className="graph-mode">
              {graphBackend === "neo4j"
                ? "Neo4j Live Graph"
                : triples.length > 0
                  ? "Timestamped Triples"
                  : "Source Link Preview"}
            </span>
          </div>
        </div>

        {/* Chronological cutoff bar */}
        <div className="time-cutoff-bar">
          <span className="time-cutoff-label">Time window:</span>
          {TIME_CUTOFFS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setUntilYear(opt.id)}
              className={`filter-btn ${untilYear === opt.id ? "filter-btn-active" : ""}`}
            >
              {opt.label}
            </button>
          ))}
        </div>

        {/* Relation + Node Legend */}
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
          {timeFilteredEdges.length > 0 ? (
            <div ref={containerRef} className="vis-network-host" />
          ) : (
            <div className="empty-box" style={{ height: "220px" }}>
              <p className="empty-title">No edges recorded up to {untilYear}</p>
              <p className="empty-desc">Select a later year or click All Dates above.</p>
            </div>
          )}
        </div>
        <p className="graph-tip">
          Tip: Hover nodes/edges for strict timestamps &middot; Click any node to filter evidence
        </p>
      </div>

      <div className="triple-list">
        {visibleEdges.map((edge, idx) => {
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
