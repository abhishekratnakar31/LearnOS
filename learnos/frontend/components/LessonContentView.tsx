"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  Bookmark,
  CheckCircle2,
  ExternalLink,
  PlayCircle,
  Target,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { MarkdownMathRenderer } from "@/components/MarkdownMathRenderer";
import { CodeBlock } from "@/components/CodeBlock";
import type { LessonDetail, LessonSection } from "@/types";

function getYouTubeId(url: string): string | null {
  try {
    const u = new URL(url);
    if (u.hostname.includes("youtu.be")) {
      return u.pathname.replace(/^\//, "").split("/")[0] || null;
    }
    if (u.hostname.includes("youtube.com")) {
      return u.searchParams.get("v");
    }
  } catch {
    return null;
  }
  return null;
}

export function LessonContentView({ lesson }: { lesson: LessonDetail }) {
  const [completed, setCompleted] = useState(false);
  const [bookmarked, setBookmarked] = useState(false);
  const [playingVideoId, setPlayingVideoId] = useState<string | null>(null);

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

      {/* Two-Column Content + Right Resources Sidebar */}
      <div className="pt-6 flex flex-col xl:flex-row gap-8 items-start">
        <div className="flex-1 min-w-0 w-full">
          {/* Document Title */}
          <header className="pb-6">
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
            {lesson.sections.map((sec, idx) => renderSection(sec, idx))}
          </article>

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

        {/* Right Resources & Video Sidebar */}
        {lesson.resources.length > 0 && (
          <aside className="w-full xl:w-80 2xl:w-96 shrink-0 xl:sticky xl:top-20 xl:max-h-[calc(100vh-6rem)] xl:overflow-y-auto rounded-xl border border-slate-200 dark:border-zinc-800 bg-slate-50/40 dark:bg-zinc-900/20 p-4 space-y-6">
            {lesson.resources.some((r) => r.resource_type === "video") && (
              <div className="space-y-3">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-zinc-400">
                  Related Videos
                </h3>
                <div className="space-y-3">
                  {lesson.resources
                    .filter((r) => r.resource_type === "video")
                    .map((vid) => {
                      const ytId = getYouTubeId(vid.url);
                      const isPlaying = ytId && playingVideoId === ytId;
                      return (
                        <div
                          key={vid.id}
                          className="rounded-xl border border-slate-200 dark:border-zinc-800 overflow-hidden bg-white/80 dark:bg-zinc-900/60 flex flex-col"
                        >
                          {ytId ? (
                            isPlaying ? (
                              <div className="aspect-video w-full bg-black">
                                <iframe
                                  src={`https://www.youtube.com/embed/${ytId}?autoplay=1`}
                                  title={vid.title}
                                  allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                                  allowFullScreen
                                  className="w-full h-full border-0"
                                />
                              </div>
                            ) : (
                              <button
                                type="button"
                                onClick={() => setPlayingVideoId(ytId)}
                                className="relative aspect-video w-full overflow-hidden bg-slate-900 group text-left"
                              >
                                <img
                                  src={`https://i.ytimg.com/vi/${ytId}/hqdefault.jpg`}
                                  alt={vid.title}
                                  className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                                />
                                <div className="absolute inset-0 bg-black/25 group-hover:bg-black/15 flex items-center justify-center transition-colors">
                                  <div className="w-12 h-9 rounded-xl bg-[#FF0000] group-hover:scale-105 transition-transform flex items-center justify-center shadow-lg">
                                    <svg viewBox="0 0 24 24" className="w-5 h-5 fill-white ml-0.5" aria-hidden="true">
                                      <path d="M8 5v14l11-7z" />
                                    </svg>
                                  </div>
                                </div>
                              </button>
                            )
                          ) : null}

                          <div className="p-3 space-y-1.5">
                            <a
                              href={vid.url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-xs font-semibold hover:text-indigo-500 line-clamp-2 block"
                            >
                              {vid.title}
                            </a>
                            <div className="flex items-center justify-between text-[11px] text-slate-400">
                              <span className="truncate">{vid.source_name || "YouTube"}</span>
                              <a
                                href={vid.url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 text-indigo-500 hover:underline shrink-0"
                              >
                                Watch <ExternalLink className="w-3 h-3" />
                              </a>
                            </div>
                          </div>
                        </div>
                      );
                    })}
                </div>
              </div>
            )}

            {lesson.resources.some((r) => r.resource_type !== "video") && (
              <div className="space-y-3">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-zinc-400">
                  References & Extra Reading
                </h3>
                <ul className="space-y-2.5">
                  {lesson.resources
                    .filter((r) => r.resource_type !== "video")
                    .map((res) => (
                      <li
                        key={res.id}
                        className="rounded-lg border border-slate-200/70 dark:border-zinc-800/80 p-2.5 bg-white/60 dark:bg-zinc-900/40"
                      >
                        <a
                          href={res.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-start gap-1.5 text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
                        >
                          <ExternalLink className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                          <span className="line-clamp-2">{res.title}</span>
                        </a>
                        {res.source_name && (
                          <p className="text-[11px] text-slate-400 mt-1 ml-5">{res.source_name}</p>
                        )}
                      </li>
                    ))}
                </ul>
              </div>
            )}
          </aside>
        )}
      </div>
    </div>
  );
}
