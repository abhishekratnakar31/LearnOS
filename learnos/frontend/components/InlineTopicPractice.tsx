"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Sparkles, XCircle } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import type { PracticeAttemptResult, QuestionPublic, TheoryAttemptResult } from "@/types";

export function InlineTopicPractice({ topicId }: { topicId: number }) {
  const [questions, setQuestions] = useState<QuestionPublic[]>([]);
  const [filterType, setFilterType] = useState<"all" | "mcq" | "theory">("all");
  const [selected, setSelected] = useState<Record<number, number>>({});
  const [theoryAnswers, setTheoryAnswers] = useState<Record<number, string>>({});
  const [results, setResults] = useState<Record<number, PracticeAttemptResult>>({});
  const [theoryResults, setTheoryResults] = useState<Record<number, TheoryAttemptResult>>({});
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    apiFetch<QuestionPublic[]>(`/topics/${topicId}/questions`)
      .then(setQuestions)
      .finally(() => setLoading(false));
  }, [topicId]);

  const submitMcq = async (questionId: number) => {
    const selectedOptionId = selected[questionId];
    if (!selectedOptionId) return;
    const res = await apiFetch<PracticeAttemptResult>(`/questions/${questionId}/attempt`, {
      method: "POST",
      body: JSON.stringify({ selected_option_id: selectedOptionId }),
    });
    setResults((prev) => ({ ...prev, [questionId]: res }));
  };

  const submitTheory = async (questionId: number) => {
    const answerText = (theoryAnswers[questionId] || "").trim();
    if (answerText.length < 3) return;
    setErrorMsg(null);
    try {
      const res = await apiFetch<TheoryAttemptResult>(`/questions/${questionId}/attempt-theory`, {
        method: "POST",
        body: JSON.stringify({ answer_text: answerText }),
      });
      setTheoryResults((prev) => ({ ...prev, [questionId]: res }));
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "Failed to grade answer");
    }
  };

  const generateQuestions = async (qType: "mcq" | "theory") => {
    setGenerating(true);
    setErrorMsg(null);
    try {
      const generated = await apiFetch<QuestionPublic[]>(`/topics/${topicId}/questions/generate`, {
        method: "POST",
        body: JSON.stringify({ question_type: qType, count: 3 }),
      });
      setQuestions((prev) => [...generated, ...prev]);
      setFilterType(qType);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "Failed to generate questions");
    } finally {
      setGenerating(false);
    }
  };

  const visibleQuestions = questions.filter((q) => {
    if (filterType === "all") return true;
    return q.question_type === filterType;
  });

  if (loading) {
    return <div className="h-48 animate-pulse rounded-xl bg-slate-200 dark:bg-zinc-800" />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold">Practice & AI Question Bank</h2>
          <p className="text-xs text-slate-500 dark:text-zinc-400 mt-1">
            Questions are generated strictly from this topic&apos;s published content and saved to your bank.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={generating}
            onClick={() => generateQuestions("mcq")}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white px-3 py-1.5 text-xs font-medium disabled:opacity-50"
          >
            <Sparkles className="w-3.5 h-3.5" />
            {generating ? "Generating..." : "Generate Fresh MCQs"}
          </button>
          <button
            type="button"
            disabled={generating}
            onClick={() => generateQuestions("theory")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-500/40 text-indigo-600 dark:text-indigo-400 hover:bg-indigo-50 dark:hover:bg-indigo-500/10 px-3 py-1.5 text-xs font-medium disabled:opacity-50"
          >
            <Sparkles className="w-3.5 h-3.5" />
            Generate Theory Questions
          </button>
        </div>
      </div>

      {/* Filter Pills */}
      <div className="flex items-center gap-2 text-xs">
        {(["all", "mcq", "theory"] as const).map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => setFilterType(tab)}
            className={`px-3 py-1 rounded-full font-medium capitalize transition-colors ${
              filterType === tab
                ? "bg-slate-900 text-white dark:bg-zinc-100 dark:text-zinc-900"
                : "bg-slate-100 dark:bg-zinc-800 text-slate-600 dark:text-zinc-300"
            }`}
          >
            {tab === "all" ? `All (${questions.length})` : tab}
          </button>
        ))}
      </div>

      {errorMsg && (
        <div className="rounded-lg border border-amber-500/40 bg-amber-50 dark:bg-amber-950/30 px-4 py-2.5 text-xs text-amber-800 dark:text-amber-200">
          {errorMsg}
        </div>
      )}

      {visibleQuestions.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 dark:border-zinc-800 p-8 text-center text-sm text-slate-500">
          No {filterType === "all" ? "" : filterType} questions yet. Click &quot;Generate Fresh MCQs&quot; or &quot;Generate Theory Questions&quot; above!
        </div>
      ) : (
        <div className="space-y-5">
          {visibleQuestions.map((q, idx) => {
            const mcqRes = results[q.id];
            const theoryRes = theoryResults[q.id];

            return (
              <div key={q.id} className="rounded-xl border border-slate-200 dark:border-zinc-800 p-5 space-y-4">
                <div>
                  <span className="text-[11px] uppercase tracking-wider text-indigo-500 font-medium">
                    Question {idx + 1} · {q.question_type.toUpperCase()} · {q.difficulty} · {q.marks} marks
                  </span>
                  <p className="text-base font-medium mt-1">{q.question_text}</p>
                </div>

                {q.question_type === "theory" ? (
                  <div className="space-y-3">
                    <textarea
                      rows={4}
                      value={theoryAnswers[q.id] || ""}
                      disabled={Boolean(theoryRes)}
                      onChange={(e) => setTheoryAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                      placeholder="Write your explanation here..."
                      className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                    {!theoryRes ? (
                      <button
                        type="button"
                        disabled={(theoryAnswers[q.id] || "").trim().length < 3}
                        onClick={() => submitTheory(q.id)}
                        className="rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 text-xs font-medium disabled:opacity-50"
                      >
                        Check Answer with AI
                      </button>
                    ) : (
                      <div
                        className={`rounded-lg p-4 text-sm space-y-2 ${
                          theoryRes.is_correct
                            ? "bg-emerald-50 dark:bg-emerald-950/40 text-emerald-900 dark:text-emerald-200"
                            : "bg-amber-50 dark:bg-amber-950/40 text-amber-900 dark:text-amber-200"
                        }`}
                      >
                        <p className="font-semibold flex items-center gap-1.5">
                          {theoryRes.is_correct ? (
                            <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                          ) : (
                            <XCircle className="w-4 h-4 text-amber-500" />
                          )}
                          Verdict: {theoryRes.verdict.replace("_", " ")} ({theoryRes.score}%) · Mastery: {theoryRes.updated_mastery_score}%
                        </p>
                        <p className="text-xs leading-relaxed">{theoryRes.feedback}</p>
                        <div className="pt-2 border-t border-black/10 dark:border-white/10 text-xs">
                          <span className="font-semibold">Model Answer: </span>
                          {theoryRes.model_answer}
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  <>
                    <div className="space-y-2">
                      {q.options.map((opt) => {
                        const isChosen = selected[q.id] === opt.id;
                        const isCorrectOpt = mcqRes && mcqRes.correct_option_id === opt.id;
                        const isWrongChosen = mcqRes && isChosen && !mcqRes.is_correct;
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
                              name={`inline-q-${q.id}`}
                              checked={isChosen}
                              disabled={Boolean(mcqRes)}
                              onChange={() => setSelected((prev) => ({ ...prev, [q.id]: opt.id }))}
                            />
                            <span>{opt.option_text}</span>
                          </label>
                        );
                      })}
                    </div>

                    {!mcqRes ? (
                      <button
                        type="button"
                        disabled={!selected[q.id]}
                        onClick={() => submitMcq(q.id)}
                        className="rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 text-xs font-medium disabled:opacity-50"
                      >
                        Submit Answer
                      </button>
                    ) : (
                      <div
                        className={`rounded-lg p-3.5 text-sm space-y-1 ${
                          mcqRes.is_correct
                            ? "bg-emerald-50 dark:bg-emerald-950/40 text-emerald-800 dark:text-emerald-200"
                            : "bg-rose-50 dark:bg-rose-950/40 text-rose-800 dark:text-rose-200"
                        }`}
                      >
                        <p className="font-medium flex items-center gap-1.5">
                          {mcqRes.is_correct ? <CheckCircle2 className="w-4 h-4" /> : <XCircle className="w-4 h-4" />}
                          {mcqRes.is_correct ? "Correct!" : "Incorrect"} (Topic Mastery: {mcqRes.updated_mastery_score}%)
                        </p>
                        {mcqRes.explanation && <p className="text-xs opacity-90">{mcqRes.explanation}</p>}
                      </div>
                    )}
                  </>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
