"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Bookmark, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { BookmarkItem } from "@/types";

export default function BookmarksPage() {
  const [bookmarks, setBookmarks] = useState<BookmarkItem[]>([]);
  const [loading, setLoading] = useState(true);

  const load = () => {
    apiFetch<BookmarkItem[]>("/bookmarks")
      .then(setBookmarks)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const remove = async (id: number) => {
    await apiFetch(`/bookmarks/${id}`, { method: "DELETE" });
    setBookmarks((prev) => prev.filter((b) => b.id !== id));
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Bookmarks</h1>
        <p className="text-sm text-slate-500 dark:text-zinc-400 mt-1">
          Quick access to saved lessons, topics, and practice questions.
        </p>
      </div>

      {loading ? (
        <div className="h-40 animate-pulse rounded-xl bg-slate-200 dark:bg-zinc-800" />
      ) : bookmarks.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 dark:border-zinc-800 p-8 text-center text-sm text-slate-500">
          No bookmarks yet.
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 dark:border-zinc-800 divide-y divide-slate-200 dark:divide-zinc-800">
          {bookmarks.map((bm) => (
            <div key={bm.id} className="px-4 py-3.5 flex items-center justify-between gap-4">
              <Link href={bm.href} className="flex items-center gap-2.5 text-sm font-medium hover:text-indigo-500 truncate">
                <Bookmark className="w-4 h-4 text-indigo-500 shrink-0" />
                <span className="truncate">{bm.title}</span>
              </Link>
              <button
                type="button"
                onClick={() => remove(bm.id)}
                className="p-1.5 rounded-md text-slate-400 hover:text-rose-500 hover:bg-slate-100 dark:hover:bg-zinc-800"
                aria-label="Remove bookmark"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

