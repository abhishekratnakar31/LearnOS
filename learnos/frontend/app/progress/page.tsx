"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import type { ProgressOverview, SubjectProgress } from "@/types";

export default function ProgressPage() {
  const [overview, setOverview] = useState<ProgressOverview | null>(null);
  const [subjects, setSubjects] = useState<SubjectProgress[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      apiFetch<ProgressOverview>("/progress/overview"),
      apiFetch<SubjectProgress[]>("/progress/subjects"),
    ])
      .then(([ov, sp]) => {
        setOverview(ov);
        setSubjects(sp);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading || !overview) {
    return <div className="h-64 animate-pulse rounded-xl bg-slate-200 dark:bg-zinc-800" />;
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Learning Analytics</h1>
        <p className="text-sm text-slate-500 dark:text-zinc-400 mt-1">
          Transparent progress and mastery metrics across subjects. Lesson completion is tracked separately from practice mastery.
        </p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl border border-slate-200 dark:border-zinc-800 p-4">
          <p className="text-xs text-slate-500">Subjects Started</p>
          <p className="text-xl font-semibold mt-1">{overview.subjects_started} / {overview.total_subjects}</p>
        </div>
        <div className="rounded-xl border border-slate-200 dark:border-zinc-800 p-4">
          <p className="text-xs text-slate-500">Topics In Progress</p>
          <p className="text-xl font-semibold mt-1">{overview.topics_in_progress}</p>
        </div>
        <div className="rounded-xl border border-slate-200 dark:border-zinc-800 p-4">
          <p className="text-xs text-slate-500">Practice Accuracy</p>
          <p className="text-xl font-semibold mt-1">{overview.practice_accuracy}%</p>
        </div>
        <div className="rounded-xl border border-slate-200 dark:border-zinc-800 p-4">
          <p className="text-xs text-slate-500">Needs Revision</p>
          <p className="text-xl font-semibold mt-1 text-rose-500">{overview.topics_needs_revision}</p>
        </div>
      </div>

      <section className="space-y-3">
        <h2 className="text-base font-semibold">Subject Breakdown</h2>
        <div className="rounded-xl border border-slate-200 dark:border-zinc-800 divide-y divide-slate-200 dark:divide-zinc-800">
          {subjects.map((s) => (
            <div key={s.subject_id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <Link href={`/subjects/${s.subject_slug}`} className="font-medium text-sm hover:text-indigo-500">
                  {s.subject_name}
                </Link>
                <p className="text-xs text-slate-500 mt-0.5">
                  {s.completed_topics}/{s.total_topics} completed · {s.needs_revision_topics} needs revision
                </p>
              </div>
              <div className="flex items-center gap-4 sm:w-72">
                <div className="flex-1 h-2 rounded-full bg-slate-100 dark:bg-zinc-800 overflow-hidden">
                  <div className="h-full bg-indigo-500 rounded-full" style={{ width: `${s.progress_percentage}%` }} />
                </div>
                <span className="text-xs font-mono w-24 text-right">
                  Mastery {s.average_mastery}%
                </span>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

