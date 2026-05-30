"use client";
import { useState, useRef, useEffect, useCallback } from "react";
import { Send, Plus, Loader2, ChevronDown, ChevronUp, ExternalLink, Sparkles, GitBranch, X } from "lucide-react";
import ReactMarkdown from "react-markdown";
import { createChatStream, createSession, getMessages, listSessions, type Citation } from "@/lib/api";
import clsx from "clsx";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  debateTrail?: Array<{ agent: string; content: string }>;
  streaming?: boolean;
}
interface Session { session_id: string; title: string; updated_at: string; }

const AGENT_COLORS: Record<string, string> = {
  Orchestrator:       "border-indigo-500/60 bg-indigo-500/10 text-indigo-300",
  RetrievalSpecialist:"border-blue-500/60 bg-blue-500/10 text-blue-300",
  Analyst:            "border-emerald-500/60 bg-emerald-500/10 text-emerald-300",
  RedTeam:            "border-red-500/60 bg-red-500/10 text-red-300",
  FinalWriter:        "border-amber-500/60 bg-amber-500/10 text-amber-300",
};

const SOURCE_COLORS: Record<string, string> = {
  upload:     "bg-blue-500/10 text-blue-300 border-blue-500/25",
  jira:       "bg-orange-500/10 text-orange-300 border-orange-500/25",
  confluence: "bg-teal-500/10 text-teal-300 border-teal-500/25",
  teams:      "bg-violet-500/10 text-violet-300 border-violet-500/25",
};

function SourcePanel({ citations, onClose }: { citations: Citation[]; onClose: () => void }) {
  const [openIdx, setOpenIdx] = useState<number | null>(null);
  if (!citations.length) return null;
  return (
    <div className="w-72 flex-shrink-0 flex flex-col border-l border-white/[0.06] bg-black/20">
      <div className="flex items-center justify-between px-4 py-3 border-b border-white/[0.06]">
        <span className="text-xs font-semibold text-slate-300">Sources ({citations.length})</span>
        <button onClick={onClose} className="text-slate-500 hover:text-slate-300 transition-colors"><X size={13} /></button>
      </div>
      <div className="flex-1 overflow-y-auto scrollbar-thin p-3 space-y-2">
        {citations.map((c, i) => {
          const colorClass = SOURCE_COLORS[c.source] || "bg-slate-500/10 text-slate-300 border-slate-500/25";
          return (
            <div key={c.chunk_id} className={`rounded-xl border overflow-hidden ${colorClass}`}>
              <div className="flex items-center gap-2 px-3 py-2 cursor-pointer select-none"
                onClick={() => setOpenIdx(openIdx === i ? null : i)}>
                <span className="font-bold text-xs opacity-60">[{c.index}]</span>
                <span className="flex-1 text-xs font-medium truncate">{c.title}</span>
                {c.source_url && (
                  <a href={c.source_url} target="_blank" rel="noopener noreferrer"
                    onClick={e => e.stopPropagation()} className="opacity-50 hover:opacity-100">
                    <ExternalLink size={10} />
                  </a>
                )}
                {openIdx === i ? <ChevronUp size={10} /> : <ChevronDown size={10} />}
              </div>
              {openIdx === i && (
                <div className="px-3 pb-3 text-[11px] opacity-70 leading-relaxed border-t border-current/10 pt-2">
                  {c.citation_hint && <div className="text-[10px] opacity-60 mb-1">{c.citation_hint}</div>}
                  <div className="line-clamp-6">{c.title}</div>
                  {c.score > 0 && <div className="text-[10px] opacity-50 mt-1">Score: {(c.score * 100).toFixed(0)}%</div>}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function DebateDrawer({ steps }: { steps: Array<{ agent: string; content: string }> }) {
  const [open, setOpen] = useState(false);
  if (!steps?.length) return null;
  return (
    <div className="mt-2 rounded-xl overflow-hidden border border-white/[0.06] bg-black/20">
      <button className="w-full flex items-center gap-2 px-3 py-2 text-[11px] text-slate-500 hover:text-slate-300 transition-colors"
        onClick={() => setOpen(v => !v)}>
        <GitBranch size={11} />
        <span>Agent debate ({steps.length} steps)</span>
        <span className="ml-auto">{open ? <ChevronUp size={11} /> : <ChevronDown size={11} />}</span>
      </button>
      {open && (
        <div className="px-3 pb-3 space-y-2 border-t border-white/[0.04] pt-2">
          {steps.map((s, i) => {
            const style = AGENT_COLORS[s.agent] || "border-slate-500/60 bg-slate-500/10 text-slate-300";
            return (
              <div key={i} className={`text-[11px] rounded-lg border px-2.5 py-2 ${style}`}>
                <div className="font-semibold mb-0.5">{s.agent}</div>
                <div className="opacity-70 leading-relaxed line-clamp-3">{s.content}</div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

const STARTERS = [
  "What are the key SFDR disclosure requirements?",
  "Explain MiFID II product governance rules",
  "What is FATCA and how does it affect SIX?",
  "Summarize the EET template structure",
];

export default function ChatPage() {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [activeSession, setActiveSession] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [showSources, setShowSources] = useState(false);
  const [activeCitations, setActiveCitations] = useState<Citation[]>([]);
  const bottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => { listSessions().then(setSessions).catch(() => {}); }, []);
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);

  const loadSession = useCallback(async (sid: string) => {
    setActiveSession(sid);
    const msgs = await getMessages(sid);
    setMessages(msgs.map(m => ({ id: m.id, role: m.role as "user"|"assistant", content: m.content, citations: m.citations })));
    setShowSources(false);
  }, []);

  const newSession = useCallback(async (firstMsg?: string) => {
    const s = await createSession(firstMsg?.slice(0, 50) || "New Chat");
    setSessions(p => [s as Session, ...p]);
    setActiveSession(s.session_id);
    setMessages([]);
    return s.session_id;
  }, []);

  const send = useCallback(async (text?: string) => {
    const content = (text || input).trim();
    if (!content || loading) return;
    let sid = activeSession;
    if (!sid) sid = await newSession(content);
    setInput("");
    setLoading(true);

    const uid = Date.now().toString();
    const aid = (Date.now() + 1).toString();
    setMessages(p => [...p, { id: uid, role: "user", content }, { id: aid, role: "assistant", content: "", streaming: true }]);

    try {
      const res = await createChatStream(content, sid);
      const reader = res.body!.getReader();
      const dec = new TextDecoder();
      let trail: Array<{ agent: string; content: string }> = [];

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        const text2 = dec.decode(value);
        for (const line of text2.split("\n")) {
          if (!line.startsWith("data: ")) continue;
          try {
            const ev = JSON.parse(line.slice(6));
            if (ev.type === "debate_step") {
              trail = [...trail, { agent: ev.agent, content: ev.content }];
              setMessages(p => p.map(m => m.id === aid ? { ...m, debateTrail: trail } : m));
            } else if (ev.type === "token") {
              setMessages(p => p.map(m => m.id === aid ? { ...m, content: m.content + ev.content } : m));
            } else if (ev.type === "done") {
              setMessages(p => p.map(m => m.id === aid ? { ...m, citations: ev.citations, streaming: false } : m));
              if (ev.citations?.length) {
                setActiveCitations(ev.citations);
                setShowSources(true);
              }
            }
          } catch { /* skip */ }
        }
      }
    } catch (err) {
      setMessages(p => p.map(m => m.id === aid ? { ...m, content: "Error: " + String(err), streaming: false } : m));
    } finally {
      setLoading(false);
      textareaRef.current?.focus();
    }
  }, [input, loading, activeSession, newSession]);

  return (
    <div className="flex h-full">
      {/* Session sidebar */}
      <div className="w-52 flex-shrink-0 flex flex-col border-r border-white/[0.06]" style={{ background: "rgba(0,0,0,0.3)" }}>
        <div className="p-3 border-b border-white/[0.06]">
          <button onClick={() => newSession()} className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-xl bg-indigo-600/80 hover:bg-indigo-600 text-white text-xs font-medium transition-colors">
            <Plus size={13} /> New Chat
          </button>
        </div>
        <div className="flex-1 overflow-y-auto scrollbar-thin p-2 space-y-0.5">
          {sessions.map(s => (
            <button key={s.session_id} onClick={() => loadSession(s.session_id)}
              className={clsx("w-full text-left px-3 py-2 rounded-lg text-[11px] truncate transition-colors",
                s.session_id === activeSession ? "bg-indigo-600/20 text-indigo-200" : "text-slate-500 hover:bg-white/[0.04] hover:text-slate-300")}>
              {s.title}
            </button>
          ))}
        </div>
      </div>

      {/* Main */}
      <div className="flex-1 flex flex-col min-w-0">
        <div className="flex flex-1 min-h-0">
          {/* Messages */}
          <div className="flex-1 flex flex-col min-w-0">
            <div className="flex-1 overflow-y-auto scrollbar-thin px-6 py-5 space-y-5">
              {messages.length === 0 && (
                <div className="flex flex-col items-center justify-center h-full text-center animate-fade-in-up">
                  <div className="w-14 h-14 rounded-2xl gradient-brand flex items-center justify-center mb-4 animate-float">
                    <Sparkles size={22} className="text-white" />
                  </div>
                  <h2 className="text-xl font-semibold text-white mb-2">Ask the Intelligence Brain</h2>
                  <p className="text-sm text-slate-500 max-w-sm mb-8">Ask anything about SIX regulations, products, or company knowledge. Every answer is grounded in real documents.</p>
                  <div className="grid grid-cols-2 gap-2 w-full max-w-md">
                    {STARTERS.map(s => (
                      <button key={s} onClick={() => send(s)}
                        className="glass glass-hover text-left px-3 py-2.5 rounded-xl text-xs text-slate-400 hover:text-slate-200 transition-colors">
                        {s}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {messages.map(msg => (
                <div key={msg.id} className={clsx("flex gap-3 max-w-3xl animate-fade-in-up", msg.role === "user" ? "ml-auto flex-row-reverse" : "")}>
                  {msg.role === "assistant" && (
                    <div className="w-7 h-7 rounded-xl gradient-brand flex items-center justify-center shrink-0 mt-0.5">
                      <Sparkles size={12} className="text-white" />
                    </div>
                  )}
                  <div className="flex-1 min-w-0">
                    <div className={clsx("rounded-2xl px-4 py-3 text-sm leading-relaxed",
                      msg.role === "user"
                        ? "bg-indigo-600/30 border border-indigo-500/30 text-slate-100 rounded-tr-sm"
                        : "glass text-slate-200 rounded-tl-sm")}>
                      {msg.role === "assistant" ? (
                        <div className="prose-chat">
                          <ReactMarkdown>{msg.content}</ReactMarkdown>
                          {msg.streaming && <span className="cursor-blink" />}
                        </div>
                      ) : msg.content}
                    </div>

                    {msg.citations && msg.citations.length > 0 && (
                      <button
                        onClick={() => { setActiveCitations(msg.citations!); setShowSources(true); }}
                        className="mt-1.5 flex items-center gap-1.5 text-[11px] text-indigo-400 hover:text-indigo-300 transition-colors">
                        <ExternalLink size={10} /> {msg.citations.length} sources
                      </button>
                    )}
                    {msg.debateTrail && <DebateDrawer steps={msg.debateTrail} />}
                  </div>
                </div>
              ))}
              <div ref={bottomRef} />
            </div>

            {/* Input */}
            <div className="px-6 pb-5 pt-3 border-t border-white/[0.04]">
              <div className="glass rounded-2xl overflow-hidden flex items-end gap-2 px-4 py-3 focus-within:border-indigo-500/40 transition-colors">
                <textarea ref={textareaRef} value={input} onChange={e => setInput(e.target.value)}
                  onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
                  placeholder="Ask about regulations, products, past decisions..."
                  className="flex-1 bg-transparent text-sm text-slate-100 placeholder-slate-600 resize-none outline-none max-h-32 leading-relaxed"
                  rows={1}
                  onInput={e => { const t = e.currentTarget; t.style.height = "auto"; t.style.height = t.scrollHeight + "px"; }} />
                <button onClick={() => send()} disabled={loading || !input.trim()}
                  className="w-8 h-8 rounded-xl gradient-brand flex items-center justify-center disabled:opacity-30 transition-opacity shrink-0 mb-0.5">
                  {loading ? <Loader2 size={14} className="animate-spin text-white" /> : <Send size={14} className="text-white" />}
                </button>
              </div>
              <p className="text-[10px] text-slate-700 text-center mt-2">Powered by Bronze/Silver/Gold retrieval + agent debate loop</p>
            </div>
          </div>

          {/* Source panel */}
          {showSources && <SourcePanel citations={activeCitations} onClose={() => setShowSources(false)} />}
        </div>
      </div>
    </div>
  );
}
