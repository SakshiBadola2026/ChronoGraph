import { useEffect, useRef, useState } from "react";
import AuditPanel from "./components/AuditPanel";
import ChatMessage from "./components/ChatMessage";
import EntityDirectory from "./components/EntityDirectory";
import EvidenceCard from "./components/EvidenceCard";
import GraphPreview from "./components/GraphPreview";
import LogsExplorer from "./components/LogsExplorer";
import TimelineHistogram, { getQuarterLabel } from "./components/TimelineHistogram";
import { askTemporalRag, fetchGraphSubgraph, loadChronoGraphData, searchChronology } from "./utils/searchRecords";

const WELCOME_MESSAGE = {
  id: "welcome",
  role: "assistant",
  content:
    "Welcome to ChronoGraph.\n\n" +
    "Ask any question about Python 3.13 & 3.14's runtime evolution (making the GIL optional via PEP 703, free-threaded execution, and the experimental PEP 744 JIT compiler) across Python Discourse discussions, GitHub PRs, and Issues.",
};

const SOURCE_FILTERS = [
  { id: "all", label: "All" },
  { id: "dev_discussion", label: "Python Forum" },
  { id: "github_pr", label: "GitHub PRs" },
  { id: "github_issue", label: "Issues" },
];

export default function App() {
  const [messages, setMessages] = useState([WELCOME_MESSAGE]);
  const [input, setInput] = useState("");
  const [isReady, setIsReady] = useState(false);

  const [stats, setStats] = useState(null);
  const [records, setRecords] = useState([]);
  const [triples, setTriples] = useState([]);
  const [apiHealth, setApiHealth] = useState({ neo4j_connected: false, backend: "snapshot" });
  const [auditData, setAuditData] = useState(null);
  const [graphNodes, setGraphNodes] = useState([]);
  const [graphBackend, setGraphBackend] = useState("snapshot");

  const [activeCitations, setActiveCitations] = useState([]);
  const [activeTriples, setActiveTriples] = useState([]);
  const [selectedCitationId, setSelectedCitationId] = useState(null);
  const [selectedQuarter, setSelectedQuarter] = useState(null);
  const [selectedEntity, setSelectedEntity] = useState(null);
  const [sourceFilter, setSourceFilter] = useState("all");
  const [rightTab, setRightTab] = useState("evidence");
  const chatBottomRef = useRef(null);

  useEffect(() => {
    chatBottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    loadChronoGraphData().then(async (loaded) => {
      setStats(loaded.stats);
      setRecords(loaded.records);
      setTriples(loaded.triples);
      if (loaded.apiHealth) {
        setApiHealth(loaded.apiHealth);
        setGraphBackend(loaded.apiHealth.backend || "snapshot");
      }
      if (loaded.auditData) {
        setAuditData(loaded.auditData);
      }
      const initialGraph = await fetchGraphSubgraph("", "");
      if (initialGraph?.nodes) setGraphNodes(initialGraph.nodes);
      setIsReady(true);
    });
  }, []);

  async function sendQuestion(questionText) {
    const trimmed = questionText.trim();
    if (!trimmed || !isReady) return;

    const userMsg = {
      id: `user_${Date.now()}`,
      role: "user",
      content: trimmed,
    };

    const historyPayload = messages
      .filter((m) => m.id !== "welcome")
      .slice(-6)
      .map((m) => ({ role: m.role, content: m.content }));

    const ragResult = await askTemporalRag(trimmed, historyPayload);
    const result = ragResult || searchChronology(records, triples, trimmed);
    if (ragResult?.backend) {
      setGraphBackend(ragResult.backend);
    }

    const assistantMsg = {
      id: `assistant_${Date.now()}`,
      role: "assistant",
      content: result.answer,
      citations: result.citations,
      triples: result.triples,
      cypherQuery: ragResult?.cypher_query || null,
      cypherParams: ragResult?.cypher_params || null,
      resolvedFromHistory: ragResult?.resolved_from_history || null,
    };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    setInput("");
    setActiveCitations(result.citations);
    setActiveTriples(result.triples);
    setSelectedCitationId(result.citations[0]?.id ?? null);
    setSelectedQuarter(null);
    setSelectedEntity(null);
    setSourceFilter("all");
    setRightTab("evidence");
  }

  function handleSelectCitation(id, msg) {
    setSelectedCitationId(id);
    if (msg?.citations) setActiveCitations(msg.citations);
    if (msg?.triples) setActiveTriples(msg.triples);
    setSourceFilter("all");
    setSelectedQuarter(null);
    setSelectedEntity(null);
    setRightTab("evidence");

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
    setSelectedQuarter(null);
    setSelectedEntity(null);
    setSourceFilter("all");
  }

  function handleSubmit(event) {
    event.preventDefault();
    sendQuestion(input);
  }

  const visibleCitations = activeCitations.filter((item) => {
    if (sourceFilter !== "all" && item.sourceType !== sourceFilter) return false;
    if (selectedQuarter && getQuarterLabel(item.timestamp) !== selectedQuarter) return false;
    if (selectedEntity) {
      const entityLower = selectedEntity.toLowerCase();
      const matchesEntity =
        item.author.toLowerCase().includes(entityLower) ||
        item.title.toLowerCase().includes(entityLower) ||
        item.linkedPeps.some((k) => k.toLowerCase() === entityLower) ||
        item.id.toLowerCase() === entityLower;
      if (!matchesEntity) return false;
    }
    return true;
  });

  const histogramItems = activeCitations.length > 0 ? activeCitations : records;

  return (
    <div className="app-shell">
      {/* Top Header */}
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <div className="brand-icon">
              <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2.2}
                  d="M7 17a3 3 0 100-6 3 3 0 000 6zm10-10a3 3 0 100-6 3 3 0 000 6zm0 12a3 3 0 100-6 3 3 0 000 6zM9.6 12.6l4.8-5.2M9.6 14.8l4.8 1.2"
                />
              </svg>
            </div>
            <div>
              <div className="brand-title-row">
                <h1 className="brand-title">ChronoGraph</h1>
                <span className="status-pill">
                  <span className="status-dot" />
                  {apiHealth.neo4j_connected ? "Neo4j Live" : "Indexed"}
                </span>
              </div>
              <p className="brand-subtitle">
                Temporal GraphRAG · Enterprise Engineering Forensics
              </p>
            </div>
          </div>

          {stats && (
            <div className="stats-bar">
              <span className="stat-pill stat-amber">{stats.devDiscussions} Forum Posts</span>
              <span className="stat-pill stat-violet">{stats.githubPrs} GitHub PRs</span>
              <span className="stat-pill stat-sky">{stats.githubIssues} Issues</span>
              {triples.length > 0 && (
                <span className="stat-pill stat-cyan">{triples.length} Triples</span>
              )}
            </div>
          )}
        </div>
      </header>

      {/* Main Split-Screen Forensics Console */}
      <main className="workspace">
        {/* LEFT COLUMN: Chat Console */}
        <section className="panel">
          <div className="panel-header">
            <span className="panel-label-group">
              <span className="panel-dot" />
              <span className="panel-label">Forensic Investigation Chat</span>
            </span>
            {messages.length > 1 && (
              <button type="button" onClick={handleClearChat} className="clear-btn">
                Clear chat
              </button>
            )}
          </div>

          <div className="chat-scroll">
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

          {stats && stats.sampleQuestions.length > 0 && (
            <div className="samples-bar">
              <p className="samples-title">Sample forensic prompts:</p>
              <div className="samples-list">
                {stats.sampleQuestions.map((q) => (
                  <button
                    key={q}
                    type="button"
                    disabled={!isReady}
                    onClick={() => sendQuestion(q)}
                    className="sample-btn"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          <form onSubmit={handleSubmit} className="chat-form">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={
                isReady
                  ? "Ask about PEP 703, GIL, Free-Threading, PEP 744 JIT..."
                  : "Loading engineering records..."
              }
              className="chat-input"
            />
            <button
              type="submit"
              disabled={!isReady || !input.trim()}
              className="send-btn"
            >
              <span>Ask</span>
              <svg fill="none" viewBox="0 0 24 24" stroke="currentColor">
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
        <section className="panel">
          <div className="tabs-bar">
            <div className="tab-group">
              <button
                type="button"
                onClick={() => setRightTab("evidence")}
                className={`tab-btn ${rightTab === "evidence" ? "tab-btn-active" : ""}`}
              >
                Timeline ({visibleCitations.length})
              </button>
              <button
                type="button"
                onClick={() => setRightTab("graph")}
                className={`tab-btn ${rightTab === "graph" ? "tab-btn-active" : ""}`}
              >
                Graph
              </button>
              <button
                type="button"
                onClick={() => setRightTab("entities")}
                className={`tab-btn ${rightTab === "entities" ? "tab-btn-active" : ""}`}
              >
                Entities
              </button>
              <button
                type="button"
                onClick={() => setRightTab("logs")}
                className={`tab-btn ${rightTab === "logs" ? "tab-btn-active" : ""}`}
              >
                Logs
              </button>
              <button
                type="button"
                onClick={() => setRightTab("audit")}
                className={`tab-btn ${rightTab === "audit" ? "tab-btn-active" : ""}`}
              >
                Audit
              </button>
            </div>
          </div>

          {rightTab === "evidence" && activeCitations.length > 0 && (
            <div className="filters-bar">
              {SOURCE_FILTERS.map((f) => (
                <button
                  key={f.id}
                  type="button"
                  onClick={() => setSourceFilter(f.id)}
                  className={`filter-btn ${sourceFilter === f.id ? "filter-btn-active" : ""}`}
                >
                  {f.label}
                </button>
              ))}
              {selectedEntity && (
                <button
                  type="button"
                  onClick={() => setSelectedEntity(null)}
                  className="active-chip"
                >
                  Node: {selectedEntity} ×
                </button>
              )}
            </div>
          )}

          <div className="panel-body">
            {rightTab === "evidence" ? (
              <>
                <TimelineHistogram
                  items={histogramItems}
                  selectedQuarter={selectedQuarter}
                  onSelectQuarter={setSelectedQuarter}
                  isQueryActive={activeCitations.length > 0}
                />

                {visibleCitations.length === 0 ? (
                  activeCitations.length === 0 ? (
                    <div className="hero-empty-card">
                      <span className="hero-empty-badge">Ready · Python 3.13 &amp; 3.14 Dataset</span>
                      <p className="empty-title">Trace Decisions Over Time</p>
                      <p className="empty-desc">
                        Explore Python Core Forum debates, PR code commits, and GitHub Issues sorted
                        oldest → newest with grounded knowledge graph links.
                      </p>
                      {stats && stats.sampleQuestions[0] && (
                        <button
                          type="button"
                          onClick={() => sendQuestion(stats.sampleQuestions[0])}
                          className="hero-empty-btn"
                        >
                          Explore PEP 703 Timeline →
                        </button>
                      )}
                    </div>
                  ) : (
                    <div className="empty-box">
                      <p className="empty-title">No records match the active filter</p>
                      <p className="empty-desc">
                        Clear the source or quarter filter above to view all matching evidence cards.
                      </p>
                    </div>
                  )
                ) : (
                  <div className="timeline-rail">
                    {visibleCitations.map((item) => (
                      <EvidenceCard
                        key={item.id}
                        item={item}
                        isSelected={selectedCitationId === item.id}
                        onSelect={() => setSelectedCitationId(item.id)}
                      />
                    ))}
                  </div>
                )}
              </>
            ) : rightTab === "graph" ? (
              <GraphPreview
                triples={activeTriples.length > 0 ? activeTriples : triples}
                citations={activeCitations}
                selectedEntity={selectedEntity}
                onSelectEntity={setSelectedEntity}
                graphBackend={graphBackend}
              />
            ) : rightTab === "entities" ? (
              <EntityDirectory
                graphNodes={graphNodes}
                graphEdges={triples}
                onSelectEntity={(name) => {
                  setSelectedEntity(name);
                  setRightTab("graph");
                }}
              />
            ) : rightTab === "logs" ? (
              <LogsExplorer records={records} />
            ) : (
              <AuditPanel audit={auditData} />
            )}
          </div>
        </section>
      </main>
    </div>
  );
}
