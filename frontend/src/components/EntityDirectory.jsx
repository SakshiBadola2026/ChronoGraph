import { useState } from "react";

const ENTITY_FILTERS = [
  { id: "ALL", label: "All" },
  { id: "Person", label: "People" },
  { id: "TechProposal", label: "PEPs & Tech" },
  { id: "Concern", label: "Issues / Concerns" },
];

const BADGE_CLASS = {
  Person: "stat-violet",
  Proposal: "stat-amber",
  Technology: "stat-sky",
  Issue: "stat-cyan",
};

// Interactive Entity Directory powered by live Neo4j nodes & extracted triples
export default function EntityDirectory({ graphNodes, graphEdges, onSelectEntity }) {
  const [filterMode, setFilterMode] = useState("ALL");

  // Compute rich entity stats directly from Neo4j edges + nodes
  const entityMap = new Map();
  for (const node of graphNodes || []) {
    entityMap.set(node.id, {
      name: node.id,
      type: node.entity_type || "Technology",
      firstSeen: (node.first_seen || "").slice(0, 10),
      lastSeen: (node.last_seen || "").slice(0, 10),
      connections: 0,
      hasConcern: node.entity_type === "Issue",
      latestDetail: "",
    });
  }

  for (const edge of graphEdges || []) {
    const date = (edge.timestamp || "").slice(0, 10);
    const isConcern = edge.relation === "ARGUED_AGAINST" || edge.relation === "REPORTED_ISSUE";

    for (const [name, etype] of [
      [edge.subject, edge.subject_type || "Person"],
      [edge.object, edge.object_type || "Technology"],
    ]) {
      if (!entityMap.has(name)) {
        entityMap.set(name, {
          name,
          type: etype,
          firstSeen: date,
          lastSeen: date,
          connections: 0,
          hasConcern: isConcern || etype === "Issue",
          latestDetail: "",
        });
      }
      const item = entityMap.get(name);
      item.connections += 1;
      if (isConcern) item.hasConcern = true;
      if (date && (!item.firstSeen || date < item.firstSeen)) item.firstSeen = date;
      if (date && (!item.lastSeen || date > item.lastSeen)) item.lastSeen = date;
      item.latestDetail = `${edge.relation} (${date})`;
    }
  }

  const entities = Array.from(entityMap.values()).sort((a, b) => b.connections - a.connections);
  const filtered = entities.filter((ent) => {
    if (filterMode === "Person") return ent.type === "Person";
    if (filterMode === "TechProposal") return ent.type === "Proposal" || ent.type === "Technology";
    if (filterMode === "Concern") return ent.hasConcern;
    return true;
  });

  return (
    <div className="graph-stack">
      <div className="audit-banner">
        <div>
          <span className="panel-label">Extracted Entity Directory</span>
          <p className="audit-subtitle">
            {entities.length} Neo4j entities with strict first-seen and last-seen timestamps.
          </p>
        </div>
        <span className="graph-mode">{filtered.length} Shown</span>
      </div>

      <div className="logs-toolbar">
        {ENTITY_FILTERS.map((f) => (
          <button
            key={f.id}
            type="button"
            onClick={() => setFilterMode(f.id)}
            className={`filter-btn ${filterMode === f.id ? "filter-btn-active" : ""}`}
          >
            {f.label}
          </button>
        ))}
      </div>

      {filtered.length === 0 ? (
        <div className="empty-box" style={{ height: "200px" }}>
          <p className="empty-title">No entities in this filter</p>
          <p className="empty-desc">Try selecting All above to view every Neo4j entity node.</p>
        </div>
      ) : (
        <div className="entity-grid">
          {filtered.map((ent) => (
            <button
              key={ent.name}
              type="button"
              onClick={() => onSelectEntity(ent.name)}
              className="entity-card"
            >
              <div className="entity-card-top">
                <span className={`source-badge ${BADGE_CLASS[ent.type] || "stat-sky"}`}>
                  {ent.type}
                </span>
                {ent.hasConcern && <span className="concern-badge">Concern / Issue</span>}
              </div>
              <div className="entity-card-name">{ent.name}</div>
              <p className="entity-card-meta mono">
                {ent.firstSeen === ent.lastSeen
                  ? ent.firstSeen || "Undated"
                  : `${ent.firstSeen} → ${ent.lastSeen}`}
              </p>
              <div className="entity-card-foot">
                <span>{ent.connections} link(s)</span>
                <span className="entity-inspect-hint">Filter Graph →</span>
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
