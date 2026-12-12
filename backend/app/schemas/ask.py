"""Request/response shapes for asking questions."""

import uuid

from pydantic import BaseModel, ConfigDict, Field


class AskRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=2000)


class Citation(BaseModel):
    number: int  # the [n] used in the answer
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    filename: str
    page_number: int | None
    snippet: str  # the start of the cited chunk, for a preview


class AskResponse(BaseModel):
    question: str
    answer: str
    answered: bool  # False when the documents didn't contain the answer
    citations: list[Citation]
    prompt_version: str
