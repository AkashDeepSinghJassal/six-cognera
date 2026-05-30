"use client";
import { useState, useEffect } from "react";
import { Brain, ChevronDown, ChevronUp, ExternalLink, Search, AlertTriangle, Loader2 } from "lucide-react";
import { listDecisions, type Decision } from "@/lib/api";
import clsx from "clsx";

function formatDate(iso: string) {
  const d = new Date(iso);
  return d.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

function EvidenceBadge({ count }: { count: number }) {
  return (
    <span className="inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded-full bg-blue-500/15 text-blue-300 border border-blue-500/20">
      {count} sources
    </span>
  );
}

function DecisionCard({ d }: { d: Decision }) {
  const [open, setOpen] = useState(false);
  return (
    <div className={clsx("glass rounded-2xl overflow-hidden transition-all", open && "border-indigo-500/30")}>
      <button className="w-full text-left px-5 py-4 flex items-start gap-4" onClick={() => setOpen(v => !v)}>
        <div className="w-8 h-8 rounded-xl bg-indigo-500/15 flex items-center justify-center shrink-0 mt-0.5">
          <Brain size={14} className="text-indigo-400" />
        </div>
        <div className="flex-1 min-w-0">
          <div className="text-sm font-medium text-slate-100 mb-1 leading-snug">{d.question}</div>
          <div className="flex items-center gap-2 text-[10px] text-slate-600">
            <span>{formatDate(d.created_at)}</span>
            {d.evidence_ids?.length > 0 && <EvidenceBadge count={d.evidence_ids.length} />}
            {d.critique_notes && (
              <span className="inline-flex items-center gap-0.5 text-amber-500/80">
                <AlertTriangle size={9} /> has critique
              </span>
            )}
          </div>
        </div>
        {open ? <ChevronUp size={13} className="text-slate-600 shrink-0 mt-1" /> : <ChevronDown size={13} className="text-slate-600 shrink-0 mt-1" />}
      </button>

      {open && (
        <div className="px-5 pb-5 space-y-4 border-t border-white/[0.04] pt-4 animate-fade-in">
          {/* Answer */}
          <div>
            <div className="text-[10px] text-slate-600 uppercase tracking-wider mb-2">Answer</div>
            <div className="text-xs text-slate-300 leading-relaxed bg-white/[0.02] rounded-xl p-3 border border-white/[0.04]">
              {d.answer}
            </div>
          </div>

          {/* Evidence */}
          {d.evidence_ids?.length > 0 && (
            <div>
              <div className="text-[10px] text-slate-600 uppercase tracking-wider mb-2">Evidence chain</div>
              <div className="flex flex-wrap gap-1.5">
                {d.evidence_ids.map((id: string) => (
                  <span key={id} className="text-[10px] px-2.5 py-1 rounded-lg bg-blue-500/10 text-blue-300 border border-blue-500/15 font-mono">
                    {id.split(":").slice(-1)[0]?.slice(0, 12) || id.slice(0, 12)}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Critique */}
          {d.critique_notes && (
            <div>
              <div className="text-[10px] text-slate-600 uppercase tracking-wider mb-2 flex items-center gap-1">
                <AlertTriangle size={9} className="text-amber-500" /> Red-team critique
              </div>
              <div className="text-xs text-amber-300/80 leading-relaxed bg-amber-500/5 rounded-xl p-3 border border-amber-500/15">
                {d.critique_notes}
              </div>
            </div>
          )}

          {/* Outcome */}
          {d.outcome_notes && (
            <div>
              <div className="text-[10px] text-slate-600 uppercase tracking-wider mb-2">Outcome / follow-up</div>
              <div className="text-xs text-slate-400 leading-relaxed">{d.outcome_notes}</div>
            </div>
          )}

          {/* Citation hints */}
          {d.citations?.length > 0 && (
            <div>
              <div className="text-[10px] text-slate-600 uppercase tracking-wider mb-2">Source documents</div>
              <div className="space-y-1">
                {d.citations.map((c: { title: string; source_url?: string; source: string }, i: number) => (
                  <div key={i} className="flex items-center gap-2 text-[11px] text-slate-400">
                    <span className="text-indigo-500/60">[{i+1}]</span>
                    <span className="flex-1 truncate">{c.title}</span>
                    {c.source_url && (
                      <a href={c.source_url} target="_blank" rel="noopener noreferrer" className="text-slate-600 hover:text-indigo-400 transition-colors">
                        <ExternalLink size={10} />
                      </a>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function MemoryPage() {
  const [decisions, setDecisions] = useState<Decision[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState("");

  useEffect(() => {
    listDecisions(200)
      .then(setDecisions)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const filtered = decisions.filter(d =>
    !filter || d.question.toLowerCase().includes(filter.toLowerCase()) || d.answer.toLowerCase().includes(filter.toLowerCase())
  );

  return (
    <div className="h-full overflow-y-auto scrollbar-thin">
      <div className="px-6 py-4 border-b border-white/[0.06] sticky top-0 z-10 flex items-center gap-3"
        style={{ background: "rgba(3,7,18,0.95)", backdropFilter: "blur(12px)" }}>
        <Brain size={16} className="text-indigo-400 shrink-0" />
        <h1 className="text-base font-semibold text-white">Decision Memory</h1>
        <div className="flex-1" />
        <div className="relative">
          <Search size={12} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
          <input value={filter} onChange={e => setFilter(e.target.value)}
            placeholder="Filter decisions..."
            className="glass rounded-xl pl-8 pr-3 py-1.5 text-xs text-slate-200 placeholder-slate-600 outline-none w-52" />
        </div>
        <span className="text-xs text-slate-600">{filtered.length} decisions</span>
      </div>

      <div className="p-6">
        {loading && (
          <div className="flex items-center justify-center py-20">
            <Loader2 size={20} className="animate-spin text-indigo-400" />
          </div>
        )}

        {!loading && filtered.length === 0 && (
          <div className="text-center py-20">
            <div className="w-12 h-12 rounded-2xl bg-indigo-500/10 flex items-center justify-center mx-auto mb-4">
              <Brain size={20} className="text-indigo-400/50" />
            </div>
            <p className="text-sm text-slate-600">
              {filter ? `No decisions matching "${filter}"` : "No decisions stored yet. Start asking questions in the Chat."}
            </p>
          </div>
        )}

        {!loading && filtered.length > 0 && (
          <div className="space-y-2 max-w-3xl">
            {/* Timeline line */}
            <div className="relative">
              <div className="absolute left-9 top-4 bottom-4 w-px bg-gradient-to-b from-indigo-500/30 via-indigo-500/10 to-transparent pointer-events-none" />
              <div className="space-y-2">
                {filtered.map(d => <DecisionCard key={d.decision_id} d={d} />)}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
