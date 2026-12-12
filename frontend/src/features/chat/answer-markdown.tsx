import { memo } from "react";
import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

import type { Citation } from "@/lib/api-types";

import { citationNumberFromHref, linkifyCitations } from "./citations";
import { SourceChip } from "./source-chip";

/** The answer as formatted text (lists, bold, tables), with clickable source chips. */
export const AnswerMarkdown = memo(function AnswerMarkdown({
  text,
  citations,
}: {
  text: string;
  citations: Citation[];
}) {
  const byNumber = new Map(citations.map((citation) => [citation.number, citation]));
  const components: Components = {
    a: ({ href, children }) => {
      const number = citationNumberFromHref(href);
      if (number !== null) return <SourceChip number={number} citation={byNumber.get(number)} />;
      // Answers come from documents: open other links safely in a new tab
      return (
        <a href={href} target="_blank" rel="noopener noreferrer nofollow">
          {children}
        </a>
      );
    },
  };
  return (
    <div className="answer-prose">
      <Markdown remarkPlugins={[remarkGfm]} components={components}>
        {linkifyCitations(text)}
      </Markdown>
    </div>
  );
});
