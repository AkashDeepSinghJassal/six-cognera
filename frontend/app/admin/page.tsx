"use client";
import { useState, useCallback } from "react";
import {
  Upload, Link2, RefreshCw, CheckCircle, XCircle,
  Loader2, FileText, Table2, Cpu, GitBranch, Cloud
} from "lucide-react";
import { uploadFile, triggerConnector, seedData, type UploadResponse } from "@/lib/api";
import clsx from "clsx";

type Step = "source" | "configure" | "ingest" | "result";
type SourceType = "file" | "jira" | "confluence" | "teams" | "seed";

const CONNECTORS = [
  {
    id: "jira" as SourceType,
    name: "Jira", desc: "Sync issues, epics and comments",
    icon: GitBranch, color: "text-blue-400", bg: "bg-blue-500/10 border-blue-500/20",
    placeholder: "e.g. https://your-org.atlassian.net, project=MYPROJ",
  },
  {
    id: "confluence" as SourceType,
    name: "Confluence", desc: "Import spaces, pages and docs",
    icon: Cloud, color: "text-teal-400", bg: "bg-teal-500/10 border-teal-500/20",
    placeholder: "e.g. https://your-org.atlassian.net/wiki, space=ENG",
  },
  {
    id: "teams" as SourceType,
    name: "MS Teams", desc: "Ingest channels and threads",
    icon: Cpu, color: "text-purple-400", bg: "bg-purple-500/10 border-purple-500/20",
    placeholder: "e.g. tenant-id/team-id/channel-id",
  },
];

const ACCEPT_TYPES = ".pdf,.txt,.md,.docx,.xlsx,.csv,.json";

export default function AdminPage() {
  const [step, setStep] = useState<Step>("source");
  const [source, setSource] = useState<SourceType>("file");
  const [files, setFiles] = useState<File[]>([]);
  const [connConfig, setConnConfig] = useState("");
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<UploadResponse[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState(false);

  const handleFiles = (fs: FileList | null) => {
    if (!fs) return;
    setFiles(Array.from(fs));
    setStep("configure");
  };

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault(); setDragOver(false);
    handleFiles(e.dataTransfer.files);
  }, []);

  const ingest = async () => {
    setLoading(true); setError(null);
    try {
      if (source === "file") {
        const res = await Promise.all(files.map(f => uploadFile(f)));
        setResults(res);
      } else if (source === "seed") {
        await seedData();
        setResults([{ raw_id: "seed", doc_id: "seed", status: "queued", message: "Seed data ingestion started" } as UploadResponse]);
      } else {
        await triggerConnector(source, connConfig);
        setResults([{ raw_id: "connector", doc_id: "connector", status: "queued", message: `${source} sync started` } as UploadResponse]);
      }
      setStep("result");
    } catch (e) {
      setError(String(e));
      setStep("result");
    } finally { setLoading(false); }
  };

  const reset = () => { setStep("source"); setFiles([]); setConnConfig(""); setResults([]); setError(null); };

  const fileIcon = (f: File) => {
    if (f.name.endsWith(".pdf")) return <FileText size={14} className="text-red-400" />;
    if (f.name.match(/\.xlsx?|\.csv/)) return <Table2 size={14} className="text-green-400" />;
    return <FileText size={14} className="text-slate-400" />;
  };

  return (
    <div className="h-full overflow-y-auto scrollbar-thin">
      <div className="px-6 py-4 border-b border-white/[0.06]" style={{ background: "rgba(0,0,0,0.2)" }}>
        <div className="flex items-center gap-2 mb-1">
          <Upload size={16} className="text-indigo-400" />
          <h1 className="text-base font-semibold text-white">Ingest & Connect</h1>
        </div>
        <p className="text-xs text-slate-500">Add new documents or connect live data sources to the knowledge base</p>
      </div>

      <div className="p-6 max-w-3xl">
        {/* Progress steps */}
        <div className="flex items-center gap-2 mb-8 text-xs">
          {(["source", "configure", "ingest", "result"] as Step[]).map((s, i, arr) => (
            <div key={s} className="flex items-center gap-2">
              <div className={clsx("w-6 h-6 rounded-full flex items-center justify-center font-bold transition-colors",
                step === s ? "bg-indigo-600 text-white" :
                arr.indexOf(step) > i ? "bg-emerald-600/30 text-emerald-400" : "bg-white/[0.05] text-slate-600")}>
                {arr.indexOf(step) > i ? <CheckCircle size={12} /> : i + 1}
              </div>
              <span className={clsx("capitalize", step === s ? "text-slate-200" : "text-slate-600")}>{s}</span>
              {i < arr.length - 1 && <div className="w-8 h-px bg-white/[0.08]" />}
            </div>
          ))}
        </div>

        {/* Step 1: Source */}
        {step === "source" && (
          <div className="space-y-4 animate-fade-in-up">
            <h2 className="text-sm font-semibold text-slate-200">Choose a data source</h2>
            <div className="grid grid-cols-2 gap-3">
              {/* File upload */}
              <div
                className={clsx("glass glass-hover rounded-2xl p-5 cursor-pointer border-2 transition-all",
                  source === "file" ? "border-indigo-500/60" : "border-transparent",
                  dragOver && "border-indigo-500/80 bg-indigo-500/5")}
                onClick={() => setSource("file")}
                onDragOver={e => { e.preventDefault(); setDragOver(true); }}
                onDragLeave={() => setDragOver(false)}
                onDrop={handleDrop}>
                <label className="flex flex-col items-center gap-2 cursor-pointer">
                  <div className="w-10 h-10 rounded-xl bg-blue-500/10 border border-blue-500/20 flex items-center justify-center">
                    <Upload size={18} className="text-blue-400" />
                  </div>
                  <div className="font-semibold text-sm text-white">File Upload</div>
                  <div className="text-[11px] text-slate-500 text-center">PDF, Excel, Word, CSV, TXT</div>
                  <input type="file" multiple accept={ACCEPT_TYPES} className="hidden"
                    onChange={e => handleFiles(e.target.files)} />
                  <div className="text-[10px] text-indigo-400/70 mt-1">Click or drag & drop</div>
                </label>
              </div>

              {/* Seed data */}
              <div
                className={clsx("glass glass-hover rounded-2xl p-5 cursor-pointer border-2 transition-all",
                  source === "seed" ? "border-amber-500/60" : "border-transparent")}
                onClick={() => { setSource("seed"); setStep("configure"); }}>
                <div className="flex flex-col items-center gap-2">
                  <div className="w-10 h-10 rounded-xl bg-amber-500/10 border border-amber-500/20 flex items-center justify-center">
                    <Cpu size={18} className="text-amber-400" />
                  </div>
                  <div className="font-semibold text-sm text-white">Demo Seed Data</div>
                  <div className="text-[11px] text-slate-500 text-center">Load SIX regulatory documents</div>
                  <div className="text-[10px] text-amber-400/70 mt-1">Includes SFDR, MiFID II, EET</div>
                </div>
              </div>
            </div>

            {/* Connectors */}
            <h2 className="text-sm font-semibold text-slate-200 mt-4">Live connectors</h2>
            <div className="space-y-2">
              {CONNECTORS.map(c => (
                <div key={c.id}
                  className={clsx("glass glass-hover rounded-xl px-4 py-3 flex items-center gap-3 cursor-pointer border-2 transition-all",
                    source === c.id ? "border-indigo-500/50" : "border-transparent")}
                  onClick={() => { setSource(c.id); setStep("configure"); }}>
                  <div className={`w-8 h-8 rounded-lg border flex items-center justify-center shrink-0 ${c.bg}`}>
                    <c.icon size={15} className={c.color} />
                  </div>
                  <div>
                    <div className="text-sm font-medium text-slate-200">{c.name}</div>
                    <div className="text-[10px] text-slate-600">{c.desc}</div>
                  </div>
                  <div className="ml-auto text-[10px] text-slate-700 px-2 py-0.5 rounded-full bg-white/[0.03]">Incremental sync</div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Step 2: Configure */}
        {step === "configure" && (
          <div className="space-y-4 animate-fade-in-up">
            <h2 className="text-sm font-semibold text-slate-200">Configure</h2>

            {source === "file" && files.length > 0 && (
              <div>
                <p className="text-xs text-slate-400 mb-3">{files.length} file(s) selected</p>
                <div className="space-y-2">
                  {files.map(f => (
                    <div key={f.name} className="glass rounded-xl px-4 py-3 flex items-center gap-3">
                      {fileIcon(f)}
                      <span className="text-sm text-slate-200 flex-1 truncate">{f.name}</span>
                      <span className="text-[11px] text-slate-600">{(f.size / 1024).toFixed(0)} KB</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {source === "seed" && (
              <div className="glass rounded-2xl p-5 border border-amber-500/20 bg-amber-500/5">
                <h3 className="text-sm font-semibold text-amber-300 mb-2">SIX Demo Seed Pack</h3>
                <p className="text-xs text-slate-400 leading-relaxed">
                  This will ingest curated SIX Financial regulatory documents including:
                  SFDR regulation texts, MiFID II articles, EET template documentation, and ESG taxonomy guides.
                  Idempotent - safe to run multiple times.
                </p>
              </div>
            )}

            {source !== "file" && source !== "seed" && (
              <div>
                <label className="text-xs text-slate-400 block mb-1.5">Connection configuration</label>
                <textarea value={connConfig} onChange={e => setConnConfig(e.target.value)} rows={3}
                  placeholder={CONNECTORS.find(c => c.id === source)?.placeholder}
                  className="w-full glass rounded-xl px-4 py-3 text-sm text-slate-100 placeholder-slate-600 outline-none resize-none" />
                <p className="text-[10px] text-slate-700 mt-1">Credentials are stored securely in environment variables</p>
              </div>
            )}

            {source === "file" && files.length === 0 && (
              <label className="flex flex-col items-center gap-3 p-10 border-2 border-dashed border-white/10 rounded-2xl cursor-pointer hover:border-indigo-500/40 transition-colors">
                <Upload size={24} className="text-slate-600" />
                <span className="text-sm text-slate-500">Drop files here or click to browse</span>
                <input type="file" multiple accept={ACCEPT_TYPES} className="hidden" onChange={e => handleFiles(e.target.files)} />
              </label>
            )}

            <div className="flex gap-2">
              <button onClick={() => setStep("source")} className="px-4 py-2 rounded-xl glass text-xs text-slate-400 hover:text-slate-200 transition-colors">Back</button>
              <button onClick={() => setStep("ingest")}
                disabled={source === "file" && files.length === 0}
                className="flex-1 py-2 rounded-xl gradient-brand text-white text-sm font-medium disabled:opacity-40 hover:opacity-90 transition-opacity">
                Continue
              </button>
            </div>
          </div>
        )}

        {/* Step 3: Ingest */}
        {step === "ingest" && (
          <div className="space-y-5 animate-fade-in-up">
            <h2 className="text-sm font-semibold text-slate-200">Ready to ingest</h2>
            <div className="glass rounded-2xl p-5">
              <div className="space-y-2 text-xs text-slate-400">
                {["Compute SHA-256 checksum for deduplication", "Write to Bronze tier (immutable raw storage)", "Normalize to Silver tier (structured document)", "Chunk + embed to Gold tier (retrieval indexes)", "Update BM25 and vector search indexes"].map((s, i) => (
                  <div key={i} className="flex items-center gap-2">
                    <span className="w-4 h-4 rounded-full bg-indigo-500/20 text-indigo-400 text-[9px] font-bold flex items-center justify-center shrink-0">{i+1}</span>
                    {s}
                  </div>
                ))}
              </div>
            </div>

            <div className="flex gap-2">
              <button onClick={() => setStep("configure")} className="px-4 py-2 rounded-xl glass text-xs text-slate-400 hover:text-slate-200">Back</button>
              <button onClick={ingest} disabled={loading}
                className="flex-1 py-2.5 rounded-xl gradient-brand text-white text-sm font-medium disabled:opacity-60 flex items-center justify-center gap-2">
                {loading ? <><Loader2 size={14} className="animate-spin" /> Processing...</> : <>Start Ingestion</>}
              </button>
            </div>
          </div>
        )}

        {/* Step 4: Result */}
        {step === "result" && (
          <div className="space-y-4 animate-fade-in-up">
            <h2 className="text-sm font-semibold text-slate-200">
              {error ? "Ingestion failed" : "Ingestion complete"}
            </h2>

            {error ? (
              <div className="glass rounded-2xl p-5 border border-red-500/30 bg-red-500/5">
                <div className="flex items-center gap-2 mb-2 text-red-400"><XCircle size={14} /> Error</div>
                <p className="text-xs text-slate-400">{error}</p>
              </div>
            ) : (
              <div className="space-y-2">
                {results.map((r, i) => (
                  <div key={i} className="glass rounded-xl px-4 py-3 flex items-center gap-3">
                    <CheckCircle size={14} className="text-emerald-400 shrink-0" />
                    <div className="flex-1 min-w-0">
                      <div className="text-xs text-slate-200 truncate">{r.doc_id}</div>
                      <div className="text-[10px] text-slate-600">{r.message || r.status}</div>
                    </div>
                    <span className={`text-[9px] px-2 py-0.5 rounded-full font-medium ${r.status === "queued" ? "bg-amber-500/15 text-amber-400" : "bg-emerald-500/15 text-emerald-400"}`}>{r.status}</span>
                  </div>
                ))}
              </div>
            )}

            <div className="flex gap-2">
              <button onClick={reset} className="flex items-center gap-1.5 px-4 py-2 rounded-xl glass text-xs text-slate-300 hover:text-white transition-colors">
                <RefreshCw size={11} /> New ingestion
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
