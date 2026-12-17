// Shared TypeScript shapes used by both the frontend page and the /api/chat backend.

export type SourceType = "dev_discussion" | "github_pr" | "jira_ticket";

export interface EvidenceItem {
  id: string; // e.g. "KAFKA-13916", "pr_12181", or "devmail_..."
  sourceType: SourceType;
  author: string;
  timestamp: string; // ISO date string like "2022-07-06T08:44:30Z"
  title: string;
  snippet: string; // Short readable excerpt from the message, PR, or Jira issue
  url: string;
  linkedJira: string[];
  linkedKips: string[];
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: EvidenceItem[];
}

export interface DataStats {
  project: string;
  devDiscussions: number;
  githubPrs: number;
  jiraTickets: number;
  totalRecords: number;
  sampleQuestions: string[];
}
