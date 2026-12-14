"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertTriangle, ArrowRight, Bookmark, CheckCircle2, Flame, Target } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/hooks/useAuth";
import type { BookmarkItem, ProgressOverview } from "@/types";

export default function DashboardPage() {
  const { user } = useAuth();
  const router = useRouter();
  const [overview, setOverview] = useState<ProgressOverview | null>(null);
  const [bookmarks, setBookmarks] = useState<BookmarkItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!user) {
      router.replace("/login");
      return;
    }
    Promise.all([
      apiFetch<ProgressOverview>("/progress/overview"),
      apiFetch<BookmarkItem[]>("/bookmarks"),
    ])
      .then(([ov, bms]) => {
        setOverview(ov);
        setBookmarks(bms);
      })
      .finally(() => setLoading(false));
  }, [user, router]);

  if (loading || !overview || !user) {
    return (
      <div className="space-y-4">
        <div className="h-8 w-64 animate-pulse rounded bg-slate-200 dark:bg-zinc-800" />
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-24 animate-pulse rounded-xl bg-slate-200 dark:bg-zinc-800" />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Welcome back, {user.name}</h1>
          <p className="text-sm text-slate-500 dark:text-zinc-400 mt-1">
            Active mode:{" "}
            <span className="font-medium text-indigo-600 dark:text-indigo-400">
              {user.preferred_learning_mode === "scratch" ? "Learn from Scratch" : "Revise What I Know"}
            </span>
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 self-start">
          <Link
            href="/build-path"
            className="inline-flex items-center gap-2 rounded-lg border border-indigo-500/40 text-indigo-600 dark:text-indigo-400 hover:bg-indigo-50 dark:hover:bg-indigo-500/10 px-4 py-2 text-sm font-medium"
          >
            Build Learning Path
          </Link>
          <Link
            href="/subjects"
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 text-sm font-medium"
          >
            Explore Subjects <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </div>

      {/* Key Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl border border-slate-200 dark:border-zinc-800 p-4">
          <div className="flex items-center justify-between text-xs text-slate-500 dark:text-zinc-400">
            <span>Topics Completed</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-500" />
          </div>
          <p className="text-2xl font-semibold mt-2">
            {overview.topics_completed} <span className="text-sm font-normal text-slate-400">/ {overview.total_topics}</span>
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-zinc-800 p-4">
          <div className="flex items-center justify-between text-xs text-slate-500 dark:text-zinc-400">
            <span>Learning Streak</span>
            <Flame className="w-4 h-4 text-amber-500" />
          </div>
          <p className="text-2xl font-semibold mt-2">{overview.learning_streak_days} days</p>
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-zinc-800 p-4">
          <div className="flex items-center justify-between text-xs text-slate-500 dark:text-zinc-400">
            <span>Practice Accuracy</span>
            <Target className="w-4 h-4 text-indigo-500" />
          </div>
          <p className="text-2xl font-semibold mt-2">{overview.practice_accuracy}%</p>
          <p className="text-xs text-slate-400 mt-0.5">{overview.questions_attempted} questions attempted</p>
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-zinc-800 p-4">
          <div className="flex items-center justify-between text-xs text-slate-500 dark:text-zinc-400">
            <span>Needs Revision</span>
            <AlertTriangle className="w-4 h-4 text-rose-500" />
          </div>
          <p className="text-2xl font-semibold mt-2">{overview.topics_needs_revision}</p>
        </div>
      </div>

      {/* Today's Learning & Weak Areas */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <section className="lg:col-span-2 rounded-xl border border-slate-200 dark:border-zinc-800 p-5 space-y-4">
          <div>
            <h2 className="text-base font-semibold">Today&apos;s Learning</h2>
            <p className="text-xs text-slate-500 dark:text-zinc-400">
              Rule-based recommendations from your progress and weak areas
            </p>
          </div>
          {overview.todays_learning.length === 0 ? (
            <p className="text-sm text-slate-500 dark:text-zinc-400">
              No recommendations yet. Open a subject to begin!
            </p>
          ) : (
            <div className="space-y-2.5">
              {overview.todays_learning.map((item, idx) => (
                <Link
                  key={idx}
                  href={item.href}
                  className="flex items-center justify-between rounded-lg border border-slate-200 dark:border-zinc-800 p-3.5 hover:bg-slate-50 dark:hover:bg-zinc-900/60 transition-colors"
                >
                  <div>
                    <span className="inline-block text-[11px] uppercase tracking-wider font-medium text-indigo-600 dark:text-indigo-400">
                      {item.kind}
                    </span>
                    <p className="text-sm font-medium mt-0.5">{item.title}</p>
                    <p className="text-xs text-slate-500 dark:text-zinc-400">{item.subtitle}</p>
                  </div>
                  <ArrowRight className="w-4 h-4 text-slate-400 shrink-0" />
                </Link>
              ))}
            </div>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 dark:border-zinc-800 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">Bookmarks</h2>
            <Link href="/bookmarks" className="text-xs text-indigo-500 hover:underline">
              View all
            </Link>
          </div>
          {bookmarks.length === 0 ? (
            <p className="text-sm text-slate-500 dark:text-zinc-400">
              Bookmark lessons or topics for quick revision.
            </p>
          ) : (
            <ul className="space-y-2">
              {bookmarks.slice(0, 5).map((bm) => (
                <li key={bm.id}>
                  <Link
                    href={bm.href}
                    className="flex items-center gap-2 text-sm text-slate-700 dark:text-zinc-300 hover:text-indigo-500 truncate"
                  >
                    <Bookmark className="w-3.5 h-3.5 shrink-0 text-indigo-500" />
                    <span className="truncate">{bm.title}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}

          <div className="pt-4 border-t border-slate-200 dark:border-zinc-800">
            <h3 className="text-sm font-semibold mb-2">Weak Areas</h3>
            {overview.weak_areas.length === 0 ? (
              <p className="text-xs text-slate-500 dark:text-zinc-400">
                No weak areas flagged yet. Attempt practice questions to measure mastery.
              </p>
            ) : (
              <ul className="space-y-2">
                {overview.weak_areas.map((wa) => (
                  <li key={wa.topic_id} className="flex items-center justify-between text-xs">
                    <span className="truncate">{wa.topic_name}</span>
                    <span className="font-mono text-rose-500">{wa.mastery_score.toFixed(0)}%</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}

