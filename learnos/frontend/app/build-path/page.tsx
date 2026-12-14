"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, CheckCircle2, Layers, Plus, Sparkles, Wand2 } from "lucide-react";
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

export default function BuildPathPage() {
  const { user, loading: authLoading } = useAuth();
  const router = useRouter();
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [domain, setDomain] = useState("");
  const [mode, setMode] = useState<"scratch" | "revision">(
    user?.preferred_learning_mode || "scratch"
  );
  const [subtopics, setSubtopics] = useState<SubtopicOption[]>([]);
  const [selectedNames, setSelectedNames] = useState<string[]>([]);
  const [customSubtopic, setCustomSubtopic] = useState("");
  const [preview, setPreview] = useState<PreviewData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeJobs, setActiveJobs] = useState<ActiveJob[]>([]);

  useEffect(() => {
    if (!authLoading && !user) {
      router.replace("/login");
    }
  }, [authLoading, user, router]);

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
    const timer = setInterval(fetchActiveJobs, 3000);
    return () => clearInterval(timer);
  }, [user]);

  const handleSuggestSubtopics = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!domain.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<{ subtopics: SubtopicOption[] }>("/paths/suggest-subtopics", {
        method: "POST",
        body: JSON.stringify({ domain: domain.trim(), learning_mode: mode }),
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
    <div className="max-w-4xl mx-auto space-y-6 pb-12">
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

          <div>
            <label className="block text-sm font-medium mb-2">Learning Mode</label>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {(["scratch", "revision"] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setMode(m)}
                  className={`text-left rounded-lg border p-3 ${
                    mode === m
                      ? "border-indigo-500 bg-indigo-50/50 dark:bg-indigo-500/10"
                      : "border-slate-200 dark:border-zinc-800"
                  }`}
                >
                  <p className="text-sm font-medium">
                    {m === "scratch" ? "Learn from Scratch" : "Revise What I Know"}
                  </p>
                  <p className="text-xs text-slate-500 mt-0.5">
                    {m === "scratch"
                      ? "Starts from prerequisites and builds step-by-step."
                      : "Focuses on core concepts, summaries, and practice."}
                  </p>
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
  );
}

