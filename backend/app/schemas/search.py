"""Request/response shapes for search."""

import uuid

from pydantic import BaseModel, ConfigDict, Field


class SearchRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)  # "   " counts as empty

    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)  # how many passages to return


class SearchResult(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    filename: str
    page_number: int | None
    content: str
    score: float  # 1 = same meaning; lower = less related


class SearchResponse(BaseModel):
    query: str
    results: list[SearchResult]
