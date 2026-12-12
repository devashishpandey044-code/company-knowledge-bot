"""Retrieval evaluation: does search find the right passage for each golden question?

Run from backend/:   python -m evaluation.retrieval_eval
No LLM and no database needed, so CI runs it on every pull request.
"""

import sys
from dataclasses import dataclass

from app.core.config import get_settings
from app.retrieval.embedder import Embedder
from app.retrieval.vector_search import ChunkMatch
from evaluation.common import (
    GoldenCase,
    InMemoryIndex,
    is_evidence,
    load_corpus_chunks,
    load_golden_cases,
)

# The quality gate: CI fails if search gets worse than this
MIN_HIT_AT_3 = 0.85
MIN_MRR = 0.7


@dataclass(frozen=True)
class RetrievalScores:
    cases: int
    k: int
    hit_at_1: float  # right chunk ranked first
    hit_at_3: float  # right chunk in the top 3
    hit_at_k: float  # right chunk among the chunks the LLM receives
    mrr: float  # Mean Reciprocal Rank: 1st place = 1, 2nd = 0.5, 3rd = 0.33, missing = 0
    misses: list[str]  # ids of questions where the right chunk was not found at all

    @property
    def passed(self) -> bool:
        return self.hit_at_3 >= MIN_HIT_AT_3 and self.mrr >= MIN_MRR


def first_hit_rank(results: list[ChunkMatch], case: GoldenCase) -> int | None:
    """Position (1, 2, 3...) of the first correct chunk, or None if it isn't there."""
    for rank, match in enumerate(results, start=1):
        if is_evidence(match, case):
            return rank
    return None


def compute_scores(case_ids: list[str], ranks: list[int | None], k: int) -> RetrievalScores:
    count = len(ranks)

    def hit_rate(limit: int) -> float:
        return sum(1 for rank in ranks if rank is not None and rank <= limit) / count

    return RetrievalScores(
        cases=count,
        k=k,
        hit_at_1=hit_rate(1),
        hit_at_3=hit_rate(3),
        hit_at_k=hit_rate(k),
        mrr=sum(1 / rank for rank in ranks if rank is not None) / count,
        misses=[case_id for case_id, rank in zip(case_ids, ranks, strict=True) if rank is None],
    )


def evaluate_retrieval(embedder: Embedder) -> RetrievalScores:
    cases = [case for case in load_golden_cases() if case.answerable]
    index = InMemoryIndex(embedder, load_corpus_chunks())
    k = get_settings().answer_top_k
    ranks = [first_hit_rank(index.search_sync(case.question, k), case) for case in cases]
    return compute_scores([case.id for case in cases], ranks, k)


def main() -> int:
    from app.retrieval.embedder import FastEmbedEmbedder

    scores = evaluate_retrieval(FastEmbedEmbedder(get_settings()))
    print(f"Retrieval evaluation on {scores.cases} golden questions")
    print(f"  hit@1  {scores.hit_at_1:.2f}")
    print(f"  hit@3  {scores.hit_at_3:.2f}   (gate: >= {MIN_HIT_AT_3})")
    print(f"  hit@{scores.k}  {scores.hit_at_k:.2f}")
    print(f"  MRR    {scores.mrr:.2f}   (gate: >= {MIN_MRR})")
    if scores.misses:
        print(f"  Not found: {', '.join(scores.misses)}")
    print("PASS" if scores.passed else "FAIL")
    return 0 if scores.passed else 1


if __name__ == "__main__":
    sys.exit(main())
