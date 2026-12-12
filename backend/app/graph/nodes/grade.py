"""Node 3: ask the LLM which of the found chunks really help answer the question."""

import logging
from typing import Any

from app.graph.state import Node, RetrievalState
from app.llm.citations import cited_source_numbers
from app.llm.prompting import format_sources, load_prompt
from app.llm_gateway.client import ChatLLM, LLMError, Message
from app.retrieval.vector_search import ChunkMatch

logger = logging.getLogger(__name__)

GRADE_PROMPT = "grade_v1"


def build_grade_messages(query: str, matches: list[ChunkMatch]) -> list[Message]:
    return [
        {"role": "system", "content": load_prompt(GRADE_PROMPT)},
        {"role": "user", "content": f"Sources:\n{format_sources(matches)}\n\nQuestion: {query}"},
    ]


def parse_grade(reply: str, matches: list[ChunkMatch]) -> list[ChunkMatch]:
    """'[1][3]' -> chunks 1 and 3. 'NONE' -> no chunks. Anything unclear -> keep them all."""
    numbers = cited_source_numbers(reply, len(matches))
    if numbers:
        return [matches[number - 1] for number in sorted(numbers)]
    if "NONE" in reply.upper():
        return []
    logger.warning("Unclear grader reply; keeping all chunks")
    return matches


def make_grade_node(llm: ChatLLM) -> Node:
    async def grade(state: RetrievalState) -> dict[str, Any]:
        matches = state["matches"]
        if not matches:
            return {"relevant": []}  # nothing found: nothing to grade
        try:
            reply = await llm.complete(build_grade_messages(state["search_query"], matches))
        except LLMError:
            # Grading is an improvement, not a must: keep everything the search found
            logger.warning("Grader unavailable; keeping all chunks")
            return {"relevant": matches}
        return {"relevant": parse_grade(reply, matches)}

    return grade
