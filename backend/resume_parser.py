"""
Multi-Format Resume Parser for ResumeIQ.

Supports:
1. Text-based PDF (via PyMuPDF)
2. Scanned / Image-based PDF (via PyMuPDF rendering + Tesseract OCR)
3. DOCX (via python-docx, preserving paragraph and table reading order)
4. TXT (safe UTF-8 and fallback decoding)
5. JPG, JPEG, and PNG resume images (via Pillow + Tesseract OCR)

Maintains full backward compatibility with `extract_resume_text(source)`.
"""

from __future__ import annotations

import io
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional, Tuple

try:
    import fitz
except ImportError:  # pragma: no cover
    try:
        import pymupdf as fitz
    except ImportError:
        fitz = None

try:
    import pytesseract
    from PIL import Image
except ImportError:  # pragma: no cover
    pytesseract = None
    Image = None

try:
    import docx
    from docx.document import Document as DocxDocument
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table, _Cell
    from docx.text.paragraph import Paragraph
except ImportError:  # pragma: no cover
    docx = None


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".jpg", ".jpeg", ".png"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
MIN_SELECTABLE_CHARS = 40
OCR_DPI = 220


class ResumeParseError(Exception):
    """Raised when a resume file cannot be parsed or lacks required dependencies."""


@dataclass
class ParsedResume:
    text: str
    file_format: str          # "PDF", "DOCX", "TXT", "JPG", "JPEG", or "PNG"
    extraction_method: str    # e.g. "PDF Text Parsing", "Tesseract OCR", etc.
    page_count: int = 1


# ----------------------------------------------------------------------------
# Internal Helpers
# ----------------------------------------------------------------------------
def _read_input_bytes(source: Any, file_name: Optional[str] = None) -> Tuple[bytes, str]:
    """Normalize a path, bytes, BytesIO, or Streamlit UploadedFile into (bytes, ext)."""
    detected_name = file_name or ""

    if isinstance(source, (str, os.PathLike)):
        path = Path(source)
        if not path.exists():
            raise ResumeParseError(f"File not found: {path}")
        detected_name = detected_name or path.name
        raw = path.read_bytes()
    elif isinstance(source, bytes):
        raw = source
    elif hasattr(source, "getvalue"):
        detected_name = detected_name or getattr(source, "name", "")
        raw = source.getvalue()
    elif hasattr(source, "read"):
        detected_name = detected_name or getattr(source, "name", "")
        if hasattr(source, "seek"):
            try:
                source.seek(0)
            except Exception:
                pass
        raw = source.read()
    else:
        raise ResumeParseError("Unsupported input object passed to resume parser.")

    ext = Path(detected_name).suffix.lower() if detected_name else ""
    if not ext:
        if raw.startswith(b"%PDF"):
            ext = ".pdf"
        elif raw.startswith(b"PK\x03\x04"):
            ext = ".docx"
        elif raw.startswith(b"\x89PNG\r\n\x1a\n"):
            ext = ".png"
        elif raw.startswith(b"\xff\xd8\xff"):
            ext = ".jpg"
        else:
            ext = ".txt"

    return raw, ext


def _configure_tesseract() -> str:
    """Locate the Tesseract executable on Windows/Linux/macOS or raise a clear error."""
    if pytesseract is None or Image is None:
        raise ResumeParseError(
            "OCR libraries (pytesseract and Pillow) are not installed. "
            "Run: pip install pytesseract Pillow"
        )

    cmd = getattr(pytesseract.pytesseract, "tesseract_cmd", "tesseract")
    if cmd and cmd != "tesseract" and os.path.exists(cmd):
        return cmd

    found = shutil.which("tesseract")
    if found:
        pytesseract.pytesseract.tesseract_cmd = found
        return found

    windows_candidates = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Tesseract-OCR\tesseract.exe"),
    ]
    for candidate in windows_candidates:
        if os.path.exists(candidate):
            pytesseract.pytesseract.tesseract_cmd = candidate
            return candidate

    raise ResumeParseError(
        "Tesseract OCR is required to read scanned PDFs and image resumes (JPG, JPEG, PNG), "
        "but it is not installed or not found in PATH. "
        "Please install Tesseract OCR for Windows (C:\\Program Files\\Tesseract-OCR\\tesseract.exe) "
        "or upload a text-based PDF, DOCX, or TXT file."
    )


# ----------------------------------------------------------------------------
# Format-Specific Parsers
# ----------------------------------------------------------------------------
def _parse_pdf(raw_bytes: bytes) -> ParsedResume:
    """Extract selectable text via PyMuPDF, falling back to Tesseract OCR for scanned PDFs."""
    if fitz is None:
        raise ResumeParseError(
            "PyMuPDF (fitz) is not installed. Run: pip install PyMuPDF"
        )

    try:
        doc = fitz.open(stream=raw_bytes, filetype="pdf")
    except Exception as exc:
        raise ResumeParseError(
            f"Unable to open PDF document. It may be corrupted or encrypted. ({exc})"
        )

    if getattr(doc, "is_encrypted", False):
        doc.close()
        raise ResumeParseError(
            "This PDF is password-protected. Please unlock it before uploading."
        )

    try:
        page_count = len(doc)
        if page_count == 0:
            raise ResumeParseError("The uploaded PDF contains zero pages.")

        # 1. Attempt selectable text extraction
        text_chunks: List[str] = []
        for page in doc:
            page_text = page.get_text("text") or ""
            if page_text.strip():
                text_chunks.append(page_text.strip())

        combined_text = "\n\n".join(text_chunks).strip()
        alnum_count = sum(ch.isalnum() for ch in combined_text)

        if alnum_count >= MIN_SELECTABLE_CHARS:
            return ParsedResume(
                text=combined_text,
                file_format="PDF",
                extraction_method="PDF Text Parsing",
                page_count=page_count,
            )

        # 2. Fallback to Tesseract OCR for scanned / image-only PDFs
        _configure_tesseract()

        ocr_chunks: List[str] = []
        zoom = OCR_DPI / 72.0
        matrix = fitz.Matrix(zoom, zoom)

        for idx, page in enumerate(doc):
            try:
                pix = page.get_pixmap(matrix=matrix, alpha=False)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                page_ocr = pytesseract.image_to_string(img) or ""
                if page_ocr.strip():
                    ocr_chunks.append(page_ocr.strip())
            except pytesseract.TesseractNotFoundError:
                raise ResumeParseError(
                    "Tesseract OCR executable was not found. Please install Tesseract OCR on Windows "
                    "and ensure it is added to your system PATH."
                )
            except Exception as exc:
                raise ResumeParseError(
                    f"OCR processing failed on page {idx + 1}: {exc}"
                )

        ocr_text = "\n\n".join(ocr_chunks).strip()
        if not ocr_text:
            raise ResumeParseError(
                "OCR completed, but no readable text could be extracted from this scanned PDF. "
                "Please ensure the scan is clear and high resolution."
            )

        return ParsedResume(
            text=ocr_text,
            file_format="PDF",
            extraction_method="Tesseract OCR",
            page_count=page_count,
        )
    finally:
        doc.close()


def _parse_image_resume(raw_bytes: bytes, ext: str) -> ParsedResume:
    """Extract text from a JPG, JPEG, or PNG resume image using Tesseract OCR."""
    _configure_tesseract()
    format_map = {
        ".jpg": "JPG",
        ".jpeg": "JPEG",
        ".png": "PNG",
    }
    fmt = format_map.get(ext.lower(), ext.lstrip(".").upper())

    try:
        img = Image.open(io.BytesIO(raw_bytes))
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        ocr_text = (pytesseract.image_to_string(img) or "").strip()
    except pytesseract.TesseractNotFoundError:
        raise ResumeParseError(
            "Tesseract OCR executable was not found. Please install Tesseract OCR on Windows "
            "and ensure it is added to your system PATH."
        )
    except Exception as exc:
        raise ResumeParseError(f"Unable to read {fmt} resume image via OCR: {exc}")

    if not ocr_text:
        raise ResumeParseError(
            f"OCR completed, but no readable text could be extracted from this {fmt} image."
        )

    return ParsedResume(
        text=ocr_text,
        file_format=fmt,
        extraction_method="Tesseract OCR",
        page_count=1,
    )


def _iter_docx_blocks(parent: Any):
    """Yield Paragraph and Table objects in the exact order they appear in the DOCX body."""
    if isinstance(parent, DocxDocument):
        parent_elm = parent.element.body
    elif isinstance(parent, _Cell):
        parent_elm = parent._tc
    else:
        return

    for child in parent_elm.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, parent)
        elif isinstance(child, CT_Tbl):
            yield Table(child, parent)


def _extract_table_lines(table: Table) -> List[str]:
    """Extract clean, deduplicated row text from a DOCX table."""
    lines: List[str] = []
    for row in table.rows:
        seen_cells: List[str] = []
        for cell in row.cells:
            cell_text = " ".join(
                p.text.strip() for p in cell.paragraphs if p.text and p.text.strip()
            )
            if cell_text and (not seen_cells or seen_cells[-1] != cell_text):
                seen_cells.append(cell_text)
        if seen_cells:
            lines.append(" | ".join(seen_cells))
    return lines


def _parse_docx(raw_bytes: bytes) -> ParsedResume:
    """Extract text from DOCX paragraphs and tables while preserving document order."""
    if docx is None:
        raise ResumeParseError(
            "python-docx is not installed. Run: pip install python-docx"
        )

    try:
        document = docx.Document(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise ResumeParseError(
            f"Unable to read DOCX file. The document may be corrupted or invalid. ({exc})"
        )

    blocks: List[str] = []

    for section in document.sections:
        for header_para in section.header.paragraphs:
            txt = header_para.text.strip()
            if txt and txt not in blocks:
                blocks.append(txt)

    for block in _iter_docx_blocks(document):
        if isinstance(block, Paragraph):
            txt = block.text.strip()
            if txt:
                blocks.append(txt)
        elif isinstance(block, Table):
            blocks.extend(_extract_table_lines(block))

    extracted = "\n".join(blocks).strip()
    if not extracted:
        raise ResumeParseError(
            "No readable text was found inside the uploaded DOCX document."
        )

    return ParsedResume(
        text=extracted,
        file_format="DOCX",
        extraction_method="DOCX Document Parser",
        page_count=1,
    )


def _parse_txt(raw_bytes: bytes) -> ParsedResume:
    """Decode plain text resumes safely across UTF-8 and Windows/Latin encodings."""
    if not raw_bytes or not raw_bytes.strip():
        raise ResumeParseError("The uploaded TXT file is empty.")

    decoded: Optional[str] = None
    for encoding in ("utf-8-sig", "utf-8", "utf-16", "cp1252", "latin-1"):
        try:
            decoded = raw_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    if decoded is None:
        decoded = raw_bytes.decode("utf-8", errors="replace")

    cleaned = decoded.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not cleaned:
        raise ResumeParseError("No readable text content was found in the TXT file.")

    return ParsedResume(
        text=cleaned,
        file_format="TXT",
        extraction_method="Plain Text Reader",
        page_count=1,
    )


# ----------------------------------------------------------------------------
# Public API
# ----------------------------------------------------------------------------
def parse_resume_document(source: Any, file_name: Optional[str] = None) -> ParsedResume:
    """
    Parse a PDF (text or scanned), DOCX, TXT, JPG, JPEG, or PNG resume and
    return structured metadata alongside extracted text.
    """
    raw_bytes, ext = _read_input_bytes(source, file_name=file_name)

    if ext not in SUPPORTED_EXTENSIONS:
        raise ResumeParseError(
            f"Unsupported file format '{ext or 'unknown'}'. "
            "Please upload a PDF, DOCX, TXT, JPG, JPEG, or PNG resume."
        )

    if ext == ".pdf":
        return _parse_pdf(raw_bytes)
    if ext == ".docx":
        return _parse_docx(raw_bytes)
    if ext in IMAGE_EXTENSIONS:
        return _parse_image_resume(raw_bytes, ext)
    return _parse_txt(raw_bytes)


def extract_resume_text(source: Any, file_name: Optional[str] = None) -> str:
    """
    Backward-compatible entry point returning extracted resume text as a string.
    """
    return parse_resume_document(source, file_name=file_name).text