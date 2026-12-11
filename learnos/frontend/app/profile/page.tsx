"use client";

import React, { useState } from "react";
import { useAuth } from "@/hooks/useAuth";
import { apiFetch } from "@/lib/api";
import type { LearningMode, User } from "@/types";

export default function ProfilePage() {
  const { user, refreshUser, setLearningMode } = useAuth();
  const [name, setName] = useState(user?.name || "");
  const [saved, setSaved] = useState(false);

  if (!user) return null;

  const handleSaveName = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch<User>("/auth/preferences", {
      method: "PATCH",
      body: JSON.stringify({ name }),
    });
    await refreshUser();
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  return (
    <div className="space-y-6 max-w-xl">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Profile & Preferences</h1>
        <p className="text-sm text-slate-500 dark:text-zinc-400 mt-1">
          Manage your account details and preferred learning mode.
        </p>
      </div>

      <form onSubmit={handleSaveName} className="rounded-xl border border-slate-200 dark:border-zinc-800 p-5 space-y-4">
        <div>
          <label className="block text-sm font-medium mb-1">Display Name</label>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-sm font-medium mb-1">Email</label>
          <input
            type="text"
            value={user.email}
            disabled
            className="w-full rounded-lg border border-slate-200 dark:border-zinc-800 bg-slate-50 dark:bg-zinc-900 px-3 py-2 text-sm text-slate-500"
          />
        </div>
        <button
          type="submit"
          className="rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 text-sm font-medium"
        >
          {saved ? "Saved!" : "Save Changes"}
        </button>
      </form>

      <div className="rounded-xl border border-slate-200 dark:border-zinc-800 p-5 space-y-3">
        <h2 className="text-base font-semibold">Default Learning Mode</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {(["scratch", "revision"] as LearningMode[]).map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => setLearningMode(m)}
              className={`text-left rounded-lg border p-3.5 transition-colors ${
                user.preferred_learning_mode === m
                  ? "border-indigo-500 bg-indigo-50/70 dark:bg-indigo-500/10"
                  : "border-slate-200 dark:border-zinc-800"
              }`}
            >
              <p className="text-sm font-medium">
                {m === "scratch" ? "Learn from Scratch" : "Revise What I Know"}
              </p>
              <p className="text-xs text-slate-500 dark:text-zinc-400 mt-1">
                {m === "scratch"
                  ? "Full step-by-step explanations and prerequisites."
                  : "Concise summaries, formulas, and diagnostics."}
              </p>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

