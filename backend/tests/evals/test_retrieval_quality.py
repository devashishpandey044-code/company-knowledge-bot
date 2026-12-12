"""Quality gate: search must keep finding the right passages for the golden questions.

Uses the REAL embedding model (downloaded once, then cached), so it is marked "eval".
"""

import pytest

from app.core.config import get_settings
from app.retrieval.embedder import FastEmbedEmbedder
from evaluation.retrieval_eval import MIN_HIT_AT_3, MIN_MRR, evaluate_retrieval

pytestmark = pytest.mark.eval


def test_search_finds_the_right_passage_for_the_golden_questions() -> None:
    scores = evaluate_retrieval(FastEmbedEmbedder(get_settings()))

    assert scores.hit_at_3 >= MIN_HIT_AT_3, f"hit@3 too low: {scores.hit_at_3:.2f}"
    assert scores.mrr >= MIN_MRR, f"MRR too low: {scores.mrr:.2f}"
