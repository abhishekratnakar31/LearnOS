"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  ArrowUp,
  BarChart3,
  Bookmark,
  BookOpen,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Flame,
  Layers,
  Network,
  Plus,
  Sparkles,
  Target,
  Trash2,
  Wand2,
} from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuth } from "@/hooks/useAuth";
import type { BookmarkItem, ProgressOverview, Subject } from "@/types";

interface ChildTopicOption {
  name: string;
  description: string;
}

interface SubtopicOption {
  name: string;
  description: string;
  difficulty: string;
  recommended: boolean;
  topics?: ChildTopicOption[];
}

interface PreviewTopic {
  name: string;
  description: string;
  difficulty: string;
  estimated_minutes: number;
  prerequisite_names: string[];
  in_library: boolean;
  existing_topic_id: number | null;
  include: boolean;
}

interface PreviewModule {
  name: string;
  description: string;
  topics: PreviewTopic[];
}

interface PreviewData {
  domain: string;
  learning_mode: string;
  subject_name: string;
  subject_description: string;
  modules: PreviewModule[];
}

interface ActiveJob {
  job_id: number;
  subject_slug: string;
  subject_name: string;
  completed_topics: number;
  total_topics: number;
  status: string;
  error_message?: string;
}

interface PathHistoryItem {
  id: number;
  title: string;
  domain: string;
  subject_id: number;
  subject_slug: string;
  job_status: string;
  completed_topics: number;
  total_topics: number;
  created_at: string;
}

const CS_SUGGESTIONS: { title: string; subtitle: string; category: string }[] = [
  { title: "Data Structures & Algorithms", subtitle: "Trees, graphs, DP & complexity", category: "Core CS" },
  { title: "Operating Systems", subtitle: "Processes, scheduling, virtual memory", category: "Core CS" },
  { title: "Database Management Systems", subtitle: "SQL, B-trees, ACID & indexing", category: "Core CS" },
  { title: "Computer Networks", subtitle: "TCP/IP, HTTP/3, DNS, TLS & routing", category: "Core CS" },
  { title: "System Design", subtitle: "Sharding, caching, load balancing", category: "Systems" },
  { title: "Distributed Systems", subtitle: "Raft, replication & CAP theorem", category: "Systems" },
  { title: "Rust Programming", subtitle: "Ownership, lifetimes & async Rust", category: "Languages" },
  { title: "Machine Learning", subtitle: "Regression, trees, SVMs & evaluation", category: "AI & ML" },
  { title: "Deep Learning", subtitle: "Backprop, CNNs, RNNs & transformers", category: "AI & ML" },
  { title: "Generative AI & LLMs", subtitle: "Attention, RAG, fine-tuning & agents", category: "AI & ML" },
];

export default function DashboardPage() {
  const { user, loading: authLoading } = useAuth();
  const router = useRouter();

  const [overview, setOverview] = useState<ProgressOverview | null>(null);
  const [bookmarks, setBookmarks] = useState<BookmarkItem[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [selectedSubjectSlug, setSelectedSubjectSlug] = useState<string | null>(null);

  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [domain, setDomain] = useState("");
  const mode = "scratch" as const;
  const [subtopics, setSubtopics] = useState<SubtopicOption[]>([]);
  const [selectedNames, setSelectedNames] = useState<string[]>([]);
  const [customSubtopic, setCustomSubtopic] = useState("");
  const [preview, setPreview] = useState<PreviewData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeJobs, setActiveJobs] = useState<ActiveJob[]>([]);
  const [pathHistory, setPathHistory] = useState<PathHistoryItem[]>([]);

  useEffect(() => {
    if (!authLoading && !user) {
      router.replace("/login");
    }
  }, [authLoading, user, router]);

  const fetchHistory = async () => {
    try {
      const items = await apiFetch<PathHistoryItem[]>("/paths/my");
      setPathHistory(items);
    } catch {
      // ignore transient errors
    }
  };

  const handleDeletePath = async (item: PathHistoryItem) => {
    if (!window.confirm(`Delete "${item.title}"? This cannot be undone.`)) return;
    await apiFetch(`/paths/subjects/${item.subject_id}`, { method: "DELETE" });
    setPathHistory((prev) => prev.filter((p) => p.subject_id !== item.subject_id));
    setActiveJobs((prev) => prev.filter((j) => j.subject_slug !== item.subject_slug));
    setSubjects((prev) => prev.filter((s) => s.id !== item.subject_id));
  };

  const fetchActiveJobs = async () => {
    try {
      const running = await apiFetch<ActiveJob[]>("/paths/active-jobs");
      setActiveJobs((prev) => {
        const map = new Map<number, ActiveJob>();
        for (const old of prev) map.set(old.job_id, old);
        for (const r of running) map.set(r.job_id, r);
        return Array.from(map.values()).sort((a, b) => b.job_id - a.job_id);
      });
    } catch {
      // ignore transient errors
    }
  };

  useEffect(() => {
    if (!user) return;
    Promise.all([
      apiFetch<ProgressOverview>("/progress/overview").catch(() => null),
      apiFetch<BookmarkItem[]>("/bookmarks").catch(() => []),
      apiFetch<Subject[]>("/subjects").catch(() => []),
    ]).then(([ov, bms, subs]) => {
      if (ov) setOverview(ov);
      setBookmarks(bms);
      setSubjects(subs);
      if (subs[0]) setSelectedSubjectSlug(subs[0].slug);
    });
    fetchActiveJobs();
    fetchHistory();
    const timer = setInterval(() => {
      fetchActiveJobs();
      fetchHistory();
    }, 3000);
    return () => clearInterval(timer);
  }, [user]);

  const activeSubject = useMemo(
    () => subjects.find((s) => s.slug === selectedSubjectSlug) || subjects[0] || null,
    [subjects, selectedSubjectSlug]
  );

  const startSuggestForDomain = async (targetDomain: string) => {
    const trimmed = targetDomain.trim();
    if (!trimmed) return;
    setDomain(trimmed);
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<{ subtopics: SubtopicOption[] }>("/paths/suggest-subtopics", {
        method: "POST",
        body: JSON.stringify({ domain: trimmed, learning_mode: mode }),
      });
      setSubtopics(res.subtopics);
      setSelectedNames(res.subtopics.filter((s) => s.recommended !== false).map((s) => s.name));
      setStep(2);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to suggest subtopics");
    } finally {
      setLoading(false);
    }
  };

  const handleSuggestSubtopics = async (e: React.FormEvent) => {
    e.preventDefault();
    await startSuggestForDomain(domain);
  };

  const toggleSubtopic = (name: string) => {
    setSelectedNames((prev) =>
      prev.includes(name) ? prev.filter((n) => n !== name) : [...prev, name]
    );
  };

  const addCustomSubtopic = () => {
    const trimmed = customSubtopic.trim();
    if (!trimmed) return;
    if (!subtopics.some((s) => s.name.toLowerCase() === trimmed.toLowerCase())) {
      setSubtopics((prev) => [
        ...prev,
        { name: trimmed, description: "Custom subtopic", difficulty: "beginner", recommended: true },
      ]);
    }
    if (!selectedNames.includes(trimmed)) {
      setSelectedNames((prev) => [...prev, trimmed]);
    }
    setCustomSubtopic("");
  };

  const handlePreview = async () => {
    if (selectedNames.length === 0) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<PreviewData>("/paths/preview", {
        method: "POST",
        body: JSON.stringify({
          domain: domain.trim(),
          selected_subtopics: selectedNames,
          learning_mode: mode,
        }),
      });
      setPreview(data);
      setStep(3);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to generate preview");
    } finally {
      setLoading(false);
    }
  };

  const togglePreviewTopic = (modIdx: number, topicIdx: number) => {
    if (!preview) return;
    const next = structuredClone(preview);
    next.modules[modIdx].topics[topicIdx].include = !next.modules[modIdx].topics[topicIdx].include;
    setPreview(next);
  };

  const handleConfirmAndBuild = async () => {
    if (!preview) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<{
        job_id: number;
        subject_slug: string;
        subject_name: string;
        total_topics: number;
        status: string;
      }>("/paths/build", {
        method: "POST",
        body: JSON.stringify(preview),
      });
      setActiveJobs((prev) => [
        {
          job_id: res.job_id,
          subject_slug: res.subject_slug,
          subject_name: res.subject_name,
          completed_topics: 0,
          total_topics: res.total_topics,
          status: res.status,
        },
        ...prev.filter((j) => j.job_id !== res.job_id),
      ]);
      setStep(1);
      setDomain("");
      setPreview(null);
      apiFetch<Subject[]>("/subjects").then(setSubjects).catch(() => {});
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to build learning path");
    } finally {
      setLoading(false);
    }
  };

  if (!user) return null;

  return (
    <div className="p-3 sm:p-4 lg:h-[calc(100vh-3.5rem)] flex flex-col lg:flex-row gap-3 bg-slate-100/70 dark:bg-zinc-950">
      {/* CENTER PANEL: Main Workspace + Floating Prompt Bar */}
      <section className="flex-1 min-w-0 rounded-2xl border border-slate-200 dark:border-zinc-800 bg-white dark:bg-zinc-900/70 flex flex-col overflow-hidden">
        {/* Top Bar */}
        <div className="px-5 py-3 border-b border-slate-200 dark:border-zinc-800 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <Wand2 className="w-4 h-4 text-indigo-500 shrink-0" />
            <h1 className="text-sm font-semibold truncate">
              {step === 1
                ? activeSubject
                  ? `${activeSubject.name} — Workspace`
                  : "LearnOS CS Workspace"
                : step === 2
                  ? `Select Subtopics for ${domain}`
                  : `Preview: ${preview?.subject_name || domain}`}
            </h1>
          </div>

          {overview && (
            <div className="flex items-center gap-3 text-[11px] text-slate-500 dark:text-zinc-400">
              <span className="inline-flex items-center gap-1">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
                {overview.topics_completed}/{overview.total_topics} done
              </span>
              <span className="inline-flex items-center gap-1">
                <Flame className="w-3.5 h-3.5 text-amber-500" />
                {overview.learning_streak_days}d streak
              </span>
              <span className="inline-flex items-center gap-1">
                <Target className="w-3.5 h-3.5 text-indigo-500" />
                {overview.practice_accuracy}% acc
              </span>
            </div>
          )}
        </div>

        {/* Scrollable Center Canvas */}
        <div className="flex-1 overflow-y-auto p-5 space-y-6">
          {error && (
            <div className="rounded-xl border border-rose-500/40 bg-rose-50 dark:bg-rose-950/30 px-4 py-2.5 text-xs text-rose-700 dark:text-rose-300">
              {error}
            </div>
          )}

          {/* Active Builds */}
          {activeJobs.length > 0 && (
            <div className="space-y-2.5">
              {activeJobs.map((job) => {
                const pct =
                  job.total_topics > 0 ? Math.round((job.completed_topics / job.total_topics) * 100) : 100;
                const isReady = job.completed_topics > 0 || job.status !== "running";
                return (
                  <div
                    key={job.job_id}
                    className="rounded-xl border border-indigo-500/30 bg-indigo-50/30 dark:bg-indigo-950/15 p-3.5 space-y-2"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <p className="text-xs font-semibold">{job.subject_name}</p>
                        <p className="text-[11px] text-slate-500 dark:text-zinc-400">
                          {job.status} · {job.completed_topics}/{job.total_topics} topics ({pct}%)
                        </p>
                      </div>
                      <Link
                        href={`/subjects/${job.subject_slug}`}
                        className={`inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-medium ${
                          isReady
                            ? "bg-indigo-600 hover:bg-indigo-700 text-white"
                            : "bg-slate-200 dark:bg-zinc-800 text-slate-500 pointer-events-none"
                        }`}
                      >
                        {isReady ? "Open" : "Building..."} <ArrowRight className="w-3 h-3" />
                      </Link>
                    </div>
                    <div className="h-1.5 w-full rounded-full bg-slate-200 dark:bg-zinc-800 overflow-hidden">
                      <div className="h-full bg-indigo-500 rounded-full transition-all" style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {/* Step 2: Subtopics */}
          {step === 2 && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <p className="text-xs text-slate-500 dark:text-zinc-400">
                  Choose the subtopics to include in your learning path:
                </p>
                <button type="button" onClick={() => setStep(1)} className="text-xs text-indigo-500 hover:underline">
                  Back
                </button>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {subtopics.map((st) => {
                  const checked = selectedNames.includes(st.name);
                  return (
                    <label
                      key={st.name}
                      className={`flex items-start gap-3 rounded-xl border p-3.5 cursor-pointer transition-colors ${
                        checked
                          ? "border-indigo-500 bg-indigo-50/40 dark:bg-indigo-950/20"
                          : "border-slate-200 dark:border-zinc-800"
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleSubtopic(st.name)}
                        className="mt-1"
                      />
                      <div>
                        <p className="text-sm font-medium">{st.name}</p>
                        <p className="text-xs text-slate-500 dark:text-zinc-400 mt-0.5">{st.description}</p>
                        {st.topics && st.topics.length > 0 && (
                          <ul className="mt-2 space-y-1 border-l-2 border-slate-200 dark:border-zinc-700 pl-2.5">
                            {st.topics.map((ct) => (
                              <li key={ct.name} className="text-[11px] text-slate-500 dark:text-zinc-400">
                                <span className="font-medium text-slate-700 dark:text-zinc-200">{ct.name}:</span>{" "}
                                {ct.description}
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    </label>
                  );
                })}
              </div>

              <div className="flex gap-2">
                <input
                  value={customSubtopic}
                  onChange={(e) => setCustomSubtopic(e.target.value)}
                  placeholder="Add another CS subtopic..."
                  className="flex-1 rounded-xl border border-slate-200 dark:border-zinc-800 bg-transparent px-3 py-2 text-xs"
                />
                <button
                  type="button"
                  onClick={addCustomSubtopic}
                  className="inline-flex items-center gap-1 rounded-xl border border-slate-200 dark:border-zinc-700 px-3 py-2 text-xs font-medium"
                >
                  <Plus className="w-3.5 h-3.5" /> Add
                </button>
              </div>

              <button
                type="button"
                disabled={loading || selectedNames.length === 0}
                onClick={handlePreview}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white px-5 py-2.5 text-xs font-semibold disabled:opacity-50"
              >
                {loading ? "Planning Roadmap..." : "Preview Learning Path"}
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          {/* Step 3: Preview */}
          {step === 3 && preview && (
            <div className="space-y-4">
              <div className="rounded-xl border border-indigo-500/40 bg-indigo-50/30 dark:bg-indigo-950/15 p-4 space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-indigo-500">
                    Curriculum Preview
                  </span>
                  <button type="button" onClick={() => setStep(2)} className="text-xs text-slate-500 hover:underline">
                    Edit subtopics
                  </button>
                </div>
                <h2 className="text-lg font-semibold">{preview.subject_name}</h2>
                <p className="text-xs text-slate-600 dark:text-zinc-300">{preview.subject_description}</p>
              </div>

              <div className="space-y-3">
                {preview.modules.map((mod, mi) => (
                  <div key={mi} className="rounded-xl border border-slate-200 dark:border-zinc-800 p-4 space-y-2.5">
                    <div className="flex items-center gap-2">
                      <Layers className="w-4 h-4 text-indigo-500" />
                      <h3 className="text-sm font-semibold">
                        Module {mi + 1}: {mod.name}
                      </h3>
                    </div>
                    <div className="divide-y divide-slate-100 dark:divide-zinc-800">
                      {mod.topics.map((t, ti) => (
                        <label key={ti} className="py-2 flex items-center justify-between gap-3 cursor-pointer">
                          <div className="flex items-start gap-2.5">
                            <input
                              type="checkbox"
                              checked={t.include}
                              onChange={() => togglePreviewTopic(mi, ti)}
                              className="mt-1"
                            />
                            <div>
                              <p className="text-xs font-medium">{t.name}</p>
                              <p className="text-[11px] text-slate-500">{t.description}</p>
                            </div>
                          </div>
                          <span className="text-[11px] text-slate-400 shrink-0">{t.estimated_minutes}m</span>
                        </label>
                      ))}
                    </div>
                  </div>
                ))}
              </div>

              <button
                type="button"
                disabled={loading}
                onClick={handleConfirmAndBuild}
                className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white px-5 py-2.5 text-xs font-semibold disabled:opacity-50"
              >
                <CheckCircle2 className="w-4 h-4" />
                {loading ? "Starting Build..." : "Confirm & Build Learning Path"}
              </button>
            </div>
          )}

          {/* Step 1 Default Canvas: Active Subject Summary + Today's Learning + CS Suggestions */}
          {step === 1 && (
            <div className="space-y-6">
              {activeSubject && (
                <div className="rounded-xl border border-slate-200 dark:border-zinc-800 bg-slate-50/60 dark:bg-zinc-950/40 p-4 flex flex-wrap items-center justify-between gap-4">
                  <div className="space-y-1 min-w-0">
                    <span className="text-[11px] uppercase tracking-wider font-semibold text-indigo-500">
                      Selected Subject
                    </span>
                    <h2 className="text-base font-semibold truncate">{activeSubject.name}</h2>
                    <p className="text-xs text-slate-500 dark:text-zinc-400 line-clamp-2">
                      {activeSubject.description}
                    </p>
                  </div>
                  <Link
                    href={`/subjects/${activeSubject.slug}`}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 text-xs font-semibold shrink-0"
                  >
                    Open Curriculum <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                </div>
              )}

              {overview && overview.todays_learning.length > 0 && (
                <div className="space-y-2.5">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-zinc-400">
                    Recommended Next Steps
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                    {overview.todays_learning.slice(0, 4).map((item, idx) => (
                      <Link
                        key={idx}
                        href={item.href}
                        className="flex items-center justify-between rounded-xl border border-slate-200 dark:border-zinc-800 p-3 hover:border-indigo-500/50 transition-colors"
                      >
                        <div className="min-w-0">
                          <span className="text-[10px] uppercase tracking-wider font-semibold text-indigo-500">
                            {item.kind}
                          </span>
                          <p className="text-xs font-medium truncate mt-0.5">{item.title}</p>
                          <p className="text-[11px] text-slate-500 dark:text-zinc-400 truncate">{item.subtitle}</p>
                        </div>
                        <ArrowRight className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                      </Link>
                    ))}
                  </div>
                </div>
              )}

              <div className="space-y-2.5">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-zinc-400">
                  Suggested Computer Science Topics
                </h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {CS_SUGGESTIONS.map((item) => (
                    <button
                      key={item.title}
                      type="button"
                      disabled={loading}
                      onClick={() => startSuggestForDomain(item.title)}
                      className="text-left rounded-xl border border-slate-200 dark:border-zinc-800 p-3 hover:border-indigo-500/60 hover:bg-indigo-50/30 dark:hover:bg-indigo-950/15 transition-colors disabled:opacity-50"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-xs font-semibold">{item.title}</p>
                        <span className="text-[10px] px-2 py-0.5 rounded-full bg-slate-100 dark:bg-zinc-800 text-slate-500">
                          {item.category}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-500 dark:text-zinc-400 mt-1">{item.subtitle}</p>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Bottom Floating Prompt / Domain Input Bar */}
        <div className="p-3 sm:p-4 border-t border-slate-200 dark:border-zinc-800 bg-slate-50/60 dark:bg-zinc-950/40">
          <form
            onSubmit={handleSuggestSubtopics}
            className="flex items-center gap-2 rounded-2xl border border-slate-300 dark:border-zinc-700 bg-white dark:bg-zinc-900 px-3.5 py-2 shadow-sm focus-within:ring-2 focus-within:ring-indigo-500"
          >
            <Sparkles className="w-4 h-4 text-indigo-500 shrink-0" />
            <input
              value={domain}
              onChange={(e) => setDomain(e.target.value)}
              placeholder="Enter any Computer Science domain to build a path (e.g. Rust, System Design, Deep Learning)..."
              className="flex-1 bg-transparent text-xs sm:text-sm focus:outline-none"
            />
            <span className="hidden sm:inline text-[11px] text-slate-400 shrink-0">
              {subjects.length} subjects
            </span>
            <button
              type="submit"
              disabled={loading || !domain.trim()}
              className="w-8 h-8 rounded-full bg-indigo-600 hover:bg-indigo-700 text-white flex items-center justify-center disabled:opacity-40 shrink-0"
              aria-label="Build learning path"
            >
              <ArrowUp className="w-4 h-4" />
            </button>
          </form>
        </div>
      </section>

      {/* RIGHT PANEL: Studio */}
      <aside className="w-full lg:w-72 xl:w-80 shrink-0 rounded-2xl border border-slate-200 dark:border-zinc-800 bg-white dark:bg-zinc-900/70 flex flex-col overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-zinc-800 flex items-center justify-between">
          <h2 className="text-sm font-semibold">Studio</h2>
          <span className="text-[11px] text-slate-400">Study Tools</span>
        </div>

        <div className="flex-1 overflow-y-auto p-3.5 space-y-4">
          <div className="rounded-xl bg-indigo-500/10 border border-indigo-500/20 px-3 py-2.5 text-[11px] text-indigo-700 dark:text-indigo-200">
            Jump into practice, assessments, syllabus views, and progress analytics from your CS library.
          </div>

          {/* 2-Column Studio Action Grid */}
          <div className="grid grid-cols-2 gap-2">
            <Link
              href="/practice"
              className="rounded-xl border border-slate-200 dark:border-zinc-800 hover:border-indigo-500/50 bg-slate-50/70 dark:bg-zinc-950/40 p-3 space-y-1.5 transition-colors"
            >
              <Target className="w-4 h-4 text-emerald-500" />
              <p className="text-xs font-medium">Practice Quiz</p>
            </Link>

            <Link
              href="/assessments"
              className="rounded-xl border border-slate-200 dark:border-zinc-800 hover:border-indigo-500/50 bg-slate-50/70 dark:bg-zinc-950/40 p-3 space-y-1.5 transition-colors"
            >
              <ClipboardCheck className="w-4 h-4 text-indigo-500" />
              <p className="text-xs font-medium">Assessments</p>
            </Link>

            <Link
              href={activeSubject ? `/subjects/${activeSubject.slug}` : "/subjects"}
              className="rounded-xl border border-slate-200 dark:border-zinc-800 hover:border-indigo-500/50 bg-slate-50/70 dark:bg-zinc-950/40 p-3 space-y-1.5 transition-colors"
            >
              <Network className="w-4 h-4 text-violet-500" />
              <p className="text-xs font-medium">Syllabus Map</p>
            </Link>

            <Link
              href="/progress"
              className="rounded-xl border border-slate-200 dark:border-zinc-800 hover:border-indigo-500/50 bg-slate-50/70 dark:bg-zinc-950/40 p-3 space-y-1.5 transition-colors"
            >
              <BarChart3 className="w-4 h-4 text-amber-500" />
              <p className="text-xs font-medium">Reports</p>
            </Link>

            <Link
              href="/bookmarks"
              className="rounded-xl border border-slate-200 dark:border-zinc-800 hover:border-indigo-500/50 bg-slate-50/70 dark:bg-zinc-950/40 p-3 space-y-1.5 transition-colors"
            >
              <Bookmark className="w-4 h-4 text-sky-500" />
              <p className="text-xs font-medium">Bookmarks</p>
            </Link>

            <button
              type="button"
              onClick={() => {
                setStep(1);
                setPreview(null);
              }}
              className="text-left rounded-xl border border-slate-200 dark:border-zinc-800 hover:border-indigo-500/50 bg-slate-50/70 dark:bg-zinc-950/40 p-3 space-y-1.5 transition-colors"
            >
              <BookOpen className="w-4 h-4 text-rose-500" />
              <p className="text-xs font-medium">Path Builder</p>
            </button>
          </div>

          {/* Created Learning Paths History */}
          <div className="pt-2 border-t border-slate-200 dark:border-zinc-800 space-y-2.5">
            <div className="flex items-center justify-between">
              <h3 className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5" />
                Path History ({pathHistory.length})
              </h3>
            </div>

            {pathHistory.length === 0 ? (
              <p className="text-xs text-slate-400">
                Your generated learning paths will appear here.
              </p>
            ) : (
              <div className="space-y-2">
                {pathHistory.map((item) => {
                  const pct =
                    item.total_topics > 0
                      ? Math.round((item.completed_topics / item.total_topics) * 100)
                      : item.job_status === "completed"
                        ? 100
                        : 0;
                  return (
                    <div
                      key={item.id}
                      className="rounded-xl border border-slate-200/80 dark:border-zinc-800/80 bg-slate-50/60 dark:bg-zinc-950/40 p-2.5 space-y-1.5 hover:border-indigo-500/40 transition-colors"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <Link
                          href={`/subjects/${item.subject_slug}`}
                          className="text-xs font-semibold hover:text-indigo-500 line-clamp-2 leading-snug"
                        >
                          {item.title}
                        </Link>
                        <button
                          type="button"
                          onClick={() => handleDeletePath(item)}
                          className="text-rose-500/70 hover:text-rose-500 p-0.5 shrink-0"
                          aria-label={`Delete ${item.title}`}
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                      <div className="flex items-center justify-between gap-1 text-[11px] text-slate-500 dark:text-zinc-400">
                        <span className="truncate">{item.domain}</span>
                        <span
                          className={`px-1.5 py-0.5 rounded font-medium capitalize shrink-0 ${
                            item.job_status === "completed"
                              ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300"
                              : item.job_status === "running"
                                ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300"
                                : "bg-rose-50 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300"
                          }`}
                        >
                          {item.job_status === "running"
                            ? `${item.completed_topics}/${item.total_topics} (${pct}%)`
                            : item.job_status}
                        </span>
                      </div>
                      <div className="h-1.5 w-full rounded-full bg-slate-200 dark:bg-zinc-800 overflow-hidden">
                        <div
                          className={`h-full rounded-full transition-all duration-300 ${
                            item.job_status === "completed"
                              ? "bg-emerald-500"
                              : item.job_status === "failed"
                                ? "bg-rose-500"
                                : "bg-indigo-500"
                          }`}
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Weak Areas & Saved Bookmarks */}
          <div className="pt-2 border-t border-slate-200 dark:border-zinc-800 space-y-3">
            <h3 className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Recent & Weak Areas
            </h3>
            {bookmarks.slice(0, 3).map((bm) => (
              <Link
                key={bm.id}
                href={bm.href}
                className="flex items-center gap-2 rounded-lg border border-slate-200/70 dark:border-zinc-800/80 p-2.5 text-xs hover:border-indigo-500/40"
              >
                <Bookmark className="w-3.5 h-3.5 text-indigo-500 shrink-0" />
                <span className="truncate">{bm.title}</span>
              </Link>
            ))}
            {overview &&
              overview.weak_areas.slice(0, 3).map((wa) => (
                <div
                  key={wa.topic_id}
                  className="flex items-center justify-between rounded-lg border border-slate-200/70 dark:border-zinc-800/80 p-2.5 text-xs"
                >
                  <span className="truncate">{wa.topic_name}</span>
                  <span className="font-mono text-rose-500 shrink-0">{wa.mastery_score.toFixed(0)}%</span>
                </div>
              ))}
            {bookmarks.length === 0 && (!overview || overview.weak_areas.length === 0) && (
              <p className="text-xs text-slate-400">
                Bookmarks and weak areas will appear here as you study.
              </p>
            )}
          </div>
        </div>
      </aside>
    </div>
  );
}
