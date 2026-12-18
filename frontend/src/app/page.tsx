// "use client" tells Next.js this component runs in the browser so we can use React hooks (useState, useEffect).
"use client";

import { useEffect, useState } from "react";
import { ChatMessage } from "@/components/ChatMessage";
import { EvidenceCard } from "@/components/EvidenceCard";
import type { ChatMessage as ChatMessageType, DataStats, EvidenceItem } from "@/types";

const WELCOME_MESSAGE: ChatMessageType = {
  id: "welcome",
  role: "assistant",
  content:
    "Welcome to ChronoGraph.\n\n" +
    "Ask any question about system architecture, technical trade-offs, or engineering decision history across mailing-list discussions, pull requests, and Jira tickets. Choose a prompt below or enter your own query to trace how decisions evolved over time.",
};

export default function HomePage() {
  // React state for the chat messages, text box, loading spinner, and right-hand explorer
  const [messages, setMessages] = useState<ChatMessageType[]>([WELCOME_MESSAGE]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const [stats, setStats] = useState<DataStats | null>(null);
  const [activeCitations, setActiveCitations] = useState<EvidenceItem[]>([]);
  const [selectedCitationId, setSelectedCitationId] = useState<string | null>(null);
  const [rightTab, setRightTab] = useState<"evidence" | "graph">("evidence");

  // Load dataset counts once when the page opens (runs GET /api/chat)
  useEffect(() => {
    fetch("/api/chat")
      .then((res) => res.json())
      .then((data: DataStats) => setStats(data))
      .catch(() => {
        // Keep page usable even if stats fail to load
      });
  }, []);

  // Send a question to our Next.js backend route (/api/chat)
  async function sendQuestion(questionText: string) {
    const trimmed = questionText.trim();
    if (!trimmed || isLoading) return;

    const userMsg: ChatMessageType = {
      id: `user_${Date.now()}`,
      role: "user",
      content: trimmed,
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setIsLoading(true);

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: trimmed }),
      });

      const data = (await response.json()) as {
        answer?: string;
        citations?: EvidenceItem[];
        error?: string;
      };

      const citations = data.citations || [];
      const assistantMsg: ChatMessageType = {
        id: `assistant_${Date.now()}`,
        role: "assistant",
        content: data.answer || data.error || "Something went wrong.",
        citations,
      };

      setMessages((prev) => [...prev, assistantMsg]);
      setActiveCitations(citations);
      setSelectedCitationId(citations[0]?.id ?? null);
      setRightTab("evidence");
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: `err_${Date.now()}`,
          role: "assistant",
          content: "Could not reach /api/chat. Make sure the Next.js server is running.",
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  }

  function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    void sendQuestion(input);
  }

  return (
    <div className="flex min-h-screen flex-col">
      {/* Top navigation bar */}
      <header className="border-b border-slate-200 bg-white px-6 py-4">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-lg font-bold text-slate-900">ChronoGraph</h1>
            <p className="text-xs text-slate-500">
              Temporal GraphRAG · Enterprise Engineering Forensics
            </p>
          </div>

          {/* Live record counts read from data/manifest.json */}
          {stats && (
            <div className="flex flex-wrap gap-2 text-xs">
              <span className="rounded-full bg-amber-50 px-3 py-1 font-medium text-amber-800 border border-amber-200">
                {stats.devDiscussions} Dev Emails
              </span>
              <span className="rounded-full bg-purple-50 px-3 py-1 font-medium text-purple-800 border border-purple-200">
                {stats.githubPrs} GitHub PRs
              </span>
              <span className="rounded-full bg-sky-50 px-3 py-1 font-medium text-sky-800 border border-sky-200">
                {stats.jiraTickets} Jira Tickets
              </span>
            </div>
          )}
        </div>
      </header>

      {/* Main 2-column workspace: Chat on the left, Timeline/Graph on the right */}
      <main className="mx-auto grid w-full max-w-7xl flex-1 grid-cols-1 gap-6 p-6 lg:grid-cols-12">
        {/* LEFT COLUMN: Chat Interface */}
        <section className="flex h-[78vh] flex-col rounded-2xl border border-slate-200 bg-slate-100/60 lg:col-span-7">
          {/* Scrollable message history */}
          <div className="flex-1 space-y-4 overflow-y-auto p-5">
            {messages.map((msg) => (
              <ChatMessage
                key={msg.id}
                message={msg}
                selectedCitationId={selectedCitationId}
                onSelectCitation={(id) => {
                  // When a user clicks [id] in chat, highlight its card on the right
                  setSelectedCitationId(id);
                  if (msg.citations) setActiveCitations(msg.citations);
                  setRightTab("evidence");
                }}
              />
            ))}

            {isLoading && (
              <div className="text-xs font-medium text-slate-500">
                Searching chronological records...
              </div>
            )}
          </div>

          {/* Starter question pills */}
          {stats && stats.sampleQuestions.length > 0 && (
            <div className="border-t border-slate-200 bg-white/80 px-4 py-2.5">
              <p className="mb-1.5 text-[11px] font-medium text-slate-500">
                Try a sample question:
              </p>
              <div className="flex flex-wrap gap-1.5">
                {stats.sampleQuestions.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => void sendQuestion(q)}
                    className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-left text-xs text-slate-700 hover:border-indigo-300 hover:bg-indigo-50"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Bottom input form */}
          <form
            onSubmit={handleSubmit}
            className="flex gap-2 rounded-b-2xl border-t border-slate-200 bg-white p-3"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about KRaft, ZooKeeper, KIP-848, KIP-405..."
              className="flex-1 rounded-xl border border-slate-300 px-3.5 py-2 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
            />
            <button
              type="submit"
              disabled={isLoading || !input.trim()}
              className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Send
            </button>
          </form>
        </section>

        {/* RIGHT COLUMN: Evidence Timeline & Week 2 Graph Placeholder */}
        <section className="flex h-[78vh] flex-col rounded-2xl border border-slate-200 bg-white lg:col-span-5">
          {/* Tab switcher */}
          <div className="flex border-b border-slate-200 px-4 pt-3">
            <button
              type="button"
              onClick={() => setRightTab("evidence")}
              className={`border-b-2 px-3 pb-2.5 text-xs font-semibold transition ${
                rightTab === "evidence"
                  ? "border-indigo-600 text-indigo-600"
                  : "border-transparent text-slate-500 hover:text-slate-800"
              }`}
            >
              Timeline Evidence ({activeCitations.length})
            </button>
            <button
              type="button"
              onClick={() => setRightTab("graph")}
              className={`border-b-2 px-3 pb-2.5 text-xs font-semibold transition ${
                rightTab === "graph"
                  ? "border-indigo-600 text-indigo-600"
                  : "border-transparent text-slate-500 hover:text-slate-800"
              }`}
            >
              Knowledge Graph
            </button>
          </div>

          {/* Tab content */}
          <div className="flex-1 overflow-y-auto p-4">
            {rightTab === "evidence" ? (
              activeCitations.length === 0 ? (
                <div className="flex h-full flex-col items-center justify-center text-center text-sm text-slate-400">
                  <p className="font-medium text-slate-600">No sources selected yet</p>
                  <p className="mt-1 max-w-xs text-xs">
                    Ask a question on the left to inspect matching emails, GitHub PRs, and Jira
                    tickets sorted oldest → newest.
                  </p>
                </div>
              ) : (
                <div className="space-y-3">
                  {activeCitations.map((item) => (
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
              <div className="space-y-3 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-5 text-xs leading-relaxed text-slate-600">
                <h2 className="text-sm font-semibold text-slate-800">
                  Temporal Knowledge Graph Explorer
                </h2>
                <p>
                  Maps{" "}
                  <code className="rounded bg-white px-1 py-0.5 font-mono text-indigo-600">
                    (Person)-[RELATION]-&gt;(Technology)
                  </code>{" "}
                  relationships extracted from engineering discussions, pull requests, and issue
                  threads. Connect Neo4j and a graph renderer (vis.js / React Flow) to display the
                  interactive subgraph here.
                </p>
                {activeCitations.length > 0 ? (
                  <div className="rounded-lg border border-slate-200 bg-white p-3">
                    <p className="mb-1.5 font-semibold text-slate-700">
                      Entity-Relationship Preview:
                    </p>
                    <ul className="space-y-1 font-mono text-[11px] text-slate-600">
                      {activeCitations.slice(0, 5).map((c) => (
                        <li key={c.id}>
                          ({c.author}) -[{c.timestamp.slice(0, 10)}]-&gt; ({c.id})
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : (
                  <p className="text-slate-500">
                    Submit a forensic query in the chat to preview linked entities and timestamps.
                  </p>
                )}
              </div>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}
