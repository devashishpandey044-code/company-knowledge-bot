"""Upload validation rules."""

import pytest

from app.services.document_service import (
    FileTooLargeError,
    UnsupportedFileError,
    safe_filename,
    validate_upload,
)


def test_real_pdf_is_accepted() -> None:
    name, content_type = validate_upload("Q1 Report.pdf", b"%PDF-1.7 content", 1000)
    assert name == "Q1_Report.pdf"
    assert content_type == "application/pdf"


def test_unknown_file_type_is_rejected() -> None:
    with pytest.raises(UnsupportedFileError):
        validate_upload("setup.exe", b"MZ executable", 1000)


def test_file_pretending_to_be_a_pdf_is_rejected() -> None:
    with pytest.raises(UnsupportedFileError):
        validate_upload("invoice.pdf", b"this is not really a pdf", 1000)


def test_empty_file_is_rejected() -> None:
    with pytest.raises(UnsupportedFileError):
        validate_upload("notes.txt", b"", 1000)


def test_too_large_file_is_rejected() -> None:
    with pytest.raises(FileTooLargeError):
        validate_upload("notes.txt", b"x" * 11, 10)


def test_text_files_must_be_utf8() -> None:
    with pytest.raises(UnsupportedFileError):
        validate_upload("notes.txt", b"\xff\xfe\x00bad", 1000)


def test_safe_filename_removes_folders_and_odd_characters() -> None:
    assert safe_filename("../../etc/pass wd.pdf") == "pass_wd.pdf"
    assert safe_filename("C:\\Users\\me\\Q1 report.pdf") == "Q1_report.pdf"
