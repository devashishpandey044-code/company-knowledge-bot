"""Build real test files (PDF, DOCX) in memory."""

import io

import docx
from fpdf import FPDF

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def make_pdf(pages: list[str]) -> bytes:
    """A real PDF with one page per string. An empty string makes a page with no text."""
    pdf = FPDF()
    for text in pages:
        pdf.add_page()
        pdf.set_font("Helvetica", size=11)
        if text:
            pdf.multi_cell(0, 6, text)
    return bytes(pdf.output())


def make_docx(paragraphs: list[str], table_rows: list[list[str]] | None = None) -> bytes:
    """A real DOCX with the given paragraphs and an optional table."""
    document = docx.Document()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    if table_rows:
        table = document.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for row_cells, row_values in zip(table.rows, table_rows, strict=True):
            for cell, value in zip(row_cells.cells, row_values, strict=True):
                cell.text = value
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()
