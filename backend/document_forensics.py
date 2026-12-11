"""
Document Forensics & Content Analysis Module for ResumeIQ.

Provides two heuristic/metadata utilities:
1. Experimental AI-writing likelihood estimation based on linguistic patterns.
2. PDF creation software identification via PyMuPDF document metadata.
"""

from __future__ import annotations

import re
import statistics
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

try:
    import fitz
except ImportError:  # pragma: no cover
    try:
        import pymupdf as fitz
    except ImportError:
        fitz = None


# ----------------------------------------------------------------------------
# Feature 1: Experimental AI-Generated Content Analysis
# ----------------------------------------------------------------------------
AI_BUZZWORDS = {
    "results-driven",
    "detail-oriented",
    "highly motivated",
    "proven track record",
    "dynamic professional",
    "passionate about",
    "leveraged",
    "spearheaded",
    "synergy",
    "cutting-edge",
    "fast-paced environment",
    "cross-functional teams",
    "orchestrated",
    "streamlined",
    "innovative solutions",
    "thought leadership",
    "adept at",
    "instrumental in",
    "robust",
    "scalable solutions",
    "seasoned professional",
    "strong work ethic",
    "team player",
    "go-getter",
    "best practices",
}

GENERIC_OPENERS = (
    "responsible for",
    "worked on",
    "assisted with",
    "helped to",
    "involved in",
    "participated in",
    "tasked with",
    "duties included",
)


@dataclass
class AIContentAnalysis:
    likelihood_pct: float
    level: str  # "Low", "Medium", or "High"
    reasons: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


def _split_sentences(text: str) -> List[str]:
    cleaned = re.sub(r"\s+", " ", text).strip()
    raw_parts = re.split(r"(?<=[.!?])\s+|\n+", cleaned)
    return [s.strip() for s in raw_parts if len(s.split()) >= 4]


def _extract_ngrams(words: List[str], n: int) -> List[Tuple[str, ...]]:
    if len(words) < n:
        return []
    return [tuple(words[i : i + n]) for i in range(len(words) - n + 1)]


def analyze_ai_content(resume_text: str) -> AIContentAnalysis:
    """
    Evaluate stylistic and structural patterns commonly associated with
    template-driven or LLM-assisted resume text.

    This is strictly an experimental heuristic indicator, not proof of AI authorship.
    """
    if not resume_text or len(resume_text.split()) < 30:
        return AIContentAnalysis(
            likelihood_pct=15.0,
            level="Low",
            reasons=[
                "Resume text is too brief to establish strong stylistic or structural patterns."
            ],
            metrics={},
        )

    lower_text = resume_text.lower()
    words = re.findall(r"[a-z]{2,}", lower_text)
    sentences = _split_sentences(resume_text)
    lines = [
        re.sub(r"^[\-\*\u2022\u25cf\u25aa\d.)]+\s*", "", ln.strip())
        for ln in resume_text.splitlines()
        if len(ln.strip().split()) >= 4
    ]

    score = 0.0
    reasons: List[str] = []

    # 1. Generic professional buzzwords & cliches
    matched_buzzwords = [bw for bw in AI_BUZZWORDS if bw in lower_text]
    buzz_density = (len(matched_buzzwords) / max(len(words), 1)) * 1000
    if len(matched_buzzwords) >= 6 or buzz_density >= 14:
        score += 26.0
        sample = ", ".join(matched_buzzwords[:4])
        reasons.append(
            f"High concentration of generic corporate buzzwords ({len(matched_buzzwords)} detected, e.g., \"{sample}\")."
        )
    elif len(matched_buzzwords) >= 3:
        score += 14.0
        sample = ", ".join(matched_buzzwords[:3])
        reasons.append(
            f"Moderate use of standard resume cliches ({len(matched_buzzwords)} detected, e.g., \"{sample}\")."
        )

    # 2. Repetitive sentence/bullet openings
    openers = [
        " ".join(re.findall(r"[a-z]+", ln.lower())[:2])
        for ln in lines
        if len(re.findall(r"[a-z]+", ln.lower())) >= 2
    ]
    opener_counts = Counter(openers)
    repeated_openers = {k: v for k, v in opener_counts.items() if v >= 3}
    if repeated_openers:
        top_opener, count = max(repeated_openers.items(), key=lambda x: x[1])
        score += min(22.0, count * 4.5)
        reasons.append(
            f"Repetitive line/bullet openings detected (\"{top_opener}...\" repeats {count} times)."
        )

    # 3. Repeated 3-word and 4-word phrases
    trigrams = _extract_ngrams(words, 3)
    trigram_counts = Counter(trigrams)
    repeated_phrases = [
        (" ".join(gram), cnt)
        for gram, cnt in trigram_counts.items()
        if cnt >= 3 and not all(w in {"and", "the", "for", "with", "in", "of", "to"} for w in gram)
    ]
    if len(repeated_phrases) >= 3:
        score += 20.0
        top_phrase = repeated_phrases[0][0]
        reasons.append(
            f"Repeated multi-word phrasing across sections (e.g., \"{top_phrase}\" appears {repeated_phrases[0][1]} times)."
        )
    elif repeated_phrases:
        score += 10.0
        reasons.append(
            f"Minor phrase repetition observed (\"{repeated_phrases[0][0]}\" repeated {repeated_phrases[0][1]} times)."
        )

    # 4. Unusually uniform sentence / bullet lengths
    target_segments = lines if len(lines) >= 6 else sentences
    if len(target_segments) >= 6:
        lengths = [len(seg.split()) for seg in target_segments]
        mean_len = statistics.mean(lengths)
        stdev_len = statistics.pstdev(lengths)
        cv = (stdev_len / mean_len) if mean_len > 0 else 1.0
        if cv < 0.28 and mean_len >= 9:
            score += 20.0
            reasons.append(
                f"Unusually uniform bullet/sentence length (average {mean_len:.1f} words with low variation)."
            )
        elif cv < 0.36 and mean_len >= 9:
            score += 10.0
            reasons.append(
                "Consistent, templated pacing across experience bullet points."
            )

    # 5. Generic passive/summary experience phrasing & low lexical diversity
    generic_hits = [op for op in GENERIC_OPENERS if op in lower_text]
    unique_ratio = len(set(words)) / max(len(words), 1)
    if len(generic_hits) >= 2:
        score += 12.0
        reasons.append(
            f"Relies on generic responsibility phrasing (e.g., \"{generic_hits[0]}\") rather than concrete metrics."
        )
    if unique_ratio < 0.44 and len(words) > 150:
        score += 12.0
        reasons.append(
            f"Lower vocabulary variety ({unique_ratio * 100:.0f}% unique words), suggesting templated phrasing."
        )

    final_score = max(8.0, min(92.0, round(score, 1)))

    if final_score >= 62.0:
        level = "High"
    elif final_score >= 34.0:
        level = "Medium"
    else:
        level = "Low"

    if not reasons:
        reasons.append(
            "Writing shows natural sentence variation, specific terminology, and low template repetition."
        )

    return AIContentAnalysis(
        likelihood_pct=final_score,
        level=level,
        reasons=reasons[:5],
        metrics={
            "unique_word_ratio": round(unique_ratio * 100, 1),
            "buzzword_count": len(matched_buzzwords),
            "segments_analyzed": len(target_segments),
        },
    )


# ----------------------------------------------------------------------------
# Feature 2: Resume Creation Software Detection (PDF Metadata via PyMuPDF)
# ----------------------------------------------------------------------------
@dataclass
class SoftwareDetectionResult:
    detected_software: str
    status: str  # "Detected" or "Unknown"
    creator: str = ""
    producer: str = ""
    creation_date: str = ""
    mod_date: str = ""
    extra_metadata: Dict[str, str] = field(default_factory=dict)


SOFTWARE_SIGNATURES: List[Tuple[str, Tuple[str, ...]]] = [
    ("Canva", ("canva",)),
    ("Google Docs", ("google docs", "google drive", "skia/pdf", "google")),
    (
        "Microsoft Word",
        ("microsoft word", "microsoft® word", "ms word", "word for microsoft 365", "microsoft office word"),
    ),
    (
        "LaTeX",
        ("latex", "pdftex", "xetex", "luatex", "overleaf", "miktex", "tex live", "dvips"),
    ),
    ("LibreOffice", ("libreoffice", "openoffice", "writer")),
    (
        "Adobe Acrobat",
        ("adobe acrobat", "acrobat distiller", "adobe pdf library", "adobe indesign", "adobe illustrator"),
    ),
    ("Apple Pages", ("pages", "macos", "quartz pdfcontext")),
    ("WPS Office", ("wps office", "kingsoft")),
]


def _format_pdf_date(raw_date: str) -> str:
    """Convert standard PDF date format (D:YYYYMMDDHHmmSS...) into readable text."""
    if not raw_date:
        return ""
    cleaned = raw_date.strip()
    match = re.match(r"^D:(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?", cleaned)
    if not match:
        return cleaned
    year = match.group(1)
    month = match.group(2) or "01"
    day = match.group(3) or "01"
    hour = match.group(4)
    minute = match.group(5)
    if hour and minute:
        return f"{year}-{month}-{day} {hour}:{minute}"
    return f"{year}-{month}-{day}"


def _match_software(creator: str, producer: str, extra: Dict[str, str]) -> Optional[str]:
    """Match explicit software signatures strictly without guessing."""
    combined = " | ".join(
        part.lower()
        for part in [creator, producer, *extra.values()]
        if part
    )
    if not combined.strip():
        return None

    # Check Canva first (Canva sometimes uses Chromium/Skia under the hood)
    if "canva" in combined:
        return "Canva"

    # Check explicit Microsoft Word before generic producers
    for software, keywords in SOFTWARE_SIGNATURES:
        if software == "Google Docs":
            # Only classify Skia/PDF as Google Docs if Google or Docs is also present,
            # or if producer explicitly says Skia/PDF with no conflicting desktop app
            if "google" in combined:
                return "Google Docs"
            if "skia/pdf" in combined and not any(
                other in combined for other in ("microsoft", "adobe", "libreoffice", "canva", "latex")
            ):
                return "Google Docs"
            continue

        if software == "Apple Pages":
            if "pages" in combined:
                return "Apple Pages"
            continue

        if any(kw in combined for kw in keywords):
            return software

    return None


def detect_creation_software(pdf_bytes: bytes) -> SoftwareDetectionResult:
    """
    Inspect PDF metadata using PyMuPDF to identify document creation software.
    Returns 'Unknown' whenever metadata is missing or inconclusive. Never guesses.
    """
    if fitz is None:
        return SoftwareDetectionResult(
            detected_software="Unknown",
            status="Unknown",
        )

    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception:
        return SoftwareDetectionResult(
            detected_software="Unknown",
            status="Unknown",
        )

    try:
        meta = doc.metadata or {}
        creator = str(meta.get("creator") or "").strip()
        producer = str(meta.get("producer") or "").strip()
        creation_date = _format_pdf_date(str(meta.get("creationDate") or ""))
        mod_date = _format_pdf_date(str(meta.get("modDate") or ""))

        extra: Dict[str, str] = {}
        for key in ("title", "author", "subject", "keywords", "format", "encryption"):
            val = str(meta.get(key) or "").strip()
            if val:
                extra[key.capitalize()] = val

        # Also inspect XMP XML metadata if standard fields are sparse
        try:
            xmp = doc.get_xml_metadata() or ""
            if xmp:
                tool_match = re.search(
                    r"<(?:xmp:CreatorTool|pdf:Producer)>([^<]+)</(?:xmp:CreatorTool|pdf:Producer)>",
                    xmp,
                    re.IGNORECASE,
                )
                if tool_match and tool_match.group(1).strip():
                    extra["XMP CreatorTool"] = tool_match.group(1).strip()
        except Exception:
            pass

        software = _match_software(creator, producer, extra)
        if software:
            return SoftwareDetectionResult(
                detected_software=software,
                status="Detected",
                creator=creator,
                producer=producer,
                creation_date=creation_date,
                mod_date=mod_date,
                extra_metadata=extra,
            )

        return SoftwareDetectionResult(
            detected_software="Unknown",
            status="Unknown",
            creator=creator,
            producer=producer,
            creation_date=creation_date,
            mod_date=mod_date,
            extra_metadata=extra,
        )
    finally:
        doc.close()