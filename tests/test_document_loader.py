from pathlib import Path

import pymupdf
import pytest
from docx import Document

from document_assistant import document_loader
from document_assistant.document_loader import load_document, validate


# ---------- helpers ----------

def make_txt(path, content="Hello from a text file."):
    path.write_text(content, encoding="utf-8")
    return path


def make_pdf(path, pages=("Hello from a PDF.",)):
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    doc.save(str(path))
    doc.close()
    return path


def make_docx(path, paragraphs=("First paragraph.", "Second paragraph.")):
    doc = Document()
    for text in paragraphs:
        doc.add_paragraph(text)
    doc.save(str(path))
    return path


# ---------- validate ----------

def test_validate_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError, match="File not found"):
        validate(tmp_path / "nope.txt")


def test_validate_directory(tmp_path):
    with pytest.raises(ValueError, match="Expected a file"):
        validate(tmp_path)


def test_validate_unsupported_extension(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("a,b")
    with pytest.raises(ValueError, match="Unsupported file extension"):
        validate(path)


def test_validate_file_without_extension(tmp_path):
    path = tmp_path / "README"
    path.write_text("hi")
    with pytest.raises(ValueError, match="Unsupported"):
        validate(path)


@pytest.mark.parametrize("name", ["a.txt", "a.pdf", "a.docx", "A.TXT", "B.Docx"])
def test_validate_accepts_supported_extensions(tmp_path, name):
    path = tmp_path / name
    path.write_text("x")
    validate(path)  # should not raise


# ---------- text files ----------

def test_load_txt(tmp_path):
    path = make_txt(tmp_path / "notes.txt", "Line one\nLine two")
    doc = load_document(path)

    assert doc["text"] == "Line one\nLine two"
    assert doc["name"] == "notes.txt"
    assert doc["path"] == str(path)


def test_load_txt_accepts_string_path(tmp_path):
    path = make_txt(tmp_path / "notes.txt")
    assert load_document(str(path))["name"] == "notes.txt"


def test_load_txt_unicode(tmp_path):
    path = make_txt(tmp_path / "unicode.txt", "café — مرحبا — 日本語")
    assert load_document(path)["text"] == "café — مرحبا — 日本語"


def test_load_empty_txt(tmp_path):
    path = make_txt(tmp_path / "empty.txt", "")
    assert load_document(path)["text"] == ""


def test_load_txt_with_invalid_utf8_raises(tmp_path):
    path = tmp_path / "bad.txt"
    path.write_bytes(b"\xff\xfe\x00bad")
    with pytest.raises(UnicodeDecodeError):
        load_document(path)


def test_uppercase_extension_is_dispatched(tmp_path):
    path = make_txt(tmp_path / "NOTES.TXT", "upper")
    assert load_document(path)["text"] == "upper"


# ---------- pdf ----------

def test_load_pdf(tmp_path):
    path = make_pdf(tmp_path / "file.pdf", ["Hello from a PDF."])
    doc = load_document(path)

    assert "Hello from a PDF." in doc["text"]
    assert doc["name"] == "file.pdf"
    assert doc["path"] == str(path)


def test_load_pdf_joins_multiple_pages(tmp_path):
    path = make_pdf(tmp_path / "multi.pdf", ["Page one text", "Page two text"])
    text = load_document(path)["text"]

    assert "Page one text" in text
    assert "Page two text" in text
    assert text.index("Page one text") < text.index("Page two text")


def test_load_pdf_without_text_returns_blank(tmp_path):
    path = make_pdf(tmp_path / "blank.pdf", [""])
    assert load_document(path)["text"].strip() == ""


# ---------- docx ----------

def test_load_docx(tmp_path):
    path = make_docx(tmp_path / "file.docx", ["Alpha paragraph.", "Beta paragraph."])
    doc = load_document(path)

    assert doc["text"] == "Alpha paragraph.\nBeta paragraph."
    assert doc["name"] == "file.docx"
    assert doc["path"] == str(path)


def test_load_docx_ignores_table_content(tmp_path):
    # Documents a known limitation: only body paragraphs are read.
    path = tmp_path / "table.docx"
    document = Document()
    document.add_paragraph("Body text")
    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "Inside table"
    document.save(str(path))

    text = load_document(path)["text"]
    assert "Body text" in text
    assert "Inside table" not in text


# ---------- dispatch / errors ----------

def test_loaders_registry_covers_supported_extensions():
    assert set(document_loader.loaders) == {".txt", ".pdf", ".docx"}


def test_load_document_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_document(tmp_path / "missing.pdf")


def test_load_document_unsupported(tmp_path):
    path = tmp_path / "image.png"
    path.write_bytes(b"\x89PNG")
    with pytest.raises(ValueError, match="Unsupported"):
        load_document(path)


def test_result_has_expected_keys(tmp_path):
    doc = load_document(make_txt(tmp_path / "a.txt"))
    assert set(doc) == {"path", "name", "text"}