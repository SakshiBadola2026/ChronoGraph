import { useState } from "react";

// Dot colors so citation buttons match their source type
const DOT_CLASS = {
  dev_discussion: "dot-dev",
  github_pr: "dot-pr",
  github_issue: "dot-jira",
};

// Format structured chronological forensics answers neatly while leaving plain messages clean
function FormattedContent({ text }) {
  const blocks = text.split("\n\n");
  if (!text.startsWith("Chronological Forensics Report")) {
    return <p className="msg-text">{text}</p>;
  }

  return (
    <div className="report-body">
      {blocks.map((block, index) => {
        const lines = block.split("\n");
        if (index === 0) {
          return (
            <div key={index} className="report-banner">
              <p className="report-headline">{lines[0]}</p>
              {lines[1] && <p className="report-contributors">{lines[1]}</p>}
            </div>
          );
        }

        if (/^\d{4}\s*\(/.test(lines[0])) {
          return (
            <div key={index} className="report-year-block">
              <p className="report-year-title">{lines[0]}</p>
              {lines.slice(1).map((line, idx) => {
                const trimmed = line.trim();
                if (trimmed.startsWith("Summary:")) {
                  return (
                    <p key={idx} className="report-phase-summary">
                      {trimmed}
                    </p>
                  );
                }
                return (
                  <p key={idx} className="report-item-line">
                    {trimmed}
                  </p>
                );
              })}
            </div>
          );
        }

        return (
          <p key={index} className="report-note">
            {block}
          </p>
        );
      })}
    </div>
  );
}

// Displays one chat message bubble (User on right, ChronoGraph on left)
export default function ChatMessage({ message, selectedCitationId, onSelectCitation }) {
  const isUser = message.role === "user";
  const [showCypher, setShowCypher] = useState(false);

  return (
    <div className={`msg-row ${isUser ? "msg-row-user" : ""}`}>
      {!isUser && <div className="msg-avatar">CG</div>}

      <div className={`msg-bubble ${isUser ? "msg-bubble-user" : "msg-bubble-assistant"}`}>
        <div className="msg-sender-row">
          <span className="msg-sender">
            {isUser ? "Lead Engineer" : "ChronoGraph Forensics"}
          </span>
          {!isUser && message.resolvedFromHistory && (
            <span className="context-pill">Context: {message.resolvedFromHistory}</span>
          )}
        </div>

        <FormattedContent text={message.content} />

        {/* Clickable citation buttons and Cypher query viewer */}
        {!isUser && ((message.citations && message.citations.length > 0) || message.cypherQuery) && (
          <div className="citation-box">
            <div className="citation-top-row">
              <p className="citation-hint">
                Evidence citations — click any tag to jump to its record:
              </p>
              {message.cypherQuery && (
                <button
                  type="button"
                  onClick={() => setShowCypher((prev) => !prev)}
                  className="cypher-toggle mono"
                >
                  {showCypher ? "Hide Cypher" : "View Cypher Query"}
                </button>
              )}
            </div>

            {showCypher && message.cypherQuery && (
              <pre className="cypher-pre mono">
                {message.cypherQuery}
                {message.cypherParams
                  ? `\n// params: ${JSON.stringify(message.cypherParams)}`
                  : ""}
              </pre>
            )}

            {message.citations && message.citations.length > 0 && (
              <div className="citation-list">
                {message.citations.map((item) => {
                  const isSelected = selectedCitationId === item.id;
                  const dotClass = DOT_CLASS[item.sourceType] || "dot-dev";
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => onSelectCitation(item.id)}
                      className={`citation-chip mono ${isSelected ? "citation-chip-active" : ""}`}
                    >
                      <span className={`source-dot ${dotClass}`} />
                      {item.id}
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
