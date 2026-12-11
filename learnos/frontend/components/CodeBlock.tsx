"use client";

import React, { useState } from "react";
import dynamic from "next/dynamic";
import { Check, Copy } from "lucide-react";
import { useTheme } from "./ThemeProvider";

const MonacoEditor = dynamic(() => import("@monaco-editor/react"), {
  ssr: false,
  loading: () => (
    <div className="h-48 w-full animate-pulse rounded-lg bg-slate-200 dark:bg-zinc-800" />
  ),
});

export function CodeBlock({
  code,
  language = "python",
}: {
  code: string;
  language?: string;
}) {
  const { theme } = useTheme();
  const [copied, setCopied] = useState(false);

  const lineCount = Math.max(code.split("\n").length, 5);
  const height = Math.min(Math.max(lineCount * 20 + 24, 140), 420);

  const handleCopy = async () => {
    await navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="rounded-lg border border-slate-200 dark:border-zinc-800 overflow-hidden bg-slate-50 dark:bg-zinc-950">
      <div className="flex items-center justify-between px-3 py-2 border-b border-slate-200 dark:border-zinc-800 text-xs text-slate-500 dark:text-zinc-400">
        <span className="font-mono uppercase">{language}</span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 rounded px-2 py-1 hover:bg-slate-200 dark:hover:bg-zinc-800 transition-colors"
        >
          {copied ? <Check className="w-3.5 h-3.5 text-emerald-500" /> : <Copy className="w-3.5 h-3.5" />}
          <span>{copied ? "Copied" : "Copy"}</span>
        </button>
      </div>
      <MonacoEditor
        height={`${height}px`}
        language={language}
        value={code}
        theme={theme === "dark" ? "vs-dark" : "light"}
        options={{
          readOnly: true,
          minimap: { enabled: false },
          scrollBeyondLastLine: false,
          fontSize: 13,
          lineNumbers: "on",
          padding: { top: 10, bottom: 10 },
        }}
      />
    </div>
  );
}

