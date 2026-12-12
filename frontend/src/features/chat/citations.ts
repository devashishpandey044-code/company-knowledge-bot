import type { Citation } from "@/lib/api-types";

// [1], [12] or [1, 3] - but not a Markdown link like [text](url)
const CITATION = /\[(\d+(?:\s*,\s*\d+)*)\](?!\()/g;

/**
 * Turn citation marks into links that the Markdown renderer shows as source chips:
 * "12 days [1]." -> "12 days [1](#cite-1)."
 */
export function linkifyCitations(text: string): string {
  return text.replace(CITATION, (_, group: string) =>
    group
      .split(",")
      .map((part) => `[${part.trim()}](#cite-${part.trim()})`)
      .join(""),
  );
}

export function citationNumberFromHref(href: string | undefined): number | null {
  const match = href?.match(/^#cite-(\d+)$/);
  return match?.[1] ? Number(match[1]) : null;
}

export function citationLabel(citation: Citation): string {
  return citation.page_number
    ? `${citation.filename}, page ${citation.page_number}`
    : citation.filename;
}
