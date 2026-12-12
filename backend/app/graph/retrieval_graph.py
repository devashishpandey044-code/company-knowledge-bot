"""The self-correcting retrieval loop, built with LangGraph.

START -> rewrite -> retrieve -> grade --(helpful chunks found)-----------> END
            ^                      |
            |                      +--(nothing helpful, tries left)--+
            +--------------------------------------------------------+
"""

from dataclasses import dataclass
from typing import Any, Literal

from langgraph.graph import END, START, StateGraph

from app.core.config import get_settings
from app.graph.nodes.grade import make_grade_node
from app.graph.nodes.retrieve import make_retrieve_node
from app.graph.nodes.rewrite import make_rewrite_node
from app.graph.state import RetrievalState, SearchFn
from app.llm_gateway.client import ChatLLM, Message
from app.retrieval.vector_search import ChunkMatch


@dataclass(frozen=True)
class RetrievalResult:
    chunks: list[ChunkMatch]  # only the helpful ones (may be empty)
    search_query: str  # the last query used
    attempts: int


def build_retrieval_graph(llm: ChatLLM, search: SearchFn, max_attempts: int) -> Any:
    def decide(state: RetrievalState) -> Literal["retry", "done"]:
        if state["relevant"]:
            return "done"  # found helpful chunks
        if not state["matches"]:
            return "done"  # the company has no searchable documents at all
        if state["attempts"] >= max_attempts:
            return "done"  # out of tries: the answer will be "I don't know"
        return "retry"  # try again with a reworded query

    graph = StateGraph(RetrievalState)
    graph.add_node("rewrite", make_rewrite_node(llm))
    graph.add_node("retrieve", make_retrieve_node(search))
    graph.add_node("grade", make_grade_node(llm))
    graph.add_edge(START, "rewrite")
    graph.add_edge("rewrite", "retrieve")
    graph.add_edge("retrieve", "grade")
    graph.add_conditional_edges("grade", decide, {"retry": "rewrite", "done": END})
    return graph.compile()


async def find_relevant_chunks(
    llm: ChatLLM,
    search: SearchFn,
    question: str,
    history: list[Message] | None = None,
    max_attempts: int | None = None,
) -> RetrievalResult:
    graph = build_retrieval_graph(
        llm, search, max_attempts or get_settings().retrieval_max_attempts
    )
    start: RetrievalState = {
        "question": question,
        "history": history or [],
        "search_query": question,
        "tried_queries": [],
        "matches": [],
        "relevant": [],
        "attempts": 0,
    }
    final = await graph.ainvoke(start)
    return RetrievalResult(
        chunks=final["relevant"], search_query=final["search_query"], attempts=final["attempts"]
    )
