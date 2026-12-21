"""Unit tests for document_parser utilities.

Covers:
- extract_text_from_txt  (Req 5.3)
- extract_text_from_pdf  (Req 5.1, 5.5) — via real pdfplumber on a minimal PDF
- extract_text_from_docx (Req 5.2, 5.4) — via real python-docx on an in-memory document
- extract_document_text  dispatcher (Req 5.1–5.7)
"""

from __future__ import annotations

import io
import os
import struct
import tempfile
import textwrap
from pathlib import Path

import pytest

from app.utils.document_parser import (
    extract_document_text,
    extract_text_from_docx,
    extract_text_from_pdf,
    extract_text_from_txt,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _write_tmp(content: bytes, suffix: str) -> str:
    """Write *content* to a named temp file and return the path."""
    fd, path = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(fd, "wb") as fh:
        fh.write(content)
    return path


def _make_docx_bytes(paragraphs: list[tuple[str, str]]) -> bytes:
    """Return DOCX bytes for the given (style, text) paragraph list.

    Uses python-docx directly so the resulting file is a real DOCX.
    """
    from docx import Document

    doc = Document()
    for style, text in paragraphs:
        if style == "Normal":
            doc.add_paragraph(text)
        else:
            doc.add_paragraph(text, style=style)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_pdf_bytes_with_pdfplumber(text: str) -> bytes:
    """Create a minimal single-page PDF with *text* at page-body position.

    Uses reportlab if available, otherwise falls back to a hand-crafted
    minimal PDF so the test suite has no extra hard dependency.
    """
    try:
        from reportlab.lib.pagesizes import LETTER
        from reportlab.pdfgen import canvas as rl_canvas

        buf = io.BytesIO()
        c = rl_canvas.Canvas(buf, pagesize=LETTER)
        width, height = LETTER
        # Draw text in the page body (well clear of header/footer margin)
        c.drawString(72, height / 2, text)
        c.save()
        return buf.getvalue()
    except ImportError:
        pass

    # Minimal hand-crafted PDF — just enough for pdfplumber to open it.
    # We embed a single text stream using PDF operator syntax.
    text_escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    # Place text at y=400 on a 612x792 page (well inside the body zone)
    stream_content = f"BT /F1 12 Tf 72 400 Td ({text_escaped}) Tj ET"
    stream_bytes = stream_content.encode("latin-1")
    stream_len = len(stream_bytes)

    objects = []
    offsets = []

    def add_obj(content: str) -> int:
        objects.append(content)
        return len(objects)  # 1-based

    # Obj 1: catalog
    add_obj("1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    # Obj 2: pages
    add_obj("2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n")
    # Obj 3: page
    add_obj(
        "3 0 obj\n"
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792]\n"
        "   /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\n"
        "endobj\n"
    )
    # Obj 4: content stream
    add_obj(
        f"4 0 obj\n<< /Length {stream_len} >>\nstream\n"
        + stream_content
        + "\nendstream\nendobj\n"
    )
    # Obj 5: font
    add_obj(
        "5 0 obj\n"
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\n"
        "endobj\n"
    )

    header = b"%PDF-1.4\n"
    body_parts = [header]
    xref_offsets = []

    current_offset = len(header)
    for obj_str in objects:
        xref_offsets.append(current_offset)
        encoded = obj_str.encode("latin-1")
        body_parts.append(encoded)
        current_offset += len(encoded)

    # Cross-reference table
    xref_offset = current_offset
    xref_lines = [f"xref\n0 {len(objects) + 1}\n".encode("latin-1")]
    xref_lines.append(b"0000000000 65535 f \n")
    for off in xref_offsets:
        xref_lines.append(f"{off:010d} 00000 n \n".encode("latin-1"))

    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode("latin-1")

    return b"".join(body_parts) + b"".join(xref_lines) + trailer


# ---------------------------------------------------------------------------
# TXT extraction tests (Req 5.3)
# ---------------------------------------------------------------------------


class TestExtractTextFromTxt:
    def test_reads_utf8_content(self, tmp_path):
        p = tmp_path / "sample.txt"
        p.write_text("Hello, World!\nSecond line.", encoding="utf-8")
        result = extract_text_from_txt(str(p))
        assert "Hello, World!" in result
        assert "Second line." in result

    def test_reads_latin1_fallback(self, tmp_path):
        p = tmp_path / "latin.txt"
        p.write_bytes("caf\xe9".encode("latin-1"))  # 'café' in latin-1
        result = extract_text_from_txt(str(p))
        assert "caf" in result

    def test_raises_for_missing_file(self):
        with pytest.raises(FileNotFoundError):
            extract_text_from_txt("/nonexistent/path/file.txt")

    def test_empty_file_returns_empty_string(self, tmp_path):
        p = tmp_path / "empty.txt"
        p.write_text("", encoding="utf-8")
        result = extract_text_from_txt(str(p))
        assert result == ""

    def test_multiline_content_preserved(self, tmp_path):
        content = "Line 1\nLine 2\nLine 3\n"
        p = tmp_path / "lines.txt"
        p.write_text(content, encoding="utf-8")
        assert extract_text_from_txt(str(p)) == content


# ---------------------------------------------------------------------------
# DOCX extraction tests (Req 5.2, 5.4)
# ---------------------------------------------------------------------------


class TestExtractTextFromDocx:
    def test_basic_paragraph(self, tmp_path):
        docx_bytes = _make_docx_bytes([("Normal", "Hello from DOCX")])
        p = tmp_path / "test.docx"
        p.write_bytes(docx_bytes)
        result = extract_text_from_docx(str(p))
        assert "Hello from DOCX" in result

    def test_heading_gets_hash_prefix(self, tmp_path):
        docx_bytes = _make_docx_bytes([
            ("Heading 1", "Main Title"),
            ("Normal", "Body text here."),
        ])
        p = tmp_path / "headings.docx"
        p.write_bytes(docx_bytes)
        result = extract_text_from_docx(str(p))
        assert "# Main Title" in result
        assert "Body text here." in result

    def test_heading_level_2(self, tmp_path):
        docx_bytes = _make_docx_bytes([
            ("Heading 2", "Sub Section"),
        ])
        p = tmp_path / "h2.docx"
        p.write_bytes(docx_bytes)
        result = extract_text_from_docx(str(p))
        assert "## Sub Section" in result

    def test_raises_for_missing_file(self):
        with pytest.raises(FileNotFoundError):
            extract_text_from_docx("/nonexistent/file.docx")

    def test_multiple_paragraphs_all_present(self, tmp_path):
        paragraphs = [
            ("Normal", "First paragraph."),
            ("Normal", "Second paragraph."),
            ("Normal", "Third paragraph."),
        ]
        docx_bytes = _make_docx_bytes(paragraphs)
        p = tmp_path / "multi.docx"
        p.write_bytes(docx_bytes)
        result = extract_text_from_docx(str(p))
        for _, text in paragraphs:
            assert text in result


# ---------------------------------------------------------------------------
# PDF extraction tests (Req 5.1, 5.5)
# ---------------------------------------------------------------------------


class TestExtractTextFromPdf:
    def test_raises_for_missing_file(self):
        with pytest.raises(FileNotFoundError):
            extract_text_from_pdf("/nonexistent/file.pdf")

    def test_returns_string(self, tmp_path):
        """extract_text_from_pdf always returns a str, even for empty PDFs."""
        # Use python-docx-independent minimal PDF
        pdf_bytes = _make_pdf_bytes_with_pdfplumber("Sample body text")
        p = tmp_path / "test.pdf"
        p.write_bytes(pdf_bytes)
        result = extract_text_from_pdf(str(p))
        assert isinstance(result, str)


# ---------------------------------------------------------------------------
# Dispatcher tests (Req 5.1–5.7)
# ---------------------------------------------------------------------------


class TestExtractDocumentText:
    def test_dispatches_to_txt(self, tmp_path):
        p = tmp_path / "note.txt"
        p.write_text("Dispatcher test content.", encoding="utf-8")
        result = extract_document_text(str(p), "txt")
        assert result["success"] is True
        assert result["error"] is None
        assert "Dispatcher test content." in result["text"]
        assert result["file_type"] == "txt"

    def test_dispatches_to_docx(self, tmp_path):
        docx_bytes = _make_docx_bytes([("Normal", "DOCX dispatcher test.")])
        p = tmp_path / "doc.docx"
        p.write_bytes(docx_bytes)
        result = extract_document_text(str(p), "docx")
        assert result["success"] is True
        assert result["file_type"] == "docx"
        assert "DOCX dispatcher test." in result["text"]

    def test_unsupported_type_returns_error(self, tmp_path):
        p = tmp_path / "file.xlsx"
        p.write_bytes(b"fake content")
        result = extract_document_text(str(p), "xlsx")
        assert result["success"] is False
        assert result["text"] is None
        assert result["error"] is not None
        assert "Unsupported" in result["error"]

    def test_missing_file_returns_error(self):
        result = extract_document_text("/no/such/file.txt", "txt")
        assert result["success"] is False
        assert result["text"] is None
        assert result["error"] is not None

    def test_file_type_is_case_insensitive(self, tmp_path):
        p = tmp_path / "note.txt"
        p.write_text("Case test.", encoding="utf-8")
        result = extract_document_text(str(p), "TXT")
        assert result["success"] is True
        assert result["file_type"] == "txt"

    def test_file_type_with_leading_dot(self, tmp_path):
        p = tmp_path / "note.txt"
        p.write_text("Dot prefix test.", encoding="utf-8")
        result = extract_document_text(str(p), ".txt")
        assert result["success"] is True

    def test_result_has_all_keys(self, tmp_path):
        p = tmp_path / "note.txt"
        p.write_text("Key check.", encoding="utf-8")
        result = extract_document_text(str(p), "txt")
        assert set(result.keys()) == {"text", "file_type", "error", "success"}

    def test_doc_extension_dispatches_to_docx(self, tmp_path):
        docx_bytes = _make_docx_bytes([("Normal", "Legacy .doc test.")])
        p = tmp_path / "legacy.doc"
        p.write_bytes(docx_bytes)
        result = extract_document_text(str(p), "doc")
        assert result["success"] is True
        assert "Legacy .doc test." in result["text"]
