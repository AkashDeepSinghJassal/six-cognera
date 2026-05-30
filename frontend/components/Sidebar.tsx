"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  MessageSquare, BookOpen, GraduationCap, Brain,
  BarChart3, Upload, Home, Sparkles, ChevronRight
} from "lucide-react";
import clsx from "clsx";

const nav = [
  { href: "/",            label: "Home",       icon: Home,           desc: "Overview" },
  { href: "/chat",        label: "Ask AI",      icon: MessageSquare,  desc: "Q&A with citations" },
  { href: "/knowledge",   label: "Knowledge",   icon: BookOpen,       desc: "Browse documents" },
  { href: "/learn",       label: "Learn",       icon: GraduationCap,  desc: "Quizzes & paths" },
  { href: "/analytics",   label: "Analytics",   icon: BarChart3,      desc: "Insights" },
  { href: "/memory",      label: "Memory",      icon: Brain,          desc: "Decision trail" },
  { href: "/admin",       label: "Admin",       icon: Upload,         desc: "Ingest & connectors" },
];

export default function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="w-60 flex-shrink-0 flex flex-col border-r border-white/[0.06]"
      style={{ background: "rgba(3,7,18,0.95)" }}>

      {/* Logo */}
      <div className="px-4 pt-5 pb-4 border-b border-white/[0.06]">
        <Link href="/" className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-xl gradient-brand flex items-center justify-center animate-pulse-glow">
            <Sparkles size={15} className="text-white" />
          </div>
          <div>
            <div className="text-sm font-semibold text-white leading-tight">Intelligence Brain</div>
            <div className="text-[10px] text-indigo-400/70 font-medium tracking-wide uppercase">SIX Financial</div>
          </div>
        </Link>
      </div>

      {/* Nav */}
      <nav className="flex-1 px-3 py-4 space-y-0.5 overflow-y-auto scrollbar-thin">
        {nav.map(({ href, label, icon: Icon, desc }) => {
          const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              className={clsx(
                "group flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm transition-all duration-150",
                active
                  ? "bg-indigo-600/20 text-indigo-300 border border-indigo-500/30"
                  : "text-slate-400 hover:text-slate-200 hover:bg-white/[0.04] border border-transparent"
              )}
            >
              <div className={clsx(
                "w-7 h-7 rounded-lg flex items-center justify-center transition-colors shrink-0",
                active ? "bg-indigo-500/20" : "bg-white/[0.04] group-hover:bg-white/[0.07]"
              )}>
                <Icon size={14} className={active ? "text-indigo-400" : "text-slate-500 group-hover:text-slate-300"} />
              </div>
              <div className="flex-1 min-w-0">
                <div className="font-medium leading-none mb-0.5">{label}</div>
                <div className="text-[10px] opacity-50 truncate">{desc}</div>
              </div>
              {active && <ChevronRight size={12} className="text-indigo-400/60 shrink-0" />}
            </Link>
          );
        })}
      </nav>

      {/* Footer */}
      <div className="px-4 py-3 border-t border-white/[0.06]">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-full bg-gradient-to-br from-violet-500 to-indigo-600 flex items-center justify-center text-xs font-bold text-white shrink-0">
            E
          </div>
          <div className="flex-1 min-w-0">
            <div className="text-xs font-medium text-slate-300 truncate">Employee</div>
            <div className="text-[10px] text-slate-600 truncate">SIX Financial</div>
          </div>
        </div>
      </div>
    </aside>
  );
}
