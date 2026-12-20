import { useEffect, useRef, useState } from "react";
import ChatMessage from "./components/ChatMessage";
import EvidenceCard from "./components/EvidenceCard";
import GraphPreview from "./components/GraphPreview";
import { loadChronoGraphData, searchChronology } from "./utils/searchRecords";

const WELCOME_MESSAGE = {
  id: "welcome",
  role: "assistant",
  content:
    "Welcome to ChronoGraph.\n\n" +
    "Ask any question about system architecture, technical trade-offs, or engineering decision history across mailing-list discussions, pull requests, and Jira tickets. Choose a prompt below or enter your own query to trace how decisions evolved over time.",
};

const SOURCE_FILTERS = [
  { id: "all", label: "All" },
  { id: "dev_discussion", label: "Dev Mail" },
  { id: "github_pr", label: "GitHub PRs" },
  { id: "jira_ticket", label: "Jira" },
];

export default function App() {
  const [messages, setMessages] = useState([WELCOME_MESSAGE]);
  const [input, setInput] = useState("");
  const [isReady, setIsReady] = useState(false);

  const [stats, setStats] = useState(null);
  const [records, setRecords] = useState([]);
  const [triples, setTriples] = useState([]);

  const [activeCitations, setActiveCitations] = useState([]);
  const [activeTriples, setActiveTriples] = useState([]);
  const [selectedCitationId, setSelectedCitationId] = useState(null);
  const [sourceFilter, setSourceFilter] = useState("all");
  const [rightTab, setRightTab] = useState("evidence");
  const chatBottomRef = useRef(null);

  // Auto-scroll to the latest reply whenever a message is added
  useEffect(() => {
    chatBottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // Load dataset counts, engineering records, and extracted triples on page load
  useEffect(() => {
    loadChronoGraphData().then((loaded) => {
      setStats(loaded.stats);
      setRecords(loaded.records);
      setTriples(loaded.triples);
      setIsReady(true);
    });
  }, []);

  function sendQuestion(questionText) {
    const trimmed = questionText.trim();
    if (!trimmed || !isReady) return;

    const userMsg = {
      id: `user_${Date.now()}`,
      role: "user",
      content: trimmed,
    };

    const result = searchChronology(records, triples, trimmed);

    const assistantMsg = {
      id: `assistant_${Date.now()}`,
      role: "assistant",
      content: result.answer,
      citations: result.citations,
      triples: result.triples,
    };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    setInput("");
    setActiveCitations(result.citations);
    setActiveTriples(result.triples);
    setSelectedCitationId(result.citations[0]?.id ?? null);
    setSourceFilter("all");
    setRightTab("evidence");
  }

  function handleSelectCitation(id, msg) {
    setSelectedCitationId(id);
    if (msg?.citations) setActiveCitations(msg.citations);
    if (msg?.triples) setActiveTriples(msg.triples);
    setSourceFilter("all");
    setRightTab("evidence");

    // Smoothly scroll the selected card into view on the timeline panel
    setTimeout(() => {
      const cardEl = document.getElementById(`evidence-${id}`);
      if (cardEl) cardEl.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }, 50);
  }

  function handleClearChat() {
    setMessages([WELCOME_MESSAGE]);
    setActiveCitations([]);
    setActiveTriples([]);
    setSelectedCitationId(null);
    setSourceFilter("all");
  }

  function handleSubmit(event) {
    event.preventDefault();
    sendQuestion(input);
  }

  const visibleCitations =
    sourceFilter === "all"
      ? activeCitations
      : activeCitations.filter((item) => item.sourceType === sourceFilter);

  return (
    <div className="flex min-h-screen flex-col">
      {/* Top Command Header */}
      <header className="sticky top-0 z-20 border-b border-white/10 bg-slate-950/80 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-3.5">
          <div className="flex items-center gap-3">
            {/* Glowing Graph Node Brand Badge */}
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-cyan-400 text-slate-950 shadow-lg shadow-indigo-500/25">
              <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2.2}
                  d="M7 17a3 3 0 100-6 3 3 0 000 6zm10-10a3 3 0 100-6 3 3 0 000 6zm0 12a3 3 0 100-6 3 3 0 000 6zM9.6 12.6l4.8-5.2M9.6 14.8l4.8 1.2"
                />
              </svg>
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-lg font-bold tracking-tight text-white">ChronoGraph</h1>
                <span className="inline-flex items-center gap-1 rounded-full border border-emerald-400/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-medium text-emerald-300">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                  Indexed
                </span>
              </div>
              <p className="text-xs text-slate-400">
                Temporal GraphRAG · Enterprise Engineering Forensics
              </p>
            </div>
          </div>

          {/* Dataset Stat Badges */}
          {stats && (
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="rounded-full border border-amber-400/25 bg-amber-500/10 px-3 py-1 font-medium text-amber-300">
                {stats.devDiscussions} Dev Emails
              </span>
              <span className="rounded-full border border-violet-400/25 bg-violet-500/10 px-3 py-1 font-medium text-violet-300">
                {stats.githubPrs} GitHub PRs
              </span>
              <span className="rounded-full border border-sky-400/25 bg-sky-500/10 px-3 py-1 font-medium text-sky-300">
                {stats.jiraTickets} Jira Tickets
              </span>
              {triples.length > 0 && (
                <span className="rounded-full border border-cyan-400/25 bg-cyan-500/10 px-3 py-1 font-medium text-cyan-300">
                  {triples.length} Triples
                </span>
              )}
            </div>
          )}
        </div>
      </header>

      {/* Main Split-Screen Forensics Console */}
      <main className="mx-auto grid w-full max-w-7xl flex-1 grid-cols-1 gap-6 p-6 lg:grid-cols-12">
        {/* LEFT COLUMN: Chat Console */}
        <section className="flex h-[79vh] flex-col overflow-hidden rounded-2xl border border-white/10 bg-slate-900/70 shadow-2xl shadow-black/40 backdrop-blur-xl lg:col-span-7">
          {/* Chat Panel Subheader */}
          <div className="flex items-center justify-between border-b border-white/10 px-5 py-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Forensic Investigation Chat
            </span>
            {messages.length > 1 && (
              <button
                type="button"
                onClick={handleClearChat}
                className="rounded-lg border border-white/10 px-2.5 py-1 text-[11px] font-medium text-slate-400 transition hover:border-white/20 hover:text-white"
              >
                Clear chat
              </button>
            )}
          </div>

          {/* Scrollable Messages */}
          <div className="flex-1 space-y-4 overflow-y-auto p-5">
            {messages.map((msg) => (
              <ChatMessage
                key={msg.id}
                message={msg}
                selectedCitationId={selectedCitationId}
                onSelectCitation={(id) => handleSelectCitation(id, msg)}
              />
            ))}
            <div ref={chatBottomRef} />
          </div>

          {/* Sample Prompts Strip */}
          {stats && stats.sampleQuestions.length > 0 && (
            <div className="border-t border-white/10 bg-slate-950/50 px-4 py-3">
              <p className="mb-2 text-[11px] font-medium text-slate-400">
                Sample forensic prompts:
              </p>
              <div className="flex flex-wrap gap-1.5">
                {stats.sampleQuestions.map((q) => (
                  <button
                    key={q}
                    type="button"
                    disabled={!isReady}
                    onClick={() => sendQuestion(q)}
                    className="rounded-lg border border-white/10 bg-slate-900/90 px-2.5 py-1.5 text-left text-xs text-slate-300 transition hover:border-cyan-400/40 hover:bg-slate-800 hover:text-white disabled:opacity-50"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Input Bar */}
          <form
            onSubmit={handleSubmit}
            className="flex items-center gap-2.5 border-t border-white/10 bg-slate-950/80 p-3.5"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={
                isReady
                  ? "Ask about KRaft, ZooKeeper, KIP-848, KIP-405..."
                  : "Loading engineering records..."
              }
              className="flex-1 rounded-xl border border-white/10 bg-slate-900 px-4 py-2.5 text-sm text-white placeholder-slate-500 outline-none transition focus:border-cyan-400/60 focus:ring-2 focus:ring-cyan-500/20"
            />
            <button
              type="submit"
              disabled={!isReady || !input.trim()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-indigo-500 to-cyan-500 px-4 py-2.5 text-sm font-semibold text-slate-950 shadow-lg shadow-cyan-500/20 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <span>Ask</span>
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2.2}
                  d="M5 12h14m-6-6l6 6-6 6"
                />
              </svg>
            </button>
          </form>
        </section>

        {/* RIGHT COLUMN: Timeline Evidence & Knowledge Graph */}
        <section className="flex h-[79vh] flex-col overflow-hidden rounded-2xl border border-white/10 bg-slate-900/70 shadow-2xl shadow-black/40 backdrop-blur-xl lg:col-span-5">
          {/* Segmented Tab Bar */}
          <div className="flex items-center justify-between border-b border-white/10 px-4 py-3">
            <div className="inline-flex rounded-xl border border-white/10 bg-slate-950/70 p-1">
              <button
                type="button"
                onClick={() => setRightTab("evidence")}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  rightTab === "evidence"
                    ? "bg-gradient-to-r from-indigo-500/25 to-cyan-500/25 text-cyan-200 border border-cyan-400/30"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                Timeline Evidence ({activeCitations.length})
              </button>
              <button
                type="button"
                onClick={() => setRightTab("graph")}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  rightTab === "graph"
                    ? "bg-gradient-to-r from-indigo-500/25 to-cyan-500/25 text-cyan-200 border border-cyan-400/30"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                Knowledge Graph
              </button>
            </div>
          </div>

          {/* Filter Chips on Timeline Tab */}
          {rightTab === "evidence" && activeCitations.length > 0 && (
            <div className="flex flex-wrap gap-1.5 border-b border-white/10 bg-slate-950/40 px-4 py-2.5">
              {SOURCE_FILTERS.map((f) => (
                <button
                  key={f.id}
                  type="button"
                  onClick={() => setSourceFilter(f.id)}
                  className={`rounded-lg px-2.5 py-1 text-[11px] font-medium transition ${
                    sourceFilter === f.id
                      ? "bg-white/15 text-white"
                      : "text-slate-400 hover:bg-white/5 hover:text-slate-200"
                  }`}
                >
                  {f.label}
                </button>
              ))}
            </div>
          )}

          {/* Panel Body */}
          <div className="flex-1 overflow-y-auto p-4">
            {rightTab === "evidence" ? (
              visibleCitations.length === 0 ? (
                <div className="flex h-full flex-col items-center justify-center rounded-xl border border-dashed border-white/10 bg-slate-950/40 p-6 text-center">
                  <p className="text-sm font-semibold text-slate-200">
                    {activeCitations.length === 0
                      ? "No timeline loaded yet"
                      : "No records in this source filter"}
                  </p>
                  <p className="mt-1.5 max-w-xs text-xs leading-relaxed text-slate-400">
                    Ask a question on the left to inspect matching emails, GitHub PRs, and Jira
                    tickets sorted oldest → newest.
                  </p>
                </div>
              ) : (
                <div className="ml-2 space-y-4 border-l-2 border-indigo-500/25 py-1">
                  {visibleCitations.map((item) => (
                    <EvidenceCard
                      key={item.id}
                      item={item}
                      isSelected={selectedCitationId === item.id}
                      onSelect={() => setSelectedCitationId(item.id)}
                    />
                  ))}
                </div>
              )
            ) : (
              <GraphPreview triples={activeTriples} citations={activeCitations} />
            )}
          </div>
        </section>
      </main>
    </div>
  );
}
