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
    const renderId = `mermaid-${rawId}`;

    function cleanupOrphanedBomb() {
      const orphan = document.getElementById(`d${renderId}`) || document.getElementById(renderId);
      if (orphan && orphan.parentNode === document.body) {
        orphan.remove();
      }
    }

    async function renderChart() {
      try {
        const mermaid = (await import("mermaid")).default;
        mermaid.initialize({
          startOnLoad: false,
          theme: theme === "dark" ? "dark" : "default",
          securityLevel: "strict",
        });

        const trimmed = chart
          .trim()
          // Strip optional ```mermaid fences if present
          .replace(/^```mermaid\s*/i, "")
          .replace(/```$/, "")
          .trim();

        const valid = await mermaid.parse(trimmed, { suppressErrors: true });
        if (!valid) {
          cleanupOrphanedBomb();
          if (!cancelled) setError("Invalid diagram syntax");
          return;
        }

        const { svg: rendered } = await mermaid.render(renderId, trimmed);
        cleanupOrphanedBomb();
        if (rendered.includes("Syntax error in text")) {
          if (!cancelled) setError("Invalid diagram syntax");
          return;
        }
        if (!cancelled) {
          setSvg(rendered);
          setError(null);
        }
      } catch (err) {
        cleanupOrphanedBomb();
        if (!cancelled) {
          setError(String(err));
        }
      }
    }
    renderChart();
    return () => {
      cancelled = true;
      cleanupOrphanedBomb();
    };
  }, [chart, theme, rawId]);

  if (error) {
    return null;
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

