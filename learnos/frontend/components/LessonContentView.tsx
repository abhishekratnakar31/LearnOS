"use client";

import React, { useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  Bookmark,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  PlayCircle,
  Sparkles,
  Target,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/hooks/useAuth";
import { MarkdownMathRenderer } from "@/components/MarkdownMathRenderer";
import { CodeBlock } from "@/components/CodeBlock";
import type { LessonDetail, LessonSection } from "@/types";

const REVISION_PRIORITY_TYPES = new Set([
  "summary",
  "terminology",
  "math",
  "common_mistakes",
  "interview_points",
  "code",
]);

export function LessonContentView({ lesson }: { lesson: LessonDetail }) {
  const { user } = useAuth();
  const [completed, setCompleted] = useState(false);
  const [bookmarked, setBookmarked] = useState(false);
  const [showFullTheory, setShowFullTheory] = useState(false);

  const mode = user?.preferred_learning_mode || "scratch";

  const { primarySections, secondarySections } = useMemo(() => {
    if (mode === "scratch") {
      return { primarySections: lesson.sections, secondarySections: [] as LessonSection[] };
    }
    const primary = lesson.sections.filter((s) => REVISION_PRIORITY_TYPES.has(s.section_type));
    const secondary = lesson.sections.filter((s) => !REVISION_PRIORITY_TYPES.has(s.section_type));
    return { primarySections: primary, secondarySections: secondary };
  }, [lesson, mode]);

  const handleMarkComplete = async () => {
    await apiFetch(`/progress/topics/${lesson.topic_id}/complete`, { method: "POST" });
    setCompleted(true);
  };

  const handleBookmark = async () => {
    await apiFetch("/bookmarks", {
      method: "POST",
      body: JSON.stringify({ lesson_id: lesson.id, topic_id: lesson.topic_id }),
    });
    setBookmarked(true);
  };

  const renderSection = (sec: LessonSection, idx: number) => (
    <section key={sec.id} className="space-y-3">
      {idx > 0 && <hr className="border-slate-200 dark:border-zinc-800 my-7" />}
      <h2 className="text-lg font-semibold tracking-tight text-slate-900 dark:text-zinc-100">
        {sec.title}
      </h2>
      {sec.section_type === "code" ? (
        <CodeBlock code={sec.content} language={sec.language || "python"} />
      ) : (
        <MarkdownMathRenderer content={sec.content} />
      )}
    </section>
  );

  return (
    <div className="w-full">
      {/* Top Action & Navigation Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-200 dark:border-zinc-800 text-xs">
        <div className="flex items-center gap-3">
          <span className="text-slate-500 dark:text-zinc-400">{lesson.estimated_minutes} min read</span>
          {mode === "revision" && (
            <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400 font-medium">
              <Sparkles className="w-3 h-3" /> Revision View
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleBookmark}
            className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 font-medium transition-colors ${
              bookmarked
                ? "text-indigo-600 dark:text-indigo-400 bg-indigo-50 dark:bg-indigo-500/10"
                : "text-slate-500 hover:bg-slate-100 dark:hover:bg-zinc-800"
            }`}
          >
            <Bookmark className="w-3.5 h-3.5" />
            <span>{bookmarked ? "Saved" : "Bookmark"}</span>
          </button>

          {lesson.previous_topic_slug && lesson.subject_slug && (
            <Link
              href={`/subjects/${lesson.subject_slug}/topics/${lesson.previous_topic_slug}`}
              className="inline-flex items-center gap-1 rounded-md px-2.5 py-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-zinc-800"
            >
              <ArrowLeft className="w-3.5 h-3.5" /> Prev
            </Link>
          )}
          {lesson.next_topic_slug && lesson.subject_slug && (
            <Link
              href={`/subjects/${lesson.subject_slug}/topics/${lesson.next_topic_slug}`}
              className="inline-flex items-center gap-1 rounded-md px-2.5 py-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-zinc-800"
            >
              Next <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          )}
        </div>
      </div>

      {/* Document Title */}
      <header className="pt-7 pb-6">
        <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-slate-900 dark:text-zinc-50">
          {lesson.title}
        </h1>
        {lesson.introduction && (
          <p className="text-sm sm:text-base text-slate-600 dark:text-zinc-400 mt-2 leading-relaxed">
            {lesson.introduction}
          </p>
        )}
      </header>

      {/* Editorial Sections */}
      <article className="space-y-2">
        {primarySections.map((sec, idx) => renderSection(sec, idx))}
      </article>

      {mode === "revision" && secondarySections.length > 0 && (
        <div className="mt-8 pt-6 border-t border-slate-200 dark:border-zinc-800 space-y-4">
          <button
            type="button"
            onClick={() => setShowFullTheory((v) => !v)}
            className="w-full flex items-center justify-between rounded-lg border border-slate-200 dark:border-zinc-800 px-4 py-3 text-sm font-medium hover:bg-slate-50 dark:hover:bg-zinc-900"
          >
            <span>
              {showFullTheory
                ? "Hide Full Theory & Background"
                : `Show Full Theory & Background (${secondarySections.length} sections)`}
            </span>
            {showFullTheory ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
          </button>
          {showFullTheory && (
            <div className="space-y-2">
              {secondarySections.map((sec, idx) => renderSection(sec, idx))}
            </div>
          )}
        </div>
      )}

      {lesson.resources.length > 0 && (
        <div className="mt-10 pt-6 border-t border-slate-200 dark:border-zinc-800 space-y-5">
          {lesson.resources.some((r) => r.resource_type === "video") && (
            <div className="space-y-3">
              <h3 className="text-sm font-semibold">Related Videos</h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                {lesson.resources
                  .filter((r) => r.resource_type === "video")
                  .map((vid) => (
                    <a
                      key={vid.id}
                      href={vid.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="rounded-lg border border-slate-200 dark:border-zinc-800 p-3.5 hover:border-indigo-500 transition-colors flex flex-col justify-between gap-2"
                    >
                      <div className="flex items-start gap-2.5">
                        <PlayCircle className="w-4 h-4 text-rose-500 shrink-0 mt-0.5" />
                        <span className="text-xs font-medium line-clamp-2">{vid.title}</span>
                      </div>
                      {vid.source_name && (
                        <span className="text-[11px] text-slate-400 pl-6">{vid.source_name}</span>
                      )}
                    </a>
                  ))}
              </div>
            </div>
          )}

          {lesson.resources.some((r) => r.resource_type !== "video") && (
            <div className="space-y-2.5">
              <h3 className="text-sm font-semibold">References & Extra Reading</h3>
              <ul className="space-y-1.5">
                {lesson.resources
                  .filter((r) => r.resource_type !== "video")
                  .map((res) => (
                    <li key={res.id}>
                      <a
                        href={res.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1.5 text-sm text-indigo-600 dark:text-indigo-400 hover:underline"
                      >
                        <ExternalLink className="w-3.5 h-3.5 shrink-0" />
                        <span>{res.title}</span>
                        {res.source_name && <span className="text-xs text-slate-400">({res.source_name})</span>}
                      </a>
                      {res.description && (
                        <p className="text-xs text-slate-500 dark:text-zinc-400 ml-5">{res.description}</p>
                      )}
                    </li>
                  ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {/* Bottom Action Footer */}
      <footer className="mt-12 pt-6 border-t border-slate-200 dark:border-zinc-800 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={handleMarkComplete}
            className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-sm font-medium transition-colors ${
              completed
                ? "bg-emerald-600 text-white"
                : "border border-slate-300 dark:border-zinc-700 hover:bg-slate-50 dark:hover:bg-zinc-900"
            }`}
          >
            <CheckCircle2 className="w-4 h-4" />
            {completed ? "Completed" : "Mark Complete"}
          </button>

          <Link
            href={`/practice/${lesson.topic_id}`}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 dark:border-zinc-700 px-4 py-2 text-sm font-medium hover:bg-slate-50 dark:hover:bg-zinc-900"
          >
            <Target className="w-4 h-4 text-indigo-500" />
            Practice Questions
          </Link>
        </div>

        {lesson.next_topic_slug && lesson.subject_slug && (
          <Link
            href={`/subjects/${lesson.subject_slug}/topics/${lesson.next_topic_slug}`}
            className="inline-flex items-center gap-1.5 rounded-lg bg-white text-zinc-950 dark:bg-zinc-100 dark:text-zinc-950 hover:opacity-90 px-5 py-2 text-sm font-semibold shadow-sm"
          >
            Next <ArrowRight className="w-4 h-4" />
          </Link>
        )}
      </footer>
    </div>
  );
}

