const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...options?.headers },
    ...options,
  });
  if (!res.ok) {
    const err = await res.text();
    throw new Error(err || `HTTP ${res.status}`);
  }
  return res.json();
}

// --- Chat ---
export function createChatStream(message: string, sessionId?: string, filters?: Record<string, string>) {
  const url = `${API_BASE}/chat/stream`;
  return fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, session_id: sessionId, filters }),
  });
}

export const createSession = (title?: string) =>
  apiFetch<{ session_id: string; title: string }>("/chat/sessions", {
    method: "POST",
    body: JSON.stringify({ title }),
  });

export const listSessions = () =>
  apiFetch<Array<{ session_id: string; title: string; updated_at: string }>>("/chat/sessions");

export const getMessages = (sessionId: string) =>
  apiFetch<Array<{ id: string; role: string; content: string; citations: Citation[]; created_at: string }>>(`/chat/sessions/${sessionId}/messages`);

// --- Knowledge ---
export const searchKnowledge = (q: string, source?: string, content_type?: string) => {
  const params = new URLSearchParams({ q });
  if (source) params.set("source", source);
  if (content_type) params.set("content_type", content_type);
  return apiFetch<{ query: string; results: KnowledgeHit[] }>(`/knowledge/search?${params}`);
};

export const listDocuments = (params?: { source?: string; content_type?: string; limit?: number; offset?: number }) => {
  const p = new URLSearchParams();
  if (params?.source) p.set("source", params.source);
  if (params?.content_type) p.set("content_type", params.content_type);
  if (params?.limit) p.set("limit", String(params.limit));
  if (params?.offset) p.set("offset", String(params.offset));
  return apiFetch<{ total: number; documents: Document[] }>(`/knowledge/documents?${p}`);
};

export const getDocument = (docId: string) =>
  apiFetch<Document & { body_text: string; chunks: Chunk[] }>(`/knowledge/documents/${encodeURIComponent(docId)}`);

export const getTierStats = () =>
  apiFetch<TierStats>("/knowledge/stats");

// --- Teach ---
export const generateTeachingMaterials = (topic: string, source?: string) =>
  apiFetch<TeachResult>("/teach/generate", {
    method: "POST",
    body: JSON.stringify({ topic, source }),
  });

// --- Memory ---
export const listDecisions = (limit?: number) =>
  apiFetch<Decision[]>(`/memory?limit=${limit || 20}`);

// --- Observability ---
export const getObservability = () =>
  apiFetch<ObservabilityData>("/observability");

// --- Admin: upload, connectors, seed ---
export const uploadFile = async (file: File): Promise<UploadResponse> => {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_BASE}/ingest/upload`, { method: "POST", body: form });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
};

export const triggerConnector = (connectorType: string, config: string) =>
  apiFetch<{ message: string; run_id: string }>("/ingest/connector", {
    method: "POST",
    body: JSON.stringify({ connector_type: connectorType, config }),
  });

export const seedData = () =>
  apiFetch<{ message: string }>("/ingest/seed", { method: "POST" });

// --- Connectors ---
export const getConnectorStatus = () =>
  apiFetch<ConnectorStatus[]>("/connectors/status");

// --- Types ---
export interface Citation {
  index: number;
  doc_id: string;
  chunk_id: string;
  title: string;
  source: string;
  source_url: string;
  citation_hint: string;
  score: number;
}

export interface KnowledgeHit {
  chunk_id: string;
  chunk_text: string;
  doc_id: string;
  title: string;
  source: string;
  source_url: string;
  content_type: string;
  section: string;
  page_number: number;
  citation_hint: string;
  score: number;
  retrieval_mode: string;
}

export interface Document {
  doc_id: string;
  title: string;
  source: string;
  source_url?: string;
  content_type: string;
  author?: string;
  updated_at: string;
  tags?: Record<string, unknown>;
  processing_version: number;
  chunks?: Chunk[];
  structured_artifacts?: Record<string, unknown>;
  raw_refs?: string[];
}

export interface Chunk {
  chunk_id: string;
  chunk_index: number;
  chunk_text: string;
  section?: string;
  page_number?: number;
}

export interface TierStats {
  bronze: { raw_objects: number };
  silver: { documents: number };
  gold: { indexed_chunks: number };
  by_source: Record<string, number>;
}

export interface TeachResult {
  topic: string;
  summary: string;
  quiz: QuizQuestion[];
  flashcards: Flashcard[];
  citations: Citation[];
}

export interface QuizQuestion {
  question: string;
  options: string[];
  answer: string;
  explanation: string;
}

export interface Flashcard {
  front: string;
  back: string;
}

export interface DecisionMemory {
  id: string;
  session_id: string;
  user_question: string;
  final_answer: string;
  retrieved_sources: Array<{ title: string; url: string }>;
  critique_notes?: string;
  created_at: string;
}

// Alias used by memory page
export interface Decision {
  decision_id: string;
  question: string;
  answer: string;
  evidence_ids: string[];
  critique_notes?: string;
  outcome_notes?: string;
  citations: Array<{ title: string; source: string; source_url?: string }>;
  created_at: string;
}

export interface UploadResponse {
  raw_id: string;
  doc_id: string;
  status: string;
  message?: string;
  checksum?: string;
  content_type?: string;
}

export interface ObservabilityData {
  tiers: { bronze_raw_objects: number; silver_documents: number; gold_indexed_chunks: number };
  decision_memory: { total_decisions: number };
  errors_last_24h: number;
  connector_health: ConnectorStatus[];
  by_content_type: Record<string, number>;
  recent_events: Array<{ event_type: string; source: string; message: string; created_at: string }>;
  llm_providers?: Array<{ provider: string; model: string; configured: boolean; litellm_model: string }>;
  embedding_providers?: Array<{ provider: string; model: string; configured: boolean }>;
}

export interface ConnectorStatus {
  connector_type: string;
  scope: string;
  status: string;
  last_sync_at?: string;
  items_synced: number;
  has_error: boolean;
  last_error?: string;
}
