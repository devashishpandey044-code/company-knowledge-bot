"""The self-correcting retrieval loop, tested with a scripted LLM and a fake search."""

import asyncio
import uuid

from app.graph.nodes.grade import GRADE_PROMPT
from app.graph.nodes.rewrite import REWRITE_PROMPT, clean_query
from app.graph.retrieval_graph import RetrievalResult, find_relevant_chunks
from app.llm.prompting import load_prompt
from app.llm_gateway.client import LLMError
from app.retrieval.vector_search import ChunkMatch


def _chunk(text: str) -> ChunkMatch:
    return ChunkMatch(uuid.uuid4(), uuid.uuid4(), "handbook.pdf", 1, text, 0.3)


class ScriptedLLM:
    """Gives pre-written replies for the rewrite and grade steps, in order."""

    def __init__(self, rewrites: list[str] | None = None, grades: list[str] | None = None) -> None:
        self.rewrites = list(rewrites or [])
        self.grades = list(grades or [])
        self.rewrite_calls: list[str] = []
        self.grade_calls = 0
        self.fail_grading = False

    async def complete(self, messages: list[dict[str, str]]) -> str:
        system, user = messages[0]["content"], messages[-1]["content"]
        if system == load_prompt(REWRITE_PROMPT):
            self.rewrite_calls.append(user)
            return self.rewrites.pop(0)
        if system == load_prompt(GRADE_PROMPT):
            self.grade_calls += 1
            if self.fail_grading:
                raise LLMError("down")
            return self.grades.pop(0)
        raise AssertionError("The retrieval graph should never write the final answer")


class FakeSearch:
    """Returns prepared chunks for known queries, nothing for anything else."""

    def __init__(self, results: dict[str, list[ChunkMatch]]) -> None:
        self.results = results
        self.queries: list[str] = []

    async def __call__(self, query: str) -> list[ChunkMatch]:
        self.queries.append(query)
        return self.results.get(query, [])


def _run(
    llm: ScriptedLLM,
    search: FakeSearch,
    question: str,
    history: list[dict[str, str]] | None = None,
) -> RetrievalResult:
    return asyncio.run(find_relevant_chunks(llm, search, question, history, max_attempts=2))


def test_first_question_is_searched_as_it_is_without_rewriting() -> None:
    leave = _chunk("12 casual leaves per year")
    llm = ScriptedLLM(grades=["[1]"])
    search = FakeSearch({"How many leaves?": [leave]})

    result = _run(llm, search, "How many leaves?")

    assert search.queries == ["How many leaves?"]
    assert llm.rewrite_calls == []
    assert result.chunks == [leave]
    assert result.attempts == 1


def test_follow_up_is_rewritten_into_a_standalone_query_using_the_history() -> None:
    sick = _chunk("8 sick leaves per year")
    llm = ScriptedLLM(rewrites=["How many sick leaves per year?"], grades=["[1]"])
    search = FakeSearch({"How many sick leaves per year?": [sick]})
    history = [
        {"role": "user", "content": "How many casual leaves per year?"},
        {"role": "assistant", "content": "12 casual leaves per year [1]."},
    ]

    result = _run(llm, search, "What about sick leave?", history=history)

    assert search.queries == ["How many sick leaves per year?"]
    assert "How many casual leaves per year?" in llm.rewrite_calls[0]
    assert "[1]" not in llm.rewrite_calls[0]  # old citation numbers are removed
    assert result.chunks == [sick]


def test_grader_keeps_only_the_chunks_that_help() -> None:
    menu, leave, parking = _chunk("Lunch menu"), _chunk("12 leaves"), _chunk("Parking")
    llm = ScriptedLLM(grades=["[2]"])
    search = FakeSearch({"How many leaves?": [menu, leave, parking]})

    result = _run(llm, search, "How many leaves?")

    assert result.chunks == [leave]


def test_nothing_helpful_means_a_second_search_with_a_reworded_query() -> None:
    menu, leave = _chunk("Lunch menu"), _chunk("Annual leave entitlement: 12 days")
    llm = ScriptedLLM(rewrites=["annual leave entitlement days"], grades=["NONE", "[1]"])
    search = FakeSearch(
        {"How many holidays do I get?": [menu], "annual leave entitlement days": [leave]}
    )

    result = _run(llm, search, "How many holidays do I get?")

    assert search.queries == ["How many holidays do I get?", "annual leave entitlement days"]
    assert "How many holidays do I get?" in llm.rewrite_calls[0]  # told what already failed
    assert result.chunks == [leave]
    assert result.attempts == 2


def test_gives_up_after_the_last_attempt() -> None:
    menu = _chunk("Lunch menu")
    llm = ScriptedLLM(rewrites=["another wording"], grades=["NONE", "NONE"])
    search = FakeSearch({"Who is the CEO?": [menu], "another wording": [menu]})

    result = _run(llm, search, "Who is the CEO?")

    assert result.chunks == []
    assert result.attempts == 2
    assert llm.grade_calls == 2


def test_company_without_documents_stops_at_once_without_any_llm_call() -> None:
    llm = ScriptedLLM()
    search = FakeSearch({})

    result = _run(llm, search, "Anything?")

    assert result.chunks == []
    assert result.attempts == 1
    assert llm.grade_calls == 0
    assert llm.rewrite_calls == []


def test_grader_outage_keeps_everything_the_search_found() -> None:
    menu, leave = _chunk("Lunch menu"), _chunk("12 leaves")
    llm = ScriptedLLM()
    llm.fail_grading = True
    search = FakeSearch({"How many leaves?": [menu, leave]})

    result = _run(llm, search, "How many leaves?")

    assert result.chunks == [menu, leave]


def test_rewritten_query_is_cleaned_up() -> None:
    assert clean_query('"sick leave policy"\nBecause the user asked...', "q") == "sick leave policy"
    assert clean_query("   ", fallback="original question") == "original question"
