"""The evaluation tools themselves: the golden data is valid and the maths is right."""

import uuid

from evaluation.answer_eval import has_expected_facts
from evaluation.common import (
    InMemoryIndex,
    is_evidence,
    load_corpus_chunks,
    load_golden_cases,
)
from evaluation.retrieval_eval import compute_scores, first_hit_rank
from tests.integration.fakes import FakeEmbedder


def test_golden_questions_are_well_formed() -> None:
    cases = load_golden_cases()

    assert len({case.id for case in cases}) == len(cases)  # no duplicate ids
    assert any(not case.answerable for case in cases)  # some must test "I don't know"
    for case in cases:
        if case.answerable:
            assert case.evidence and case.must_include, case.id
        else:
            assert case.evidence is None and case.must_include == [], case.id


def test_every_evidence_phrase_exists_in_one_chunk_of_its_document() -> None:
    chunks = load_corpus_chunks()
    for case in load_golden_cases():
        if case.answerable:
            assert any(is_evidence(chunk, case) for chunk in chunks), case.id


def test_scores_are_calculated_correctly() -> None:
    scores = compute_scores(["a", "b", "c", "d"], [1, 2, None, 4], k=6)

    assert scores.hit_at_1 == 0.25
    assert scores.hit_at_3 == 0.5
    assert scores.hit_at_k == 0.75
    assert scores.mrr == (1 + 0.5 + 0.25) / 4
    assert scores.misses == ["c"]


def test_in_memory_search_ranks_the_matching_chunk_first() -> None:
    chunks = load_corpus_chunks()
    index = InMemoryIndex(FakeEmbedder(), chunks)
    case = next(c for c in load_golden_cases() if c.id == "security-phishing")

    results = index.search_sync("forward phishing email security", top_k=3)

    assert first_hit_rank(results, case) == 1
    assert all(isinstance(chunk.chunk_id, uuid.UUID) for chunk in results)


def test_expected_facts_check() -> None:
    assert has_expected_facts("You get 12 casual leave days [1].", [["12"]])
    assert has_expected_facts("Up to five days [1].", [["5", "five"]])
    assert not has_expected_facts("You get 10 days [1].", [["12"]])
