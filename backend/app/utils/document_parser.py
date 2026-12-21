"""Document text extraction utilities.

Supports PDF (via pdfplumber), DOCX (via python-docx), and plain-text files.

Requirements addressed:
- Req 5.1: PDF extraction via pdfplumber
- Req 5.2: DOC/DOCX extraction via python-docx
- Req 5.3: TXT files read directly
- Req 5.4: Preserve document structure (headings, lists)
- Req 5.5: Strip headers, footers, and page numbers from PDFs
- Req 5.6: Returns structured result for callers that persist to the database
- Req 5.7: Logs failures and surfaces error info to callers
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants / heuristics
# ---------------------------------------------------------------------------

# Fraction of a page's height treated as the header/footer zone.
# Text whose bounding-box top (y0) falls within this fraction of the page top
# is considered a header; text whose bounding-box bottom (y1) falls within
# this fraction of the page bottom is considered a footer.
_HEADER_FOOTER_MARGIN: float = 0.08

# Regex that matches bare page-number lines after joining all tokens on a line.
# Matches: "1", "- 1 -", "Page 1", "Page 1 of 10", "1 / 10"
_PAGE_NUMBER_RE = re.compile(
    r"^\s*(?:page\s+)?\d+(?:\s*(?:of|/)\s*\d+)?\s*$",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# PDF extraction (Req 5.1, 5.5)
# ---------------------------------------------------------------------------

def extract_text_from_pdf(file_path: str) -> str:
    """Extract text from a PDF file using pdfplumber.

    Headers, footers, and page-number lines are removed heuristically:
    - Text boxes whose vertical position falls within the top or bottom
      ``_HEADER_FOOTER_MARGIN`` fraction of the page are discarded.
    - Remaining lines that match the page-number pattern are stripped.

    Args:
        file_path: Absolute or relative path to the PDF file.

    Returns:
        Extracted text with headers/footers/page-numbers removed.

    Raises:
        FileNotFoundError: If *file_path* does not exist.
        RuntimeError: If pdfplumber cannot open or parse the file.
    """
    import pdfplumber  # deferred so the module is importable even without it

    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF file not found: {file_path}")

    pages_text: list[str] = []

    with pdfplumber.open(str(path)) as pdf:
        for page in pdf.pages:
            page_height: float = page.height or 1.0
            header_cutoff = page_height * _HEADER_FOOTER_MARGIN
            footer_cutoff = page_height * (1.0 - _HEADER_FOOTER_MARGIN)

            # Filter words whose bounding box falls outside the header/footer bands.
            # pdfplumber exposes word-level objects with x0, top, x1, bottom fields.
            words = page.extract_words(
                x_tolerance=3,
                y_tolerance=3,
                keep_blank_chars=False,
                use_text_flow=True,
            )

            filtered_words: list[dict] = [
                w for w in words
                if w["top"] > header_cutoff and w["bottom"] < footer_cutoff
            ]

            if not filtered_words:
                pages_text.append("")
                continue

            # Re-assemble lines from filtered words, preserving reading order.
            # Group words by approximate line (y-coordinate within 3pt tolerance).
            lines: list[str] = _words_to_lines(filtered_words)

            # Drop bare page-number lines.
            lines = [ln for ln in lines if not _PAGE_NUMBER_RE.match(ln)]

            pages_text.append("\n".join(lines))

    return "\n\n".join(block for block in pages_text if block.strip())


def _words_to_lines(words: list[dict]) -> list[str]:
    """Group word dicts into text lines by proximity of their top coordinates."""
    if not words:
        return []

    # Sort by top (y), then left (x) for natural reading order.
    sorted_words = sorted(words, key=lambda w: (round(w["top"] / 3) * 3, w["x0"]))

    lines: list[str] = []
    current_line_top: float = sorted_words[0]["top"]
    current_tokens: list[str] = []

    for word in sorted_words:
        if abs(word["top"] - current_line_top) <= 3:
            current_tokens.append(word["text"])
        else:
            lines.append(" ".join(current_tokens))
            current_tokens = [word["text"]]
            current_line_top = word["top"]

    if current_tokens:
        lines.append(" ".join(current_tokens))

    return lines


# ---------------------------------------------------------------------------
# DOCX extraction (Req 5.2, 5.4)
# ---------------------------------------------------------------------------

def extract_text_from_docx(file_path: str) -> str:
    """Extract text from a DOCX file using python-docx.

    Preserves document structure:
    - Heading paragraphs are prefixed with Markdown-style ``#`` markers so
      their hierarchy is retained in the extracted text.
    - List items are prefixed with ``-`` (unordered) or ``N.`` (ordered) to
      reflect the original list structure.

    Args:
        file_path: Absolute or relative path to the DOCX file.

    Returns:
        Extracted text with structural markup preserved.

    Raises:
        FileNotFoundError: If *file_path* does not exist.
        RuntimeError: If python-docx cannot open or parse the file.
    """
    from docx import Document  # deferred import
    from docx.oxml.ns import qn

    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"DOCX file not found: {file_path}")

    doc = Document(str(path))
    output_lines: list[str] = []
    ordered_counters: dict[int, int] = {}  # level → current counter

    for para in doc.paragraphs:
        style_name: str = para.style.name if para.style else ""
        text: str = para.text.strip()

        if not text:
            output_lines.append("")
            continue

        # --- Headings (Req 5.4) ---
        if style_name.startswith("Heading"):
            # Extract level number from style name, e.g. "Heading 1" → 1
            parts = style_name.split()
            try:
                level = int(parts[-1])
            except (ValueError, IndexError):
                level = 1
            level = max(1, min(level, 6))
            prefix = "#" * level
            output_lines.append(f"{prefix} {text}")
            continue

        # --- List items (Req 5.4) ---
        # python-docx exposes list metadata via the paragraph's XML.
        num_pr = para._element.find(qn("w:pPr"))
        num_id_el = None
        ilvl_el = None
        if num_pr is not None:
            num_id_el = num_pr.find(qn("w:numId"))
            ilvl_el = num_pr.find(qn("w:ilvl"))

        if num_id_el is not None:
            num_id = int(num_id_el.get(qn("w:val"), 0))
            ilvl = int(ilvl_el.get(qn("w:val"), 0)) if ilvl_el is not None else 0
            indent = "  " * ilvl

            # Determine ordered vs unordered by inspecting the abstract numFmt
            is_ordered = _is_ordered_list(doc, num_id, ilvl)

            if is_ordered:
                key = (num_id, ilvl)
                ordered_counters[key] = ordered_counters.get(key, 0) + 1
                output_lines.append(f"{indent}{ordered_counters[key]}. {text}")
            else:
                output_lines.append(f"{indent}- {text}")
            continue

        # --- Regular paragraph ---
        output_lines.append(text)

    return "\n".join(output_lines).strip()


def _is_ordered_list(doc, num_id: int, ilvl: int) -> bool:
    """Return True when the given numId/ilvl combination is an ordered list."""
    from docx.oxml.ns import qn

    try:
        numbering_part = doc.part.numbering_part
        if numbering_part is None:
            return False

        root = numbering_part._element

        # Find the abstractNumId for this numId
        for num_el in root.findall(qn("w:num")):
            if num_el.get(qn("w:numId")) == str(num_id):
                abstract_ref = num_el.find(qn("w:abstractNumId"))
                if abstract_ref is None:
                    return False
                abstract_num_id = abstract_ref.get(qn("w:val"))

                # Find the abstract numbering definition
                for abs_num in root.findall(qn("w:abstractNum")):
                    if abs_num.get(qn("w:abstractNumId")) == abstract_num_id:
                        for lvl_el in abs_num.findall(qn("w:lvl")):
                            if lvl_el.get(qn("w:ilvl")) == str(ilvl):
                                num_fmt_el = lvl_el.find(qn("w:numFmt"))
                                if num_fmt_el is not None:
                                    fmt = num_fmt_el.get(qn("w:val"), "")
                                    return fmt not in ("bullet", "none", "")
                return False
    except Exception:  # noqa: BLE001
        pass
    return False


# ---------------------------------------------------------------------------
# TXT extraction (Req 5.3)
# ---------------------------------------------------------------------------

def extract_text_from_txt(file_path: str) -> str:
    """Read the full text content of a plain-text file.

    Args:
        file_path: Absolute or relative path to the TXT file.

    Returns:
        Raw text content of the file.

    Raises:
        FileNotFoundError: If *file_path* does not exist.
        UnicodeDecodeError: Re-raised if the file is not valid UTF-8.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"TXT file not found: {file_path}")

    # Try UTF-8 first; fall back to latin-1 which never fails on arbitrary bytes.
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        logger.debug("UTF-8 decode failed for %s — retrying with latin-1", file_path)
        return path.read_text(encoding="latin-1")


# ---------------------------------------------------------------------------
# Dispatcher (Req 5.1–5.7)
# ---------------------------------------------------------------------------

def extract_document_text(file_path: str, file_type: str) -> dict:
    """Dispatch to the appropriate extractor based on *file_type*.

    Logs any extraction failure and returns a structured dict so the caller
    can persist the result to the database and surface errors to the user
    (Req 5.6, 5.7).

    Args:
        file_path: Absolute or relative path to the uploaded document.
        file_type: One of ``"pdf"``, ``"doc"``, ``"docx"``, or ``"txt"``
                   (case-insensitive).

    Returns:
        A dict with the following keys:

        ``text`` (``str | None``)
            Extracted text, or ``None`` on failure.

        ``file_type`` (``str``)
            Normalised file type (lower-case).

        ``error`` (``str | None``)
            Human-readable error message, or ``None`` on success.

        ``success`` (``bool``)
            ``True`` when extraction succeeded.
    """
    normalised = file_type.lower().lstrip(".")

    _extractors = {
        "pdf": extract_text_from_pdf,
        "doc": extract_text_from_docx,   # treat legacy .doc as DOCX
        "docx": extract_text_from_docx,
        "txt": extract_text_from_txt,
    }

    if normalised not in _extractors:
        error_msg = (
            f"Unsupported file type '{file_type}'. "
            f"Supported types: {', '.join(_extractors)}"
        )
        logger.error("extract_document_text: %s (file: %s)", error_msg, file_path)
        return {
            "text": None,
            "file_type": normalised,
            "error": error_msg,
            "success": False,
        }

    extractor = _extractors[normalised]

    try:
        text = extractor(file_path)
        logger.info(
            "extract_document_text: extracted %d chars from '%s' (%s)",
            len(text),
            file_path,
            normalised,
        )
        return {
            "text": text,
            "file_type": normalised,
            "error": None,
            "success": True,
        }
    except FileNotFoundError as exc:
        error_msg = f"File not found: {file_path}"
        logger.error("extract_document_text [%s]: %s", normalised, exc)
        return {
            "text": None,
            "file_type": normalised,
            "error": error_msg,
            "success": False,
        }
    except Exception as exc:  # noqa: BLE001
        error_msg = f"Extraction failed for '{Path(file_path).name}': {exc}"
        logger.error(
            "extract_document_text [%s] error for '%s': %s",
            normalised,
            file_path,
            exc,
            exc_info=True,
        )
        return {
            "text": None,
            "file_type": normalised,
            "error": error_msg,
            "success": False,
        }
