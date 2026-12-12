"""Node 1: rewrite the question into a standalone search query (only when needed)."""

import logging
from typing import Any

from app.graph.state import Node, RetrievalState
from app.llm.citations import remove_citation_marks
from app.llm.prompting import load_prompt
from app.llm_gateway.client import ChatLLM, LLMError, Message

logger = logging.getLogger(__name__)

REWRITE_PROMPT = "rewrite_v1"
MAX_QUERY_CHARS = 500


def build_rewrite_messages(
    question: str, history: list[Message], tried_queries: list[str]
) -> list[Message]:
    parts: list[str] = []
    if history:
        lines = [
            f"{m['role']}: {remove_citation_marks(m['content'])[:MAX_QUERY_CHARS]}" for m in history
        ]
        parts.append("Earlier conversation:\n" + "\n".join(lines))
    if tried_queries:
        tried = "\n".join(f"- {query}" for query in tried_queries)
        parts.append(f"Searches that found nothing useful:\n{tried}")
    parts.append(f"Latest question: {question}")
    return [
        {"role": "system", "content": load_prompt(REWRITE_PROMPT)},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def clean_query(reply: str, fallback: str) -> str:
    """Keep the first line, without quotes. Fall back to the question if nothing is left."""
    lines = reply.strip().splitlines()
    first_line = lines[0].strip().strip("\"'").strip() if lines else ""
    return first_line[:MAX_QUERY_CHARS] or fallback


def make_rewrite_node(llm: ChatLLM) -> Node:
    async def rewrite(state: RetrievalState) -> dict[str, Any]:
        question = state["question"]
        if not state["history"] and not state["tried_queries"]:
            return {"search_query": question}  # a first question can be searched as it is

        messages = build_rewrite_messages(question, state["history"], state["tried_queries"])
        try:
            reply = await llm.complete(messages)
        except LLMError:
            # Rewriting is an improvement, not a must: fall back to the original question
            logger.warning("Query rewrite unavailable; searching with the original question")
            return {"search_query": question}
        return {"search_query": clean_query(reply, fallback=question)}

    return rewrite
