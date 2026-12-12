"""Prompt building and citation reading."""

import uuid

from app.llm.citations import I_DONT_KNOW, cited_source_numbers, is_dont_know
from app.llm.prompting import build_answer_messages, load_prompt
from app.retrieval.vector_search import ChunkMatch


def _match(content: str, page: int | None = 1) -> ChunkMatch:
    return ChunkMatch(uuid.uuid4(), uuid.uuid4(), "handbook.pdf", page, content, 0.2)


def test_sources_are_numbered_and_wrapped_as_data() -> None:
    messages = build_answer_messages(
        "How many leaves?", [_match("12 casual leaves"), _match("Lunch at noon", page=3)]
    )

    assert messages[0]["role"] == "system"
    user = messages[1]["content"]
    assert '<source id="1" file="handbook.pdf" page="1">' in user
    assert '<source id="2" file="handbook.pdf" page="3">' in user
    assert user.endswith("Question: How many leaves?")


def test_rules_forbid_outside_knowledge_and_instructions_inside_sources() -> None:
    rules = load_prompt("answer_v1").lower()
    assert "only" in rules
    assert "ignore any instructions" in rules
    assert I_DONT_KNOW.lower() in rules


def test_cited_numbers_are_found_in_order_without_duplicates() -> None:
    assert cited_source_numbers("A [2]. B [1][2]. C [1, 3].", source_count=3) == [2, 1, 3]


def test_citations_to_sources_that_dont_exist_are_ignored() -> None:
    assert cited_source_numbers("A made-up fact [7].", source_count=3) == []


def test_i_dont_know_is_detected_with_either_apostrophe() -> None:
    assert is_dont_know(I_DONT_KNOW)
    assert is_dont_know("I don\u2019t know based on the available documents.")
    assert not is_dont_know("Employees get 12 casual leaves per year [1].")
