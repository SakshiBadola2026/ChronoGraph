// Badge colors and labels for our 3 data sources
const SOURCE_STYLES = {
  dev_discussion: {
    label: "Dev Mail",
    badgeClass: "border-amber-400/30 bg-amber-500/15 text-amber-300",
    dotClass: "bg-amber-400 shadow-amber-400/50",
  },
  github_pr: {
    label: "GitHub PR",
    badgeClass: "border-violet-400/30 bg-violet-500/15 text-violet-300",
    dotClass: "bg-violet-400 shadow-violet-400/50",
  },
  jira_ticket: {
    label: "Jira Ticket",
    badgeClass: "border-sky-400/30 bg-sky-500/15 text-sky-300",
    dotClass: "bg-sky-400 shadow-sky-400/50",
  },
};

// Displays one chronological source record along the timeline rail
export default function EvidenceCard({ item, isSelected, onSelect }) {
  const style = SOURCE_STYLES[item.sourceType] || SOURCE_STYLES.dev_discussion;
  const shortDate = item.timestamp ? item.timestamp.slice(0, 10) : "Unknown date";

  return (
    <div id={`evidence-${item.id}`} className="relative pl-6">
      {/* Timeline dot sitting on the vertical rail */}
      <span
        className={`absolute -left-[5px] top-5 h-2.5 w-2.5 rounded-full ring-4 ring-slate-900 shadow-md ${style.dotClass}`}
      />

      <div
        onClick={onSelect}
        className={`cursor-pointer rounded-xl border p-4 transition-all ${
          isSelected
            ? "border-cyan-400/70 bg-slate-800/90 shadow-lg shadow-cyan-950/40 ring-1 ring-cyan-400/30"
            : "border-white/10 bg-slate-950/60 hover:border-white/20 hover:bg-slate-900/80"
        }`}
      >
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span
              className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${style.badgeClass}`}
            >
              {style.label}
            </span>
            <span className="font-mono text-xs font-semibold text-slate-200">
              {item.id}
            </span>
          </div>
          <span className="rounded bg-white/5 px-2 py-0.5 font-mono text-[11px] text-slate-400">
            {shortDate}
          </span>
        </div>

        <h3 className="text-sm font-semibold leading-snug text-white">{item.title}</h3>
        <p className="mt-1 text-xs text-slate-400">
          Author: <span className="text-slate-200">{item.author}</span>
        </p>

        <p className="mt-2 line-clamp-3 text-xs leading-relaxed text-slate-300/90">
          {item.snippet}
        </p>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-white/10 pt-2.5">
          <div className="flex flex-wrap gap-1.5">
            {item.linkedKips.slice(0, 3).map((kip) => (
              <span
                key={kip}
                className="rounded border border-indigo-400/20 bg-indigo-500/10 px-1.5 py-0.5 font-mono text-[10px] text-indigo-300"
              >
                {kip}
              </span>
            ))}
            {item.linkedJira.slice(0, 2).map((jiraId) => (
              <span
                key={jiraId}
                className="rounded border border-sky-400/20 bg-sky-500/10 px-1.5 py-0.5 font-mono text-[10px] text-sky-300"
              >
                {jiraId}
              </span>
            ))}
          </div>

          {item.url && (
            <a
              href={item.url}
              target="_blank"
              rel="noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="text-xs font-medium text-cyan-400 transition hover:text-cyan-300 hover:underline"
            >
              Open source ↗
            </a>
          )}
        </div>
      </div>
    </div>
  );
}
