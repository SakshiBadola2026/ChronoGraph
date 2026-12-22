// Badge colors and dot styles for our 3 data sources
const SOURCE_STYLES = {
  dev_discussion: {
    label: "Python Forum",
    badgeClass: "stat-amber",
    dotClass: "dot-dev",
  },
  github_pr: {
    label: "GitHub PR",
    badgeClass: "stat-violet",
    dotClass: "dot-pr",
  },
  github_issue: {
    label: "GitHub Issue",
    badgeClass: "stat-sky",
    dotClass: "dot-jira",
  },
};

// Displays one chronological source record along the vertical timeline rail
export default function EvidenceCard({ item, isSelected, onSelect }) {
  const style = SOURCE_STYLES[item.sourceType] || SOURCE_STYLES.dev_discussion;
  const shortDate = item.timestamp ? item.timestamp.slice(0, 10) : "Unknown date";

  return (
    <div id={`evidence-${item.id}`} className="evidence-wrap">
      <span className={`timeline-dot ${style.dotClass}`} />

      <div
        onClick={onSelect}
        className={`evidence-card card-${item.sourceType} ${isSelected ? "evidence-card-selected" : ""}`}
      >
        <div className="card-top">
          <div className="card-id-group">
            <span className={`source-badge ${style.badgeClass}`}>{style.label}</span>
            <span className="card-id mono">{item.id}</span>
          </div>
          <span className="card-date mono">{shortDate}</span>
        </div>

        <h3 className="card-title">{item.title}</h3>
        <p className="card-author">
          Author: <strong>{item.author}</strong>
        </p>

        <p className="card-snippet">{item.snippet}</p>

        <div className="card-footer">
          <div className="tag-list">
            {(item.linkedPeps || []).slice(0, 3).map((pep) => (
              <span key={pep} className="tag-kip mono">
                {pep}
              </span>
            ))}
            {(item.linkedRefs || []).slice(0, 2).map((refId) => (
              <span key={refId} className="tag-jira mono">
                {refId}
              </span>
            ))}
          </div>

          {item.url && (
            <a
              href={item.url}
              target="_blank"
              rel="noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="source-link"
            >
              Open source ↗
            </a>
          )}
        </div>
      </div>
    </div>
  );
}
