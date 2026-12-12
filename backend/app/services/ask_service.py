"""Answer questions from a company's own documents, with citations."""

import asyncio
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.llm.citations import I_DONT_KNOW, cited_source_numbers, is_dont_know
from app.llm.prompting import ANSWER_PROMPT, build_answer_messages
from app.llm_gateway.client import ChatLLM
from app.retrieval.embedder import Embedder
from app.retrieval.vector_search import search_chunks
from app.schemas.ask import AskRequest, AskResponse, Citation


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
    # 1. Retrieve: the most relevant chunks from THIS company's documents only
    query_vector = await asyncio.to_thread(embedder.embed_query, data.question)
    matches = await search_chunks(db, org_id, query_vector, top_k=get_settings().answer_top_k)
    if not matches:
        return _not_answered(data.question)  # nothing to go on: no LLM call, no guessing

    # 2. Generate: the LLM answers from the numbered sources (raises LLMError if unavailable)
    answer = await llm.complete(build_answer_messages(data.question, matches))
    if is_dont_know(answer):
        return _not_answered(data.question)

    # 3. Cite: map each [n] in the answer back to its file, page and chunk
    citations = [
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
    return AskResponse(
        question=data.question,
        answer=answer,
        answered=True,
        citations=citations,
        prompt_version=ANSWER_PROMPT,
    )
