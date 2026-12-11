"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { BookOpen } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { useAuth } from "@/hooks/useAuth";
import type { User } from "@/types";

const registerSchema = z.object({
  name: z.string().min(2, "Name must be at least 2 characters"),
  email: z.string().email("Enter a valid email"),
  password: z.string().min(8, "Password must be at least 8 characters"),
  preferred_learning_mode: z.enum(["scratch", "revision"]),
});

type RegisterForm = z.infer<typeof registerSchema>;

export default function RegisterPage() {
  const router = useRouter();
  const { refreshUser } = useAuth();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<RegisterForm>({
    resolver: zodResolver(registerSchema),
    defaultValues: { preferred_learning_mode: "scratch" },
  });

  const selectedMode = watch("preferred_learning_mode");

  const onSubmit = async (data: RegisterForm) => {
    setServerError(null);
    try {
      await apiFetch<User>("/auth/register", {
        method: "POST",
        body: JSON.stringify(data),
      });
      await refreshUser();
      router.push("/dashboard");
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Registration failed");
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-slate-50 dark:bg-zinc-950">
      <div className="w-full max-w-lg rounded-xl border border-slate-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 p-6 sm:p-8 shadow-sm">
        <div className="flex items-center gap-2 mb-2">
          <BookOpen className="w-6 h-6 text-indigo-500" />
          <h1 className="text-xl font-semibold">Create your LearnOS account</h1>
        </div>
        <p className="text-sm text-slate-500 dark:text-zinc-400 mb-6">
          Choose how you want to start—you can switch learning modes anytime.
        </p>

        {serverError && (
          <div className="mb-4 rounded-lg border border-red-200 dark:border-red-900/60 bg-red-50 dark:bg-red-950/40 px-3 py-2 text-sm text-red-700 dark:text-red-300">
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">Full Name</label>
            <input
              type="text"
              {...register("name")}
              className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              placeholder="Alex Rivera"
            />
            {errors.name && <p className="text-xs text-red-500 mt-1">{errors.name.message}</p>}
          </div>

          <div>
            <label className="block text-sm font-medium mb-1">Email</label>
            <input
              type="email"
              {...register("email")}
              className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              placeholder="alex@university.edu"
            />
            {errors.email && <p className="text-xs text-red-500 mt-1">{errors.email.message}</p>}
          </div>

          <div>
            <label className="block text-sm font-medium mb-1">Password</label>
            <input
              type="password"
              {...register("password")}
              className="w-full rounded-lg border border-slate-300 dark:border-zinc-700 bg-transparent px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              placeholder="Minimum 8 characters"
            />
            {errors.password && <p className="text-xs text-red-500 mt-1">{errors.password.message}</p>}
          </div>

          <div>
            <label className="block text-sm font-medium mb-2">Initial Learning Mode</label>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => setValue("preferred_learning_mode", "scratch")}
                className={`text-left rounded-lg border p-3 transition-colors ${
                  selectedMode === "scratch"
                    ? "border-indigo-500 bg-indigo-50/70 dark:bg-indigo-500/10"
                    : "border-slate-200 dark:border-zinc-800"
                }`}
              >
                <p className="text-sm font-medium">Learn from Scratch</p>
                <p className="text-xs text-slate-500 dark:text-zinc-400 mt-1">
                  Step-by-step prerequisites, full theory, math, and worked examples.
                </p>
              </button>
              <button
                type="button"
                onClick={() => setValue("preferred_learning_mode", "revision")}
                className={`text-left rounded-lg border p-3 transition-colors ${
                  selectedMode === "revision"
                    ? "border-emerald-500 bg-emerald-50/70 dark:bg-emerald-500/10"
                    : "border-slate-200 dark:border-zinc-800"
                }`}
              >
                <p className="text-sm font-medium">Revise What I Know</p>
                <p className="text-xs text-slate-500 dark:text-zinc-400 mt-1">
                  Concise summaries, key formulas, common mistakes, and diagnostics.
                </p>
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-medium py-2.5 text-sm transition-colors disabled:opacity-60"
          >
            {isSubmitting ? "Creating account..." : "Create account"}
          </button>
        </form>

        <p className="mt-5 text-center text-sm text-slate-500 dark:text-zinc-400">
          Already have an account?{" "}
          <Link href="/login" className="text-indigo-600 dark:text-indigo-400 font-medium hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}

