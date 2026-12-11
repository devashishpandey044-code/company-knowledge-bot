"""Turn uploaded files into plain text, page by page where the format has pages."""

import io
import re
from dataclasses import dataclass

import docx
from pypdf import PdfReader


@dataclass(frozen=True)
class PageText:
    page_number: int | None  # None for formats without pages (DOCX, TXT, MD)
    text: str


class ExtractionError(Exception):
    """The file couldn't be read (damaged, password-protected, unsupported)."""


def clean_text(text: str) -> str:
    """Remove characters that break storage and tidy up whitespace."""
    text = text.replace("\x00", "")  # Postgres can't store this character
    text = re.sub(r"[ \t]+", " ", text)  # many spaces/tabs -> one space
    text = re.sub(r" *\n *", "\n", text)  # no spaces around line breaks
    text = re.sub(r"\n{3,}", "\n\n", text)  # at most one blank line in a row
    return text.strip()


def _extract_pdf(data: bytes) -> list[PageText]:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise ExtractionError("This PDF is password-protected")
        return [
            PageText(page_number=number, text=clean_text(page.extract_text() or ""))
            for number, page in enumerate(reader.pages, start=1)
        ]
    except ExtractionError:
        raise
    except Exception as exc:  # damaged PDFs fail in many different ways
        raise ExtractionError("This PDF could not be read (it may be damaged)") from exc


def _extract_docx(data: bytes) -> list[PageText]:
    try:
        document = docx.Document(io.BytesIO(data))
    except Exception as exc:
        raise ExtractionError("This DOCX file could not be read (it may be damaged)") from exc

    parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
    for table in document.tables:  # tables often hold the important facts (rates, dates)
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return [PageText(page_number=None, text=clean_text("\n\n".join(parts)))]


def extract_pages(data: bytes, content_type: str) -> list[PageText]:
    """Extract text from an uploaded file based on its content type."""
    if content_type == "application/pdf":
        return _extract_pdf(data)
    if content_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        return _extract_docx(data)
    if content_type in {"text/plain", "text/markdown"}:
        return [PageText(page_number=None, text=clean_text(data.decode("utf-8")))]
    raise ExtractionError(f"No text extractor for {content_type}")
