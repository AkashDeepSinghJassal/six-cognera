"use client";
import { useState } from "react";
import { ChevronDown, ChevronUp, GitBranch } from "lucide-react";

const AGENT_STYLES: Record<string, string> = {
  Orchestrator: "border-indigo-500 text-indigo-300",
  RetrievalSpecialist: "border-blue-500 text-blue-300",
  Analyst: "border-green-500 text-green-300",
  RedTeam: "border-red-500 text-red-300",
  FinalWriter: "border-yellow-500 text-yellow-300",
};

interface Step { agent: string; content: string; }

export default function DebateTrail({ steps }: { steps: Step[] }) {
  const [open, setOpen] = useState(false);
  if (!steps || steps.length === 0) return null;

  return (
    <div className="mt-3 rounded-lg bg-gray-900/60 border border-gray-700 overflow-hidden">
      <button
        className="w-full flex items-center gap-2 px-3 py-2 text-xs text-gray-400 hover:text-gray-200 transition-colors"
        onClick={() => setOpen((v) => !v)}
      >
        <GitBranch size={12} />
        <span>Agent debate trail ({steps.length} steps)</span>
        <span className="ml-auto">{open ? <ChevronUp size={12} /> : <ChevronDown size={12} />}</span>
      </button>
      {open && (
        <div className="px-3 pb-3 space-y-2 border-t border-gray-700 pt-2">
          {steps.map((step, i) => {
            const style = AGENT_STYLES[step.agent] || "border-gray-500 text-gray-300";
            return (
              <div key={i} className={`pl-3 border-l-2 ${style}`}>
                <div className="text-xs font-semibold mb-0.5">{step.agent}</div>
                <div className="text-xs text-gray-400 leading-relaxed line-clamp-3">{step.content}</div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
