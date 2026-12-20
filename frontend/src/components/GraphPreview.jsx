// Pure React SVG graph preview + extracted triple list (zero external chart library needed)
export default function GraphPreview({ triples, citations }) {
  // Use real extracted triples when matched; otherwise build simple edges from citations
  const edges =
    triples.length > 0
      ? triples.slice(0, 6).map((t) => ({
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
          object: c.linkedKips[0] || c.id,
          date: c.timestamp.slice(0, 10),
          quote: c.title,
          sourceId: c.id,
        }));

  if (edges.length === 0) {
    return (
      <div className="flex h-full flex-col items-center justify-center rounded-xl border border-dashed border-white/15 bg-slate-950/50 p-6 text-center">
        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl border border-indigo-400/30 bg-indigo-500/10 text-indigo-300">
          <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={1.6}
              d="M7 12a3 3 0 100-6 3 3 0 000 6zm10 6a3 3 0 100-6 3 3 0 000 6zM17 6a3 3 0 100-6 3 3 0 000 6zM9.6 7.8l4.8-2.6M9.6 10.2l4.8 3.6"
            />
          </svg>
        </div>
        <h3 className="text-sm font-semibold text-white">Temporal Knowledge Graph</h3>
        <p className="mt-1.5 max-w-xs text-xs leading-relaxed text-slate-400">
          Run any forensic query on the left to visualize engineer-to-technology relationships and
          extracted triples across time.
        </p>
      </div>
    );
  }

  // Compute simple left-to-right bipartite coordinates for an SVG node-link diagram
  const leftNodes = [...new Set(edges.map((e) => e.subject))];
  const rightNodes = [...new Set(edges.map((e) => e.object))];
  const rowCount = Math.max(leftNodes.length, rightNodes.length, 1);
  const svgHeight = Math.max(210, rowCount * 54 + 28);

  function getY(index, total) {
    const step = svgHeight / (total + 1);
    return Math.round(step * (index + 1));
  }

  return (
    <div className="space-y-4">
      {/* Interactive SVG Subgraph Card */}
      <div className="rounded-xl border border-white/10 bg-slate-950/80 p-3">
        <div className="mb-2 flex items-center justify-between px-1">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Subgraph Topology
          </span>
          <span className="text-[11px] text-cyan-400">
            {triples.length > 0 ? "LLM-Extracted Triples" : "Source Link Preview"}
          </span>
        </div>

        <svg viewBox={`0 0 460 ${svgHeight}`} className="w-full overflow-visible">
          {/* Connecting edges */}
          {edges.map((edge, idx) => {
            const y1 = getY(leftNodes.indexOf(edge.subject), leftNodes.length);
            const y2 = getY(rightNodes.indexOf(edge.object), rightNodes.length);
            const midX = 230;
            const midY = Math.round((y1 + y2) / 2);

            return (
              <g key={`${edge.sourceId}_${idx}`}>
                <path
                  d={`M 140 ${y1} C 195 ${y1}, 265 ${y2}, 320 ${y2}`}
                  fill="none"
                  stroke="rgba(56, 189, 248, 0.35)"
                  strokeWidth="1.8"
                />
                <rect
                  x={midX - 48}
                  y={midY - 9}
                  width="96"
                  height="16"
                  rx="4"
                  fill="#0f172a"
                  stroke="rgba(99, 102, 241, 0.35)"
                />
                <text
                  x={midX}
                  y={midY + 2}
                  textAnchor="middle"
                  fill="#a5b4fc"
                  fontSize="8.5"
                  fontFamily="JetBrains Mono, monospace"
                >
                  {edge.relation.slice(0, 14)}
                </text>
              </g>
            );
          })}

          {/* Left nodes: Engineers / Subjects */}
          {leftNodes.map((label, idx) => {
            const y = getY(idx, leftNodes.length);
            return (
              <g key={`L_${label}`}>
                <rect
                  x="8"
                  y={y - 14}
                  width="132"
                  height="28"
                  rx="8"
                  fill="#1e1b4b"
                  stroke="#6366f1"
                  strokeWidth="1.2"
                />
                <text
                  x="74"
                  y={y + 4}
                  textAnchor="middle"
                  fill="#e0e7ff"
                  fontSize="10"
                  fontWeight="600"
                >
                  {label.length > 18 ? label.slice(0, 17) + "…" : label}
                </text>
              </g>
            );
          })}

          {/* Right nodes: Technologies / KIPs / Tickets */}
          {rightNodes.map((label, idx) => {
            const y = getY(idx, rightNodes.length);
            return (
              <g key={`R_${label}`}>
                <rect
                  x="320"
                  y={y - 14}
                  width="132"
                  height="28"
                  rx="8"
                  fill="#083344"
                  stroke="#22d3ee"
                  strokeWidth="1.2"
                />
                <text
                  x="386"
                  y={y + 4}
                  textAnchor="middle"
                  fill="#cffafe"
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

      {/* Detailed Triple Cards */}
      <div className="space-y-2">
        {edges.map((edge, idx) => (
          <div
            key={`${edge.sourceId}_card_${idx}`}
            className="rounded-xl border border-white/10 bg-slate-950/70 p-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-[11px]">
              <div>
                <span className="font-semibold text-indigo-300">({edge.subject})</span>{" "}
                <span className="text-slate-400">-[{edge.relation}]-&gt;</span>{" "}
                <span className="font-semibold text-cyan-300">({edge.object})</span>
              </div>
              <span className="text-[10px] text-slate-500">{edge.date}</span>
            </div>
            <p className="mt-1.5 text-[11px] italic text-slate-400">
              &ldquo;{edge.quote}&rdquo;{" "}
              <span className="not-italic text-slate-500">[{edge.sourceId}]</span>
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
