"""Answer questions from a company's own documents, with citations."""

import asyncio
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.graph.retrieval_graph import find_relevant_chunks
from app.graph.state import SearchFn
from app.llm.citations import I_DONT_KNOW, cited_source_numbers, is_dont_know
from app.llm.prompting import ANSWER_PROMPT, build_answer_messages
from app.llm_gateway.client import ChatLLM
from app.retrieval.embedder import Embedder
from app.retrieval.vector_search import ChunkMatch, search_chunks
from app.schemas.ask import AskRequest, AskResponse, Citation


async def retrieve(
    db: AsyncSession, embedder: Embedder, org_id: uuid.UUID, query: str
) -> list[ChunkMatch]:
    """The most relevant chunks from THIS company's documents only."""
    query_vector = await asyncio.to_thread(embedder.embed_query, query)
    return await search_chunks(db, org_id, query_vector, top_k=get_settings().answer_top_k)


def make_search(db: AsyncSession, embedder: Embedder, org_id: uuid.UUID) -> SearchFn:
    """A search function for the retrieval graph, locked to ONE company."""

    async def search(query: str) -> list[ChunkMatch]:
        matches = await retrieve(db, embedder, org_id, query)
        await db.commit()  # give the database connection back while the AI is thinking
        return matches

    return search


def build_citations(answer: str, matches: list[ChunkMatch]) -> list[Citation]:
    """Map each [n] in the answer back to its file, page and chunk."""
    return [
        Citation(
            number=number,
            chunk_id=matches[number - 1].chunk_id,
            document_id=matches[number - 1].document_id,
            filename=matches[number - 1].filename,
            page_number=matches[number - 1].page_number,
            snippet=matches[number - 1].content[:240],
        )
        for number in cited_source_numbers(answer, len(matches))
    ]


def _not_answered(question: str) -> AskResponse:
    return AskResponse(
        question=question,
        answer=I_DONT_KNOW,
        answered=False,
        citations=[],
        prompt_version=ANSWER_PROMPT,
    )


async def answer_question(
    db: AsyncSession, embedder: Embedder, llm: ChatLLM, org_id: uuid.UUID, data: AskRequest
) -> AskResponse:
    # 1. Retrieve with the self-correcting loop: search, grade, retry with a reworded query
    result = await find_relevant_chunks(llm, make_search(db, embedder, org_id), data.question)
    if not result.chunks:
        return _not_answered(data.question)  # nothing helpful found: no answer, no guessing

    # 2. Generate (raises LLMError if the model is unavailable)
    answer = await llm.complete(build_answer_messages(data.question, result.chunks))
    if is_dont_know(answer):
        return _not_answered(data.question)

    # 3. Cite
    return AskResponse(
        question=data.question,
        answer=answer,
        answered=True,
        citations=build_citations(answer, result.chunks),
        prompt_version=ANSWER_PROMPT,
    )
