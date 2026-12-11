"""Text extraction and chunking rules."""

import pytest

from app.ingestion.chunker import MIN_CHUNK_CHARS, chunk_pages
from app.ingestion.extractors import ExtractionError, PageText, clean_text, extract_pages
from tests.factories import DOCX_CONTENT_TYPE, make_docx, make_pdf


def test_pdf_text_is_extracted_page_by_page() -> None:
    pdf = make_pdf(["Leave policy: 12 casual leaves.", "Remote work: two days a week."])

    pages = extract_pages(pdf, "application/pdf")

    assert [page.page_number for page in pages] == [1, 2]
    assert "12 casual leaves" in pages[0].text
    assert "two days a week" in pages[1].text


def test_docx_paragraphs_and_tables_are_extracted() -> None:
    data = make_docx(["Holiday policy applies to all staff."], [["Plan", "Price"], ["Pro", "999"]])

    pages = extract_pages(data, DOCX_CONTENT_TYPE)

    assert pages[0].page_number is None
    assert "Holiday policy" in pages[0].text
    assert "Pro | 999" in pages[0].text


def test_text_file_is_read_as_utf8() -> None:
    pages = extract_pages("Namaste. Café rules apply.".encode(), "text/plain")
    assert pages[0].text == "Namaste. Café rules apply."


def test_damaged_pdf_raises_a_clear_error() -> None:
    with pytest.raises(ExtractionError):
        extract_pages(b"%PDF-1.4 this is not really a pdf", "application/pdf")


def test_clean_text_removes_null_characters_and_extra_blank_lines() -> None:
    assert clean_text("Hello\x00 world\n\n\n\nBye   now") == "Hello world\n\nBye now"


def test_long_text_becomes_overlapping_chunks_within_the_size_limit() -> None:
    text = " ".join(f"word{number}" for number in range(400))  # every word is unique

    chunks = chunk_pages([PageText(page_number=3, text=text)], chunk_size=200, chunk_overlap=40)

    assert len(chunks) > 1
    assert all(len(chunk.content) <= 200 for chunk in chunks)
    assert [chunk.index for chunk in chunks] == list(range(len(chunks)))
    assert all(chunk.page_number == 3 for chunk in chunks)
    # Overlap: the next chunk starts with words that ended the previous one
    assert chunks[1].content.split()[0] in chunks[0].content.split()


def test_chunks_never_mix_pages() -> None:
    pages = [
        PageText(1, "First page text that is long enough."),
        PageText(2, "Second page text that is also long enough."),
    ]

    chunks = chunk_pages(pages, chunk_size=1000, chunk_overlap=100)

    assert [(chunk.page_number, chunk.content) for chunk in chunks] == [
        (1, "First page text that is long enough."),
        (2, "Second page text that is also long enough."),
    ]


def test_tiny_pieces_like_page_numbers_are_skipped() -> None:
    assert chunk_pages([PageText(1, "12")], chunk_size=1000, chunk_overlap=100) == []
    assert MIN_CHUNK_CHARS > 2
