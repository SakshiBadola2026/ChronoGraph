// Dot colors so citation buttons match their source type at a glance
const DOT_COLORS = {
  dev_discussion: "bg-amber-400",
  github_pr: "bg-violet-400",
  jira_ticket: "bg-sky-400",
};

// Displays one chat message bubble (User on right, ChronoGraph on left)
export default function ChatMessage({ message, selectedCitationId, onSelectCitation }) {
  const isUser = message.role === "user";

  return (
    <div className={`flex items-start gap-3 ${isUser ? "justify-end" : "justify-start"}`}>
      {/* ChronoGraph avatar icon for assistant messages */}
      {!isUser && (
        <div className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500 to-cyan-400 text-[11px] font-bold text-slate-950 shadow-md shadow-indigo-500/20">
          CG
        </div>
      )}

      <div
        className={`max-w-[85%] rounded-2xl px-4 py-3.5 text-sm leading-relaxed ${
          isUser
            ? "bg-gradient-to-r from-indigo-600 to-cyan-600 text-white shadow-lg shadow-indigo-950/50"
            : "border border-white/10 bg-slate-900/90 text-slate-200 shadow-lg shadow-black/25"
        }`}
      >
        <div
          className={`mb-1.5 flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider ${
            isUser ? "text-cyan-100/80" : "text-slate-400"
          }`}
        >
          <span>{isUser ? "Lead Engineer" : "ChronoGraph Forensics"}</span>
        </div>

        <p className="whitespace-pre-wrap text-[13.5px] leading-6">{message.content}</p>

        {/* Clickable [citation] pills below assistant replies */}
        {!isUser && message.citations && message.citations.length > 0 && (
          <div className="mt-3.5 border-t border-white/10 pt-2.5">
            <p className="mb-2 text-[11px] font-medium text-slate-400">
              Evidence citations — click any tag to jump to its record:
            </p>
            <div className="flex flex-wrap gap-1.5">
              {message.citations.map((item) => {
                const isSelected = selectedCitationId === item.id;
                const dotClass = DOT_COLORS[item.sourceType] || "bg-slate-400";
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => onSelectCitation(item.id)}
                    className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 font-mono text-[11px] font-medium transition ${
                      isSelected
                        ? "border-cyan-400 bg-cyan-500/20 text-cyan-200 shadow-sm shadow-cyan-500/20"
                        : "border-white/10 bg-slate-950/70 text-slate-300 hover:border-indigo-400/50 hover:bg-slate-800"
                    }`}
                  >
                    <span className={`h-1.5 w-1.5 rounded-full ${dotClass}`} />
                    {item.id}
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
