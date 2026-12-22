// Converts an ISO timestamp like "2023-05-14T..." into "2023 Q2"
export function getQuarterLabel(timestamp) {
  if (!timestamp || timestamp.length < 7) return null;
  const year = timestamp.slice(0, 4);
  const month = Number(timestamp.slice(5, 7));
  if (!month || Number.isNaN(month)) return null;
  const quarter = Math.ceil(month / 3);
  return `${year} Q${quarter}`;
}

// Compact 2022-2024 quarterly activity bar chart using plain CSS
export default function TimelineHistogram({
  items,
  selectedQuarter,
  onSelectQuarter,
  isQueryActive,
}) {
  const counts = {};
  for (const item of items) {
    const q = getQuarterLabel(item.timestamp);
    if (q) counts[q] = (counts[q] || 0) + 1;
  }

  const quarters = Object.keys(counts).sort().slice(-10);
  if (quarters.length === 0) return null;

  const maxCount = Math.max(...quarters.map((q) => counts[q]), 1);

  return (
    <div className="histogram-box">
      <div className="histogram-top">
        <span className="histogram-title">
          {isQueryActive ? "Matched Timeline Distribution" : "Indexed Activity (2023–2025)"}
        </span>
        {selectedQuarter ? (
          <button
            type="button"
            onClick={() => onSelectQuarter(null)}
            className="active-chip mono"
          >
            {selectedQuarter} ×
          </button>
        ) : (
          <span className="histogram-hint">Click bar to filter</span>
        )}
      </div>

      <div className="histogram-bars">
        {quarters.map((q) => {
          const count = counts[q];
          const heightPct = Math.max(18, Math.round((count / maxCount) * 100));
          const isActive = selectedQuarter === q;
          return (
            <button
              key={q}
              type="button"
              title={`${q}: ${count} record(s)`}
              onClick={() => onSelectQuarter(isActive ? null : q)}
              className="histogram-col"
            >
              <span className="histogram-count mono">{count}</span>
              <div className="histogram-track">
                <div
                  style={{ height: `${heightPct}%` }}
                  className={`histogram-bar ${isActive ? "histogram-bar-active" : ""}`}
                />
              </div>
              <span className="histogram-label mono">{q.slice(2).replace(" ", "")}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
