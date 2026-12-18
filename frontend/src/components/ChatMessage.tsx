import type { ChatMessage as ChatMessageType } from "@/types";

interface Props {
  message: ChatMessageType;
  selectedCitationId: string | null;
  onSelectCitation: (id: string) => void;
}

// Displays a single chat bubble (either from the user or the assistant).
export function ChatMessage({ message, selectedCitationId, onSelectCitation }: Props) {
  const isUser = message.role === "user";

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-sm ${
          isUser
            ? "bg-indigo-600 text-white"
            : "border border-slate-200 bg-white text-slate-800"
        }`}
      >
        {/* Role label */}
        <div
          className={`mb-1 text-[11px] font-semibold uppercase tracking-wide ${
            isUser ? "text-indigo-200" : "text-slate-400"
          }`}
        >
          {isUser ? "You" : "ChronoGraph"}
        </div>

        {/* Preserve line breaks from the assistant response */}
        <p className="whitespace-pre-wrap">{message.content}</p>

        {/* Clickable citation buttons under assistant replies */}
        {!isUser && message.citations && message.citations.length > 0 && (
          <div className="mt-3 border-t border-slate-100 pt-2">
            <p className="mb-1.5 text-[11px] font-medium text-slate-500">
              Click a citation to inspect it on the timeline →
            </p>
            <div className="flex flex-wrap gap-1.5">
              {message.citations.map((item) => {
                const isSelected = selectedCitationId === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => onSelectCitation(item.id)}
                    className={`rounded-md border px-2 py-0.5 text-xs font-medium transition ${
                      isSelected
                        ? "border-indigo-600 bg-indigo-50 text-indigo-700"
                        : "border-slate-200 bg-slate-50 text-slate-700 hover:border-indigo-300 hover:bg-indigo-50"
                    }`}
                  >
                    [{item.id}]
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
