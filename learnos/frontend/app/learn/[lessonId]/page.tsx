"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { apiFetch } from "@/lib/api";
import { CourseSidebar } from "@/components/CourseSidebar";
import { LessonContentView } from "@/components/LessonContentView";
import type { LessonDetail } from "@/types";

export default function LessonViewerPage() {
  const params = useParams<{ lessonId: string }>();
  const [lesson, setLesson] = useState<LessonDetail | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<LessonDetail>(`/lessons/${params.lessonId}`)
      .then(setLesson)
      .finally(() => setLoading(false));
  }, [params.lessonId]);

  if (loading) {
    return (
      <div className="max-w-3xl mx-auto p-6 space-y-4">
        <div className="h-8 w-64 animate-pulse rounded bg-slate-200 dark:bg-zinc-800" />
        <div className="h-96 animate-pulse rounded-lg bg-slate-200 dark:bg-zinc-800" />
      </div>
    );
  }

  if (!lesson) {
    return <p className="p-6 text-sm text-slate-500">Lesson not found.</p>;
  }

  return (
    <div className="flex flex-col lg:flex-row items-start">
      {lesson.subject_slug && (
        <CourseSidebar subjectSlug={lesson.subject_slug} activeTopicSlug={lesson.topic_slug} />
      )}
      <div className="flex-1 min-w-0 p-4 sm:p-6 lg:p-10 pb-12">
        <LessonContentView lesson={lesson} />
      </div>
    </div>
  );
}
