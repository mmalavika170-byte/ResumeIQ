from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Tuple

try:
    import fitz  # PyMuPDF
except ImportError:
    try:
        import pymupdf as fitz
    except ImportError:
        fitz = None


@dataclass
class CanvaDetectionResult:
    status: str  # "Likely Canva" | "Canva not detected" | "Unable to determine"
    detected_tool: str = "Unknown / Not determined"
    confidence_note: str = ""
    evidence: List[str] = field(default_factory=list)
    explanation: str = ""
    hidden_text_flagged: bool = False
    hidden_text_details: str = ""


def _inspect_hidden_text(doc: Any) -> Tuple[bool, str]:
    """
    Detect hidden white-text or microscopic font (< 2.2pt) keyword stuffing
    used to manipulate ATS parsers.
    """
    suspicious_snippets: List[str] = []
    try:
        page_limit = min(len(doc), 3)
        for page_num in range(page_limit):
            page = doc[page_num]
            text_dict = page.get_text("dict") or {}
            blocks = text_dict.get("blocks", [])
            for block in blocks:
                if block.get("type") != 0:
                    continue
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        text = (span.get("text") or "").strip()
                        if len(text) < 4:
                            continue
                        size = float(span.get("size", 10.0))
                        color = int(span.get("color", 0))
                        r = (color >> 16) & 255
                        g = (color >> 8) & 255
                        b = color & 255
                        is_white = r >= 245 and g >= 245 and b >= 245
                        is_micro = size <= 2.2
                        if is_white or is_micro:
                            reason = "white-colored text" if is_white else f"microscopic font ({size:.1f}pt)"
                            suspicious_snippets.append(f"Page {page_num + 1} ({reason}): '{text[:40]}'")
    except Exception:
        return False, "Hidden text inspection skipped due to PDF structure."

    if len(suspicious_snippets) >= 2:
        sample = "; ".join(suspicious_snippets[:3])
        return True, f"Potential ATS keyword stuffing detected ({len(suspicious_snippets)} hidden spans, e.g., {sample})."
    return False, "No hidden white-text or microscopic keyword stuffing detected."


def detect_canva_resume(file_bytes: bytes, file_name: str) -> CanvaDetectionResult:
    """
    Estimate authoring tool (Canva, Overleaf/LaTeX, Microsoft Word, Google Docs, etc.)
    and check for hidden white-text keyword stuffing.
    """
    ext = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""

    if ext != "pdf":
        tool_map = {
            "docx": "Microsoft Word / DOCX Editor",
            "txt": "Plain Text Editor",
            "jpg": "Raster Image (Scan/Screenshot)",
            "jpeg": "Raster Image (Scan/Screenshot)",
            "png": "Raster Image (Scan/Screenshot)",
        }
        return CanvaDetectionResult(
            status="Unable to determine",
            detected_tool=tool_map.get(ext, f".{ext.upper() or 'UNKNOWN'} File"),
            confidence_note="PDF metadata inspection applies only to PDF files.",
            evidence=[f"Uploaded file format: .{ext.upper() or 'UNKNOWN'}"],
            explanation=(
                "Canva and LaTeX authorship signatures are embedded inside PDF metadata and vector layers. "
                "Non-PDF files do not carry PDF Creator/Producer headers."
            ),
            hidden_text_flagged=False,
            hidden_text_details="Hidden PDF layer check applies only to PDF resumes.",
        )

    if fitz is None:
        return CanvaDetectionResult(
            status="Unable to determine",
            detected_tool="PDF (PyMuPDF unavailable)",
            confidence_note="PyMuPDF library is not installed.",
            evidence=["PyMuPDF (fitz) is missing in the environment."],
            explanation="Install PyMuPDF (`pip install pymupdf`) to inspect PDF metadata.",
        )

    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        return CanvaDetectionResult(
            status="Unable to determine",
            detected_tool="Unreadable PDF",
            confidence_note="Could not inspect PDF internals.",
            evidence=[f"PDF open error: {exc}"],
            explanation="The PDF could not be parsed for metadata inspection.",
        )

    evidence: List[str] = []
    canva_score = 0

    try:
        metadata = doc.metadata or {}
        creator = (metadata.get("creator") or "").strip()
        producer = (metadata.get("producer") or "").strip()
        title = (metadata.get("title") or "").strip()
        keywords = (metadata.get("keywords") or "").strip()

        evidence.append(f"Creator metadata: {creator or 'Not present'}")
        evidence.append(f"Producer metadata: {producer or 'Not present'}")
        if title:
            evidence.append(f"Document title metadata: {title}")

        combined_meta = f"{creator} {producer} {title} {keywords}".lower()
        xmp = ""
        try:
            if hasattr(doc, "get_xml_metadata"):
                xmp = doc.get_xml_metadata() or ""
        except Exception:
            pass

        detected_tool = "Unknown / Stripped Metadata"
        if "canva" in combined_meta or "canva" in xmp.lower():
            detected_tool = "Canva Design"
            canva_score += 5
            evidence.append("Direct 'Canva' signature found in PDF document metadata / XMP stream.")
        elif any(k in combined_meta for k in ("tex", "latex", "overleaf", "pdftex", "xetex", "luatex")):
            detected_tool = "Overleaf / LaTeX"
            evidence.append("LaTeX / TeX engine signature detected in Producer/Creator metadata.")
        elif "microsoft" in combined_meta or "word" in combined_meta:
            detected_tool = "Microsoft Word"
            evidence.append("Microsoft Word signature detected in document metadata.")
        elif "google" in combined_meta or "docs" in combined_meta:
            detected_tool = "Google Docs"
            evidence.append("Google Docs signature detected in document metadata.")
        elif "libreoffice" in combined_meta or "writer" in combined_meta:
            detected_tool = "LibreOffice Writer"
            evidence.append("LibreOffice Writer signature detected in document metadata.")
        elif "chromium" in producer.lower() or "skia/pdf" in producer.lower():
            detected_tool = "Web / Chromium PDF Exporter (Canva / Web Builder)"
            canva_score += 1
            evidence.append(f"PDF generated via Chromium/Skia ({producer}), commonly used by Canva and web builders.")
        elif creator or producer:
            detected_tool = creator or producer

        clip_count = 0
        has_images = False
        try:
            for page_idx in range(min(len(doc), 2)):
                page = doc[page_idx]
                if page.get_images():
                    has_images = True
                for drawing in page.get_drawings(extended=True):
                    if drawing.get("type") == "clip":
                        clip_count += 1
        except Exception:
            pass

        if has_images and clip_count >= 2:
            canva_score += 1
            evidence.append(
                f"Detected {clip_count} vector clipping paths alongside embedded images (common in framed templates)."
            )

        hidden_flagged, hidden_details = _inspect_hidden_text(doc)
        evidence.append(f"Authenticity check: {hidden_details}")

        if canva_score >= 5:
            return CanvaDetectionResult(
                status="Likely Canva",
                detected_tool=detected_tool,
                confidence_note="Estimated from strong metadata indicators (not 100% guaranteed).",
                evidence=evidence,
                explanation=(
                    "Strong metadata indicators match Canva's PDF export pipeline. Because PDF metadata "
                    "can be edited or re-saved by third-party tools, this is an informed estimate."
                ),
                hidden_text_flagged=hidden_flagged,
                hidden_text_details=hidden_details,
            )

        if not creator and not producer:
            return CanvaDetectionResult(
                status="Unable to determine",
                detected_tool=detected_tool,
                confidence_note="PDF metadata has been stripped or omitted.",
                evidence=evidence,
                explanation=(
                    "Both Creator and Producer fields are empty. ATS portals, print-to-PDF tools, and PDF "
                    "compressors often strip metadata, preventing reliable tool identification."
                ),
                hidden_text_flagged=hidden_flagged,
                hidden_text_details=hidden_details,
            )

        if canva_score >= 2:
            return CanvaDetectionResult(
                status="Unable to determine",
                detected_tool=detected_tool,
                confidence_note="Indirect structural clues found, but no explicit Canva tag.",
                evidence=evidence,
                explanation=(
                    "The file uses a Chromium/Skia PDF producer and image clipping frames similar to Canva, "
                    "but lacks an explicit Canva metadata tag."
                ),
                hidden_text_flagged=hidden_flagged,
                hidden_text_details=hidden_details,
            )

        return CanvaDetectionResult(
            status="Canva not detected",
            detected_tool=detected_tool,
            confidence_note=f"Metadata indicates {detected_tool} (estimate only).",
            evidence=evidence,
            explanation=(
                f"No Canva signatures were found. Document metadata points to '{detected_tool}'. "
                "Note that exporting or re-saving a Canva PDF through another editor can overwrite metadata."
            ),
            hidden_text_flagged=hidden_flagged,
            hidden_text_details=hidden_details,
        )
    finally:
        doc.close()