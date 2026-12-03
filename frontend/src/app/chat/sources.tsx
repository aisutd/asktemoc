"use client";

import { ChevronRight, ExternalLink } from "lucide-react";
import { listSources, sourceLocation } from "@/lib/citations";
import type { Message } from "@/types";

/**
 * The pages an answer was drawn from, collapsed under the answer by default.
 * A native <details> keeps it keyboard- and screen-reader-accessible without
 * extra JavaScript; it stays open or closed across streaming re-renders.
 */
export function SourcesList({ content }: { content: Message["content"] }) {
  const sources = listSources(content);
  if (sources.length === 0) return null;

  const count = `${sources.length} ${sources.length === 1 ? "source" : "sources"}`;

  return (
    <details className="group border-t border-utd-primary/15 pt-2">
      <summary className="flex w-fit cursor-pointer list-none items-center gap-1 rounded-md py-1 pr-2 text-sm font-medium text-muted-foreground outline-none transition-colors select-none hover:text-utd-primary focus-visible:ring-2 focus-visible:ring-utd-primary/40 [&::-webkit-details-marker]:hidden">
        <ChevronRight
          aria-hidden="true"
          className="h-4 w-4 shrink-0 transition-transform group-open:rotate-90 motion-reduce:transition-none"
        />
        {count}
      </summary>
      <ol className="mt-1 space-y-1">
        {sources.map((source) => (
          <li key={source.index}>
            {source.href ? (
              <a
                href={source.href}
                target="_blank"
                rel="noopener noreferrer"
                title={source.href}
                className="group/source flex items-start gap-2 rounded-md px-2 py-1.5 transition-colors hover:bg-utd-primary/10 focus-visible:ring-2 focus-visible:ring-utd-primary/40 outline-none"
              >
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium text-foreground group-hover/source:text-utd-primary">
                    {source.label}
                  </span>
                  <span className="block truncate text-xs text-muted-foreground">
                    {sourceLocation(source.href)}
                  </span>
                </span>
                <ExternalLink
                  aria-hidden="true"
                  className="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted-foreground group-hover/source:text-utd-primary"
                />
                <span className="sr-only">(opens in a new tab)</span>
              </a>
            ) : (
              <span className="block truncate px-2 py-1.5 text-sm text-muted-foreground">
                {source.label}
              </span>
            )}
          </li>
        ))}
      </ol>
    </details>
  );
}
