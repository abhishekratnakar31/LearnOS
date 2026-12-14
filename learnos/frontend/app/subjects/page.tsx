"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { BookOpen, Clock, Search, Trash2, Wand2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { Subject } from "@/types";

export default function SubjectsPage() {
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [myPathSubjectIds, setMyPathSubjectIds] = useState<Set<number>>(new Set());
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState<string>("all");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      apiFetch<Subject[]>("/subjects"),
      apiFetch<{ subject_id: number }[]>("/paths/my").catch(() => []),
    ])
      .then(([subjs, myPaths]) => {
        setSubjects(subjs);
        setMyPathSubjectIds(new Set(myPaths.map((p) => p.subject_id)));
      })
      .finally(() => setLoading(false));
  }, []);

  const handleDeletePath = async (e: React.MouseEvent, subjectId: number, name: string) => {
    e.preventDefault();
    e.stopPropagation();
    if (!window.confirm(`Delete "${name}"? This cannot be undone.`)) return;
    await apiFetch(`/paths/subjects/${subjectId}`, { method: "DELETE" });
    setSubjects((prev) => prev.filter((s) => s.id !== subjectId));
  };

  const categories = useMemo(() => {
    const cats = Array.from(new Set(subjects.map((s) => s.category)));
    return ["all", ...cats];
  }, [subjects]);

  const filtered = useMemo(() => {
    return subjects.filter((s) => {
      const matchesCat = category === "all" || s.category === category;
      const q = search.trim().toLowerCase();
      const matchesSearch =
        !q || s.name.toLowerCase().includes(q) || s.description.toLowerCase().includes(q);
      return matchesCat && matchesSearch;
    });
  }, [subjects, category, search]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Subjects</h1>
          <p className="text-sm text-slate-500 dark:text-zinc-400 mt-1">
            Explore your unified curriculum or auto-build a new learning path for any domain.
          </p>
        </div>
        <Link
          href="/build-path"
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 text-sm font-medium self-start"
        >
          <Wand2 className="w-4 h-4" /> Build Learning Path
        </Link>
      </div>

      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search subjects..."
            className="w-full rounded-lg border border-slate-200 dark:border-zinc-800 bg-transparent pl-9 pr-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="rounded-lg border border-slate-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 px-3 py-2 text-sm"
        >
          {categories.map((c) => (
            <option key={c} value={c}>
              {c === "all" ? "All Categories" : c}
            </option>
          ))}
        </select>
      </div>

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <div key={i} className="h-44 animate-pulse rounded-xl bg-slate-200 dark:bg-zinc-800" />
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 dark:border-zinc-800 p-10 text-center text-sm text-slate-500">
          No subjects match your filter.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filtered.map((subj) => (
            <Link
              key={subj.id}
              href={`/subjects/${subj.slug}`}
              className="group rounded-xl border border-slate-200 dark:border-zinc-800 p-5 flex flex-col justify-between hover:border-indigo-500/60 transition-colors"
            >
              <div>
                <div className="flex items-center justify-between gap-2 mb-3">
                  <span className="text-[11px] font-medium uppercase tracking-wider px-2 py-0.5 rounded bg-slate-100 dark:bg-zinc-800 text-slate-600 dark:text-zinc-300">
                    {subj.category}
                  </span>
                  <div className="flex items-center gap-1.5">
                    {subj.is_sample && (
                      <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-indigo-50 dark:bg-indigo-500/15 text-indigo-600 dark:text-indigo-400">
                        Sample
                      </span>
                    )}
                    {myPathSubjectIds.has(subj.id) && (
                      <button
                        type="button"
                        onClick={(e) => handleDeletePath(e, subj.id, subj.name)}
                        className="p-1 rounded text-slate-400 hover:text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/30 transition-colors"
                        title="Delete learning path"
                        aria-label={`Delete ${subj.name}`}
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                </div>
                <h2 className="text-base font-semibold group-hover:text-indigo-500 transition-colors flex items-center gap-2">
                  <BookOpen className="w-4 h-4 text-indigo-500 shrink-0" />
                  <span>{subj.name}</span>
                </h2>
                <p className="text-xs text-slate-500 dark:text-zinc-400 mt-2 line-clamp-2">
                  {subj.description}
                </p>
              </div>

              <div className="mt-5 pt-3 border-t border-slate-100 dark:border-zinc-800/80 space-y-2">
                <div className="flex items-center justify-between text-xs text-slate-500 dark:text-zinc-400">
                  <span>{subj.total_topics} topics</span>
                  <span className="inline-flex items-center gap-1">
                    <Clock className="w-3.5 h-3.5" /> {Math.round(subj.estimated_minutes / 60)}h
                  </span>
                </div>
                <div className="h-1.5 w-full rounded-full bg-slate-100 dark:bg-zinc-800 overflow-hidden">
                  <div
                    className="h-full bg-indigo-500 rounded-full transition-all"
                    style={{ width: `${subj.progress_percentage}%` }}
                  />
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

