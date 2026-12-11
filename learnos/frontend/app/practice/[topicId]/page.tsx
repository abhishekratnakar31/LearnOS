"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Bookmark, CheckCircle2, XCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { PracticeAttemptResult, QuestionPublic } from "@/types";

export default function TopicPracticePage() {
  const params = useParams<{ topicId: string }>();
  const [questions, setQuestions] = useState<QuestionPublic[]>([]);
  const [difficulty, setDifficulty] = useState<string>("all");
  const [selected, setSelected] = useState<Record<number, number>>({});
  const [results, setResults] = useState<Record<number, PracticeAttemptResult>>({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const query = difficulty === "all" ? "" : `?difficulty=${difficulty}`;
    setLoading(true);
    apiFetch<QuestionPublic[]>(`/topics/${params.topicId}/questions${query}`)
      .then(setQuestions)
      .finally(() => setLoading(false));
  }, [params.topicId, difficulty]);

  const submitAnswer = async (questionId: number) => {
    const selectedOptionId = selected[questionId];
    if (!selectedOptionId) return;
    const res = await apiFetch<PracticeAttemptResult>(`/questions/${questionId}/attempt`, {
      method: "POST",
      body: JSON.stringify({ selected_option_id: selectedOptionId }),
    });
    setResults((prev) => ({ ...prev, [questionId]: res }));
  };

  const bookmarkQuestion = async (questionId: number) => {
    await apiFetch("/bookmarks", {
      method: "POST",
      body: JSON.stringify({ question_id: questionId }),
    });
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div className="flex items-center justify-between gap-4">
        <Link href="/practice" className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-indigo-500">
          <ArrowLeft className="w-4 h-4" /> Back to Practice Hub
        </Link>
        <select
          value={difficulty}
          onChange={(e) => setDifficulty(e.target.value)}
          className="rounded-lg border border-slate-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 px-3 py-1.5 text-xs"
        >
          <option value="all">All Difficulties</option>
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
        </select>
      </div>

      {loading ? (
        <div className="h-48 animate-pulse rounded-xl bg-slate-200 dark:bg-zinc-800" />
      ) : questions.length === 0 ? (
        <p className="text-sm text-slate-500">No questions found for this filter.</p>
      ) : (
        <div className="space-y-5">
          {questions.map((q, idx) => {
            const res = results[q.id];
            return (
              <div key={q.id} className="rounded-xl border border-slate-200 dark:border-zinc-800 p-5 space-y-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <span className="text-[11px] uppercase tracking-wider text-indigo-500 font-medium">
                      Q{idx + 1} · {q.difficulty} · {q.marks}m
                    </span>
                    <p className="text-base font-medium mt-1">{q.question_text}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => bookmarkQuestion(q.id)}
                    className="p-1.5 rounded-md text-slate-400 hover:text-indigo-500 hover:bg-slate-100 dark:hover:bg-zinc-800"
                    title="Bookmark question"
                  >
                    <Bookmark className="w-4 h-4" />
                  </button>
                </div>

                <div className="space-y-2">
                  {q.options.map((opt) => {
                    const isChosen = selected[q.id] === opt.id;
                    const isCorrectOpt = res && res.correct_option_id === opt.id;
                    const isWrongChosen = res && isChosen && !res.is_correct;
                    return (
                      <label
                        key={opt.id}
                        className={`flex items-center gap-3 rounded-lg border p-3 text-sm cursor-pointer transition-colors ${
                          isCorrectOpt
                            ? "border-emerald-500 bg-emerald-50 dark:bg-emerald-500/10"
                            : isWrongChosen
                              ? "border-rose-500 bg-rose-50 dark:bg-rose-500/10"
                              : isChosen
                                ? "border-indigo-500 bg-indigo-50/50 dark:bg-indigo-500/10"
                                : "border-slate-200 dark:border-zinc-800"
                        }`}
                      >
                        <input
                          type="radio"
                          name={`q-${q.id}`}
                          checked={isChosen}
                          disabled={Boolean(res)}
                          onChange={() => setSelected((prev) => ({ ...prev, [q.id]: opt.id }))}
                        />
                        <span>{opt.option_text}</span>
                      </label>
                    );
                  })}
                </div>

                {!res ? (
                  <button
                    type="button"
                    disabled={!selected[q.id]}
                    onClick={() => submitAnswer(q.id)}
                    className="rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 text-xs font-medium disabled:opacity-50"
                  >
                    Check Answer
                  </button>
                ) : (
                  <div
                    className={`rounded-lg p-3.5 text-sm space-y-1 ${
                      res.is_correct
                        ? "bg-emerald-50 dark:bg-emerald-950/40 text-emerald-800 dark:text-emerald-200"
                        : "bg-rose-50 dark:bg-rose-950/40 text-rose-800 dark:text-rose-200"
                    }`}
                  >
                    <p className="font-medium flex items-center gap-1.5">
                      {res.is_correct ? (
                        <CheckCircle2 className="w-4 h-4" />
                      ) : (
                        <XCircle className="w-4 h-4" />
                      )}
                      {res.is_correct ? "Correct!" : "Incorrect"} (Topic Mastery: {res.updated_mastery_score}%)
                    </p>
                    {res.explanation && <p className="text-xs opacity-90">{res.explanation}</p>}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

