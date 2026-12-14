"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { BookOpen, Code2, HelpCircle, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { CourseSidebar } from "@/components/CourseSidebar";
import { LessonContentView } from "@/components/LessonContentView";
import { InlineTopicPractice } from "@/components/InlineTopicPractice";
import type { LessonDetail, LessonSummary, Topic } from "@/types";

export default function TopicDetailPage() {
  const params = useParams<{ subjectSlug: string; topicSlug: string }>();
  const [topic, setTopic] = useState<Topic | null>(null);
  const [lessons, setLessons] = useState<LessonSummary[]>([]);
  const [activeLesson, setActiveLesson] = useState<LessonDetail | null>(null);
  const [activeTab, setActiveTab] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [synthesizing, setSynthesizing] = useState(false);

  const loadTopicData = async () => {
    const t = await apiFetch<Topic>(`/topics/${params.topicSlug}`);
    setTopic(t);
    const ls = await apiFetch<LessonSummary[]>(`/topics/${t.id}/lessons`);
    setLessons(ls);
    if (ls[0]) {
      setActiveTab(`lesson-${ls[0].id}`);
      const detail = await apiFetch<LessonDetail>(`/lessons/${ls[0].id}`);
      setActiveLesson(detail);
    } else if (t.question_count > 0) {
      setActiveTab("mcq");
    }
  };

  useEffect(() => {
    setLoading(true);
    setActiveLesson(null);
    loadTopicData().finally(() => setLoading(false));
  }, [params.topicSlug]);

  const handleSynthesizeTopic = async () => {
    if (!topic) return;
    setSynthesizing(true);
    try {
      await apiFetch(`/paths/topics/${topic.id}/synthesize`, { method: "POST" });
      await loadTopicData();
    } finally {
      setSynthesizing(false);
    }
  };

  const isRawPdfContent =
    lessons.some(
      (l) => l.source_origin === "personal_notes" || l.title.includes("Retrieved Study Notes")
    ) ||
    Boolean(activeLesson?.sections.some((s) => s.content.includes("*(continued in next section)*")));

  const selectLesson = async (lessonId: number) => {
    setActiveTab(`lesson-${lessonId}`);
    const detail = await apiFetch<LessonDetail>(`/lessons/${lessonId}`);
    setActiveLesson(detail);
  };

  const selectMcq = () => {
    setActiveTab("mcq");
  };

  return (
    <div className="flex flex-col lg:flex-row items-start">
      <CourseSidebar
        subjectSlug={params.subjectSlug}
        activeTopicSlug={params.topicSlug}
        activeLessons={lessons}
        activeTab={activeTab}
        onSelectLesson={selectLesson}
        onSelectMcq={selectMcq}
      />

      <div className="flex-1 min-w-0 w-full p-4 sm:p-6 lg:p-10 pb-12">
        {loading ? (
          <div className="space-y-4">
            <div className="h-8 w-64 animate-pulse rounded bg-slate-200 dark:bg-zinc-800" />
            <div className="h-96 animate-pulse rounded-lg bg-slate-200 dark:bg-zinc-800" />
          </div>
        ) : !topic ? (
          <p className="text-sm text-slate-500">Topic not found.</p>
        ) : (
          <div className="space-y-6">
            {isRawPdfContent && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-500/40 bg-amber-50/50 dark:bg-amber-950/20 px-4 py-3 text-xs">
                <p className="text-amber-800 dark:text-amber-200">
                  This topic shows raw extracted PDF text. Synthesize it to generate clean, structured concepts, diagrams, code, and MCQs.
                </p>
                <button
                  type="button"
                  disabled={synthesizing}
                  onClick={handleSynthesizeTopic}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white px-3 py-1.5 text-xs font-medium disabled:opacity-50 shrink-0"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  {synthesizing ? "Synthesizing..." : "Synthesize Clean Lesson"}
                </button>
              </div>
            )}

            {/* Separated Subtopic / Code / MCQ Navigation Bar */}
            {(lessons.length > 0 || topic.question_count > 0) && (
              <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 dark:border-zinc-800 pb-3">
                {lessons.map((l) => {
                  const isCode = l.title.toLowerCase().includes("code example");
                  const isSelected = activeTab === `lesson-${l.id}`;
                  return (
                    <button
                      key={l.id}
                      type="button"
                      onClick={() => selectLesson(l.id)}
                      className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                        isSelected
                          ? "bg-indigo-600 text-white"
                          : "bg-slate-100 dark:bg-zinc-800/80 text-slate-600 dark:text-zinc-300 hover:bg-slate-200 dark:hover:bg-zinc-800"
                      }`}
                    >
                      {isCode ? <Code2 className="w-3.5 h-3.5" /> : <BookOpen className="w-3.5 h-3.5" />}
                      <span>{l.title}</span>
                    </button>
                  );
                })}

                {topic.question_count > 0 && (
                  <button
                    type="button"
                    onClick={selectMcq}
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                      activeTab === "mcq"
                        ? "bg-blue-600 text-white"
                        : "bg-slate-100 dark:bg-zinc-800/80 text-slate-600 dark:text-zinc-300 hover:bg-slate-200 dark:hover:bg-zinc-800"
                    }`}
                  >
                    <HelpCircle className="w-3.5 h-3.5" />
                    <span>Practice MCQs ({topic.question_count})</span>
                  </button>
                )}
              </div>
            )}

            {activeTab === "mcq" ? (
              <InlineTopicPractice topicId={topic.id} />
            ) : activeLesson ? (
              <LessonContentView lesson={activeLesson} />
            ) : (
              <p className="text-sm text-slate-400">No content published for this topic yet.</p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
