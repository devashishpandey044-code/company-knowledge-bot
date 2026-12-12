"""Node 2: search the company's documents with the current query."""

from typing import Any

from app.graph.state import Node, RetrievalState, SearchFn


def make_retrieve_node(search: SearchFn) -> Node:
    async def retrieve(state: RetrievalState) -> dict[str, Any]:
        query = state["search_query"]
        return {
            "matches": await search(query),
            "attempts": state["attempts"] + 1,
            "tried_queries": [*state["tried_queries"], query],
        }

    return retrieve
