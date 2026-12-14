"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, CheckCircle2, Clock, Layers, Plus, Sparkles, Trash2, Wand2 } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuth } from "@/hooks/useAuth";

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

const CS_SUGGESTIONS: {
  category: string;
  items: { title: string; subtitle: string }[];
}[] = [
  {
    category: "Core CS Fundamentals",
    items: [
      { title: "Data Structures & Algorithms", subtitle: "Trees, graphs, dynamic programming, and complexity" },
      { title: "Operating Systems", subtitle: "Processes, threads, scheduling, virtual memory, deadlocks" },
      { title: "Database Management Systems", subtitle: "SQL, indexing, B-trees, ACID transactions, normalization" },
      { title: "Computer Networks", subtitle: "TCP/IP, HTTP/3, DNS, TLS, routing, congestion control" },
      { title: "Computer Architecture", subtitle: "CPU pipelines, caches, instruction sets, memory hierarchy" },
      { title: "Compiler Design", subtitle: "Lexing, parsing, ASTs, IR optimization, code generation" },
    ],
  },
  {
    category: "Systems & Backend Engineering",
    items: [
      { title: "System Design", subtitle: "Load balancing, sharding, consistent hashing, rate limiting" },
      { title: "Distributed Systems", subtitle: "Consensus (Raft/Paxos), replication, CAP theorem, clocks" },
      { title: "Backend Engineering", subtitle: "REST & GraphQL APIs, auth, queues, caching, Node.js/FastAPI" },
      { title: "Rust Programming", subtitle: "Ownership, lifetimes, traits, async Rust, concurrency" },
      { title: "Go Programming", subtitle: "Goroutines, channels, interfaces, high-concurrency services" },
      { title: "Docker & Kubernetes", subtitle: "Containers, pods, services, deployments, orchestration" },
    ],
  },
  {
    category: "AI, ML & Data",
    items: [
      { title: "Machine Learning", subtitle: "Regression, trees, SVMs, evaluation, feature engineering" },
      { title: "Deep Learning", subtitle: "Backpropagation, CNNs, RNNs, transformers, optimization" },
      { title: "Generative AI & LLMs", subtitle: "Attention, tokenization, RAG, fine-tuning, agents" },
      { title: "Computer Vision", subtitle: "Image processing, object detection, segmentation, ViT" },
    ],
  },
  {
    category: "Frontend & Web",
    items: [
      { title: "React & Next.js", subtitle: "Hooks, server components, routing, state & performance" },
      { title: "TypeScript", subtitle: "Type narrowing, generics, utility types, strict patterns" },
    ],
  },
];

export default function BuildPathPage() {
  const { user, loading: authLoading } = useAuth();
  const router = useRouter();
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
    fetchActiveJobs();
    fetchHistory();
    const timer = setInterval(() => {
      fetchActiveJobs();
      fetchHistory();
    }, 3000);
    return () => clearInterval(timer);
  }, [user]);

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
    const val = customSubtopic.trim();
    if (!val || selectedNames.includes(val)) return;
    setSubtopics((prev) => [
      ...prev,
      { name: val, description: "Custom subtopic", difficulty: "beginner", recommended: true },
    ]);
    setSelectedNames((prev) => [...prev, val]);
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
    const next = { ...preview };
    next.modules = next.modules.map((m, mi) =>
      mi !== modIdx
        ? m
        : {
            ...m,
            topics: m.topics.map((t, ti) =>
              ti !== topicIdx ? t : { ...t, include: !t.include }
            ),
          }
    );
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
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to build learning path");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col lg:flex-row items-start">
      {/* Left History Sidebar */}
      <aside className="w-full lg:w-72 shrink-0 border-b lg:border-b-0 lg:border-r border-slate-200 dark:border-zinc-800 bg-slate-50/40 dark:bg-zinc-900/20 lg:sticky lg:top-14 lg:h-[calc(100vh-3.5rem)] overflow-y-auto p-4 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-zinc-400 flex items-center gap-1.5">
            <Clock className="w-3.5 h-3.5" />
            History ({pathHistory.length})
          </h2>
          <button
            type="button"
            onClick={() => {
              setStep(1);
              setDomain("");
              setPreview(null);
              setError(null);
            }}
            className="inline-flex items-center gap-1 rounded-md border border-slate-200 dark:border-zinc-700 px-2 py-1 text-[11px] font-medium hover:bg-slate-100 dark:hover:bg-zinc-800"
          >
            <Plus className="w-3 h-3" /> New
          </button>
        </div>

        {pathHistory.length === 0 ? (
          <p className="text-xs text-slate-500 dark:text-zinc-400 py-4 text-center border border-dashed border-slate-200 dark:border-zinc-800 rounded-lg px-3">
            No paths created yet.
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
                  className="group rounded-lg border border-slate-200/80 dark:border-zinc-800/80 bg-white/70 dark:bg-zinc-900/40 p-2.5 hover:border-indigo-500/40 transition-colors space-y-2"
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
                      className="opacity-70 hover:opacity-100 text-rose-500 p-0.5 shrink-0"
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
      </aside>

      {/* Main Builder Area */}
      <div className="flex-1 min-w-0 w-full p-4 sm:p-6 lg:p-8 pb-12">
        <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight flex items-center gap-2">
          <Wand2 className="w-6 h-6 text-indigo-500" />
          Build Automated Learning Path
        </h1>
        <p className="text-sm text-slate-500 dark:text-zinc-400 mt-1">
          Enter any domain, choose subtopics, preview your roadmap, and let LearnOS scrape docs, videos, concepts, and MCQs automatically.
        </p>
      </div>

      {/* Stepper */}
      <div className="flex items-center gap-2 text-xs">
        {["1. Domain", "2. Subtopics", "3. Preview Path"].map((label, idx) => {
          const active = step === idx + 1;
          const done = step > idx + 1;
          return (
            <div
              key={label}
              className={`px-3 py-1.5 rounded-full font-medium ${
                active
                  ? "bg-indigo-600 text-white"
                  : done
                    ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300"
                    : "bg-slate-100 dark:bg-zinc-800 text-slate-500"
              }`}
            >
              {label}
            </div>
          );
        })}
      </div>

      {error && (
        <div className="rounded-lg border border-rose-500/40 bg-rose-50 dark:bg-rose-950/30 px-4 py-2.5 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      {/* Step 1: Domain */}
      {step === 1 && (
        <form onSubmit={handleSuggestSubtopics} className="rounded-xl border border-slate-200 dark:border-zinc-800 p-6 space-y-5">
          <div>
            <label className="block text-sm font-medium mb-1.5">What domain do you want to learn?</label>
            <input
              required
              value={domain}
              onChange={(e) => setDomain(e.target.value)}
              placeholder="e.g. Backend, AI, Rust Programming, System Design, Kubernetes..."
              className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
            <div className="flex flex-wrap gap-2 mt-2.5">
              {["Backend", "AI & Machine Learning", "Rust Programming", "System Design", "DevOps & Docker"].map((preset) => (
                <button
                  key={preset}
                  type="button"
                  onClick={() => setDomain(preset)}
                  className="text-xs px-2.5 py-1 rounded-md border border-slate-200 dark:border-zinc-800 hover:border-indigo-500"
                >
                  {preset}
                </button>
              ))}
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white px-5 py-2.5 text-sm font-medium disabled:opacity-50"
          >
            <Sparkles className="w-4 h-4" />
            {loading ? "Discovering subtopics..." : "Find Subtopics"}
          </button>
        </form>
      )}

      {/* Step 2: Select Subtopics */}
      {step === 2 && (
        <div className="rounded-xl border border-slate-200 dark:border-zinc-800 p-6 space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">Select Subtopics for {domain}</h2>
            <button type="button" onClick={() => setStep(1)} className="text-xs text-slate-500 hover:underline">
              Change domain
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {subtopics.map((st) => {
              const checked = selectedNames.includes(st.name);
              return (
                <label
                  key={st.name}
                  className={`flex items-start gap-3 rounded-lg border p-3.5 cursor-pointer transition-colors ${
                    checked
                      ? "border-indigo-500 bg-indigo-50/50 dark:bg-indigo-500/10"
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
                        <ul className="mt-2.5 space-y-1.5 border-l-2 border-slate-200 dark:border-zinc-700 pl-3">
                          {st.topics.map((ct) => (
                            <li key={ct.name} className="text-xs">
                              <span className="font-medium text-slate-700 dark:text-zinc-200">{ct.name}:</span>{" "}
                              <span className="text-slate-500 dark:text-zinc-400">{ct.description}</span>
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
              placeholder="Add another subtopic (e.g. WebSockets, GraphQL)..."
              className="flex-1 rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm"
            />
            <button
              type="button"
              onClick={addCustomSubtopic}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-zinc-700 px-3 py-2 text-xs font-medium"
            >
              <Plus className="w-3.5 h-3.5" /> Add
            </button>
          </div>

          <button
            type="button"
            disabled={loading || selectedNames.length === 0}
            onClick={handlePreview}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white px-5 py-2.5 text-sm font-medium disabled:opacity-50"
          >
            {loading ? "Planning Roadmap..." : "Preview Learning Path"}
            <ArrowRight className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Step 3: Interactive Preview Before Creation */}
      {step === 3 && preview && (
        <div className="space-y-5">
          <div className="rounded-xl border border-indigo-500/40 bg-indigo-50/30 dark:bg-indigo-950/10 p-5 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-indigo-500">
                Curriculum Preview (Nothing Created Yet)
              </span>
              <button type="button" onClick={() => setStep(2)} className="text-xs text-slate-500 hover:underline">
                Edit subtopics
              </button>
            </div>
            <h2 className="text-xl font-semibold">{preview.subject_name}</h2>
            <p className="text-sm text-slate-600 dark:text-zinc-300">{preview.subject_description}</p>
          </div>

          <div className="space-y-4">
            {preview.modules.map((mod, mi) => (
              <div key={mi} className="rounded-xl border border-slate-200 dark:border-zinc-800 p-5 space-y-3">
                <div className="flex items-center gap-2">
                  <Layers className="w-4 h-4 text-indigo-500" />
                  <h3 className="text-base font-semibold">
                    Module {mi + 1}: {mod.name}
                  </h3>
                </div>
                <p className="text-xs text-slate-500">{mod.description}</p>
                <div className="divide-y divide-slate-100 dark:divide-zinc-800">
                  {mod.topics.map((t, ti) => (
                    <label key={ti} className="py-2.5 flex items-center justify-between gap-3 cursor-pointer">
                      <div className="flex items-start gap-3">
                        <input
                          type="checkbox"
                          checked={t.include}
                          onChange={() => togglePreviewTopic(mi, ti)}
                          className="mt-1"
                        />
                        <div>
                          <p className="text-sm font-medium">{t.name}</p>
                          <p className="text-xs text-slate-500">{t.description}</p>
                        </div>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <span
                          className={`text-[11px] px-2 py-0.5 rounded-full font-medium ${
                            t.in_library
                              ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300"
                              : "bg-indigo-50 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300"
                          }`}
                        >
                          {t.in_library ? "In Library" : "Will Scrape & Build"}
                        </span>
                        <span className="text-xs text-slate-400">{t.estimated_minutes}m</span>
                      </div>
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
            className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white px-6 py-2.5 text-sm font-semibold disabled:opacity-50"
          >
            <CheckCircle2 className="w-4 h-4" />
            {loading ? "Starting Build..." : "Confirm & Build Learning Path"}
          </button>
        </div>
      )}

      {/* Active Builds List (each path in its own card) */}
      {activeJobs.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-sm font-semibold text-slate-700 dark:text-zinc-200">
            Active Builds ({activeJobs.length})
          </h2>
          <div className="space-y-3">
            {activeJobs.map((job) => {
              const pct = job.total_topics > 0 ? Math.round((job.completed_topics / job.total_topics) * 100) : 100;
              const isReady = job.completed_topics > 0 || job.status !== "running";
              return (
                <div
                  key={job.job_id}
                  className="rounded-xl border border-slate-200 dark:border-zinc-800 p-5 space-y-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="text-base font-semibold">{job.subject_name}</h3>
                      <p className="text-xs text-slate-500 dark:text-zinc-400">
                        Status: <span className="font-medium capitalize">{job.status}</span> ·{" "}
                        {job.completed_topics} / {job.total_topics} topics built
                      </p>
                    </div>
                    <Link
                      href={`/subjects/${job.subject_slug}`}
                      className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-medium ${
                        isReady
                          ? "bg-indigo-600 hover:bg-indigo-700 text-white"
                          : "bg-slate-200 dark:bg-zinc-800 text-slate-500 pointer-events-none"
                      }`}
                    >
                      {isReady ? "Open Learning Path" : "Preparing Topic 1..."}
                      <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                  </div>
                  <div className="h-2 w-full rounded-full bg-slate-200 dark:bg-zinc-800 overflow-hidden">
                    <div
                      className="h-full bg-indigo-600 rounded-full transition-all"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      )}
        </div>
      </div>

      {/* Right Sidebar: Suggested CS Topics */}
      <aside className="w-full xl:w-80 2xl:w-96 shrink-0 border-t xl:border-t-0 xl:border-l border-slate-200 dark:border-zinc-800 bg-slate-50/40 dark:bg-zinc-900/20 xl:sticky xl:top-14 xl:h-[calc(100vh-3.5rem)] overflow-y-auto p-4 space-y-4">
        <div>
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-zinc-400">
            Suggested CS Topics
          </h2>
          <p className="text-[11px] text-slate-500 dark:text-zinc-400 mt-0.5">
            Click any topic to discover subtopics & build a path.
          </p>
        </div>

        <div className="space-y-4">
          {CS_SUGGESTIONS.map((group) => (
            <div key={group.category} className="space-y-1.5">
              <h3 className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 dark:text-zinc-500">
                {group.category}
              </h3>
              <div className="space-y-1.5">
                {group.items.map((item) => (
                  <button
                    key={item.title}
                    type="button"
                    disabled={loading}
                    onClick={() => startSuggestForDomain(item.title)}
                    className="w-full text-left rounded-lg border border-slate-200/80 dark:border-zinc-800 bg-white/70 dark:bg-zinc-900/40 p-2.5 hover:border-indigo-500/60 hover:bg-indigo-50/30 dark:hover:bg-indigo-950/10 transition-colors disabled:opacity-50"
                  >
                    <p className="text-xs font-semibold text-slate-800 dark:text-zinc-100">{item.title}</p>
                    <p className="text-[11px] text-slate-500 dark:text-zinc-400 mt-0.5 line-clamp-2">
                      {item.subtitle}
                    </p>
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      </aside>
    </div>
  );
}

