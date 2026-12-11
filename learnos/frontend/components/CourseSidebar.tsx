"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Check, ChevronDown, ChevronRight, Layers, Menu, X } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { LessonSummary, SubjectDetail } from "@/types";

interface CourseSidebarProps {
  subjectSlug: string;
  activeTopicSlug?: string | null;
  activeLessons?: LessonSummary[];
  activeTab?: string | null;
  onSelectLesson?: (lessonId: number) => void;
  onSelectMcq?: () => void;
}

export function CourseSidebar({
  subjectSlug,
  activeTopicSlug,
  activeLessons = [],
  activeTab,
  onSelectLesson,
  onSelectMcq,
}: CourseSidebarProps) {
  const [subject, setSubject] = useState<SubjectDetail | null>(null);
  const [expandedModules, setExpandedModules] = useState<Record<number, boolean>>({});
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    apiFetch<SubjectDetail>(`/subjects/${subjectSlug}`).then((data) => {
      setSubject(data);
      const initialExpanded: Record<number, boolean> = {};
      data.modules.forEach((m, idx) => {
        const containsActive = m.topics.some((t) => t.slug === activeTopicSlug);
        initialExpanded[m.id] = containsActive || idx === 0;
      });
      setExpandedModules(initialExpanded);
    });
  }, [subjectSlug, activeTopicSlug]);

  if (!subject) {
    return (
      <aside className="hidden lg:block w-72 shrink-0 border-r border-slate-200 dark:border-zinc-800 pr-4">
        <div className="h-64 animate-pulse rounded-xl bg-slate-200 dark:bg-zinc-800" />
      </aside>
    );
  }

  const toggleModule = (modId: number) => {
    setExpandedModules((prev) => ({ ...prev, [modId]: !prev[modId] }));
  };

  const sidebarBody = (
    <div className="flex flex-col h-full">
      {/* Subject Header */}
      <div className="p-4 border-b border-slate-200 dark:border-zinc-800 space-y-3">
        <div className="flex items-start gap-3">
          <div className="w-10 h-10 rounded-lg bg-indigo-100 dark:bg-indigo-500/15 text-indigo-600 dark:text-indigo-400 flex items-center justify-center shrink-0">
            <Layers className="w-5 h-5" />
          </div>
          <div className="min-w-0 flex-1">
            <h2 className="text-sm font-semibold truncate">{subject.name}</h2>
            <Link
              href={`/subjects/${subject.slug}`}
              className="inline-flex items-center gap-1 text-xs text-blue-600 dark:text-blue-400 hover:underline mt-0.5"
            >
              <span>View full syllabus</span>
              <ArrowUpRight className="w-3 h-3" />
            </Link>
          </div>
        </div>

        <div className="space-y-1.5">
          <div className="h-1.5 w-full rounded-full bg-slate-200 dark:bg-zinc-800 overflow-hidden">
            <div
              className="h-full bg-emerald-500 rounded-full transition-all"
              style={{ width: `${subject.progress_percentage}%` }}
            />
          </div>
          <p className="text-[11px] text-slate-500 dark:text-zinc-400">
            {subject.progress_percentage}% Completed
          </p>
        </div>
      </div>

      {/* Collapsible Modules, Topics & Subtopics */}
      <div className="flex-1 overflow-y-auto py-2">
        {subject.modules.map((mod) => {
          const isOpen = Boolean(expandedModules[mod.id]);
          return (
            <div key={mod.id} className="border-b border-slate-100 dark:border-zinc-800/70 last:border-b-0">
              <button
                type="button"
                onClick={() => toggleModule(mod.id)}
                className="w-full flex items-center gap-2 px-3 py-2.5 text-left text-xs font-semibold text-slate-800 dark:text-zinc-200 hover:bg-slate-100 dark:hover:bg-zinc-900/70 transition-colors"
              >
                {isOpen ? (
                  <ChevronDown className="w-4 h-4 text-slate-400 shrink-0" />
                ) : (
                  <ChevronRight className="w-4 h-4 text-slate-400 shrink-0" />
                )}
                <span className="truncate">{mod.name}</span>
              </button>

              {isOpen && (
                <ul className="pb-2 space-y-0.5">
                  {mod.topics.map((t) => {
                    const isActive = t.slug === activeTopicSlug;
                    const isDone = t.status === "completed";
                    return (
                      <li key={t.id}>
                        <Link
                          href={`/subjects/${subject.slug}/topics/${t.slug}`}
                          onClick={() => setMobileOpen(false)}
                          className={`flex items-center justify-between gap-2 pl-7 pr-3 py-2 text-xs transition-colors ${
                            isActive
                              ? "bg-indigo-50/70 dark:bg-indigo-500/10 text-indigo-700 dark:text-indigo-300 font-semibold"
                              : "text-slate-600 dark:text-zinc-400 hover:bg-slate-100 dark:hover:bg-zinc-900/50"
                          }`}
                        >
                          <span className="truncate">{t.name}</span>
                          {isDone && <Check className="w-3.5 h-3.5 text-emerald-500 shrink-0" />}
                        </Link>

                        {/* Bite-sized Subtopics + Code Examples + Practice MCQs for the active topic */}
                        {isActive && activeLessons.length > 0 && (
                          <ul className="pl-9 pr-2 py-1 space-y-0.5 border-l border-slate-200 dark:border-zinc-800 ml-7">
                            {activeLessons.map((l) => {
                              const isCode = l.title.toLowerCase().includes("code example");
                              const selected = activeTab === `lesson-${l.id}`;
                              return (
                                <li key={l.id}>
                                  <button
                                    type="button"
                                    onClick={() => {
                                      onSelectLesson?.(l.id);
                                      setMobileOpen(false);
                                    }}
                                    className={`w-full flex items-center justify-between gap-2 px-2 py-1.5 rounded text-[11px] text-left transition-colors ${
                                      selected
                                        ? "bg-indigo-600/15 text-indigo-400 font-medium"
                                        : "text-slate-500 dark:text-zinc-400 hover:text-slate-800 dark:hover:text-zinc-200"
                                    }`}
                                  >
                                    <span className="truncate">{l.title}</span>
                                    <span
                                      className={`text-[9px] px-1.5 py-0.5 rounded-full shrink-0 font-medium ${
                                        isCode
                                          ? "bg-amber-50 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300"
                                          : "bg-purple-50 text-purple-700 dark:bg-purple-500/15 dark:text-purple-300"
                                      }`}
                                    >
                                      {isCode ? "Code" : "Concept"}
                                    </span>
                                  </button>
                                </li>
                              );
                            })}

                            {t.question_count > 0 && (
                              <li>
                                <button
                                  type="button"
                                  onClick={() => {
                                    onSelectMcq?.();
                                    setMobileOpen(false);
                                  }}
                                  className={`w-full flex items-center justify-between gap-2 px-2 py-1.5 rounded text-[11px] text-left transition-colors ${
                                    activeTab === "mcq"
                                      ? "bg-blue-600/15 text-blue-400 font-medium"
                                      : "text-slate-500 dark:text-zinc-400 hover:text-slate-800 dark:hover:text-zinc-200"
                                  }`}
                                >
                                  <span className="truncate">Practice MCQs ({t.question_count})</span>
                                  <span className="text-[9px] px-1.5 py-0.5 rounded-full shrink-0 font-medium bg-blue-50 text-blue-700 dark:bg-blue-500/15 dark:text-blue-300">
                                    MCQ
                                  </span>
                                </button>
                              </li>
                            )}
                          </ul>
                        )}
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );

  return (
    <>
      <div className="lg:hidden px-4 pt-4">
        <button
          type="button"
          onClick={() => setMobileOpen(true)}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-200 dark:border-zinc-800 px-3 py-1.5 text-xs font-medium"
        >
          <Menu className="w-3.5 h-3.5" />
          <span>Course Syllabus</span>
        </button>
      </div>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/50" onClick={() => setMobileOpen(false)} />
          <div className="relative w-80 max-w-full bg-white dark:bg-zinc-950 border-r border-slate-200 dark:border-zinc-800 z-10 h-full">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              className="absolute top-3 right-3 p-1.5 rounded-md text-slate-500"
              aria-label="Close syllabus"
            >
              <X className="w-4 h-4" />
            </button>
            {sidebarBody}
          </div>
        </div>
      )}

      <aside className="hidden lg:flex lg:flex-col w-72 shrink-0 border-r border-slate-200 dark:border-zinc-800 bg-slate-50/50 dark:bg-zinc-900/40 sticky top-14 h-[calc(100vh-3.5rem)] overflow-hidden">
        {sidebarBody}
      </aside>
    </>
  );
}
