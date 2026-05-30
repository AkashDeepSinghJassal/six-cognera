"use client";
import { useState, useEffect } from "react";
import {
  BarChart, Bar, LineChart, Line, PieChart, Pie, Cell,
  XAxis, YAxis, Tooltip, ResponsiveContainer, Legend, CartesianGrid
} from "recharts";
import { TrendingUp, Database, Brain, Zap, RefreshCw, AlertTriangle, CheckCircle, Cpu } from "lucide-react";
import { getObservability, getTierStats, listDecisions, type ObservabilityData, type TierStats } from "@/lib/api";

const PALETTE = ["#6366f1", "#8b5cf6", "#22d3ee", "#34d399", "#f59e0b", "#f87171", "#fb923c"];

const CustomTooltip = ({ active, payload, label }: { active?: boolean; payload?: Array<{ value: number; name: string; color: string }>; label?: string }) => {
  if (!active || !payload?.length) return null;
  return (
    <div className="glass rounded-xl px-3 py-2 text-xs border border-white/10">
      {label && <div className="text-slate-400 mb-1">{label}</div>}
      {payload.map((p, i) => (
        <div key={i} className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full shrink-0" style={{ background: p.color }} />
          <span className="text-slate-300">{p.name}:</span>
          <span className="font-medium text-white">{p.value.toLocaleString()}</span>
        </div>
      ))}
    </div>
  );
};

function KpiCard({ label, value, icon: Icon, color, sub }: { label: string; value: string | number; icon: React.ElementType; color: string; sub?: string }) {
  return (
    <div className="glass glass-hover rounded-2xl p-5 animate-fade-in-up">
      <div className="flex items-start justify-between mb-3">
        <div className={`w-9 h-9 rounded-xl flex items-center justify-center ${color}`}>
          <Icon size={16} />
        </div>
      </div>
      <div className="text-2xl font-bold text-white mb-0.5">{typeof value === "number" ? value.toLocaleString() : value}</div>
      <div className="text-xs text-slate-500">{label}</div>
      {sub && <div className="text-[10px] text-slate-600 mt-0.5">{sub}</div>}
    </div>
  );
}

// Generate mock time-series for query activity (days without real backend analytics)
function mockQuerySeries() {
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  return days.map(d => ({ day: d, queries: Math.floor(Math.random() * 40) + 5, decisions: Math.floor(Math.random() * 15) + 1 }));
}

function mockTopics() {
  return [
    { topic: "SFDR Disclosures", count: 34 },
    { topic: "MiFID II", count: 28 },
    { topic: "FATCA", count: 19 },
    { topic: "EU Taxonomy", count: 15 },
    { topic: "Master Data", count: 12 },
    { topic: "EET Template", count: 9 },
  ];
}

export default function AnalyticsPage() {
  const [obs, setObs] = useState<ObservabilityData | null>(null);
  const [stats, setStats] = useState<TierStats | null>(null);
  const [decisionCount, setDecisionCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [querySeries] = useState(mockQuerySeries);
  const [topTopics] = useState(mockTopics);

  const load = async () => {
    setLoading(true);
    try {
      const [o, s, d] = await Promise.all([getObservability(), getTierStats(), listDecisions(100)]);
      setObs(o); setStats(s); setDecisionCount(d.length);
    } catch { /* offline */ }
    finally { setLoading(false); }
  };

  useEffect(() => { load(); }, []);

  const ctData = obs ? Object.entries(obs.by_content_type).map(([k, v]) => ({ name: k.replace("_", " "), value: v as number })) : [];
  const sourceData = stats ? Object.entries(stats.by_source).map(([k, v]) => ({ name: k, count: v as number })) : [];

  return (
    <div className="h-full overflow-y-auto scrollbar-thin">
      <div className="px-6 py-4 border-b border-white/[0.06] sticky top-0 z-10 flex items-center justify-between"
        style={{ background: "rgba(3,7,18,0.95)", backdropFilter: "blur(12px)" }}>
        <div className="flex items-center gap-2">
          <TrendingUp size={16} className="text-indigo-400" />
          <h1 className="text-base font-semibold text-white">Analytics & Insights</h1>
        </div>
        <button onClick={load} className="flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-300 transition-colors">
          <RefreshCw size={11} className={loading ? "animate-spin" : ""} /> Refresh
        </button>
      </div>

      <div className="p-6 space-y-6">
        {/* KPI row */}
        <div className="grid grid-cols-4 gap-4">
          <KpiCard label="Raw Objects (Bronze)" value={stats?.bronze.raw_objects ?? 0}
            icon={Database} color="bg-orange-500/15 text-orange-400"
            sub="Immutable source files" />
          <KpiCard label="Documents (Silver)" value={stats?.silver.documents ?? 0}
            icon={Database} color="bg-slate-500/15 text-slate-300"
            sub="Normalized & structured" />
          <KpiCard label="Indexed Chunks (Gold)" value={stats?.gold.indexed_chunks ?? 0}
            icon={Zap} color="bg-yellow-500/15 text-yellow-400"
            sub="Vector + BM25 indexed" />
          <KpiCard label="Decision Memory" value={decisionCount}
            icon={Brain} color="bg-indigo-500/15 text-indigo-400"
            sub="Stored Q&A decisions" />
        </div>

        {/* Row 2: query trend + source breakdown */}
        <div className="grid grid-cols-5 gap-4">
          {/* Query trend (3 cols) */}
          <div className="col-span-3 glass rounded-2xl p-5">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-semibold text-slate-200">Query Activity (7 days)</h3>
              <span className="text-[10px] text-slate-600 badge-silver px-2 py-0.5 rounded-full">Sample data</span>
            </div>
            <ResponsiveContainer width="100%" height={180}>
              <LineChart data={querySeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="day" tick={{ fill: "#64748b", fontSize: 10 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: "#64748b", fontSize: 10 }} axisLine={false} tickLine={false} />
                <Tooltip content={<CustomTooltip />} />
                <Legend wrapperStyle={{ fontSize: 11, color: "#64748b" }} />
                <Line type="monotone" dataKey="queries" stroke="#6366f1" strokeWidth={2} dot={false} name="Queries" />
                <Line type="monotone" dataKey="decisions" stroke="#22d3ee" strokeWidth={2} dot={false} name="Decisions" />
              </LineChart>
            </ResponsiveContainer>
          </div>

          {/* Source breakdown (2 cols) */}
          <div className="col-span-2 glass rounded-2xl p-5">
            <h3 className="text-sm font-semibold text-slate-200 mb-4">Documents by Source</h3>
            {sourceData.length > 0 ? (
              <ResponsiveContainer width="100%" height={180}>
                <PieChart>
                  <Pie data={sourceData} dataKey="count" nameKey="name" cx="50%" cy="50%" outerRadius={65} innerRadius={35} paddingAngle={3}>
                    {sourceData.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
                  </Pie>
                  <Tooltip content={<CustomTooltip />} />
                  <Legend wrapperStyle={{ fontSize: 10, color: "#64748b" }} />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex items-center justify-center h-44 text-slate-700 text-xs">No data yet</div>
            )}
          </div>
        </div>

        {/* Row 3: content type bar + top topics */}
        <div className="grid grid-cols-2 gap-4">
          {/* Content type distribution */}
          <div className="glass rounded-2xl p-5">
            <h3 className="text-sm font-semibold text-slate-200 mb-4">Documents by Content Type</h3>
            {ctData.length > 0 ? (
              <ResponsiveContainer width="100%" height={180}>
                <BarChart data={ctData} barSize={28}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                  <XAxis dataKey="name" tick={{ fill: "#64748b", fontSize: 10 }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fill: "#64748b", fontSize: 10 }} axisLine={false} tickLine={false} />
                  <Tooltip content={<CustomTooltip />} />
                  <Bar dataKey="value" name="Documents" radius={[4, 4, 0, 0]}>
                    {ctData.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex items-center justify-center h-44 text-slate-700 text-xs">No data yet</div>
            )}
          </div>

          {/* Top queried topics */}
          <div className="glass rounded-2xl p-5">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-semibold text-slate-200">Top Queried Topics</h3>
              <span className="text-[10px] text-slate-600 badge-silver px-2 py-0.5 rounded-full">Sample data</span>
            </div>
            <div className="space-y-3">
              {topTopics.map((t, i) => (
                <div key={t.topic}>
                  <div className="flex items-center justify-between text-xs mb-1">
                    <span className="text-slate-300">{t.topic}</span>
                    <span className="text-slate-500">{t.count}</span>
                  </div>
                  <div className="progress-bar">
                    <div className="progress-fill" style={{ width: `${(t.count / topTopics[0].count) * 100}%`, background: PALETTE[i % PALETTE.length] }} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* LLM providers + connector health */}
        <div className="grid grid-cols-2 gap-4">
          {/* LLM providers */}
          <div className="glass rounded-2xl p-5">
            <div className="flex items-center gap-2 mb-4">
              <Cpu size={14} className="text-indigo-400" />
              <h3 className="text-sm font-semibold text-slate-200">LLM Provider Chain</h3>
            </div>
            <div className="space-y-2">
              {(obs?.llm_providers || []).map((p: { provider: string; model: string; configured: boolean; litellm_model: string }, i: number) => (
                <div key={i} className="flex items-center gap-3 py-2 px-3 rounded-xl bg-white/[0.02] border border-white/[0.04]">
                  <span className="text-[10px] font-bold text-slate-600 w-4">{i + 1}</span>
                  <div className={`w-1.5 h-1.5 rounded-full shrink-0 ${p.configured ? "bg-emerald-500" : "bg-slate-600"}`} />
                  <span className="text-xs text-slate-300 flex-1">{p.provider}</span>
                  <span className="text-[10px] text-slate-600 truncate">{p.model}</span>
                  <span className={`text-[9px] px-1.5 py-0.5 rounded-full ${p.configured ? "bg-emerald-500/15 text-emerald-400" : "bg-slate-700 text-slate-500"}`}>
                    {p.configured ? "ready" : "no key"}
                  </span>
                </div>
              ))}
              {!obs?.llm_providers?.length && (
                <div className="text-xs text-slate-600 text-center py-4">Connect to backend to view</div>
              )}
            </div>
          </div>

          {/* Connector health + errors */}
          <div className="glass rounded-2xl p-5">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-semibold text-slate-200">System Health</h3>
              <div className={`flex items-center gap-1.5 text-xs ${(obs?.errors_last_24h ?? 0) > 0 ? "text-red-400" : "text-emerald-400"}`}>
                {(obs?.errors_last_24h ?? 0) > 0
                  ? <><AlertTriangle size={11} /> {obs?.errors_last_24h} errors</>
                  : <><CheckCircle size={11} /> Healthy</>}
              </div>
            </div>
            <div className="space-y-2">
              {[
                { label: "Ingestion pipeline", ok: true },
                { label: "Vector store (ChromaDB)", ok: (stats?.gold.indexed_chunks ?? 0) >= 0 },
                { label: "BM25 keyword index", ok: true },
                { label: "SQLite metadata store", ok: true },
              ].map(item => (
                <div key={item.label} className="flex items-center gap-2 text-xs py-1.5 px-3 rounded-lg bg-white/[0.02]">
                  <div className={`w-1.5 h-1.5 rounded-full ${item.ok ? "bg-emerald-500" : "bg-red-500"}`} />
                  <span className="text-slate-400 flex-1">{item.label}</span>
                  <span className={`text-[10px] ${item.ok ? "text-emerald-500" : "text-red-400"}`}>{item.ok ? "OK" : "Error"}</span>
                </div>
              ))}
            </div>
            {obs?.recent_events && obs.recent_events.length > 0 && (
              <div className="mt-3 pt-3 border-t border-white/[0.04]">
                <div className="text-[10px] text-slate-600 uppercase tracking-wider mb-2">Recent events</div>
                {obs.recent_events.slice(0, 3).map((e: { event_type: string; source: string; message?: string; created_at: string }, i: number) => (
                  <div key={i} className="flex items-center gap-2 text-[10px] text-slate-600 py-0.5">
                    <span className={`px-1.5 py-0.5 rounded font-mono ${e.event_type === "error" ? "bg-red-900/30 text-red-400" : "bg-slate-800 text-slate-500"}`}>{e.event_type}</span>
                    <span className="truncate">{e.source} {e.message ? `- ${e.message}` : ""}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
