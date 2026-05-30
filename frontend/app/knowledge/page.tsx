"use client";
import { useState, useEffect, useCallback } from "react";
import {
  Search, FileText, Table2, MessageSquare, FileCheck,
  Globe, Loader2, X, ExternalLink, ChevronRight, Filter
} from "lucide-react";
import { searchKnowledge, listDocuments, getTierStats, getDocument, type Document, type KnowledgeHit, type TierStats } from "@/lib/api";
import clsx from "clsx";

const CT_META: Record<string, { icon: React.ReactNode; color: string; label: string }> = {
  pdf:             { icon: <FileText size={13} />,    color: "text-red-400",    label: "PDF" },
  spreadsheet:     { icon: <Table2 size={13} />,      color: "text-green-400",  label: "Spreadsheet" },
  chat_thread:     { icon: <MessageSquare size={13} />, color: "text-purple-400", label: "Chat" },
  transcript:      { icon: <FileCheck size={13} />,   color: "text-blue-400",   label: "Transcript" },
  confluence_page: { icon: <FileCheck size={13} />,   color: "text-teal-400",   label: "Confluence" },
  web_page:        { icon: <Globe size={13} />,        color: "text-cyan-400",   label: "Web" },
};

const SOURCE_BADGE: Record<string, string> = {
  upload:     "bg-blue-500/15 text-blue-300 border-blue-500/25",
  jira:       "bg-orange-500/15 text-orange-300 border-orange-500/25",
  confluence: "bg-teal-500/15 text-teal-300 border-teal-500/25",
  teams:      "bg-violet-500/15 text-violet-300 border-violet-500/25",
};

function DocDrawer({ doc, onClose }: { doc: Document & { body_text?: string; chunks?: Array<{ chunk_id: string; chunk_index: number; chunk_text: string; section?: string; page_number?: number }> }; onClose: () => void }) {
  const ct = CT_META[doc.content_type] || { icon: <FileText size={13} />, color: "text-slate-400", label: doc.content_type };
  return (
    <div className="w-80 flex-shrink-0 flex flex-col border-l border-white/[0.06] bg-black/30 animate-fade-in">
      <div className="flex items-center justify-between px-4 py-3 border-b border-white/[0.06]">
        <span className="text-xs font-semibold text-slate-300 truncate flex-1 mr-2">{doc.title}</span>
        <button onClick={onClose} className="text-slate-500 hover:text-slate-300 shrink-0"><X size={13} /></button>
      </div>
      <div className="flex-1 overflow-y-auto scrollbar-thin p-4 space-y-4">
        <div className="flex flex-wrap gap-1.5">
          <span className={`inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded-full border ${ct.color} bg-white/[0.04] border-white/10`}>
            {ct.icon} {ct.label}
          </span>
          <span className={`text-[10px] px-2 py-0.5 rounded-full border ${SOURCE_BADGE[doc.source] || "bg-slate-500/15 text-slate-300 border-slate-500/25"}`}>
            {doc.source}
          </span>
          {doc.processing_version > 1 && (
            <span className="text-[10px] px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">v{doc.processing_version}</span>
          )}
        </div>
        {doc.author && <div className="text-xs text-slate-500"><span className="text-slate-400">Author:</span> {doc.author}</div>}
        {doc.updated_at && <div className="text-xs text-slate-500"><span className="text-slate-400">Updated:</span> {new Date(doc.updated_at).toLocaleDateString()}</div>}
        {doc.source_url && (
          <a href={doc.source_url} target="_blank" rel="noopener noreferrer"
            className="flex items-center gap-1.5 text-xs text-indigo-400 hover:text-indigo-300 transition-colors">
            <ExternalLink size={11} /> View source
          </a>
        )}
        {doc.body_text && (
          <div>
            <div className="text-[10px] text-slate-600 uppercase tracking-wider mb-1.5">Preview</div>
            <div className="text-xs text-slate-400 leading-relaxed line-clamp-10 bg-white/[0.02] rounded-lg p-3 border border-white/[0.04]">
              {doc.body_text.slice(0, 600)}
            </div>
          </div>
        )}
        {doc.chunks && doc.chunks.length > 0 && (
          <div>
            <div className="text-[10px] text-slate-600 uppercase tracking-wider mb-1.5">{doc.chunks.length} Chunks</div>
            <div className="space-y-1.5">
              {doc.chunks.slice(0, 5).map(c => (
                <div key={c.chunk_id} className="text-[11px] text-slate-500 bg-white/[0.02] rounded-lg p-2 border border-white/[0.04]">
                  {c.page_number && <span className="text-indigo-500/70 mr-1">p.{c.page_number}</span>}
                  {c.section && <span className="text-slate-600 mr-1">{c.section.slice(0, 30)}</span>}
                  <span className="line-clamp-2">{c.chunk_text.slice(0, 120)}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default function KnowledgePage() {
  const [query, setQuery] = useState("");
  const [searchResults, setSearchResults] = useState<KnowledgeHit[]>([]);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [stats, setStats] = useState<TierStats | null>(null);
  const [loading, setLoading] = useState(false);
  const [sourceFilter, setSourceFilter] = useState("");
  const [ctFilter, setCtFilter] = useState("");
  const [tab, setTab] = useState<"browse" | "search">("browse");
  const [preview, setPreview] = useState<(Document & { body_text?: string; chunks?: unknown[] }) | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);

  useEffect(() => {
    getTierStats().then(setStats).catch(() => {});
    listDocuments({ limit: 200 }).then(r => setDocuments(r.documents)).catch(() => {});
  }, []);

  const doSearch = useCallback(async () => {
    if (!query.trim()) return;
    setLoading(true);
    try {
      const r = await searchKnowledge(query, sourceFilter || undefined, ctFilter || undefined);
      setSearchResults(r.results);
      setTab("search");
    } finally { setLoading(false); }
  }, [query, sourceFilter, ctFilter]);

  const openPreview = useCallback(async (docId: string) => {
    setPreviewLoading(true);
    try {
      const d = await getDocument(docId);
      setPreview(d as Document & { body_text?: string; chunks?: unknown[] });
    } finally { setPreviewLoading(false); }
  }, []);

  const filteredDocs = documents.filter(d => {
    if (sourceFilter && d.source !== sourceFilter) return false;
    if (ctFilter && d.content_type !== ctFilter) return false;
    if (query && tab === "browse") return d.title.toLowerCase().includes(query.toLowerCase());
    return true;
  });

  return (
    <div className="flex h-full">
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-6 py-4 border-b border-white/[0.06]" style={{ background: "rgba(0,0,0,0.2)" }}>
          <div className="flex items-center justify-between mb-3">
            <h1 className="text-base font-semibold text-white">Knowledge Explorer</h1>
            {stats && (
              <div className="flex items-center gap-4 text-xs">
                <span className="badge-bronze px-2 py-0.5 rounded-full text-[10px] font-medium">{stats.bronze.raw_objects} Bronze</span>
                <span className="badge-silver px-2 py-0.5 rounded-full text-[10px] font-medium">{stats.silver.documents} Silver</span>
                <span className="badge-gold px-2 py-0.5 rounded-full text-[10px] font-medium">{stats.gold.indexed_chunks} Gold chunks</span>
              </div>
            )}
          </div>
          <div className="flex gap-2">
            <div className="relative flex-1">
              <Search size={13} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
              <input value={query} onChange={e => setQuery(e.target.value)}
                onKeyDown={e => e.key === "Enter" && doSearch()}
                placeholder="Semantic search across all knowledge..."
                className="w-full glass rounded-xl pl-9 pr-4 py-2 text-sm text-slate-100 placeholder-slate-600 outline-none focus:border-indigo-500/50 transition-colors" />
            </div>
            <div className="flex items-center gap-1.5">
              <Filter size={12} className="text-slate-600" />
              <select value={sourceFilter} onChange={e => setSourceFilter(e.target.value)}
                className="glass rounded-xl px-3 py-2 text-xs text-slate-300 outline-none">
                <option value="">All sources</option>
                <option value="upload">Upload</option>
                <option value="jira">Jira</option>
                <option value="confluence">Confluence</option>
                <option value="teams">Teams</option>
              </select>
              <select value={ctFilter} onChange={e => setCtFilter(e.target.value)}
                className="glass rounded-xl px-3 py-2 text-xs text-slate-300 outline-none">
                <option value="">All types</option>
                <option value="pdf">PDF</option>
                <option value="spreadsheet">Spreadsheet</option>
                <option value="transcript">Transcript</option>
                <option value="chat_thread">Chat</option>
              </select>
            </div>
            <button onClick={doSearch} disabled={loading || !query.trim()}
              className="px-4 py-2 rounded-xl gradient-brand text-white text-xs font-medium disabled:opacity-40 transition-opacity flex items-center gap-1.5">
              {loading && <Loader2 size={12} className="animate-spin" />}
              Search
            </button>
          </div>
        </div>

        {/* Tabs */}
        <div className="flex border-b border-white/[0.06] px-6">
          {(["browse", "search"] as const).map(t => (
            <button key={t} onClick={() => setTab(t)}
              className={clsx("py-2.5 px-4 text-xs capitalize transition-colors border-b-2 -mb-px",
                tab === t ? "border-indigo-500 text-indigo-300" : "border-transparent text-slate-500 hover:text-slate-300")}>
              {t}
              {t === "browse" && ` (${filteredDocs.length})`}
              {t === "search" && searchResults.length > 0 && ` (${searchResults.length})`}
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto scrollbar-thin p-6">
          {tab === "browse" && (
            <div className="grid grid-cols-2 xl:grid-cols-3 gap-3">
              {filteredDocs.map(doc => {
                const ct = CT_META[doc.content_type] || { icon: <FileText size={13} />, color: "text-slate-400", label: doc.content_type };
                return (
                  <button key={doc.doc_id} onClick={() => openPreview(doc.doc_id)}
                    className="glass glass-hover rounded-xl p-4 text-left group animate-fade-in-up">
                    <div className="flex items-start gap-3">
                      <div className={`w-8 h-8 rounded-lg bg-white/[0.04] flex items-center justify-center shrink-0 ${ct.color}`}>
                        {ct.icon}
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="text-xs font-medium text-slate-200 truncate group-hover:text-indigo-300 transition-colors">{doc.title}</div>
                        <div className="flex items-center gap-1.5 mt-1.5 flex-wrap">
                          <span className={`text-[9px] px-1.5 py-0.5 rounded-full border ${SOURCE_BADGE[doc.source] || "bg-slate-500/15 text-slate-400 border-slate-500/25"}`}>{doc.source}</span>
                          <span className="text-[9px] text-slate-600">{doc.updated_at ? new Date(doc.updated_at).toLocaleDateString() : ""}</span>
                        </div>
                      </div>
                      <ChevronRight size={11} className="text-slate-600 group-hover:text-indigo-400 transition-colors shrink-0 mt-0.5" />
                    </div>
                  </button>
                );
              })}
            </div>
          )}

          {tab === "search" && (
            <div className="space-y-3">
              {searchResults.map((hit, i) => (
                <div key={hit.chunk_id} className="glass rounded-xl p-4 animate-fade-in-up">
                  <div className="flex items-center gap-2 mb-2">
                    <span className="text-xs font-bold text-indigo-400">[{i+1}]</span>
                    <span className="text-sm font-medium text-slate-200 truncate flex-1">{hit.title}</span>
                    <span className={`text-[10px] px-1.5 py-0.5 rounded-full ${
                      hit.retrieval_mode === "hybrid" ? "bg-indigo-500/15 text-indigo-300" :
                      hit.retrieval_mode === "vector" ? "bg-blue-500/15 text-blue-300" : "bg-amber-500/15 text-amber-300"
                    }`}>{hit.retrieval_mode}</span>
                    <span className="text-[10px] text-slate-600 shrink-0">{(hit.score * 100).toFixed(0)}%</span>
                  </div>
                  {hit.citation_hint && <div className="text-[10px] text-slate-600 mb-2">{hit.citation_hint}</div>}
                  <p className="text-xs text-slate-400 leading-relaxed line-clamp-3">{hit.chunk_text}</p>
                </div>
              ))}
              {searchResults.length === 0 && !loading && query && (
                <div className="text-center py-12 text-slate-600 text-sm">No results for "{query}"</div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Preview drawer */}
      {previewLoading && (
        <div className="w-80 flex-shrink-0 border-l border-white/[0.06] flex items-center justify-center">
          <Loader2 size={20} className="animate-spin text-indigo-400" />
        </div>
      )}
      {preview && !previewLoading && (
        <DocDrawer doc={preview as Document & { body_text?: string; chunks?: Array<{ chunk_id: string; chunk_index: number; chunk_text: string; section?: string; page_number?: number }> }} onClose={() => setPreview(null)} />
      )}
    </div>
  );
}
