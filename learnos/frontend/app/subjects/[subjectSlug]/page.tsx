"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  Circle,
  Clock,
  Flag,
  HelpCircle,
  Layers,
  Sparkles,
  Trash2,
  TrendingUp,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { SubjectDetail, Topic } from "@/types";

export default function SubjectDetailPage() {
  const params = useParams<{ subjectSlug: string }>();
  const router = useRouter();
  const [subject, setSubject] = useState<SubjectDetail | null>(null);
  const [canDelete, setCanDelete] = useState(false);
  const [buildJob, setBuildJob] = useState<{
    status: string;
    total_topics: number;
    completed_topics: number;
    estimated_seconds_remaining: number;
    error_message?: string;
  } | null>(null);
  const [loading, setLoading] = useState(true);
  const [organizing, setOrganizing] = useState(false);
  const [synthesizing, setSynthesizing] = useState(false);

  const loadSubject = async () => {
    const [data, myPaths] = await Promise.all([
      apiFetch<SubjectDetail>(`/subjects/${params.subjectSlug}`),
      apiFetch<{ subject_id: number }[]>("/paths/my").catch(() => []),
    ]);
    setSubject(data);
    setCanDelete(myPaths.some((p) => p.subject_id === data.id));
    const job = await apiFetch<{
      status: string;
      total_topics: number;
      completed_topics: number;
      estimated_seconds_remaining: number;
      error_message?: string;
    }>(`/paths/subjects/${data.id}/job`);
    setBuildJob(job);
    return { data, job };
  };

  const handleDelete = async () => {
    if (!subject) return;
    if (!window.confirm(`Delete "${subject.name}"? This cannot be undone.`)) return;
    await apiFetch(`/paths/subjects/${subject.id}`, { method: "DELETE" });
    router.push("/subjects");
  };

  const handleOrganize = async () => {
    if (!subject) return;
    setOrganizing(true);
    try {
      await apiFetch(`/paths/subjects/${subject.id}/organize`, { method: "POST" });
      await loadSubject();
    } finally {
      setOrganizing(false);
    }
  };

  const handleSynthesizeSubject = async () => {
    if (!subject) return;
    setSynthesizing(true);
    try {
      await apiFetch(`/paths/subjects/${subject.id}/synthesize`, { method: "POST" });
      await loadSubject();
    } finally {
      setSynthesizing(false);
    }
  };

  useEffect(() => {
    loadSubject().finally(() => setLoading(false));
  }, [params.subjectSlug]);

  useEffect(() => {
    if (!buildJob || buildJob.status !== "running") return;
    const timer = setInterval(() => {
      loadSubject();
    }, 3000);
    return () => clearInterval(timer);
  }, [buildJob?.status, params.subjectSlug]);

  const { totalLessons, totalQuestions, resumeTopic } = useMemo(() => {
    if (!subject) return { totalLessons: 0, totalQuestions: 0, resumeTopic: null as Topic | null };
    const allTopics = subject.modules.flatMap((m) => m.topics);
    const lessons = allTopics.reduce((acc, t) => acc + t.lesson_count, 0);
    const questions = allTopics.reduce((acc, t) => acc + t.question_count, 0);
    const nextIncomplete = allTopics.find((t) => t.status !== "completed") || allTopics[0] || null;
    return { totalLessons: lessons, totalQuestions: questions, resumeTopic: nextIncomplete };
  }, [subject]);

  if (loading) {
    return (
      <div className="max-w-4xl mx-auto space-y-4">
        <div className="h-56 animate-pulse rounded-2xl bg-slate-200 dark:bg-zinc-800" />
        <div className="h-44 animate-pulse rounded-xl bg-slate-200 dark:bg-zinc-800" />
      </div>
    );
  }

  if (!subject) {
    return <p className="text-sm text-slate-500">Subject not found.</p>;
  }

  const totalHours = Math.max(1, Math.round(subject.estimated_minutes / 60));

  return (
    <div className="max-w-4xl mx-auto space-y-6 pb-12">
      <div className="flex items-center justify-between gap-3">
        <Link
          href="/subjects"
          className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-indigo-500"
        >
          <ArrowLeft className="w-4 h-4" /> Back to Subjects
        </Link>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={synthesizing || buildJob?.status === "running"}
            onClick={handleSynthesizeSubject}
            className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/40 text-emerald-600 dark:text-emerald-400 hover:bg-emerald-50 dark:hover:bg-emerald-500/10 px-3 py-1.5 text-xs font-medium disabled:opacity-50"
          >
            <Sparkles className="w-3.5 h-3.5" />{" "}
            {synthesizing || buildJob?.status === "running"
              ? "Synthesizing..."
              : "Rewrite & Enrich Content"}
          </button>
          <button
            type="button"
            disabled={organizing}
            onClick={handleOrganize}
            className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-500/40 text-indigo-600 dark:text-indigo-400 hover:bg-indigo-50 dark:hover:bg-indigo-500/10 px-3 py-1.5 text-xs font-medium disabled:opacity-50"
          >
            <Sparkles className="w-3.5 h-3.5" /> {organizing ? "Organizing..." : "Auto-Organize"}
          </button>
          <button
            type="button"
            onClick={handleDelete}
            className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/40 text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/30 px-3 py-1.5 text-xs font-medium"
          >
            <Trash2 className="w-3.5 h-3.5" /> Delete Subject
          </button>
        </div>
      </div>

      {/* Hero Course Banner */}
      <div className="rounded-2xl bg-gradient-to-br from-blue-900 via-indigo-900 to-slate-900 text-white p-6 sm:p-8 shadow-sm border border-blue-800/40 space-y-5">
        <div className="flex items-start justify-between gap-4">
          <div className="w-12 h-12 rounded-xl bg-white/95 text-indigo-700 flex items-center justify-center shadow-sm">
            <Layers className="w-6 h-6" />
          </div>
          <div className="flex items-center gap-2">
            <span className="text-xs font-medium px-3 py-1 rounded-full bg-white/15 backdrop-blur">
              {subject.category}
            </span>
            {subject.is_sample && (
              <span className="text-xs font-medium px-3 py-1 rounded-full bg-amber-400/20 text-amber-200">
                Sample
              </span>
            )}
          </div>
        </div>

        <div className="space-y-2">
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">{subject.name}</h1>
          <p className="text-sm text-blue-100/85 leading-relaxed max-w-3xl">
            {subject.description}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-blue-100/90">
          <span className="inline-flex items-center gap-1.5">
            <BookOpen className="w-3.5 h-3.5" /> {totalLessons || subject.total_topics} Lessons
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Clock className="w-3.5 h-3.5" /> {totalHours} {totalHours === 1 ? "Hour" : "Hours"}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <HelpCircle className="w-3.5 h-3.5" /> {totalQuestions} Questions
          </span>
          <span className="inline-flex items-center gap-1.5 capitalize">
            <TrendingUp className="w-3.5 h-3.5" /> {subject.difficulty}
          </span>
        </div>

        {/* Progress + Resume CTA */}
        <div className="pt-2 flex flex-col sm:flex-row sm:items-center gap-4">
          <div className="flex-1 space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-emerald-300">
                Your Progress : {subject.progress_percentage}% Completed
              </span>
              <Flag className="w-3.5 h-3.5 text-blue-200/70" />
            </div>
            <div className="h-2 w-full rounded-full bg-white/20 overflow-hidden">
              <div
                className="h-full bg-emerald-400 rounded-full transition-all"
                style={{ width: `${subject.progress_percentage}%` }}
              />
            </div>
          </div>

          {resumeTopic && (
            <Link
              href={`/subjects/${subject.slug}/topics/${resumeTopic.slug}`}
              className="inline-flex items-center justify-center rounded-lg bg-blue-500 hover:bg-blue-400 text-white px-6 py-2.5 text-sm font-semibold shadow-sm transition-colors shrink-0"
            >
              {subject.completed_topics > 0 ? "Resume" : "Start Learning"}
            </Link>
          )}
        </div>
      </div>

      {/* Live Build Progress Banner (when path is still building in background) */}
      {buildJob && buildJob.total_topics > 0 && buildJob.status === "running" && (
        <div className="rounded-xl border border-indigo-500/40 bg-indigo-50/40 dark:bg-indigo-950/20 p-4 space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="font-semibold text-indigo-600 dark:text-indigo-400">
              Building Curriculum Content: {buildJob.completed_topics} / {buildJob.total_topics} topics built
            </span>
            <span className="text-slate-500 dark:text-zinc-400 font-mono">
              Est. ~{Math.max(1, Math.ceil(buildJob.estimated_seconds_remaining / 60))} min remaining
            </span>
          </div>
          <div className="h-2 w-full rounded-full bg-slate-200 dark:bg-zinc-800 overflow-hidden">
            <div
              className="h-full bg-indigo-500 rounded-full transition-all"
              style={{
                width: `${Math.round((buildJob.completed_topics / buildJob.total_topics) * 100)}%`,
              }}
            />
          </div>
        </div>
      )}

      {/* Numbered Module Cards */}
      {subject.modules.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 dark:border-zinc-800 p-8 text-center text-sm text-slate-500">
          No modules added yet. Admins can add modules and topics from the Admin CMS.
        </div>
      ) : (
        <div className="space-y-4">
          {subject.modules.map((mod, modIdx) => {
            const modTotal = mod.topics.length;
            const modDone = mod.topics.filter((t) => t.status === "completed").length;
            const modPct = modTotal > 0 ? Math.round((modDone / modTotal) * 100) : 0;

            return (
              <section
                key={mod.id}
                className="rounded-xl border border-slate-200 dark:border-zinc-800 bg-slate-50/70 dark:bg-zinc-900/70 p-6 space-y-4"
              >
                <div className="flex items-start gap-4">
                  <div className="w-9 h-9 rounded-full bg-slate-200 dark:bg-zinc-800 text-slate-700 dark:text-zinc-200 flex items-center justify-center text-sm font-semibold shrink-0">
                    {modIdx + 1}
                  </div>
                  <div className="space-y-1.5 flex-1">
                    <h2 className="text-lg font-semibold tracking-tight">{mod.name}</h2>
                    {mod.description && (
                      <p className="text-xs sm:text-sm text-slate-500 dark:text-zinc-400 leading-relaxed">
                        {mod.description}
                      </p>
                    )}
                    <p className="text-xs font-medium text-emerald-500 pt-1">
                      {modPct}% Completed
                    </p>
                  </div>
                </div>

                <ul className="space-y-2.5 pl-13 sm:pl-13 ml-12">
                  {mod.topics.map((topic) => {
                    const isDone = topic.status === "completed";
                    const needsRev = topic.status === "needs_revision";
                    return (
                      <li key={topic.id} className="flex items-center justify-between gap-3">
                        <Link
                          href={`/subjects/${subject.slug}/topics/${topic.slug}`}
                          className="inline-flex items-center gap-3 text-sm text-blue-600 dark:text-blue-400 hover:underline min-w-0"
                        >
                          {isDone ? (
                            <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                          ) : (
                            <Circle
                              className={`w-4 h-4 shrink-0 ${
                                needsRev
                                  ? "text-rose-400"
                                  : "text-slate-300 dark:text-zinc-700"
                              }`}
                            />
                          )}
                          <span className="truncate">{topic.name}</span>
                        </Link>
                        <div className="flex items-center gap-2 shrink-0">
                          {topic.lesson_count === 0 && buildJob?.status === "running" ? (
                            <span className="text-[10px] px-2 py-0.5 rounded-full bg-amber-50 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300 font-medium">
                              Building...
                            </span>
                          ) : topic.lesson_count > 0 ? (
                            <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300 font-medium">
                              {topic.lesson_count} parts
                            </span>
                          ) : null}
                          <span className="text-xs text-slate-400">{topic.estimated_minutes}m</span>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </section>
            );
          })}
        </div>
      )}
    </div>
  );
}
