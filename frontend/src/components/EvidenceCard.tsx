import type { EvidenceItem, SourceType } from "@/types";

interface Props {
  item: EvidenceItem;
  isSelected: boolean;
  onSelect: () => void;
}

// Badge label and colors for each of our 3 data sources
const SOURCE_STYLES: Record<SourceType, { label: string; badgeClass: string }> = {
  dev_discussion: {
    label: "Dev Mail",
    badgeClass: "bg-amber-100 text-amber-800 border-amber-200",
  },
  github_pr: {
    label: "GitHub PR",
    badgeClass: "bg-purple-100 text-purple-800 border-purple-200",
  },
  jira_ticket: {
    label: "Jira Ticket",
    badgeClass: "bg-sky-100 text-sky-800 border-sky-200",
  },
};

// Displays one chronological source record (mailing-list email, PR, or Jira ticket).
export function EvidenceCard({ item, isSelected, onSelect }: Props) {
  const style = SOURCE_STYLES[item.sourceType];
  const shortDate = item.timestamp ? item.timestamp.slice(0, 10) : "Unknown date";

  return (
    <div
      onClick={onSelect}
      className={`cursor-pointer rounded-xl border bg-white p-4 transition ${
        isSelected
          ? "border-indigo-500 ring-2 ring-indigo-200"
          : "border-slate-200 hover:border-slate-300"
      }`}
    >
      {/* Top row: source badge + ID + date */}
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${style.badgeClass}`}
          >
            {style.label}
          </span>
          <span className="font-mono text-xs font-semibold text-slate-700">
            {item.id}
          </span>
        </div>
        <span className="text-xs text-slate-500">{shortDate}</span>
      </div>

      {/* Title & author */}
      <h3 className="text-sm font-semibold text-slate-900">{item.title}</h3>
      <p className="mt-0.5 text-xs text-slate-500">By {item.author}</p>

      {/* Text preview */}
      <p className="mt-2 line-clamp-3 text-xs leading-relaxed text-slate-600">
        {item.snippet}
      </p>

      {/* Optional linked KIP / Jira tags + external link */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2">
        <div className="flex flex-wrap gap-1">
          {item.linkedKips.slice(0, 3).map((kip) => (
            <span
              key={kip}
              className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-600"
            >
              {kip}
            </span>
          ))}
          {item.linkedJira.slice(0, 2).map((jiraId) => (
            <span
              key={jiraId}
              className="rounded bg-sky-50 px-1.5 py-0.5 font-mono text-[10px] text-sky-700"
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
            className="text-xs font-medium text-indigo-600 hover:underline"
          >
            Open source ↗
          </a>
        )}
      </div>
    </div>
  );
}
