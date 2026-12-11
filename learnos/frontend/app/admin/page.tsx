"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Shield, Sparkles, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/hooks/useAuth";
import type { LessonDetail, Subject, Topic } from "@/types";

export default function AdminCmsPage() {
  const { user } = useAuth();
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [topics, setTopics] = useState<Topic[]>([]);
  const [drafts, setDrafts] = useState<LessonDetail[]>([]);
  const [enrichSubjectId, setEnrichSubjectId] = useState<number>(0);
  const [enrichTopicId, setEnrichTopicId] = useState<number>(0);
  const [enriching, setEnriching] = useState(false);
  const [autoPublish, setAutoPublish] = useState(true);
  const [jobStatus, setJobStatus] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  // Subject form
  const [subjName, setSubjName] = useState("");
  const [subjSlug, setSubjSlug] = useState("");
  const [subjCategory, setSubjCategory] = useState("Backend");
  const [subjDesc, setSubjDesc] = useState("");

  // Module form
  const [modSubjectId, setModSubjectId] = useState<number>(0);
  const [modName, setModName] = useState("");

  // Topic form
  const [topicModuleId, setTopicModuleId] = useState<number>(0);
  const [topicName, setTopicName] = useState("");
  const [topicSlug, setTopicSlug] = useState("");

  // Lesson form
  const [lessonTopicId, setLessonTopicId] = useState<number>(0);
  const [lessonTitle, setLessonTitle] = useState("");
  const [sectionTitle, setSectionTitle] = useState("Theory");
  const [sectionType, setSectionType] = useState("theory");
  const [sectionContent, setSectionContent] = useState("");

  // Question form
  const [qTopicId, setQTopicId] = useState<number>(0);
  const [qText, setQText] = useState("");
  const [qOpt1, setQOpt1] = useState("");
  const [qOpt2, setQOpt2] = useState("");
  const [qExplanation, setQExplanation] = useState("");

  const loadData = async () => {
    const [s, t, d] = await Promise.all([
      apiFetch<Subject[]>("/subjects?include_unpublished=true"),
      apiFetch<Topic[]>("/topics?include_unpublished=true"),
      apiFetch<LessonDetail[]>("/admin/drafts"),
    ]);
    setSubjects(s);
    setTopics(t);
    setDrafts(d);
    if (s[0] && !modSubjectId) {
      setModSubjectId(s[0].id);
      setEnrichSubjectId(s[0].id);
    }
    if (t[0] && !lessonTopicId) {
      setLessonTopicId(t[0].id);
      setQTopicId(t[0].id);
      setEnrichTopicId(t[0].id);
    }
  };

  useEffect(() => {
    if (user?.role === "admin") {
      loadData();
    }
  }, [user]);

  if (!user || user.role !== "admin") {
    return (
      <div className="rounded-xl border border-rose-200 dark:border-rose-900 p-6 text-sm text-rose-600">
        Admin privileges required to access this page.
      </div>
    );
  }

  const notify = (msg: string) => {
    setMessage(msg);
    setTimeout(() => setMessage(null), 4000);
  };

  const handleEnrichTopic = async () => {
    if (!enrichTopicId) return;
    setEnriching(true);
    try {
      await apiFetch(`/admin/topics/${enrichTopicId}/enrich?auto_publish=${autoPublish}`, { method: "POST" });
      await loadData();
      notify(autoPublish ? "Topic enriched and published!" : "Topic enriched! Review Draft below.");
    } finally {
      setEnriching(false);
    }
  };

  const startEnrichSubjectById = async (subjectId: number) => {
    setEnriching(true);
    setJobStatus("Auto-building curriculum & retrieving external resources...");
    try {
      const job = await apiFetch<{ id: number }>(
        `/admin/subjects/${subjectId}/enrich?auto_publish=${autoPublish}`,
        { method: "POST" }
      );
      const poll = setInterval(async () => {
        const status = await apiFetch<{
          status: string;
          completed_topics: number;
          total_topics: number;
          error_message?: string;
        }>(`/admin/ingestion-jobs/${job.id}`);
        setJobStatus(
          status.status === "failed"
            ? `Failed: ${status.error_message || "Check GEMINI_API_KEY in .env"}`
            : `Enriching: ${status.completed_topics} / ${status.total_topics} topics (${status.status})`
        );
        if (status.status !== "running") {
          clearInterval(poll);
          setEnriching(false);
          await loadData();
          if (status.status === "completed") {
            notify("Subject enrichment complete! Modules, topics, concepts, and MCQs are ready.");
          }
        }
      }, 2500);
    } catch {
      setEnriching(false);
    }
  };

  const handleEnrichSubject = async () => {
    if (!enrichSubjectId) return;
    await startEnrichSubjectById(enrichSubjectId);
  };

  const handlePublishDraft = async (lessonId: number) => {
    await apiFetch(`/admin/lessons/${lessonId}/publish`, { method: "POST" });
    await loadData();
    notify("Draft published and now live for students.");
  };

  const handleDiscardDraft = async (lessonId: number) => {
    await apiFetch(`/admin/lessons/${lessonId}`, { method: "DELETE" });
    await loadData();
    notify("Draft discarded.");
  };

  const createSubject = async (e: React.FormEvent, withAiBuild = false) => {
    e.preventDefault();
    const created = await apiFetch<Subject>("/subjects", {
      method: "POST",
      body: JSON.stringify({
        name: subjName,
        slug: subjSlug,
        category: subjCategory,
        description: subjDesc,
        is_published: true,
      }),
    });
    setSubjName("");
    setSubjSlug("");
    setSubjDesc("");
    await loadData();
    setEnrichSubjectId(created.id);
    if (withAiBuild) {
      await startEnrichSubjectById(created.id);
    } else {
      notify("Subject created and published.");
    }
  };

  const createModule = async (e: React.FormEvent) => {
    e.preventDefault();
    const created = await apiFetch<{ id: number }>("/modules", {
      method: "POST",
      body: JSON.stringify({ subject_id: modSubjectId, name: modName, position: 1 }),
    });
    setTopicModuleId(created.id);
    setModName("");
    notify(`Module created (ID: ${created.id}).`);
  };

  const createTopic = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/topics", {
      method: "POST",
      body: JSON.stringify({
        module_id: topicModuleId,
        name: topicName,
        slug: topicSlug,
        is_published: true,
      }),
    });
    setTopicName("");
    setTopicSlug("");
    await loadData();
    notify("Topic created and published.");
  };

  const createLesson = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/lessons", {
      method: "POST",
      body: JSON.stringify({
        topic_id: lessonTopicId,
        title: lessonTitle,
        is_published: true,
        sections: [
          {
            title: sectionTitle,
            section_type: sectionType,
            content: sectionContent,
            position: 1,
          },
        ],
      }),
    });
    setLessonTitle("");
    setSectionContent("");
    notify("Lesson created and published.");
  };

  const createQuestion = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/questions", {
      method: "POST",
      body: JSON.stringify({
        topic_id: qTopicId,
        question_text: qText,
        explanation: qExplanation,
        is_published: true,
        options: [
          { option_text: qOpt1, is_correct: true },
          { option_text: qOpt2, is_correct: false },
        ],
      }),
    });
    setQText("");
    setQOpt1("");
    setQOpt2("");
    setQExplanation("");
    await loadData();
    notify("Practice question created.");
  };

  return (
    <div className="space-y-8">
      <div className="flex items-center gap-2">
        <Shield className="w-6 h-6 text-amber-500" />
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Admin Content Management</h1>
          <p className="text-sm text-slate-500 dark:text-zinc-400">
            Create and publish subjects, modules, topics, structured lessons, and practice questions.
          </p>
        </div>
      </div>

      {message && (
        <div className="rounded-lg border border-emerald-500/40 bg-emerald-50 dark:bg-emerald-950/40 px-4 py-2.5 text-sm text-emerald-700 dark:text-emerald-300">
          {message}
        </div>
      )}

      {/* Hybrid Content Retrieval & Pending Drafts */}
      <section className="rounded-xl border border-indigo-500/30 bg-indigo-50/30 dark:bg-indigo-950/10 p-5 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-indigo-500" />
            <div>
              <h2 className="text-base font-semibold">Auto-Build & Enrich Subject (Docs + YouTube + AI)</h2>
              <p className="text-xs text-slate-500 dark:text-zinc-400">
                Select any subject to automatically create modules, topics, bite-sized concepts, code examples, diagrams, and MCQs.
              </p>
            </div>
          </div>

          <label className="inline-flex items-center gap-2 text-xs font-medium cursor-pointer shrink-0">
            <input
              type="checkbox"
              checked={autoPublish}
              onChange={(e) => setAutoPublish(e.target.checked)}
              className="rounded border-slate-300"
            />
            <span>Auto-publish directly to Subject</span>
          </label>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="flex items-center gap-2">
            <select
              value={enrichSubjectId}
              onChange={(e) => setEnrichSubjectId(Number(e.target.value))}
              className="flex-1 rounded-lg border border-slate-300 dark:border-zinc-700 bg-white dark:bg-zinc-900 px-3 py-2 text-xs"
            >
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
            <button
              type="button"
              disabled={enriching}
              onClick={handleEnrichSubject}
              className="rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 text-xs font-medium disabled:opacity-50 shrink-0"
            >
              {enriching ? "Building..." : "Enrich Entire Subject"}
            </button>
          </div>

          <div className="flex items-center gap-2">
            <select
              value={enrichTopicId}
              onChange={(e) => setEnrichTopicId(Number(e.target.value))}
              className="flex-1 rounded-lg border border-slate-300 dark:border-zinc-700 bg-white dark:bg-zinc-900 px-3 py-2 text-xs"
            >
              {topics.map((t) => (
                <option key={t.id} value={t.id}>{t.name}</option>
              ))}
            </select>
            <button
              type="button"
              disabled={enriching}
              onClick={handleEnrichTopic}
              className="rounded-lg border border-indigo-500 text-indigo-600 dark:text-indigo-400 hover:bg-indigo-50 dark:hover:bg-indigo-500/10 px-3.5 py-2 text-xs font-medium disabled:opacity-50 shrink-0"
            >
              Enrich Topic
            </button>
          </div>
        </div>

        <div className="flex items-center justify-between gap-4">
          {jobStatus ? <p className="text-xs font-mono text-indigo-500">{jobStatus}</p> : <span />}
          {subjects.find((s) => s.id === enrichSubjectId) && (
            <Link
              href={`/subjects/${subjects.find((s) => s.id === enrichSubjectId)!.slug}`}
              className="text-xs text-indigo-600 dark:text-indigo-400 hover:underline font-medium"
            >
              View Selected Subject →
            </Link>
          )}
        </div>

        {drafts.length > 0 && (
          <div className="space-y-3 pt-2 border-t border-slate-200 dark:border-zinc-800">
            <h3 className="text-sm font-semibold">Pending Drafts ({drafts.length})</h3>
            <div className="space-y-2.5">
              {drafts.map((d) => (
                <div
                  key={d.id}
                  className="rounded-lg border border-slate-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                >
                  <div className="space-y-1">
                    <p className="text-sm font-medium">{d.title}</p>
                    <p className="text-xs text-slate-500">
                      Topic: {d.topic_name || d.topic_id} · {d.sections.length} sections · {d.resources.length} resources/videos
                    </p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => handlePublishDraft(d.id)}
                      className="inline-flex items-center gap-1 rounded-md bg-emerald-600 hover:bg-emerald-700 text-white px-3 py-1.5 text-xs font-medium"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" /> Publish
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDiscardDraft(d.id)}
                      className="inline-flex items-center gap-1 rounded-md border border-rose-500/40 text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/30 px-3 py-1.5 text-xs font-medium"
                    >
                      <Trash2 className="w-3.5 h-3.5" /> Discard
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Create Subject */}
        <form onSubmit={createSubject} className="rounded-xl border border-slate-200 dark:border-zinc-800 p-5 space-y-3">
          <h2 className="text-base font-semibold">1. Create Subject</h2>
          <input
            required
            value={subjName}
            onChange={(e) => setSubjName(e.target.value)}
            placeholder="Subject Name (e.g. Operating Systems)"
            className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm"
          />
          <input
            required
            value={subjSlug}
            onChange={(e) => setSubjSlug(e.target.value)}
            placeholder="Slug (e.g. operating-systems)"
            className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm"
          />
          <input
            required
            value={subjCategory}
            onChange={(e) => setSubjCategory(e.target.value)}
            placeholder="Category (e.g. OS)"
            className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm"
          />
          <textarea
            value={subjDesc}
            onChange={(e) => setSubjDesc(e.target.value)}
            placeholder="Description"
            className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm"
          />
          <div className="flex flex-wrap items-center gap-2">
            <button type="submit" className="rounded-lg bg-indigo-600 text-white px-4 py-2 text-sm font-medium">
              Create Subject
            </button>
            <button
              type="button"
              disabled={enriching || !subjName || !subjSlug}
              onClick={(e) => createSubject(e, true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-500 text-indigo-600 dark:text-indigo-400 hover:bg-indigo-50 dark:hover:bg-indigo-500/10 px-4 py-2 text-sm font-medium disabled:opacity-50"
            >
              <Sparkles className="w-4 h-4" /> Create &amp; Auto-Build with AI
            </button>
          </div>
        </form>

        {/* Create Module */}
        <form onSubmit={createModule} className="rounded-xl border border-slate-200 dark:border-zinc-800 p-5 space-y-3">
          <h2 className="text-base font-semibold">2. Create Module</h2>
          <select
            value={modSubjectId}
            onChange={(e) => setModSubjectId(Number(e.target.value))}
            className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-white dark:bg-zinc-900 px-3 py-2 text-sm"
          >
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
          <input
            required
            value={modName}
            onChange={(e) => setModName(e.target.value)}
            placeholder="Module Name"
            className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm"
          />
          <button type="submit" className="rounded-lg bg-indigo-600 text-white px-4 py-2 text-sm font-medium">
            Create Module
          </button>
        </form>

        {/* Create Topic */}
        <form onSubmit={createTopic} className="rounded-xl border border-slate-200 dark:border-zinc-800 p-5 space-y-3">
          <h2 className="text-base font-semibold">3. Create Topic</h2>
          <input
            required
            type="number"
            value={topicModuleId || ""}
            onChange={(e) => setTopicModuleId(Number(e.target.value))}
            placeholder="Module ID"
            className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm"
          />
          <input
            required
            value={topicName}
            onChange={(e) => setTopicName(e.target.value)}
            placeholder="Topic Name"
            className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm"
          />
          <input
            required
            value={topicSlug}
            onChange={(e) => setTopicSlug(e.target.value)}
            placeholder="Topic Slug"
            className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm"
          />
          <button type="submit" className="rounded-lg bg-indigo-600 text-white px-4 py-2 text-sm font-medium">
            Create Topic
          </button>
        </form>

        {/* Create Lesson */}
        <form onSubmit={createLesson} className="rounded-xl border border-slate-200 dark:border-zinc-800 p-5 space-y-3">
          <h2 className="text-base font-semibold">4. Create Lesson + Section</h2>
          <select
            value={lessonTopicId}
            onChange={(e) => setLessonTopicId(Number(e.target.value))}
            className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-white dark:bg-zinc-900 px-3 py-2 text-sm"
          >
            {topics.map((t) => (
              <option key={t.id} value={t.id}>{t.name}</option>
            ))}
          </select>
          <input
            required
            value={lessonTitle}
            onChange={(e) => setLessonTitle(e.target.value)}
            placeholder="Lesson Title"
            className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm"
          />
          <div className="grid grid-cols-2 gap-2">
            <input
              required
              value={sectionTitle}
              onChange={(e) => setSectionTitle(e.target.value)}
              placeholder="Section Title"
              className="rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm"
            />
            <select
              value={sectionType}
              onChange={(e) => setSectionType(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-zinc-700 bg-white dark:bg-zinc-900 px-3 py-2 text-sm"
            >
              <option value="theory">Theory</option>
              <option value="math">Math</option>
              <option value="code">Code</option>
              <option value="summary">Summary</option>
              <option value="common_mistakes">Common Mistakes</option>
              <option value="interview_points">Interview Points</option>
            </select>
          </div>
          <textarea
            required
            rows={3}
            value={sectionContent}
            onChange={(e) => setSectionContent(e.target.value)}
            placeholder="Markdown / LaTeX / Code content"
            className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm font-mono"
          />
          <button type="submit" className="rounded-lg bg-indigo-600 text-white px-4 py-2 text-sm font-medium">
            Publish Lesson
          </button>
        </form>

        {/* Create Practice Question */}
        <form onSubmit={createQuestion} className="lg:col-span-2 rounded-xl border border-slate-200 dark:border-zinc-800 p-5 space-y-3">
          <h2 className="text-base font-semibold">5. Create Practice MCQ</h2>
          <select
            value={qTopicId}
            onChange={(e) => setQTopicId(Number(e.target.value))}
            className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-white dark:bg-zinc-900 px-3 py-2 text-sm"
          >
            {topics.map((t) => (
              <option key={t.id} value={t.id}>{t.name}</option>
            ))}
          </select>
          <input
            required
            value={qText}
            onChange={(e) => setQText(e.target.value)}
            placeholder="Question text"
            className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm"
          />
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              required
              value={qOpt1}
              onChange={(e) => setQOpt1(e.target.value)}
              placeholder="Correct Option"
              className="rounded-lg border border-emerald-500/50 bg-transparent px-3 py-2 text-sm"
            />
            <input
              required
              value={qOpt2}
              onChange={(e) => setQOpt2(e.target.value)}
              placeholder="Distractor Option"
              className="rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm"
            />
          </div>
          <input
            value={qExplanation}
            onChange={(e) => setQExplanation(e.target.value)}
            placeholder="Explanation shown after submission"
            className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm"
          />
          <button type="submit" className="rounded-lg bg-indigo-600 text-white px-4 py-2 text-sm font-medium">
            Add Question
          </button>
        </form>
      </div>
    </div>
  );
}

