"use client";
import { useState } from "react";
import { ExternalLink, ChevronDown, ChevronUp } from "lucide-react";
import type { Citation } from "@/lib/api";

const SOURCE_COLORS: Record<string, string> = {
  upload: "bg-blue-900/40 text-blue-300 border-blue-700",
  jira: "bg-orange-900/40 text-orange-300 border-orange-700",
  confluence: "bg-teal-900/40 text-teal-300 border-teal-700",
  teams: "bg-purple-900/40 text-purple-300 border-purple-700",
};

export default function SourceCard({ citation, snippet }: { citation: Citation; snippet?: string }) {
  const [open, setOpen] = useState(false);
  const colorClass = SOURCE_COLORS[citation.source] || "bg-gray-800 text-gray-300 border-gray-700";

  return (
    <div className={`rounded-lg border text-xs ${colorClass} overflow-hidden`}>
      <div
        className="flex items-center gap-2 px-3 py-2 cursor-pointer select-none"
        onClick={() => setOpen((v) => !v)}
      >
        <span className="font-semibold opacity-60">[{citation.index}]</span>
        <span className="flex-1 truncate font-medium">{citation.title}</span>
        {citation.citation_hint && (
          <span className="opacity-50 shrink-0">{citation.citation_hint}</span>
        )}
        {citation.source_url && (
          <a
            href={citation.source_url}
            target="_blank"
            rel="noopener noreferrer"
            onClick={(e) => e.stopPropagation()}
            className="opacity-60 hover:opacity-100"
          >
            <ExternalLink size={11} />
          </a>
        )}
        {open ? <ChevronUp size={11} /> : <ChevronDown size={11} />}
      </div>
      {open && snippet && (
        <div className="px-3 pb-2 opacity-75 leading-relaxed border-t border-current/20 pt-2">
          {snippet}
        </div>
      )}
    </div>
  );
}
