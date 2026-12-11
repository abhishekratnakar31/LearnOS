"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Target, XCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { Topic } from "@/types";

interface PracticeHistoryItem {
  id: number;
  question_id: number;
  question_text: string;
  topic_id: number;
  is_correct: boolean;
  attempted_at: string;
}

export default function PracticeHubPage() {
  const [topics, setTopics] = useState<Topic[]>([]);
  const [history, setHistory] = useState<PracticeHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      apiFetch<Topic[]>("/topics"),
      apiFetch<PracticeHistoryItem[]>("/practice/history?limit=15"),
    ])
      .then(([ts, hist]) => {
        setTopics(ts.filter((t) => t.question_count > 0));
        setHistory(hist);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="h-64 animate-pulse rounded-xl bg-slate-200 dark:bg-zinc-800" />;
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Practice Engine</h1>
        <p className="text-sm text-slate-500 dark:text-zinc-400 mt-1">
          Select a topic to practice MCQs with instant explanations and mastery updates.
        </p>
      </div>

      <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {topics.length === 0 ? (
          <p className="text-sm text-slate-500">No topics have practice questions yet.</p>
        ) : (
          topics.map((t) => (
            <Link
              key={t.id}
              href={`/practice/${t.id}`}
              className="rounded-xl border border-slate-200 dark:border-zinc-800 p-5 hover:border-indigo-500 transition-colors space-y-2"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs capitalize text-indigo-500 font-medium">{t.difficulty}</span>
                <span className="text-xs text-slate-400">{t.question_count} questions</span>
              </div>
              <h2 className="text-base font-semibold flex items-center gap-2">
                <Target className="w-4 h-4 text-indigo-500" />
                {t.name}
              </h2>
              <p className="text-xs text-slate-500 dark:text-zinc-400 line-clamp-2">{t.description}</p>
            </Link>
          ))
        )}
      </section>

      <section className="space-y-3">
        <h2 className="text-base font-semibold">Recent Practice Attempts</h2>
        {history.length === 0 ? (
          <p className="text-sm text-slate-500">No practice attempts yet.</p>
        ) : (
          <div className="rounded-xl border border-slate-200 dark:border-zinc-800 divide-y divide-slate-200 dark:divide-zinc-800">
            {history.map((item) => (
              <div key={item.id} className="px-4 py-3 flex items-center justify-between gap-4 text-sm">
                <div className="flex items-center gap-2.5 min-w-0">
                  {item.is_correct ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                  ) : (
                    <XCircle className="w-4 h-4 text-rose-500 shrink-0" />
                  )}
                  <span className="truncate">{item.question_text}</span>
                </div>
                <span className="text-xs text-slate-400 shrink-0">
                  {new Date(item.attempted_at).toLocaleDateString()}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

