"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import {
  MessageSquare, BookOpen, GraduationCap, Brain, BarChart3,
  Upload, ArrowRight, Zap, Shield, Database, Cpu, TrendingUp, Users
} from "lucide-react";
import { getTierStats, type TierStats } from "@/lib/api";

const features = [
  {
    icon: MessageSquare,
    title: "Ask Anything",
    desc: "Get instant, cited answers from the full company knowledge base. Every response includes evidence sources and confidence.",
    href: "/chat",
    color: "from-indigo-500/20 to-violet-500/10",
    border: "border-indigo-500/20",
    iconColor: "text-indigo-400",
  },
  {
    icon: BookOpen,
    title: "Knowledge Explorer",
    desc: "Browse the Bronze/Silver/Gold document tiers. Search semantically or by keyword across all ingested sources.",
    href: "/knowledge",
    color: "from-blue-500/20 to-cyan-500/10",
    border: "border-blue-500/20",
    iconColor: "text-blue-400",
  },
  {
    icon: GraduationCap,
    title: "Learn & Practice",
    desc: "Auto-generated quizzes, flashcards and learning paths. Track progress across regulatory and product topics.",
    href: "/learn",
    color: "from-emerald-500/20 to-teal-500/10",
    border: "border-emerald-500/20",
    iconColor: "text-emerald-400",
  },
  {
    icon: BarChart3,
    title: "Analytics",
    desc: "Knowledge coverage gaps, query trends, connector health, and usage insights in one live dashboard.",
    href: "/analytics",
    color: "from-amber-500/20 to-orange-500/10",
    border: "border-amber-500/20",
    iconColor: "text-amber-400",
  },
  {
    icon: Brain,
    title: "Decision Memory",
    desc: "Every Q&A is stored with its evidence chain and Red-Team critique — building compounding institutional memory.",
    href: "/memory",
    color: "from-rose-500/20 to-pink-500/10",
    border: "border-rose-500/20",
    iconColor: "text-rose-400",
  },
  {
    icon: Upload,
    title: "Ingest & Connect",
    desc: "Upload documents or sync live from Jira, Confluence, and MS Teams with incremental delta updates.",
    href: "/admin",
    color: "from-purple-500/20 to-fuchsia-500/10",
    border: "border-purple-500/20",
    iconColor: "text-purple-400",
  },
];

const pillars = [
  { icon: Database, label: "3-Tier Storage", desc: "Bronze raw | Silver normalized | Gold indexed" },
  { icon: Cpu,      label: "Agent Debate Loop", desc: "Retrieval + Analyst + Red-Team + Writer" },
  { icon: Shield,   label: "Source Citations", desc: "Every claim backed by document evidence" },
  { icon: Zap,      label: "Multi-Provider LLM", desc: "Auto-failover across OpenAI, Anthropic, local" },
];

function CountUp({ target, suffix = "" }: { target: number; suffix?: string }) {
  const [val, setVal] = useState(0);
  useEffect(() => {
    if (target === 0) return;
    let start = 0;
    const step = Math.ceil(target / 40);
    const id = setInterval(() => {
      start = Math.min(start + step, target);
      setVal(start);
      if (start >= target) clearInterval(id);
    }, 30);
    return () => clearInterval(id);
  }, [target]);
  return <>{val.toLocaleString()}{suffix}</>;
}

export default function LandingPage() {
  const [stats, setStats] = useState<TierStats | null>(null);

  useEffect(() => {
    getTierStats().then(setStats).catch(() => null);
  }, []);

  return (
    <div className="h-full overflow-y-auto scrollbar-thin gradient-hero">
      {/* Hero */}
      <div className="max-w-5xl mx-auto px-6 pt-16 pb-12 text-center">
        <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full glass text-xs text-indigo-300 border border-indigo-500/20 mb-6 animate-fade-in">
          <span className="w-1.5 h-1.5 rounded-full bg-indigo-400 animate-pulse" />
          Live knowledge base | SIX Hack Zurich 2026
        </div>

        <h1 className="text-5xl font-bold tracking-tight text-white mb-5 animate-fade-in-up stagger-1">
          Your company&apos;s<br />
          <span className="gradient-text">Intelligence Brain</span>
        </h1>

        <p className="text-lg text-slate-400 max-w-2xl mx-auto mb-8 animate-fade-in-up stagger-2">
          Capture, contextualize and reuse expert knowledge across your organization.
          Stop losing critical know-how when people change roles or leave.
        </p>

        <div className="flex items-center justify-center gap-3 animate-fade-in-up stagger-3">
          <Link href="/chat" className="flex items-center gap-2 px-5 py-2.5 rounded-xl gradient-brand text-white text-sm font-semibold hover:opacity-90 transition-opacity shadow-lg shadow-indigo-900/40">
            Start Asking <ArrowRight size={15} />
          </Link>
          <Link href="/learn" className="flex items-center gap-2 px-5 py-2.5 rounded-xl glass text-slate-200 text-sm font-medium hover:bg-white/[0.06] transition-colors border border-white/10">
            Explore Learning
          </Link>
        </div>
      </div>

      {/* Live stats */}
      <div className="max-w-4xl mx-auto px-6 mb-14">
        <div className="grid grid-cols-3 gap-4">
          {[
            { label: "Raw Documents", value: stats?.bronze.raw_objects ?? 0, suffix: "", tier: "Bronze", color: "text-orange-400" },
            { label: "Indexed Chunks", value: stats?.gold.indexed_chunks ?? 0, suffix: "", tier: "Gold", color: "text-yellow-400" },
            { label: "Knowledge Sources", value: stats ? Object.keys(stats.by_source).length : 0, suffix: "", tier: "Active", color: "text-indigo-400" },
          ].map((s, i) => (
            <div key={s.label} className={`glass rounded-2xl p-5 text-center animate-fade-in-up stagger-${i + 2}`}>
              <div className={`text-3xl font-bold mb-1 ${s.color}`}>
                <CountUp target={s.value} />
              </div>
              <div className="text-sm text-slate-300 font-medium">{s.label}</div>
              <div className={`text-xs mt-1 px-2 py-0.5 inline-block rounded-full ${
                s.tier === "Bronze" ? "badge-bronze" : s.tier === "Gold" ? "badge-gold" : "bg-indigo-900/30 text-indigo-400 border border-indigo-500/30"
              }`}>{s.tier}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Feature grid */}
      <div className="max-w-5xl mx-auto px-6 mb-14">
        <h2 className="text-center text-2xl font-semibold text-white mb-2">Everything you need</h2>
        <p className="text-center text-slate-500 text-sm mb-8">Six integrated modules for capturing, retrieving and growing company knowledge</p>
        <div className="grid grid-cols-3 gap-4">
          {features.map(({ icon: Icon, title, desc, href, color, border, iconColor }, i) => (
            <Link key={href} href={href}
              className={`glass glass-hover rounded-2xl p-5 animate-fade-in-up stagger-${(i % 5) + 1} group`}>
              <div className={`w-10 h-10 rounded-xl bg-gradient-to-br ${color} ${border} border flex items-center justify-center mb-3`}>
                <Icon size={18} className={iconColor} />
              </div>
              <div className="font-semibold text-sm text-white mb-1 group-hover:text-indigo-300 transition-colors">{title}</div>
              <div className="text-xs text-slate-500 leading-relaxed">{desc}</div>
            </Link>
          ))}
        </div>
      </div>

      {/* Architecture pillars */}
      <div className="max-w-4xl mx-auto px-6 mb-16">
        <div className="glass rounded-2xl p-6">
          <h3 className="text-sm font-semibold text-slate-400 uppercase tracking-wider mb-5 text-center">Under the hood</h3>
          <div className="grid grid-cols-4 gap-4">
            {pillars.map(({ icon: Icon, label, desc }) => (
              <div key={label} className="text-center">
                <div className="w-10 h-10 rounded-xl bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center mx-auto mb-2">
                  <Icon size={16} className="text-indigo-400" />
                </div>
                <div className="text-xs font-semibold text-slate-200 mb-1">{label}</div>
                <div className="text-[10px] text-slate-600 leading-snug">{desc}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
