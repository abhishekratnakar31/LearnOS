"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { CheckCircle2, Clock, XCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { AssessmentDetail, AssessmentResult } from "@/types";

export default function AssessmentRunnerPage() {
  const params = useParams<{ assessmentId: string }>();
  const [assessment, setAssessment] = useState<AssessmentDetail | null>(null);
  const [attemptId, setAttemptId] = useState<number | null>(null);
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [currentIndex, setCurrentIndex] = useState(0);
  const [secondsLeft, setSecondsLeft] = useState<number>(0);
  const [result, setResult] = useState<AssessmentResult | null>(null);
  const [started, setStarted] = useState(false);

  useEffect(() => {
    apiFetch<AssessmentDetail>(`/assessments/${params.assessmentId}`).then(setAssessment);
  }, [params.assessmentId]);

  useEffect(() => {
    if (!started || result || secondsLeft <= 0) return;
    const timer = setInterval(() => setSecondsLeft((s) => Math.max(0, s - 1)), 1000);
    return () => clearInterval(timer);
  }, [started, result, secondsLeft]);

  const handleStart = async () => {
    if (!assessment) return;
    const res = await apiFetch<{ attempt_id: number; duration_minutes: number }>(
      `/assessments/${assessment.id}/start`,
      { method: "POST" }
    );
    setAttemptId(res.attempt_id);
    setSecondsLeft(res.duration_minutes * 60);
    setStarted(true);
  };

  const handleSubmit = async () => {
    if (!assessment) return;
    const res = await apiFetch<AssessmentResult>(`/assessments/${assessment.id}/submit`, {
      method: "POST",
      body: JSON.stringify({ attempt_id: attemptId, answers }),
    });
    setResult(res);
  };

  if (!assessment) {
    return <div className="h-56 animate-pulse rounded-xl bg-slate-200 dark:bg-zinc-800" />;
  }

  if (result) {
    return (
      <div className="space-y-6 max-w-3xl">
        <div className="rounded-xl border border-slate-200 dark:border-zinc-800 p-6 space-y-2">
          <h1 className="text-2xl font-semibold">{result.assessment_title} — Result</h1>
          <p className="text-lg font-mono text-indigo-500">
            Score: {result.score} / {result.max_score} ({result.percentage}%)
          </p>
          <Link href="/assessments" className="inline-block text-sm text-indigo-500 hover:underline pt-2">
            Back to Assessments
          </Link>
        </div>

        <div className="space-y-4">
          {result.review.map((item, idx) => (
            <div key={item.question_id} className="rounded-xl border border-slate-200 dark:border-zinc-800 p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium">Question {idx + 1}</span>
                <span className={`text-xs font-medium inline-flex items-center gap-1 ${item.is_correct ? "text-emerald-500" : "text-rose-500"}`}>
                  {item.is_correct ? <CheckCircle2 className="w-3.5 h-3.5" /> : <XCircle className="w-3.5 h-3.5" />}
                  {item.marks_awarded} / {item.max_marks}
                </span>
              </div>
              <p className="text-sm font-medium">{item.question_text}</p>
              {item.explanation && (
                <p className="text-xs text-slate-500 dark:text-zinc-400 bg-slate-50 dark:bg-zinc-900 p-3 rounded-lg">
                  {item.explanation}
                </p>
              )}
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (!started) {
    return (
      <div className="max-w-xl rounded-xl border border-slate-200 dark:border-zinc-800 p-6 space-y-4">
        <h1 className="text-xl font-semibold">{assessment.title}</h1>
        <p className="text-sm text-slate-500 dark:text-zinc-400">{assessment.description}</p>
        <ul className="text-sm space-y-1 text-slate-600 dark:text-zinc-300">
          <li>Questions: {assessment.question_count}</li>
          <li>Time Limit: {assessment.duration_minutes} minutes</li>
          <li>Total Marks: {assessment.total_marks}</li>
        </ul>
        <button
          type="button"
          onClick={handleStart}
          className="rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white px-5 py-2.5 text-sm font-medium"
        >
          Begin Assessment
        </button>
      </div>
    );
  }

  const currentQ = assessment.questions[currentIndex];
  const mins = Math.floor(secondsLeft / 60);
  const secs = secondsLeft % 60;

  return (
    <div className="max-w-3xl space-y-6">
      <div className="flex items-center justify-between rounded-xl border border-slate-200 dark:border-zinc-800 px-4 py-3">
        <span className="text-sm font-medium">
          Question {currentIndex + 1} of {assessment.questions.length}
        </span>
        <span className="inline-flex items-center gap-1.5 font-mono text-sm text-amber-500">
          <Clock className="w-4 h-4" />
          {String(mins).padStart(2, "0")}:{String(secs).padStart(2, "0")}
        </span>
      </div>

      {/* Question Navigator */}
      <div className="flex flex-wrap gap-2">
        {assessment.questions.map((q, idx) => (
          <button
            key={q.id}
            type="button"
            onClick={() => setCurrentIndex(idx)}
            className={`w-8 h-8 rounded-md text-xs font-medium border ${
              idx === currentIndex
                ? "border-indigo-500 bg-indigo-600 text-white"
                : answers[q.id]
                  ? "border-emerald-500 text-emerald-600 dark:text-emerald-400"
                  : "border-slate-200 dark:border-zinc-800"
            }`}
          >
            {idx + 1}
          </button>
        ))}
      </div>

      {currentQ && (
        <div className="rounded-xl border border-slate-200 dark:border-zinc-800 p-6 space-y-4">
          <p className="text-base font-medium">{currentQ.question_text}</p>
          <div className="space-y-2">
            {currentQ.options.map((opt) => (
              <label
                key={opt.id}
                className={`flex items-center gap-3 rounded-lg border p-3 text-sm cursor-pointer ${
                  answers[currentQ.id] === opt.id
                    ? "border-indigo-500 bg-indigo-50/50 dark:bg-indigo-500/10"
                    : "border-slate-200 dark:border-zinc-800"
                }`}
              >
                <input
                  type="radio"
                  name={`aq-${currentQ.id}`}
                  checked={answers[currentQ.id] === opt.id}
                  onChange={() => setAnswers((prev) => ({ ...prev, [currentQ.id]: opt.id }))}
                />
                <span>{opt.option_text}</span>
              </label>
            ))}
          </div>
        </div>
      )}

      <div className="flex items-center justify-between">
        <button
          type="button"
          disabled={currentIndex === 0}
          onClick={() => setCurrentIndex((i) => Math.max(0, i - 1))}
          className="rounded-lg border border-slate-200 dark:border-zinc-800 px-4 py-2 text-sm disabled:opacity-40"
        >
          Previous
        </button>

        {currentIndex < assessment.questions.length - 1 ? (
          <button
            type="button"
            onClick={() => setCurrentIndex((i) => Math.min(assessment.questions.length - 1, i + 1))}
            className="rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 text-sm"
          >
            Next
          </button>
        ) : (
          <button
            type="button"
            onClick={handleSubmit}
            className="rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white px-5 py-2 text-sm font-medium"
          >
            Submit Assessment
          </button>
        )}
      </div>
    </div>
  );
}

