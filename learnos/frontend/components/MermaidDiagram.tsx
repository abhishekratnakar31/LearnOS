"use client";

import React, { useEffect, useId, useState } from "react";
import { useTheme } from "./ThemeProvider";

export function MermaidDiagram({ chart }: { chart: string }) {
  const { theme } = useTheme();
  const rawId = useId().replace(/:/g, "");
  const [svg, setSvg] = useState<string>("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function renderChart() {
      try {
        const mermaid = (await import("mermaid")).default;
        mermaid.initialize({
          startOnLoad: false,
          theme: theme === "dark" ? "dark" : "default",
          securityLevel: "strict",
        });
        const { svg: rendered } = await mermaid.render(`mermaid-${rawId}`, chart.trim());
        if (!cancelled) {
          setSvg(rendered);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setError(String(err));
        }
      }
    }
    renderChart();
    return () => {
      cancelled = true;
    };
  }, [chart, theme, rawId]);

  if (error) {
    return (
      <pre className="rounded-lg border border-slate-200 dark:border-zinc-800 bg-slate-50 dark:bg-zinc-900 p-3 text-xs overflow-x-auto">
        {chart}
      </pre>
    );
  }

  if (!svg) {
    return <div className="h-40 animate-pulse rounded-lg bg-slate-200 dark:bg-zinc-800" />;
  }

  return (
    <div
      className="my-4 overflow-x-auto rounded-xl border border-slate-200 dark:border-zinc-800 bg-white dark:bg-zinc-900/60 p-4 flex justify-center"
      dangerouslySetInnerHTML={{ __html: svg }}
    />
  );
}

