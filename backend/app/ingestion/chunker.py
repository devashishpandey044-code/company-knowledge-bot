"""Split page texts into overlapping chunks that never cross a page boundary."""

from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.ingestion.extractors import PageText

# Pieces shorter than this are usually junk (page numbers, headers): skip them
MIN_CHUNK_CHARS = 20


@dataclass(frozen=True)
class TextChunk:
    index: int
    page_number: int | None
    content: str


def chunk_pages(pages: list[PageText], chunk_size: int, chunk_overlap: int) -> list[TextChunk]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        # Try to split at paragraphs first, then lines, sentences, words, and finally characters
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks: list[TextChunk] = []
    for page in pages:
        for piece in splitter.split_text(page.text):
            content = piece.strip()
            if len(content) < MIN_CHUNK_CHARS:
                continue
            chunks.append(
                TextChunk(index=len(chunks), page_number=page.page_number, content=content)
            )
    return chunks
