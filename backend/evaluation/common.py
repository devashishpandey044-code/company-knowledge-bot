"""Shared pieces for the evaluations: the sample company's documents and golden questions."""

import json
import math
import uuid
from dataclasses import dataclass
from pathlib import Path

from app.core.config import ROOT_DIR, get_settings
from app.ingestion.chunker import chunk_pages
from app.ingestion.extractors import extract_pages
from app.retrieval.embedder import Embedder
from app.retrieval.vector_search import ChunkMatch

EVALS_DIR = ROOT_DIR / "evals"
CORPUS_DIR = EVALS_DIR / "sample_company"
GOLDEN_FILE = EVALS_DIR / "datasets" / "golden_v1.jsonl"
REPORTS_DIR = EVALS_DIR / "reports"


@dataclass(frozen=True)
class GoldenCase:
    """One test question with its known right answer."""

    id: str
    question: str
    source: str | None  # the document that answers it (None = the documents can't answer it)
    evidence: str | None  # a phrase the right chunk must contain
    must_include: list[list[str]]  # for each group, the answer must contain at least one option

    @property
    def answerable(self) -> bool:
        return self.source is not None


def load_golden_cases(path: Path = GOLDEN_FILE) -> list[GoldenCase]:
    """Read the golden questions (JSONL = one JSON object per line)."""
    cases: list[GoldenCase] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            data = json.loads(line)
            cases.append(
                GoldenCase(
                    id=data["id"],
                    question=data["question"],
                    source=data.get("source"),
                    evidence=data.get("evidence"),
                    must_include=data.get("must_include", []),
                )
            )
    return cases


def load_corpus_chunks(corpus_dir: Path = CORPUS_DIR) -> list[ChunkMatch]:
    """Read every sample document and chunk it exactly like real uploads are chunked."""
    settings = get_settings()
    chunks: list[ChunkMatch] = []
    for path in sorted(corpus_dir.glob("*.md")):
        document_id = uuid.uuid4()
        pages = extract_pages(path.read_bytes(), "text/markdown")
        for chunk in chunk_pages(pages, settings.chunk_size_chars, settings.chunk_overlap_chars):
            chunks.append(
                ChunkMatch(
                    uuid.uuid4(), document_id, path.name, chunk.page_number, chunk.content, 0.0
                )
            )
    return chunks


def cosine_distance(a: list[float], b: list[float]) -> float:
    """0 = same direction (same meaning), 2 = opposite. The same measure pgvector's <=> uses."""
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norms = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return 1.0 - dot / norms if norms else 1.0


class InMemoryIndex:
    """A tiny vector search over the sample documents, so evaluations need no database."""

    def __init__(self, embedder: Embedder, chunks: list[ChunkMatch]) -> None:
        self._embedder = embedder
        self._chunks = chunks
        self._vectors = embedder.embed_documents([chunk.content for chunk in chunks])

    def search_sync(self, query: str, top_k: int) -> list[ChunkMatch]:
        query_vector = self._embedder.embed_query(query)
        scored = [
            chunk._replace(distance=cosine_distance(query_vector, vector))
            for chunk, vector in zip(self._chunks, self._vectors, strict=True)
        ]
        return sorted(scored, key=lambda chunk: chunk.distance)[:top_k]

    async def search(self, query: str) -> list[ChunkMatch]:
        """Same shape as the app's search function, so the LangGraph loop can use it."""
        return self.search_sync(query, get_settings().answer_top_k)


def is_evidence(match: ChunkMatch, case: GoldenCase) -> bool:
    """Is this chunk the one that answers the question?"""
    if case.source is None or case.evidence is None:
        return False
    return match.filename == case.source and case.evidence.lower() in match.content.lower()
