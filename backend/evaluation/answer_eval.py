"""Answer evaluation with the REAL LLM: right facts, right citations, honest refusals.

Run from backend/ (needs LLM_API_KEY in .env):
    python -m evaluation.answer_eval             # all questions (a few minutes)
    python -m evaluation.answer_eval --limit 3   # a quick try

It waits between questions to stay inside the free tier's per-minute limits.
The report is saved to evals/reports/answer_eval_latest.md
"""

import argparse
import asyncio
import sys
import time
from dataclasses import dataclass
from datetime import UTC, datetime

from app.core.config import get_settings
from app.graph.retrieval_graph import find_relevant_chunks
from app.llm.citations import I_DONT_KNOW, is_dont_know
from app.llm.prompting import ANSWER_PROMPT, build_answer_messages
from app.llm_gateway.client import ChatLLM, LiteLLMChat, LLMError
from app.services.ask_service import build_citations
from evaluation.common import (
    REPORTS_DIR,
    GoldenCase,
    InMemoryIndex,
    load_corpus_chunks,
    load_golden_cases,
)


@dataclass(frozen=True)
class CaseResult:
    case: GoldenCase
    answer: str
    answered: bool
    facts_ok: bool  # answerable: has the expected facts. Unanswerable: refused.
    citation_ok: bool  # answerable: cites the right document. Unanswerable: no citations.
    error: str | None = None

    @property
    def passed(self) -> bool:
        return self.error is None and self.facts_ok and self.citation_ok


def has_expected_facts(answer: str, must_include: list[list[str]]) -> bool:
    """Every group must be matched by at least one of its options (case doesn't matter)."""
    text = answer.lower()
    return all(any(option.lower() in text for option in group) for group in must_include)


async def run_case(llm: ChatLLM, index: InMemoryIndex, case: GoldenCase) -> CaseResult:
    """Run one question through the same steps as POST /ask."""
    try:
        result = await find_relevant_chunks(llm, index.search, case.question)
        if result.chunks:
            answer = await llm.complete(build_answer_messages(case.question, result.chunks))
        else:
            answer = I_DONT_KNOW
    except LLMError as exc:
        return CaseResult(case, "", False, False, False, error=str(exc))

    answered = not is_dont_know(answer)
    citations = build_citations(answer, result.chunks) if answered else []
    if case.answerable:
        facts_ok = answered and has_expected_facts(answer, case.must_include)
        citation_ok = any(citation.filename == case.source for citation in citations)
    else:
        facts_ok = not answered
        citation_ok = not citations
    return CaseResult(case, answer, answered, facts_ok, citation_ok)


def _rate(results: list[CaseResult], field: str) -> str:
    if not results:
        return "-"
    good = sum(1 for result in results if getattr(result, field))
    return f"{good}/{len(results)} ({good / len(results):.0%})"


def build_report(results: list[CaseResult], model: str) -> str:
    answerable = [r for r in results if r.case.answerable]
    unanswerable = [r for r in results if not r.case.answerable]
    lines = [
        "# Answer evaluation report",
        "",
        f"- Date: {datetime.now(UTC):%Y-%m-%d %H:%M} UTC",
        f"- Model: `{model}`",
        f"- Answer prompt: `{ANSWER_PROMPT}`",
        f"- Questions: {len(results)} ({len(answerable)} answerable, "
        f"{len(unanswerable)} not answerable from the documents)",
        "",
        "| Metric | Score |",
        "|---|---|",
        f"| Correct facts (answerable questions) | {_rate(answerable, 'facts_ok')} |",
        f"| Correct citation (answerable questions) | {_rate(answerable, 'citation_ok')} |",
        f"| Honest refusals (unanswerable questions) | {_rate(unanswerable, 'facts_ok')} |",
        f"| **Overall pass rate** | **{_rate(results, 'passed')}** |",
        "",
        "| Question | Result | Answer (start) |",
        "|---|---|---|",
    ]
    for r in results:
        status = "PASS" if r.passed else ("ERROR" if r.error else "FAIL")
        snippet = (r.error or r.answer).replace("|", "/").replace("\n", " ")[:90]
        lines.append(f"| `{r.case.id}` | {status} | {snippet} |")
    return "\n".join(lines) + "\n"


async def run(limit: int | None, delay_seconds: float) -> list[CaseResult]:
    from app.retrieval.embedder import FastEmbedEmbedder

    settings = get_settings()
    llm = LiteLLMChat(settings)
    index = InMemoryIndex(FastEmbedEmbedder(settings), load_corpus_chunks())
    cases = load_golden_cases()[:limit] if limit else load_golden_cases()

    results: list[CaseResult] = []
    for number, case in enumerate(cases, start=1):
        if number > 1:
            time.sleep(delay_seconds)  # stay inside the free tier's per-minute limits
        result = await run_case(llm, index, case)
        status = "PASS" if result.passed else ("ERROR" if result.error else "FAIL")
        print(f"[{number}/{len(cases)}] {status}  {case.id}")
        results.append(result)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate answers with the real LLM")
    parser.add_argument("--limit", type=int, default=None, help="only the first N questions")
    parser.add_argument("--delay", type=float, default=20, help="seconds between questions")
    args = parser.parse_args()

    settings = get_settings()
    if not settings.llm_api_key:
        print("LLM_API_KEY is not set in your .env file")
        return 2

    results = asyncio.run(run(args.limit, args.delay))
    report = build_report(results, settings.llm_model)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / "answer_eval_latest.md"
    path.write_text(report, encoding="utf-8")
    print(f"\n{report}\nSaved to {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
