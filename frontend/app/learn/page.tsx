"use client";
import { useState } from "react";
import {
  GraduationCap, Zap, Trophy, BookOpen, RotateCcw,
  CheckCircle, XCircle, ChevronRight, Loader2, Star, Clock
} from "lucide-react";
import { generateTeachingMaterials, type QuizQuestion, type Flashcard } from "@/lib/api";
import clsx from "clsx";

/* ------------------------------------------------------------------ */
/* Static learning paths - extend with real data from API              */
/* ------------------------------------------------------------------ */
const PATHS = [
  {
    id: "regulatory",
    title: "Regulatory Foundations",
    desc: "MiFID II, SFDR, FATCA and key EU financial regulations",
    topics: ["MiFID II Overview", "SFDR Disclosures", "FATCA Compliance", "EET Template"],
    duration: "45 min",
    level: "Beginner",
    color: "from-blue-500/20 to-indigo-500/10",
    border: "border-blue-500/20",
    icon: "EU",
  },
  {
    id: "product",
    title: "Product Coverage",
    desc: "SIX product data, master data attributes and coverage scope",
    topics: ["Master Data", "Data Attributes", "Coverage Mapping", "Quality Rules"],
    duration: "30 min",
    level: "Intermediate",
    color: "from-emerald-500/20 to-teal-500/10",
    border: "border-emerald-500/20",
    icon: "PD",
  },
  {
    id: "esg",
    title: "ESG & Taxonomy",
    desc: "EU Taxonomy, ESG reporting templates and sustainability disclosures",
    topics: ["EU Taxonomy", "SFDR Templates", "ESG Indicators", "Reporting Standards"],
    duration: "35 min",
    level: "Advanced",
    color: "from-amber-500/20 to-orange-500/10",
    border: "border-amber-500/20",
    icon: "ES",
  },
];

const DAILY_CHALLENGES = [
  "What are the 6 categories in the EU Taxonomy Regulation?",
  "Explain the difference between SFDR Article 6, 8, and 9 funds",
  "What is the purpose of the MiFID II EMT template?",
  "Describe the FATCA W-8 and W-9 form requirements",
];

type Tab = "paths" | "quiz" | "flashcards" | "summary";

interface QuizState {
  answers: Record<number, string>;
  revealed: Record<number, boolean>;
}

export default function LearnPage() {
  const [topic, setTopic] = useState("");
  const [loading, setLoading] = useState(false);
  const [quiz, setQuiz] = useState<QuizQuestion[]>([]);
  const [flashcards, setFlashcards] = useState<Flashcard[]>([]);
  const [summary, setSummary] = useState("");
  const [tab, setTab] = useState<Tab>("paths");
  const [quizState, setQuizState] = useState<QuizState>({ answers: {}, revealed: {} });
  const [cardIdx, setCardIdx] = useState(0);
  const [cardFlipped, setCardFlipped] = useState(false);
  const [score, setScore] = useState<number | null>(null);
  const [dailyIdx] = useState(() => Math.floor(Math.random() * DAILY_CHALLENGES.length));

  const generate = async (t?: string) => {
    const q = t || topic;
    if (!q.trim()) return;
    setTopic(q);
    setLoading(true);
    setQuiz([]); setFlashcards([]); setSummary("");
    setQuizState({ answers: {}, revealed: {} });
    setCardIdx(0); setCardFlipped(false); setScore(null);
    try {
      const r = await generateTeachingMaterials(q);
      setQuiz(r.quiz || []);
      setFlashcards(r.flashcards || []);
      setSummary(r.summary || "");
      setTab("quiz");
    } catch (e) {
      alert("Error generating materials: " + e);
    } finally { setLoading(false); }
  };

  const answer = (qi: number, letter: string) => {
    if (quizState.revealed[qi]) return;
    setQuizState(s => ({ ...s, answers: { ...s.answers, [qi]: letter } }));
  };

  const reveal = (qi: number) => {
    setQuizState(s => ({ ...s, revealed: { ...s.revealed, [qi]: true } }));
  };

  const submitAll = () => {
    const all: Record<number, boolean> = {};
    quiz.forEach((_, i) => { all[i] = true; });
    setQuizState(s => ({ ...s, revealed: all }));
    const correct = quiz.filter((q, i) => quizState.answers[i] === q.answer).length;
    setScore(correct);
  };

  const answeredCount = Object.keys(quizState.answers).length;
  const correctCount = score !== null ? score : quiz.filter((q, i) => quizState.revealed[i] && quizState.answers[i] === q.answer).length;

  return (
    <div className="h-full overflow-y-auto scrollbar-thin">
      {/* Header */}
      <div className="px-6 py-4 border-b border-white/[0.06] sticky top-0 z-10" style={{ background: "rgba(3,7,18,0.95)", backdropFilter: "blur(12px)" }}>
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <GraduationCap size={18} className="text-indigo-400" />
            <h1 className="text-base font-semibold text-white">Learning Hub</h1>
          </div>
          {quiz.length > 0 && (
            <div className="flex items-center gap-3 text-xs text-slate-400">
              <span className="text-emerald-400 font-medium">{correctCount} correct</span>
              <span>/</span>
              <span>{quiz.length} questions</span>
              <div className="w-24 progress-bar">
                <div className="progress-fill" style={{ width: `${(answeredCount / quiz.length) * 100}%` }} />
              </div>
            </div>
          )}
        </div>
        <div className="flex gap-2">
          <input value={topic} onChange={e => setTopic(e.target.value)}
            onKeyDown={e => e.key === "Enter" && generate()}
            placeholder="Topic to learn (e.g. SFDR Article 8 funds, MiFID product governance...)"
            className="flex-1 glass rounded-xl px-4 py-2 text-sm text-slate-100 placeholder-slate-600 outline-none focus:border-indigo-500/40 transition-colors" />
          <button onClick={() => generate()} disabled={loading || !topic.trim()}
            className="px-4 py-2 rounded-xl gradient-brand text-white text-sm font-medium disabled:opacity-40 flex items-center gap-2 transition-opacity">
            {loading ? <Loader2 size={14} className="animate-spin" /> : <Zap size={14} />}
            Generate
          </button>
        </div>
      </div>

      <div className="p-6">
        {/* Tabs */}
        {(quiz.length > 0 || tab !== "paths") && (
          <div className="flex gap-1 mb-5 glass p-1 rounded-xl w-fit">
            {(["paths", "quiz", "flashcards", "summary"] as Tab[]).map(t => (
              <button key={t} onClick={() => setTab(t)}
                className={clsx("px-3 py-1.5 rounded-lg text-xs font-medium transition-all capitalize",
                  tab === t ? "bg-indigo-600 text-white" : "text-slate-400 hover:text-slate-200")}>
                {t}
                {t === "quiz" && quiz.length > 0 && ` (${quiz.length})`}
                {t === "flashcards" && flashcards.length > 0 && ` (${flashcards.length})`}
              </button>
            ))}
          </div>
        )}

        {/* Paths tab */}
        {tab === "paths" && !loading && (
          <div className="space-y-6">
            {/* Daily challenge */}
            <div className="glass rounded-2xl p-5 border border-amber-500/20 bg-gradient-to-br from-amber-500/5 to-transparent">
              <div className="flex items-center gap-2 mb-3">
                <Star size={14} className="text-amber-400" />
                <span className="text-xs font-semibold text-amber-300 uppercase tracking-wide">Daily Challenge</span>
              </div>
              <p className="text-sm text-slate-200 mb-4 leading-relaxed">
                &quot;{DAILY_CHALLENGES[dailyIdx]}&quot;
              </p>
              <button onClick={() => generate(DAILY_CHALLENGES[dailyIdx])}
                className="flex items-center gap-1.5 text-xs text-amber-400 hover:text-amber-300 font-medium transition-colors">
                Take the challenge <ChevronRight size={12} />
              </button>
            </div>

            {/* Learning paths */}
            <div>
              <h2 className="text-sm font-semibold text-slate-300 mb-3">Learning Paths</h2>
              <div className="grid grid-cols-3 gap-3">
                {PATHS.map(path => (
                  <div key={path.id} className={`glass glass-hover rounded-2xl p-5 border ${path.border} bg-gradient-to-br ${path.color} cursor-pointer group`}
                    onClick={() => generate(path.title)}>
                    <div className="flex items-start justify-between mb-3">
                      <div className="w-9 h-9 rounded-xl bg-white/[0.06] flex items-center justify-center text-xs font-bold text-white">
                        {path.icon}
                      </div>
                      <span className={clsx("text-[9px] px-2 py-0.5 rounded-full font-medium",
                        path.level === "Beginner" ? "bg-emerald-500/15 text-emerald-400" :
                        path.level === "Intermediate" ? "bg-amber-500/15 text-amber-400" :
                        "bg-red-500/15 text-red-400")}>
                        {path.level}
                      </span>
                    </div>
                    <div className="font-semibold text-sm text-white mb-1 group-hover:text-indigo-300 transition-colors">{path.title}</div>
                    <div className="text-[11px] text-slate-500 mb-3 leading-relaxed">{path.desc}</div>
                    <div className="flex items-center gap-1.5 text-[10px] text-slate-600 mb-3">
                      <Clock size={9} />
                      {path.duration}
                    </div>
                    <div className="space-y-1">
                      {path.topics.map((t, i) => (
                        <div key={t} className="flex items-center gap-1.5 text-[10px] text-slate-500">
                          <span className="w-3.5 h-3.5 rounded-full bg-white/[0.04] flex items-center justify-center text-[8px] text-slate-600 shrink-0">{i+1}</span>
                          {t}
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Quick topics */}
            <div>
              <h2 className="text-sm font-semibold text-slate-300 mb-3">Quick Topics</h2>
              <div className="flex flex-wrap gap-2">
                {["SFDR", "MiFID II", "FATCA", "EU Taxonomy", "EET Template", "EMT Template",
                  "Product Governance", "Transaction Reporting", "Reference Data", "Master Data"].map(t => (
                  <button key={t} onClick={() => generate(t)}
                    className="px-3 py-1.5 rounded-lg glass glass-hover text-xs text-slate-400 hover:text-indigo-300 transition-colors">
                    {t}
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Loading */}
        {loading && (
          <div className="flex flex-col items-center justify-center py-20 text-center">
            <div className="w-12 h-12 rounded-2xl gradient-brand flex items-center justify-center mb-4 animate-spin-slow">
              <GraduationCap size={20} className="text-white" />
            </div>
            <p className="text-sm text-slate-400">Generating learning materials for<br />
              <span className="text-indigo-300 font-medium">{topic}</span>
            </p>
          </div>
        )}

        {/* Quiz tab */}
        {tab === "quiz" && !loading && quiz.length > 0 && (
          <div className="max-w-2xl space-y-4">
            {score !== null && (
              <div className={clsx("glass rounded-2xl p-4 border text-center mb-2",
                score >= quiz.length * 0.8 ? "border-emerald-500/30 bg-emerald-500/5" :
                score >= quiz.length * 0.5 ? "border-amber-500/30 bg-amber-500/5" : "border-red-500/30 bg-red-500/5")}>
                <div className="text-3xl font-bold text-white mb-1">{score}/{quiz.length}</div>
                <div className="text-sm text-slate-400">
                  {score >= quiz.length * 0.8 ? "Excellent!" : score >= quiz.length * 0.5 ? "Good effort!" : "Keep practicing!"}
                </div>
                <button onClick={() => { setQuizState({ answers: {}, revealed: {} }); setScore(null); }}
                  className="mt-2 flex items-center gap-1 text-xs text-indigo-400 hover:text-indigo-300 mx-auto transition-colors">
                  <RotateCcw size={11} /> Retry
                </button>
              </div>
            )}

            {quiz.map((q, qi) => (
              <div key={qi} className="glass rounded-2xl p-5">
                <div className="flex items-start gap-2 mb-4">
                  <span className="w-5 h-5 rounded-full bg-indigo-500/20 text-indigo-400 text-[10px] font-bold flex items-center justify-center shrink-0 mt-0.5">{qi+1}</span>
                  <p className="text-sm font-medium text-slate-100 leading-relaxed">{q.question}</p>
                </div>
                <div className="space-y-2 mb-3">
                  {q.options.map(opt => {
                    const letter = opt[0];
                    const selected = quizState.answers[qi] === letter;
                    const correct = letter === q.answer;
                    const show = quizState.revealed[qi];
                    return (
                      <button key={opt} onClick={() => answer(qi, letter)}
                        className={clsx("w-full text-left px-4 py-2.5 rounded-xl text-sm border transition-all",
                          show && correct ? "bg-emerald-500/15 border-emerald-500/40 text-emerald-200" :
                          show && selected && !correct ? "bg-red-500/15 border-red-500/40 text-red-300" :
                          selected ? "bg-indigo-500/20 border-indigo-500/40 text-indigo-200" :
                          "glass hover:border-white/20 text-slate-300")}>
                        <span className="flex items-center gap-2">
                          {show && correct && <CheckCircle size={13} className="text-emerald-400 shrink-0" />}
                          {show && selected && !correct && <XCircle size={13} className="text-red-400 shrink-0" />}
                          {opt}
                        </span>
                      </button>
                    );
                  })}
                </div>
                {quizState.answers[qi] !== undefined && !quizState.revealed[qi] && (
                  <button onClick={() => reveal(qi)}
                    className="text-xs text-indigo-400 hover:text-indigo-300 transition-colors">
                    Reveal answer
                  </button>
                )}
                {quizState.revealed[qi] && q.explanation && (
                  <div className="text-xs text-slate-500 leading-relaxed border-t border-white/[0.04] pt-2 mt-2">
                    {q.explanation}
                  </div>
                )}
              </div>
            ))}

            {score === null && answeredCount > 0 && (
              <button onClick={submitAll}
                className="w-full py-2.5 rounded-xl gradient-brand text-white text-sm font-medium hover:opacity-90 transition-opacity flex items-center justify-center gap-2">
                <Trophy size={14} /> Submit ({answeredCount}/{quiz.length} answered)
              </button>
            )}
          </div>
        )}

        {/* Flashcards tab */}
        {tab === "flashcards" && !loading && flashcards.length > 0 && (
          <div className="max-w-md mx-auto">
            <div className="flex items-center justify-between mb-4 text-xs text-slate-500">
              <span>{cardIdx + 1} of {flashcards.length}</span>
              <div className="w-32 progress-bar">
                <div className="progress-fill" style={{ width: `${((cardIdx + 1) / flashcards.length) * 100}%` }} />
              </div>
            </div>

            <div className="glass rounded-2xl min-h-48 flex items-center justify-center cursor-pointer p-8 text-center
              hover:border-indigo-500/35 transition-all border-white/10 border mb-4"
              onClick={() => setCardFlipped(f => !f)}>
              <div>
                <div className="text-[10px] text-slate-600 uppercase tracking-wider mb-4 flex items-center justify-center gap-1">
                  {cardFlipped ? <BookOpen size={10} /> : <Zap size={10} />}
                  {cardFlipped ? "Answer" : "Question"}
                </div>
                <p className={clsx("font-medium leading-relaxed transition-all",
                  cardFlipped ? "text-base text-emerald-200" : "text-sm text-slate-100")}>
                  {cardFlipped ? flashcards[cardIdx].back : flashcards[cardIdx].front}
                </p>
                <p className="text-[10px] text-slate-700 mt-4">Click to flip</p>
              </div>
            </div>

            <div className="flex justify-center gap-3">
              <button disabled={cardIdx === 0}
                onClick={() => { setCardIdx(i => Math.max(0, i-1)); setCardFlipped(false); }}
                className="px-4 py-2 rounded-xl glass text-xs text-slate-400 disabled:opacity-30 hover:text-slate-200 transition-colors">
                Prev
              </button>
              <button disabled={cardIdx === flashcards.length - 1}
                onClick={() => { setCardIdx(i => Math.min(flashcards.length-1, i+1)); setCardFlipped(false); }}
                className="px-4 py-2 rounded-xl glass text-xs text-slate-400 disabled:opacity-30 hover:text-slate-200 transition-colors">
                Next
              </button>
              <button onClick={() => { setCardIdx(0); setCardFlipped(false); }}
                className="px-4 py-2 rounded-xl glass text-xs text-slate-400 hover:text-slate-200 transition-colors flex items-center gap-1">
                <RotateCcw size={11} /> Reset
              </button>
            </div>
          </div>
        )}

        {/* Summary tab */}
        {tab === "summary" && !loading && summary && (
          <div className="max-w-2xl glass rounded-2xl p-6">
            <div className="flex items-center gap-2 mb-4">
              <BookOpen size={14} className="text-indigo-400" />
              <h2 className="text-sm font-semibold text-slate-200">Summary: {topic}</h2>
            </div>
            <p className="text-sm text-slate-300 leading-relaxed">{summary}</p>
          </div>
        )}
      </div>
    </div>
  );
}
