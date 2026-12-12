"""The shared "notebook" every step of the retrieval graph reads from and writes to."""

from collections.abc import Awaitable, Callable
from typing import Any, Protocol, TypedDict

from app.llm_gateway.client import Message
from app.retrieval.vector_search import ChunkMatch

# A function that takes a search query and returns the closest chunks (from ONE company)
SearchFn = Callable[[str], Awaitable[list[ChunkMatch]]]


class RetrievalState(TypedDict):
    question: str  # exactly what the user typed
    history: list[Message]  # earlier messages in the chat (empty for a first question)
    search_query: str  # the standalone query actually used for searching
    tried_queries: list[str]  # every query searched so far
    matches: list[ChunkMatch]  # what the latest search found
    relevant: list[ChunkMatch]  # the matches the grader says really help
    attempts: int  # how many searches have run


class Node(Protocol):
    """One step of the graph: reads the state, returns only the fields it changes."""

    def __call__(self, state: RetrievalState) -> Awaitable[dict[str, Any]]: ...
