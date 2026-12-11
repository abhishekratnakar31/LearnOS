"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ClipboardCheck, Clock } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { AssessmentItem } from "@/types";

interface HistoryItem {
  attempt_id: number;
  assessment_id: number;
  assessment_title: string;
  score: number;
  max_score: number;
  percentage: number;
  submitted_at: string | null;
}

export default function AssessmentsPage() {
  const [assessments, setAssessments] = useState<AssessmentItem[]>([]);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      apiFetch<AssessmentItem[]>("/assessments"),
      apiFetch<HistoryItem[]>("/assessments/history"),
    ])
      .then(([a, h]) => {
        setAssessments(a);
        setHistory(h);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="h-64 animate-pulse rounded-xl bg-slate-200 dark:bg-zinc-800" />;
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Assessments</h1>
        <p className="text-sm text-slate-500 dark:text-zinc-400 mt-1">
          Timed checkpoints to evaluate your topic understanding and update mastery.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {assessments.map((a) => (
          <div key={a.id} className="rounded-xl border border-slate-200 dark:border-zinc-800 p-5 flex flex-col justify-between gap-4">
            <div>
              <h2 className="text-base font-semibold flex items-center gap-2">
                <ClipboardCheck className="w-4 h-4 text-indigo-500" />
                {a.title}
              </h2>
              <p className="text-xs text-slate-500 dark:text-zinc-400 mt-1">{a.description}</p>
            </div>
            <div className="flex items-center justify-between pt-3 border-t border-slate-100 dark:border-zinc-800">
              <div className="flex items-center gap-3 text-xs text-slate-500">
                <span className="inline-flex items-center gap-1">
                  <Clock className="w-3.5 h-3.5" /> {a.duration_minutes}m
                </span>
                <span>{a.question_count} questions · {a.total_marks} marks</span>
              </div>
              <Link
                href={`/assessments/${a.id}`}
                className="rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white px-3.5 py-1.5 text-xs font-medium"
              >
                Start
              </Link>
            </div>
          </div>
        ))}
      </div>

      <section className="space-y-3">
        <h2 className="text-base font-semibold">Assessment History</h2>
        {history.length === 0 ? (
          <p className="text-sm text-slate-500">No completed assessments yet.</p>
        ) : (
          <div className="rounded-xl border border-slate-200 dark:border-zinc-800 divide-y divide-slate-200 dark:divide-zinc-800">
            {history.map((h) => (
              <div key={h.attempt_id} className="px-4 py-3 flex items-center justify-between text-sm">
                <span>{h.assessment_title}</span>
                <span className="font-mono text-xs">
                  {h.score} / {h.max_score} ({h.percentage}%)
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

