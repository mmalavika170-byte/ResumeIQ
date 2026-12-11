"""
ResumeIQ - Hybrid AI Talent Intelligence & Applicant Tracking System
Lavender Dark Pro Edition (Deep Lavender Obsidian + Crisp White Typography)

Features:
    - Multi-Page Sidebar Navigation (Dashboard, Single Screening, Bulk Leaderboard, IT Role Catalog, Hybrid Architecture)
    - Hybrid 3-Layer Scoring (45% Lexical TF-IDF + 35% Semantic Concept-Cluster + 20% Skill Coverage)
    - Canva-Aware Large-Font Top Header Name Extraction (Candidate Name appears first)
    - Multi-Tool Origin Detection (Canva, Overleaf/LaTeX, Microsoft Word, Google Docs, LibreOffice)
    - Hidden White-Text / Microscopic Font Keyword Stuffing Detection
    - Top-5 Suitable IT Job Role Recommendations across 22 IT Domains + Learning Roadmap
    - ATS Health Audit & Tailored Interview Questions
    - Bulk Multi-Resume Ranking + Duplicate/Plagiarism Detection + CSV Export

Run with:
    streamlit run app.py
"""

from __future__ import annotations

import base64
import csv
import html
import io
import os
import re
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import streamlit as st

try:
    import fitz  # PyMuPDF
except ImportError:
    try:
        import pymupdf as fitz
    except ImportError:
        fitz = None

try:
    import docx  # python-docx
except ImportError:
    docx = None

try:
    from PIL import Image
    import pytesseract
except ImportError:
    Image = None
    pytesseract = None

from backend.resume_parser import extract_resume_text
from backend.matcher import calculate_similarity, compare_skills
from backend.canva_detector import CanvaDetectionResult, detect_canva_resume
from backend.job_recommender import ROLE_DATABASE, RoleRecommendation, recommend_job_roles
from backend.resume_insights import (
    ATSAuditResult,
    HybridScoreBreakdown,
    audit_resume_ats,
    compute_hybrid_score,
    compute_text_overlap,
    generate_interview_questions,
)

# ----------------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------------
APP_NAME = "ResumeIQ"
APP_TAGLINE = "Hybrid AI Talent Intelligence"
MAX_FILE_MB = 10
MIN_JD_WORDS = 10
RESULT_KEY = "screening_result_lavender_v1"
BULK_KEY = "bulk_results_lavender_v1"
HISTORY_KEY = "screening_history_lavender_v1"
SUPPORTED_EXTS = ["pdf", "docx", "txt", "jpg", "jpeg", "png"]

PHOTO_MAX_PAGES = 3
PHOTO_MIN_PIXELS = 60
PHOTO_MAX_BYTES = 8 * 1024 * 1024
PHOTO_RENDER_PX = 640

st.set_page_config(
    page_title=f"{APP_NAME} | Hybrid AI Talent Intelligence",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded",
)

# ----------------------------------------------------------------------------
# Lavender Dark Theme Styles (Crisp White Typography)
# ----------------------------------------------------------------------------
STYLES = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

:root {
    --bg-main: #0d0a1a;
    --bg-sidebar: #120e24;
    --bg-card: #181330;
    --bg-card-2: #20193f;
    --bg-elevated: #2a2152;
    --lavender: #a78bfa;
    --lavender-bright: #c4b5fd;
    --lavender-deep: #7c3aed;
    --lavender-soft: rgba(167, 139, 250, 0.14);
    --text-white: #ffffff;
    --text-soft: #ede9fe;
    --text-muted: #c4b5fd;
    --border: #2e2559;
    --border-strong: #43367d;
    --success: #34d399;
    --warning: #fbbf24;
    --danger: #f87171;
    --shadow: 0 6px 24px rgba(5, 3, 15, 0.55);
}

html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    background-color: var(--bg-main) !important;
    color: var(--text-white) !important;
}

/* Sidebar styling */
[data-testid="stSidebar"] {
    background-color: var(--bg-sidebar) !important;
    border-right: 1px solid var(--border-strong) !important;
}
[data-testid="stSidebar"] * {
    color: var(--text-white) !important;
}

/* Global Typography - Crisp White Letters */
.stApp, .stApp div, .stApp p, .stApp label, .stApp button, .stApp textarea,
.stApp input, .stApp h1, .stApp h2, .stApp h3, .stApp li, .stApp a,
.stApp span:not([data-testid="stIconMaterial"]):not([class*="material"]) {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
}

.stApp p, .stApp label, .stApp li, .stMarkdown, .stApp h1, .stApp h2, .stApp h3, .stApp b, .stApp strong {
    color: var(--text-white) !important;
}
[data-testid="stCaptionContainer"], .stApp small {
    color: var(--text-soft) !important;
}

#MainMenu, footer { visibility: hidden; height: 0; }
header[data-testid="stHeader"] { background: transparent !important; }
.block-container { max-width: 1200px; padding-top: 1.2rem !important; padding-bottom: 3.5rem; }

/* ---------- Sidebar Brand ---------- */
.sb-brand {
    display: flex; align-items: center; gap: 12px;
    padding: 8px 4px 16px; border-bottom: 1px solid var(--border-strong); margin-bottom: 14px;
}
.sb-mark {
    width: 40px; height: 40px; border-radius: 10px;
    background: linear-gradient(135deg, #c084fc 0%, #7c3aed 100%);
    display: flex; align-items: center; justify-content: center;
    font-weight: 800; font-size: 1rem; color: #ffffff !important;
    box-shadow: 0 0 18px rgba(167, 139, 250, 0.45);
}
.sb-title { font-size: 1.18rem; font-weight: 800; color: #ffffff !important; line-height: 1.1; }
.sb-sub { font-size: 0.7rem; font-weight: 600; color: var(--lavender-bright) !important; text-transform: uppercase; letter-spacing: 0.05em; }

/* Radio navigation in sidebar */
[data-testid="stSidebar"] [data-testid="stRadio"] > div { gap: 7px; }
[data-testid="stSidebar"] [data-testid="stRadio"] label {
    background: var(--bg-card); border: 1px solid var(--border);
    border-radius: 9px; padding: 10px 12px; width: 100%;
    transition: border-color .15s ease, background .15s ease;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
    border-color: var(--lavender); background: var(--bg-card-2);
}

/* ---------- Page Heading ---------- */
.page-head { padding: 4px 0 16px; border-bottom: 1px solid var(--border-strong); margin-bottom: 20px; }
.page-head h1 {
    font-size: 1.8rem; font-weight: 800; letter-spacing: -0.02em;
    margin: 0 0 6px; color: #ffffff !important; padding: 0;
}
.page-head p { margin: 0; color: var(--text-soft) !important; font-size: 0.95rem; max-width: 820px; line-height: 1.6; }

/* ---------- Lavender Dark Panels ---------- */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: var(--bg-card) !important;
    border: 1px solid var(--border-strong) !important;
    border-radius: 12px !important;
    box-shadow: var(--shadow);
}
.panel-title { font-size: 1rem; font-weight: 700; color: #ffffff !important; margin: 0 0 3px; }
.panel-sub { font-size: 0.83rem; color: var(--text-soft) !important; margin: 0 0 12px; }

/* ---------- File Uploader ---------- */
[data-testid="stFileUploaderDropzone"], [data-testid="stFileUploader"] section {
    background: var(--bg-card-2) !important;
    border: 1.5px dashed var(--lavender) !important;
    border-radius: 10px; padding: 22px 16px; min-height: 155px;
    display: flex; align-items: center; justify-content: center;
    transition: border-color .15s ease, background .15s ease;
}
[data-testid="stFileUploaderDropzone"]:hover, [data-testid="stFileUploader"] section:hover {
    border-color: #e9d5ff !important; background: rgba(167, 139, 250, 0.14) !important;
}
[data-testid="stFileUploaderDropzone"] *, [data-testid="stFileUploader"] section * { color: #ffffff !important; }
[data-testid="stFileUploaderDropzone"] small, [data-testid="stFileUploader"] section small { display: none !important; }
[data-testid="stFileUploader"] button {
    background: var(--lavender-deep) !important; color: #ffffff !important;
    border: 1px solid var(--lavender) !important; border-radius: 7px !important; font-weight: 600 !important;
}
[data-testid="stFileUploader"] button:hover { background: #6d28d9 !important; }
[data-testid="stFileUploaderFile"] * { color: #ffffff !important; }
[data-testid="stFileUploaderFile"] small { display: inline !important; color: var(--text-soft) !important; }

/* ---------- Inputs & Text Area ---------- */
.stTextArea textarea, .stTextInput input, [data-baseweb="select"] > div {
    background: var(--bg-card-2) !important; color: #ffffff !important;
    border: 1px solid var(--border-strong) !important; border-radius: 8px !important;
    font-size: 0.92rem !important;
}
.stTextArea textarea::placeholder, .stTextInput input::placeholder {
    color: #a594d6 !important; opacity: 1 !important;
}
.stTextArea textarea:focus, .stTextInput input:focus {
    border-color: var(--lavender) !important;
    box-shadow: 0 0 0 3px rgba(167, 139, 250, 0.25) !important;
}
.stTextArea textarea:disabled { -webkit-text-fill-color: #ffffff !important; background: var(--bg-card-2) !important; }
.stTextArea label { display: none; }

/* ---------- Buttons ---------- */
div.stButton > button, div.stDownloadButton > button {
    width: 100%; padding: 0.8rem 1.5rem; font-size: 0.96rem; font-weight: 700;
    color: #ffffff !important;
    background: linear-gradient(135deg, #8b5cf6 0%, #6d28d9 100%) !important;
    border: 1px solid var(--lavender) !important; border-radius: 9px !important; letter-spacing: 0.01em;
    box-shadow: 0 4px 16px rgba(124, 58, 237, 0.45);
    transition: transform .12s ease, filter .15s ease;
}
div.stButton > button:hover, div.stDownloadButton > button:hover {
    filter: brightness(1.12); transform: translateY(-1px); color: #ffffff !important;
}

/* ---------- Notices ---------- */
.notice {
    border: 1px solid var(--border-strong); border-left: 4px solid var(--lavender);
    background: var(--bg-card); border-radius: 8px; padding: 14px 18px; margin: 12px 0;
    font-size: 0.88rem; line-height: 1.55; color: #ffffff; box-shadow: var(--shadow);
}
.notice b { display: block; font-weight: 700; margin-bottom: 2px; color: #ffffff; }
.notice.error { border-left-color: var(--danger); background: rgba(239, 68, 68, 0.16); }
.notice.warning { border-left-color: var(--warning); background: rgba(245, 158, 11, 0.16); }
.notice.info { border-left-color: var(--lavender); background: rgba(167, 139, 250, 0.14); }
.file-meta { font-size: 0.83rem; color: var(--text-soft); margin-top: 8px; }
.file-meta b { color: #ffffff; font-weight: 700; }

/* ---------- Section Labels ---------- */
.section-label {
    font-size: 0.75rem; font-weight: 700; letter-spacing: 0.09em; text-transform: uppercase;
    color: var(--lavender-bright); margin: 28px 0 12px;
}

/* ---------- Candidate Profile Card ---------- */
.profile {
    display: grid; grid-template-columns: auto 1fr minmax(275px, 340px);
    background: var(--bg-card); border: 1px solid var(--border-strong); border-radius: 12px;
    box-shadow: var(--shadow); overflow: hidden;
}
.profile-photo { padding: 26px 0 26px 28px; display: flex; flex-direction: column; align-items: center; gap: 8px; }
.avatar {
    width: 128px; height: 128px; border-radius: 50%; overflow: hidden;
    border: 3px solid var(--lavender);
    box-shadow: 0 0 22px rgba(167, 139, 250, 0.35);
    background: var(--bg-card-2);
    display: flex; align-items: center; justify-content: center;
}
.avatar img { width: 100%; height: 100%; object-fit: cover; object-position: center; display: block; }
.photo-note { font-size: 0.72rem; color: var(--text-soft); text-align: center; }
.profile-id { padding: 24px 28px; min-width: 0; }
.cand-name { font-size: 1.5rem; font-weight: 800; color: #ffffff; letter-spacing: -0.01em; line-height: 1.2; word-break: break-word; }
.cand-file { font-size: 0.8rem; color: var(--text-soft); margin: 3px 0 14px; word-break: break-word; }
.contact-row { display: grid; grid-template-columns: 108px 1fr; gap: 10px; padding: 6px 0; font-size: 0.86rem; border-top: 1px solid var(--border); }
.contact-row span { color: var(--text-soft); }
.contact-row b { color: #ffffff; font-weight: 600; word-break: break-word; }
.contact-row b.na { color: #9c8ec9; font-weight: 400; }

/* Status Pills */
.pill {
    display: inline-block; padding: 2px 10px; border-radius: 999px;
    font-size: 0.75rem; font-weight: 600; border: 1px solid;
}
.pill.likely { color: #ffffff; background: rgba(139, 92, 246, 0.28); border-color: #c4b5fd; }
.pill.not-detected { color: #ffffff; background: rgba(16, 185, 129, 0.24); border-color: #6ee7b7; }
.pill.unknown { color: #ffffff; background: rgba(245, 158, 11, 0.24); border-color: #fcd34d; }
.pill.fraud { color: #ffffff; background: rgba(239, 68, 68, 0.28); border-color: #fca5a5; }

.profile-score { padding: 24px 28px; background: var(--bg-card-2); border-left: 1px solid var(--border-strong); }
.eyebrow { font-size: 0.74rem; font-weight: 700; color: var(--text-soft); letter-spacing: 0.06em; text-transform: uppercase; }
.score { font-size: 3.1rem; font-weight: 800; letter-spacing: -0.03em; line-height: 1.1; margin-top: 4px; }
.score span { font-size: 1.4rem; font-weight: 600; margin-left: 2px; }
.verdict { font-size: 0.95rem; font-weight: 700; margin-top: 2px; }
.meter { height: 7px; background: #2e2559; border-radius: 4px; margin: 12px 0 10px; overflow: hidden; }
.meter-fill { height: 100%; border-radius: 4px; }
.verdict-text { margin: 0; font-size: 0.82rem; color: #ffffff; line-height: 1.5; }
.hybrid-mini {
    margin-top: 12px; padding-top: 10px; border-top: 1px solid var(--border-strong);
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; font-size: 0.75rem;
}
.hybrid-mini div span { display: block; color: var(--text-soft); }
.hybrid-mini div b { color: #ffffff; font-size: 0.88rem; }

/* Metric tiles */
.metrics { display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; margin-top: 14px; }
.metric { background: var(--bg-card); border: 1px solid var(--border-strong); border-radius: 10px; padding: 14px 16px; box-shadow: var(--shadow); }
.metric span { display: block; font-size: 0.7rem; font-weight: 600; color: var(--text-soft); letter-spacing: 0.06em; text-transform: uppercase; }
.metric b { display: block; font-size: 1.38rem; font-weight: 700; color: #ffffff; margin-top: 4px; }

/* Skills */
.skill-card {
    background: var(--bg-card); border: 1px solid var(--border-strong); border-radius: 10px;
    box-shadow: var(--shadow); padding: 18px 22px; min-height: 140px;
}
.skill-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px; }
.skill-title { font-size: 0.96rem; font-weight: 700; color: #ffffff; }
.skill-count {
    font-size: 0.75rem; font-weight: 700; padding: 2px 10px; border-radius: 999px;
    background: var(--bg-card-2); border: 1px solid var(--lavender); color: #ffffff;
}
.skill-sub { font-size: 0.8rem; color: var(--text-soft); margin-bottom: 12px; }
.chips { display: flex; flex-wrap: wrap; gap: 7px; }
.chip { padding: 4px 11px; border-radius: 6px; font-size: 0.8rem; font-weight: 600; border: 1px solid; color: #ffffff !important; }
.chip.matched { background: rgba(139, 92, 246, 0.24); border-color: #a78bfa; }
.chip.missing { background: rgba(239, 68, 68, 0.22); border-color: #f87171; }
.chip.learn { background: rgba(16, 185, 129, 0.22); border-color: #34d399; }
.empty { color: var(--text-soft); font-size: 0.86rem; }

/* Job recommendation cards */
.role-card {
    background: var(--bg-card); border: 1px solid var(--border-strong); border-radius: 10px;
    box-shadow: var(--shadow); padding: 18px 22px; margin-bottom: 12px;
}
.role-top { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.role-rank {
    display: inline-block; font-size: 0.72rem; font-weight: 800; text-transform: uppercase;
    letter-spacing: 0.06em; color: #ffffff; background: var(--lavender-deep);
    padding: 3px 10px; border-radius: 5px; margin-right: 8px;
}
.role-domain {
    display: inline-block; font-size: 0.72rem; font-weight: 600; color: #ffffff;
    background: rgba(167, 139, 250, 0.2); border: 1px solid var(--lavender);
    padding: 2px 10px; border-radius: 999px; margin-left: 8px;
}
.role-title { font-size: 1.08rem; font-weight: 700; color: #ffffff; }
.role-score { font-size: 1.25rem; font-weight: 800; }
.role-desc { font-size: 0.85rem; color: var(--text-soft); margin: 4px 0 10px; }
.role-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--border); }
.role-col-label { font-size: 0.72rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: var(--lavender-bright); margin-bottom: 6px; }

/* Info boxes */
.info-box {
    background: var(--bg-card); border: 1px solid var(--border-strong); border-radius: 10px;
    padding: 16px 20px; font-size: 0.86rem; line-height: 1.6; box-shadow: var(--shadow);
    color: #ffffff;
}
.info-box ul { margin: 8px 0; padding-left: 20px; color: #ffffff; }
.info-box li { color: #ffffff; margin-bottom: 3px; }
.canva-disclaimer { font-size: 0.8rem; color: var(--text-soft); margin-top: 8px; font-style: italic; }

/* Question cards */
.q-item {
    background: var(--bg-card); border: 1px solid var(--border-strong); border-left: 3px solid var(--lavender);
    border-radius: 8px; padding: 12px 16px; margin-bottom: 8px;
}
.q-cat { font-size: 0.74rem; font-weight: 700; color: var(--lavender-bright); text-transform: uppercase; letter-spacing: 0.04em; }
.q-text { font-size: 0.92rem; color: #ffffff; margin-top: 3px; font-weight: 500; }

/* Expander */
[data-testid="stExpander"] {
    border: 1px solid var(--border-strong) !important; border-radius: 10px !important;
    background: var(--bg-card) !important; box-shadow: var(--shadow); margin-bottom: 10px;
}
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary * { color: #ffffff !important; font-weight: 600; }

/* Architecture steps */
.step { display: flex; gap: 16px; padding: 16px 0; border-bottom: 1px solid var(--border); }
.step:last-child { border-bottom: none; }
.step-n {
    width: 30px; height: 30px; flex-shrink: 0; border-radius: 50%;
    border: 1px solid var(--lavender); color: #ffffff; background: var(--lavender-deep);
    display: flex; align-items: center; justify-content: center; font-size: 0.84rem; font-weight: 700;
}
.step-title { font-weight: 700; color: #ffffff; font-size: 0.96rem; }
.step-body { color: var(--text-soft); font-size: 0.88rem; line-height: 1.55; margin-top: 3px; }

.app-footer { margin-top: 38px; padding-top: 16px; border-top: 1px solid var(--border-strong); font-size: 0.78rem; color: var(--text-soft); }

@media (max-width: 900px) {
    .profile { grid-template-columns: 1fr; }
    .profile-photo { padding: 22px 22px 0; align-items: flex-start; }
    .profile-id { padding: 16px 22px 22px; }
    .profile-score { border-left: none; border-top: 1px solid var(--border-strong); padding: 20px 22px; }
    .metrics { grid-template-columns: repeat(2, 1fr); }
    .role-grid { grid-template-columns: 1fr; }
}
</style>
"""
st.markdown(STYLES, unsafe_allow_html=True)

# ----------------------------------------------------------------------------
# Data models
# ----------------------------------------------------------------------------
class ScreeningError(Exception):
    """Raised for expected, user-facing problems during screening."""


@dataclass
class CandidateProfile:
    name: str = ""
    email: str = ""
    phone: str = ""
    linkedin: str = ""
    photo_uri: Optional[str] = None
    photo_notes: List[str] = field(default_factory=list)


@dataclass
class ScreeningResult:
    file_name: str
    hybrid_breakdown: HybridScoreBreakdown
    matched: List[str] = field(default_factory=list)
    missing: List[str] = field(default_factory=list)
    resume_text: str = ""
    profile: CandidateProfile = field(default_factory=CandidateProfile)
    canva_detection: CanvaDetectionResult = field(
        default_factory=lambda: CanvaDetectionResult(
            status="Unable to determine",
            confidence_note="No inspection data.",
        )
    )
    detected_skills: List[str] = field(default_factory=list)
    recommended_roles: List[RoleRecommendation] = field(default_factory=list)
    ats_audit: ATSAuditResult = field(default_factory=lambda: ATSAuditResult(health_score=0))
    interview_questions: List[Dict[str, str]] = field(default_factory=list)

    @property
    def score(self) -> float:
        return self.hybrid_breakdown.hybrid_score

    @property
    def coverage(self) -> Optional[float]:
        total = len(self.matched) + len(self.missing)
        return (len(self.matched) / total * 100) if total else None


# ----------------------------------------------------------------------------
# Multi-format resume text extraction (PDF, DOCX, TXT, JPG, JPEG, PNG)
# ----------------------------------------------------------------------------
def _extract_text_value(result: Any) -> Optional[str]:
    if isinstance(result, (tuple, list)) and result:
        result = result[0]
    return result if isinstance(result, str) else None


def _call_backend_parser(raw: bytes, file_name: str) -> Optional[str]:
    def stream():
        buf = io.BytesIO(raw)
        buf.name = file_name
        return buf

    for attempt in (lambda: extract_resume_text(stream()), lambda: extract_resume_text(raw)):
        try:
            text = _extract_text_value(attempt())
            if text and text.strip():
                return text
        except Exception:
            pass

    suffix = Path(file_name).suffix or ".pdf"
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(raw)
            tmp_path = tmp.name
        text = _extract_text_value(extract_resume_text(tmp_path))
        if text and text.strip():
            return text
    except Exception:
        pass
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
    return None


def _extract_docx_text(raw: bytes) -> str:
    if docx is not None:
        document = docx.Document(io.BytesIO(raw))
        parts = [p.text for p in document.paragraphs if p.text.strip()]
        for table in document.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)
        return "\n".join(parts)

    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        if "word/document.xml" not in zf.namelist():
            return ""
        xml_bytes = zf.read("word/document.xml").decode("utf-8", errors="ignore")
        return re.sub(r"<[^>]+>", " ", xml_bytes)


def _extract_image_text(raw: bytes) -> str:
    if Image is None or pytesseract is None:
        raise ScreeningError(
            "Image resume OCR requires Pillow and Tesseract (`pip install pillow pytesseract`). "
            "Please upload a PDF, DOCX, or TXT resume if OCR is not installed."
        )
    img = Image.open(io.BytesIO(raw))
    return pytesseract.image_to_string(img)


def read_resume_text(uploaded_file) -> str:
    raw = uploaded_file.getvalue()
    file_name = uploaded_file.name
    ext = Path(file_name).suffix.lower()

    backend_text = _call_backend_parser(raw, file_name)
    if backend_text:
        return backend_text

    if ext == ".txt":
        for encoding in ("utf-8", "utf-16", "latin-1"):
            try:
                return raw.decode(encoding)
            except UnicodeDecodeError:
                continue

    if ext == ".docx":
        try:
            return _extract_docx_text(raw)
        except Exception as exc:
            raise ScreeningError(f"Could not read DOCX file: {exc}") from exc

    if ext in {".jpg", ".jpeg", ".png"}:
        try:
            return _extract_image_text(raw)
        except ScreeningError:
            raise
        except Exception as exc:
            raise ScreeningError(f"Could not extract text from image resume: {exc}") from exc

    if ext == ".pdf" and fitz is not None:
        try:
            doc = fitz.open(stream=raw, filetype="pdf")
            text = "\n".join(page.get_text("text") for page in doc)
            doc.close()
            if text.strip():
                return text
        except Exception:
            pass

    raise ScreeningError(
        "No readable text could be extracted from this file. Scanned PDFs without an OCR layer "
        "or corrupted files cannot be analyzed."
    )


# ----------------------------------------------------------------------------
# Backend similarity & skill gap adapters
# ----------------------------------------------------------------------------
def to_percent(value: Any) -> float:
    number = float(value)
    if number <= 1.0:
        number *= 100
    return max(0.0, min(100.0, number))


def parse_similarity(result: Any) -> float:
    if isinstance(result, dict):
        result = next(
            (v for v in result.values() if isinstance(v, (int, float)) and not isinstance(v, bool)),
            None,
        )
    elif isinstance(result, (tuple, list)):
        result = next(
            (v for v in result if isinstance(v, (int, float)) and not isinstance(v, bool)),
            None,
        )
    if result is None:
        raise ScreeningError("The similarity function did not return a numeric score.")
    return to_percent(result)


def as_list(value: Any) -> List[str]:
    if value is None:
        return []
    items: Iterable = (
        value.keys()
        if isinstance(value, dict)
        else (value if isinstance(value, (list, set, tuple)) else [value])
    )
    seen, cleaned = set(), []
    for item in items:
        text = str(item).strip()
        if text and text.lower() not in seen:
            seen.add(text.lower())
            cleaned.append(text)
    return cleaned


def parse_skills(result: Any) -> Tuple[List[str], List[str]]:
    collections = (list, set, tuple, dict)
    if isinstance(result, dict):
        matched: List[str] = []
        missing: List[str] = []
        for key, value in result.items():
            if not isinstance(value, collections):
                continue
            name = str(key).lower()
            if "missing" in name or "gap" in name or "lack" in name:
                missing = as_list(value)
            elif "match" in name or "common" in name or "found" in name or "present" in name:
                matched = as_list(value)
        return matched, missing
    if isinstance(result, (tuple, list)):
        groups = [as_list(item) for item in result if isinstance(item, collections)]
        if len(groups) >= 2:
            return groups[0], groups[1]
        if len(groups) == 1:
            return groups[0], []
        return as_list(result), []
    return [], []


# ----------------------------------------------------------------------------
# Candidate profile extraction (Canva-aware font-size name + contacts + photo)
# ----------------------------------------------------------------------------
NAME_STOPWORDS = {
    "resume", "curriculum", "vitae", "cv", "profile", "summary", "objective",
    "contact", "experience", "education", "skills", "projects", "engineer",
    "developer", "manager", "analyst", "designer", "consultant", "intern",
    "student", "scientist", "architect", "specialist", "engineering", "software",
    "senior", "junior", "lead", "data", "full", "stack", "web", "details",
    "personal", "about", "me", "page", "machine", "learning", "deep", "artificial",
    "intelligence", "science", "computer", "technology", "information", "system",
    "systems", "network", "security", "cloud", "database", "analytics", "business",
    "project", "work", "internship", "certifications", "achievements", "languages",
    "interests", "hobbies", "references", "declaration", "address", "phone", "email",
    "linkedin", "github", "portfolio", "python", "java", "react", "node", "sql",
}
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"\+?\d[\d\s().\-]{7,}\d")
LINKEDIN_RE = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_\-%]+", re.IGNORECASE)
DATE_RANGE_RE = re.compile(
    r"^\s*(?:19|20)\d{2}\s*[-\u2013\u2014]\s*(?:(?:19|20)\d{2}|present)\s*$", re.IGNORECASE
)


def detect_name_from_pdf_layout(pdf_bytes: bytes) -> str:
    """
    In Canva and multi-column PDFs, sidebar text (like 'Machine Learning') may appear
    first in raw stream order, while the candidate's actual name is rendered in the
    largest font size in the top 45% of Page 1.
    """
    if fitz is None:
        return ""
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        page = doc[0]
        page_height = page.rect.height
        text_dict = page.get_text("dict") or {}

        candidates: List[Tuple[float, float, str]] = []
        for block in text_dict.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                y0 = float(line.get("bbox", (0, 0, 0, 0))[1])
                if y0 > page_height * 0.45:
                    continue
                spans = line.get("spans", [])
                if not spans:
                    continue
                raw_line = " ".join((s.get("text") or "").strip() for s in spans).strip()
                max_size = max(float(s.get("size", 0)) for s in spans)

                if not raw_line or "@" in raw_line or any(ch.isdigit() for ch in raw_line):
                    continue
                words = raw_line.replace(",", " ").split()
                if not 1 <= len(words) <= 4:
                    continue
                if any(w.lower().strip(".:,-") in NAME_STOPWORDS for w in words):
                    continue
                if all(re.fullmatch(r"[A-Za-z][A-Za-z.'\-]*", w) for w in words):
                    candidates.append((max_size, -y0, raw_line))

        doc.close()
        if candidates:
            candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
            best_name = candidates[0][2]
            return best_name.title() if best_name.isupper() else best_name
    except Exception:
        pass
    return ""


def detect_name(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()][:15]
    for line in lines:
        if "@" in line or any(ch.isdigit() for ch in line):
            continue
        words = line.replace(",", " ").split()
        if not 2 <= len(words) <= 4:
            continue
        if any(word.lower().strip(".:,-") in NAME_STOPWORDS for word in words):
            continue
        if all(re.fullmatch(r"[A-Za-z][A-Za-z.'\-]*", word) for word in words):
            return line.title() if line.isupper() else line
    return ""


def detect_phone(text: str) -> str:
    for match in PHONE_RE.finditer(text):
        candidate = match.group(0).strip()
        digits = re.sub(r"\D", "", candidate)
        if 9 <= len(digits) <= 15 and not DATE_RANGE_RE.match(candidate):
            return candidate
    return ""


def detect_contacts(text: str) -> Tuple[str, str, str]:
    head = text[:2500]
    email = EMAIL_RE.search(head)
    linkedin = LINKEDIN_RE.search(text)
    return (
        email.group(0) if email else "",
        detect_phone(head),
        linkedin.group(0) if linkedin else "",
    )


def _load_image(doc: Any, xref: int) -> Optional[dict]:
    try:
        info = doc.extract_image(xref)
        if info and info.get("image"):
            return info
    except Exception:
        pass
    try:
        pixmap = fitz.Pixmap(doc, xref)
        if pixmap.colorspace is None:
            return None
        if pixmap.n - pixmap.alpha >= 4:
            pixmap = fitz.Pixmap(fitz.csRGB, pixmap)
        return {
            "image": pixmap.tobytes("png"),
            "ext": "png",
            "width": pixmap.width,
            "height": pixmap.height,
            "colorspace": 3,
            "smask": 0,
        }
    except Exception:
        return None


def _encode_image(doc: Any, xref: int, info: dict) -> Tuple[bytes, str]:
    ext = (info.get("ext") or "").lower()
    smask = info.get("smask", 0)
    components = info.get("colorspace", 3)
    if not smask and components in (1, 3) and ext in {"jpeg", "jpg", "png"}:
        mime = "image/jpeg" if ext in {"jpeg", "jpg"} else "image/png"
        return info["image"], mime

    pixmap = fitz.Pixmap(doc, xref)
    if smask:
        pixmap = fitz.Pixmap(pixmap, fitz.Pixmap(doc, smask))
    if pixmap.n - pixmap.alpha >= 4:
        pixmap = fitz.Pixmap(fitz.csRGB, pixmap)
    return pixmap.tobytes("png"), "image/png"


def _page_images(page: Any) -> List[dict]:
    candidates: List[dict] = []
    try:
        try:
            infos = page.get_image_info(xrefs=True)
        except Exception:
            infos = page.get_image_info()
        for info in infos:
            transform = info.get("transform") or (1, 0, 0, 1, 0, 0)
            candidates.append(
                {
                    "bbox": fitz.Rect(info["bbox"]),
                    "px_w": int(info.get("width", 0) or 0),
                    "px_h": int(info.get("height", 0) or 0),
                    "xref": int(info.get("xref", 0) or 0),
                    "rotated": abs(transform[1]) > 1e-3 or abs(transform[2]) > 1e-3,
                }
            )
    except Exception:
        candidates = []

    if candidates:
        return candidates

    for image in page.get_images(full=True):
        xref, px_w, px_h = image[0], image[2], image[3]
        try:
            rects = page.get_image_rects(xref)
        except Exception:
            rects = []
        for rect in rects:
            candidates.append(
                {
                    "bbox": fitz.Rect(rect),
                    "px_w": px_w,
                    "px_h": px_h,
                    "xref": xref,
                    "rotated": False,
                }
            )
    return candidates


def _page_clips(page: Any) -> List[Any]:
    clips: List[Any] = []
    try:
        page_area = page.rect.get_area()
        for item in page.get_drawings(extended=True):
            if item.get("type") != "clip":
                continue
            scissor = item.get("scissor") or item.get("rect")
            if scissor is None:
                continue
            rect = fitz.Rect(scissor)
            if rect.is_empty or rect.get_area() > page_area * 0.6:
                continue
            clips.append(rect)
    except Exception:
        pass
    return clips


def _visible_rect(bbox: Any, clips: List[Any], page_rect: Any) -> Tuple[Optional[Any], bool]:
    rect = fitz.Rect(bbox)
    rect.intersect(page_rect)
    if rect.is_empty or rect.get_area() <= 0:
        return None, False

    best = None
    for clip in clips:
        inter = fitz.Rect(rect)
        inter.intersect(clip)
        if inter.is_empty or inter.height <= 0:
            continue
        ratio = inter.get_area() / rect.get_area()
        if ratio >= 0.985 or ratio < 0.1:
            continue
        if not 0.5 <= inter.width / inter.height <= 2.0:
            continue
        if best is None or inter.get_area() < best.get_area():
            best = inter

    if best is not None:
        return best, True

    cropped = rect.get_area() < fitz.Rect(bbox).get_area() * 0.985
    return rect, cropped


def _photo_score(page_index: int, visible: Any, px_w: int, px_h: int, page_rect: Any) -> Optional[float]:
    if px_w and px_h and min(px_w, px_h) < PHOTO_MIN_PIXELS:
        return None
    if visible.width < 30 or visible.height < 30:
        return None
    aspect = visible.width / visible.height
    if not 0.45 <= aspect <= 2.0:
        return None
    page_area = page_rect.get_area()
    share = visible.get_area() / page_area if page_area else 0
    if share > 0.4 or share < 0.002:
        return None

    score = max(0.0, 1 - abs(aspect - 0.95)) * 40
    score += min(share, 0.08) / 0.08 * 25
    score += (1 - min(max(visible.y0 / page_rect.height, 0), 1)) * 20
    score += min(px_w * px_h, 250_000) / 250_000 * 15
    score -= page_index * 15
    return score


def _render_region(page: Any, rect: Any) -> bytes:
    longest = max(rect.width, rect.height)
    zoom = max(1.0, min(6.0, PHOTO_RENDER_PX / longest))
    pixmap = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=rect, alpha=False)
    return pixmap.tobytes("png")


def _photo_payload(doc: Any, page: Any, candidate: dict, visible: Any, cropped: bool) -> Optional[Tuple[bytes, str, str]]:
    if not cropped and candidate["xref"] and not candidate["rotated"]:
        info = _load_image(doc, candidate["xref"])
        if info:
            try:
                data, mime = _encode_image(doc, candidate["xref"], info)
                if data and len(data) <= PHOTO_MAX_BYTES:
                    return data, mime, "original embedded image"
            except Exception:
                pass
    try:
        data = _render_region(page, visible)
        if data and len(data) <= PHOTO_MAX_BYTES:
            return data, "image/png", "rendered from page (cropped or framed photo)"
    except Exception:
        pass
    return None


def extract_pdf_photo(pdf_bytes: bytes) -> Tuple[Optional[str], List[str]]:
    notes: List[str] = []
    if fitz is None:
        return None, ["PyMuPDF is not installed, so PDF photo extraction is unavailable."]
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:
        return None, [f"The PDF could not be opened for image extraction: {exc}"]

    ranked: List[Tuple[float, int, dict, Any, bool]] = []
    try:
        pages = min(len(doc), PHOTO_MAX_PAGES)
        for page_index in range(pages):
            page = doc[page_index]
            clips = _page_clips(page)
            images = _page_images(page)
            if not images:
                notes.append(f"Page {page_index + 1}: no images found.")
            for cand in images:
                visible, cropped = _visible_rect(cand["bbox"], clips, page.rect)
                label = f"Page {page_index + 1}: image {cand['px_w']}x{cand['px_h']} px"
                if visible is None:
                    notes.append(f"{label} - outside the page, skipped.")
                    continue
                score = _photo_score(page_index, visible, cand["px_w"], cand["px_h"], page.rect)
                size = f"visible {visible.width:.0f}x{visible.height:.0f} pt"
                if score is None:
                    notes.append(f"{label}, {size} - rejected (size, shape or background).")
                    continue
                notes.append(f"{label}, {size}{', cropped' if cropped else ''} - score {score:.1f}.")
                ranked.append((score, page_index, cand, visible, cropped))

        ranked.sort(key=lambda entry: entry[0], reverse=True)
        for score, page_index, cand, visible, cropped in ranked:
            payload = _photo_payload(doc, doc[page_index], cand, visible, cropped)
            if payload:
                data, mime, method = payload
                notes.append(f"Selected: page {page_index + 1}, score {score:.1f}, {method}.")
                return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}", notes
    except Exception as exc:
        notes.append(f"Photo extraction stopped unexpectedly: {exc}")
    finally:
        doc.close()

    notes.append("No suitable photograph was found in the PDF.")
    return None, notes


def extract_docx_photo(docx_bytes: bytes) -> Tuple[Optional[str], List[str]]:
    notes: List[str] = []
    try:
        with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
            media_files = [
                name
                for name in zf.namelist()
                if name.startswith("word/media/")
                and Path(name).suffix.lower() in {".png", ".jpg", ".jpeg"}
            ]
            if not media_files:
                return None, ["DOCX inspection: no embedded images found in word/media/."]

            best_candidate: Optional[Tuple[float, str, bytes, str]] = None
            for idx, media_name in enumerate(media_files):
                data = zf.read(media_name)
                if len(data) > PHOTO_MAX_BYTES:
                    continue
                ext = Path(media_name).suffix.lower()
                mime = "image/jpeg" if ext in {".jpg", ".jpeg"} else "image/png"

                score = 50.0 - idx * 5.0
                if Image is not None:
                    try:
                        with Image.open(io.BytesIO(data)) as im:
                            w, h = im.size
                            if min(w, h) < PHOTO_MIN_PIXELS:
                                notes.append(f"{media_name} ({w}x{h} px) - rejected (too small).")
                                continue
                            aspect = w / h if h else 0
                            if not 0.45 <= aspect <= 2.0:
                                notes.append(f"{media_name} ({w}x{h} px) - rejected (aspect ratio).")
                                continue
                            score += max(0.0, 1 - abs(aspect - 0.9)) * 40.0
                            notes.append(f"{media_name} ({w}x{h} px) - score {score:.1f}.")
                    except Exception:
                        pass

                if best_candidate is None or score > best_candidate[0]:
                    best_candidate = (score, media_name, data, mime)

            if best_candidate is not None:
                _, chosen_name, chosen_data, chosen_mime = best_candidate
                notes.append(f"Selected embedded DOCX image: {chosen_name}.")
                return f"data:{chosen_mime};base64,{base64.b64encode(chosen_data).decode('ascii')}", notes
    except Exception as exc:
        notes.append(f"DOCX image extraction error: {exc}")

    notes.append("No suitable photograph found in DOCX.")
    return None, notes


def extract_profile_photo(file_bytes: bytes, file_name: str) -> Tuple[Optional[str], List[str]]:
    ext = Path(file_name).suffix.lower()
    if ext == ".pdf":
        return extract_pdf_photo(file_bytes)
    if ext == ".docx":
        return extract_docx_photo(file_bytes)
    return None, [f"Automatic photo extraction is active for PDF and DOCX resumes (uploaded: {ext or 'unknown'})."]


def build_profile(uploaded_file, resume_text: str) -> CandidateProfile:
    raw_bytes = uploaded_file.getvalue()
    email, phone, linkedin = detect_contacts(resume_text)

    name = ""
    if uploaded_file.name.lower().endswith(".pdf"):
        name = detect_name_from_pdf_layout(raw_bytes)
    if not name:
        name = detect_name(resume_text)

    try:
        photo_uri, photo_notes = extract_profile_photo(raw_bytes, uploaded_file.name)
    except Exception as exc:
        photo_uri, photo_notes = None, [f"Photo extraction failed: {exc}"]

    return CandidateProfile(
        name=name or Path(uploaded_file.name).stem.replace("_", " ").replace("-", " ").strip(),
        email=email,
        phone=phone,
        linkedin=linkedin,
        photo_uri=photo_uri,
        photo_notes=photo_notes,
    )


# ----------------------------------------------------------------------------
# Complete Hybrid Screening Pipeline
# ----------------------------------------------------------------------------
def run_screening(uploaded_file, job_description: str) -> ScreeningResult:
    raw_bytes = uploaded_file.getvalue()
    file_name = uploaded_file.name

    resume_text = read_resume_text(uploaded_file)
    if not resume_text or not resume_text.strip():
        raise ScreeningError(
            "No readable text was found in this resume. Please upload a readable PDF, DOCX, TXT, or clear image."
        )

    lexical_score = parse_similarity(calculate_similarity(resume_text, job_description))
    matched, missing = parse_skills(compare_skills(resume_text, job_description))
    hybrid_breakdown = compute_hybrid_score(
        lexical_tfidf=lexical_score,
        resume_text=resume_text,
        job_description=job_description,
        matched_count=len(matched),
        missing_count=len(missing),
    )

    canva_result = detect_canva_resume(raw_bytes, file_name)
    detected_skills, recommended_roles = recommend_job_roles(resume_text, top_n=5)
    profile = build_profile(uploaded_file, resume_text)
    ats_audit = audit_resume_ats(resume_text, bool(profile.email), bool(profile.phone))
    top_role_title = recommended_roles[0].title if recommended_roles else "Target Role"
    questions = generate_interview_questions(matched, missing, top_role_title)

    return ScreeningResult(
        file_name=file_name,
        hybrid_breakdown=hybrid_breakdown,
        matched=matched,
        missing=missing,
        resume_text=resume_text,
        profile=profile,
        canva_detection=canva_result,
        detected_skills=detected_skills,
        recommended_roles=recommended_roles,
        ats_audit=ats_audit,
        interview_questions=questions,
    )


def build_text_report(result: ScreeningResult) -> str:
    hb = result.hybrid_breakdown
    lines = [
        "RESUMEIQ HYBRID CANDIDATE EVALUATION REPORT",
        "=" * 60,
        f"Candidate Name      : {result.profile.name}",
        f"Resume File         : {result.file_name}",
        f"Email               : {result.profile.email or 'Not detected'}",
        f"Phone               : {result.profile.phone or 'Not detected'}",
        f"LinkedIn            : {result.profile.linkedin or 'Not detected'}",
        f"GitHub              : {result.ats_audit.github_url or 'Not detected'}",
        f"Canva Origin        : {result.canva_detection.status} ({result.canva_detection.detected_tool})",
        f"Hidden Text Check   : {result.canva_detection.hidden_text_details}",
        "",
        "HYBRID ARCHITECTURE SCORES",
        "-" * 60,
        f"Overall Hybrid Score: {hb.hybrid_score:.1f}%",
        f"  - Lexical TF-IDF  : {hb.lexical_tfidf_score:.1f}% (45% weight)",
        f"  - Semantic Match  : {hb.semantic_score:.1f}% (35% weight via {hb.semantic_engine})",
        f"  - Skill Coverage  : {hb.skill_coverage_score:.1f}% (20% weight)",
        f"ATS Health Score    : {result.ats_audit.health_score}/100",
        f"Experience          : {result.ats_audit.experience_years}",
        f"Education           : {result.ats_audit.education_summary}",
        f"Matched JD Skills   : {', '.join(result.matched) or 'None'}",
        f"Missing JD Skills   : {', '.join(result.missing) or 'None'}",
        "",
        "TOP 5 RECOMMENDED IT JOB ROLES",
        "-" * 60,
    ]
    for i, r in enumerate(result.recommended_roles, 1):
        lines.append(f"{i}. {r.title} [{r.domain}] - {r.suitability:.1f}% Suitability")
        lines.append(f"   Matched : {', '.join(r.matched_skills) or 'None'}")
        lines.append(f"   Learn   : {', '.join(r.next_skills) or 'None'}")
    lines.append("")
    lines.append("RECOMMENDED INTERVIEW QUESTIONS")
    lines.append("-" * 60)
    for idx, q in enumerate(result.interview_questions, 1):
        lines.append(f"Q{idx} [{q['category']}]: {q['question']}")
    return "\n".join(lines)


# ----------------------------------------------------------------------------
# UI Helpers & Renderers
# ----------------------------------------------------------------------------
PLACEHOLDER_SVG = (
    '<svg viewBox="0 0 24 24" width="62" height="62" fill="none" stroke="#c4b5fd" '
    'stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">'
    '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-8 8-8s8 3.6 8 8"/></svg>'
)


def markup(content: str) -> None:
    flattened = " ".join(line.strip() for line in content.splitlines() if line.strip())
    st.markdown(flattened, unsafe_allow_html=True)


def notice(kind: str, title: str, body: str) -> None:
    markup(f'<div class="notice {kind}"><b>{html.escape(title)}</b>{html.escape(body)}</div>')


def panel():
    try:
        return st.container(border=True)
    except TypeError:
        return st.container()


def score_profile(score: float) -> Tuple[str, str, str]:
    if score >= 75:
        return "#34d399", "Strong Hybrid Match", "High lexical, semantic, and skill alignment. Recommended to advance."
    if score >= 50:
        return "#c4b5fd", "Moderate Hybrid Match", "Solid conceptual and skill overlap. Review missing skills."
    if score >= 30:
        return "#fbbf24", "Partial Match", "Some relevant overlap exists, but key requirements are missing."
    return "#f87171", "Low Match", "Limited alignment with the target job description."


def contact_row(label: str, value: str) -> str:
    if value:
        return f'<div class="contact-row"><span>{label}</span><b>{html.escape(value)}</b></div>'
    return f'<div class="contact-row"><span>{label}</span><b class="na">Not detected</b></div>'


def canva_badge_html(detection: CanvaDetectionResult) -> str:
    cls = (
        "likely"
        if detection.status == "Likely Canva"
        else ("not-detected" if detection.status == "Canva not detected" else "unknown")
    )
    fraud_pill = (
        '<span class="pill fraud" style="margin-left:6px;">Hidden Text Flagged</span>'
        if detection.hidden_text_flagged
        else ""
    )
    return (
        f'<div class="contact-row"><span>Source Tool</span>'
        f'<div><span class="pill {cls}">{html.escape(detection.status)}</span> '
        f'<b style="margin-left:6px;">{html.escape(detection.detected_tool)}</b>'
        f"{fraud_pill}</div></div>"
    )


def render_profile(result: ScreeningResult) -> None:
    profile = result.profile
    hb = result.hybrid_breakdown
    color, label, description = score_profile(hb.hybrid_score)

    if profile.photo_uri:
        avatar = f'<div class="avatar"><img src="{profile.photo_uri}" alt="Candidate photograph"></div>'
        note = "Extracted from resume"
    else:
        avatar = f'<div class="avatar">{PLACEHOLDER_SVG}</div>'
        note = "No photo in resume"

    contacts = (
        contact_row("Email", profile.email)
        + contact_row("Phone", profile.phone)
        + contact_row("LinkedIn", profile.linkedin)
        + contact_row("GitHub", result.ats_audit.github_url)
        + canva_badge_html(result.canva_detection)
    )

    markup(
        f"""
        <div class="profile">
            <div class="profile-photo">
                {avatar}
                <div class="photo-note">{note}</div>
            </div>
            <div class="profile-id">
                <div class="cand-name">{html.escape(profile.name or "Candidate")}</div>
                <div class="cand-file">{html.escape(result.file_name)}</div>
                {contacts}
            </div>
            <div class="profile-score">
                <div class="eyebrow">Hybrid Match Score</div>
                <div class="score" style="color:{color}">{hb.hybrid_score:.0f}<span>%</span></div>
                <div class="verdict" style="color:{color}">{label}</div>
                <div class="meter"><div class="meter-fill" style="width:{hb.hybrid_score:.1f}%;background:{color}"></div></div>
                <p class="verdict-text">{description}</p>
                <div class="hybrid-mini">
                    <div><span>TF-IDF</span><b>{hb.lexical_tfidf_score:.0f}%</b></div>
                    <div><span>Semantic</span><b>{hb.semantic_score:.0f}%</b></div>
                    <div><span>Skills</span><b>{hb.skill_coverage_score:.0f}%</b></div>
                </div>
            </div>
        </div>
        """
    )


def render_metrics(result: ScreeningResult) -> None:
    coverage = f"{result.coverage:.0f}%" if result.coverage is not None else "N/A"
    markup(
        f"""
        <div class="metrics">
            <div class="metric"><span>Matched JD skills</span><b>{len(result.matched)}</b></div>
            <div class="metric"><span>Missing JD skills</span><b>{len(result.missing)}</b></div>
            <div class="metric"><span>JD skill coverage</span><b>{coverage}</b></div>
            <div class="metric"><span>Extracted skills</span><b>{len(result.detected_skills)}</b></div>
            <div class="metric"><span>ATS Health Score</span><b>{result.ats_audit.health_score}/100</b></div>
        </div>
        """
    )


def render_skill_card(title: str, subtitle: str, skills: List[str], kind: str, empty_text: str) -> None:
    if skills:
        chips = "".join(f'<span class="chip {kind}">{html.escape(s)}</span>' for s in skills)
        body = f'<div class="chips">{chips}</div>'
    else:
        body = f'<div class="empty">{html.escape(empty_text)}</div>'

    markup(
        f"""
        <div class="skill-card">
            <div class="skill-head">
                <span class="skill-title">{title}</span>
                <span class="skill-count">{len(skills)}</span>
            </div>
            <div class="skill-sub">{subtitle}</div>
            {body}
        </div>
        """
    )


def render_canva_section(detection: CanvaDetectionResult) -> None:
    markup('<div class="section-label">Resume Authoring Tool & Authenticity Detection</div>')
    if detection.hidden_text_flagged:
        notice("error", "ATS Keyword Stuffing Alert", detection.hidden_text_details)

    evidence_items = "".join(f"<li>{html.escape(item)}</li>" for item in detection.evidence)
    markup(
        f"""
        <div class="info-box">
            <div><strong>Canva Status:</strong> {html.escape(detection.status)}  | 
            <strong>Identified Authoring Tool:</strong> {html.escape(detection.detected_tool)}</div>
            <div style="margin-top:6px;"><strong>Metadata & Structural Evidence:</strong></div>
            <ul>{evidence_items}</ul>
            <div><strong>Explanation:</strong> {html.escape(detection.explanation)}</div>
            <div class="canva-disclaimer">Note: Metadata and structural heuristics provide an informed estimate and cannot guarantee 100% accuracy.</div>
        </div>
        """
    )


def render_ats_audit_section(audit: ATSAuditResult) -> None:
    markup('<div class="section-label">ATS Formatting, Experience & Readability Audit</div>')
    tips_html = "".join(f"<li>{html.escape(t)}</li>" for t in audit.tips)
    markup(
        f"""
        <div class="info-box">
            <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 10px; margin-bottom: 10px;">
                <div><strong>ATS Health Score:</strong> {audit.health_score}/100</div>
                <div><strong>Experience Detected:</strong> {html.escape(audit.experience_years)}</div>
                <div><strong>Education Detected:</strong> {html.escape(audit.education_summary)}</div>
                <div><strong>Action Verbs / Metrics:</strong> {audit.action_verbs_count} verbs · {audit.quantified_metrics_count} metrics</div>
            </div>
            <div><strong>Sections Found ({len(audit.sections_found)}/6):</strong> {html.escape(', '.join(audit.sections_found) or 'None')}</div>
            <div style="margin-top:6px;"><strong>Actionable Improvement Suggestions:</strong></div>
            <ul>{tips_html}</ul>
        </div>
        """
    )


def render_job_recommendations(result: ScreeningResult) -> None:
    markup('<div class="section-label">Top 5 Suitable IT Job Role Recommendations</div>')

    if result.detected_skills:
        skill_chips = "".join(f'<span class="chip matched">{html.escape(s)}</span>' for s in result.detected_skills)
        markup(
            f"""
            <div class="skill-card" style="min-height:auto; margin-bottom:14px;">
                <div class="skill-head">
                    <span class="skill-title">Skills Automatically Extracted from Resume</span>
                    <span class="skill-count">{len(result.detected_skills)}</span>
                </div>
                <div class="skill-sub">Benchmarked across {len(ROLE_DATABASE)} IT & Software job roles</div>
                <div class="chips">{skill_chips}</div>
            </div>
            """
        )

    for rank, role in enumerate(result.recommended_roles, start=1):
        bar_color = "#34d399" if role.suitability >= 70 else ("#c4b5fd" if role.suitability >= 45 else "#fbbf24")

        matched_html = (
            "".join(f'<span class="chip matched">{html.escape(s)}</span>' for s in role.matched_skills)
            if role.matched_skills
            else '<span class="empty">None detected yet</span>'
        )
        missing_html = (
            "".join(f'<span class="chip missing">{html.escape(s)}</span>' for s in role.missing_skills)
            if role.missing_skills
            else '<span class="empty">All tracked role skills covered</span>'
        )
        learn_html = (
            "".join(f'<span class="chip learn">{html.escape(s)}</span>' for s in role.next_skills)
            if role.next_skills
            else '<span class="empty">Ready for advanced specialization</span>'
        )

        markup(
            f"""
            <div class="role-card">
                <div class="role-top">
                    <div>
                        <span class="role-rank">#{rank}</span>
                        <span class="role-title">{html.escape(role.title)}</span>
                        <span class="role-domain">{html.escape(role.domain)}</span>
                    </div>
                    <div class="role-score" style="color:{bar_color};">{role.suitability:.0f}% Suitability</div>
                </div>
                <div class="role-desc">{html.escape(role.summary)}</div>
                <div class="meter" style="margin:8px 0 4px;">
                    <div class="meter-fill" style="width:{role.suitability:.1f}%;background:{bar_color};"></div>
                </div>
                <div class="role-grid">
                    <div>
                        <div class="role-col-label">Matched Skills ({len(role.matched_skills)})</div>
                        <div class="chips">{matched_html}</div>
                    </div>
                    <div>
                        <div class="role-col-label">Missing Skills ({len(role.missing_skills)})</div>
                        <div class="chips">{missing_html}</div>
                    </div>
                    <div>
                        <div class="role-col-label">Skills to Learn Next</div>
                        <div class="chips">{learn_html}</div>
                    </div>
                </div>
            </div>
            """
        )


def render_interview_questions(questions: List[Dict[str, str]]) -> None:
    markup('<div class="section-label">Tailored Interview Questions</div>')
    for idx, item in enumerate(questions, start=1):
        markup(
            f"""
            <div class="q-item">
                <div class="q-cat">Question {idx} · {html.escape(item['category'])}</div>
                <div class="q-text">{html.escape(item['question'])}</div>
            </div>
            """
        )


def render_results(result: ScreeningResult) -> None:
    markup('<div class="section-label">Candidate profile</div>')
    render_profile(result)
    render_metrics(result)

    render_canva_section(result.canva_detection)
    render_ats_audit_section(result.ats_audit)

    markup('<div class="section-label">Job description skills analysis</div>')
    left, right = st.columns(2, gap="medium")
    with left:
        render_skill_card(
            "Matched skills",
            "Required JD skills found in the resume",
            result.matched,
            "matched",
            "No matching skills were detected.",
        )
    with right:
        render_skill_card(
            "Missing skills",
            "Required JD skills not found in the resume",
            result.missing,
            "missing",
            "No missing skills were detected.",
        )

    render_job_recommendations(result)
    render_interview_questions(result.interview_questions)

    markup('<div class="section-label">Export & Diagnostics</div>')
    report_txt = build_text_report(result)
    st.download_button(
        label="Download Hybrid Evaluation Report (.txt)",
        data=report_txt.encode("utf-8"),
        file_name=f"{Path(result.file_name).stem}_ResumeIQ_Hybrid_Report.txt",
        mime="text/plain",
    )

    with st.expander("Extracted resume text"):
        st.caption(f"{len(result.resume_text.split()):,} words extracted from {result.file_name}")
        st.text_area(
            "Extracted resume text",
            value=result.resume_text,
            height=280,
            disabled=True,
            label_visibility="collapsed",
        )
    with st.expander("Photo detection details"):
        for line in result.profile.photo_notes or ["No diagnostic information available."]:
            st.text(line)


# ----------------------------------------------------------------------------
# Validation
# ----------------------------------------------------------------------------
def validate_inputs(uploaded_file, job_description: str) -> Optional[Tuple[str, str]]:
    has_jd = bool(job_description.strip())
    if uploaded_file is None and not has_jd:
        return "Required information missing", "Upload a resume and enter a job description to continue."
    if uploaded_file is None:
        return "Resume not provided", "Upload a candidate resume (PDF, DOCX, TXT, JPG, JPEG, or PNG) to continue."
    if not has_jd:
        return "Job description not provided", "Enter the job description to compare the resume against."
    if len(uploaded_file.getvalue()) > MAX_FILE_MB * 1024 * 1024:
        return "File too large", f"The resume must be smaller than {MAX_FILE_MB} MB."

    ext = Path(uploaded_file.name).suffix.lower().lstrip(".")
    if ext not in SUPPORTED_EXTS:
        return "Unsupported file type", "Supported formats: PDF, DOCX, TXT, JPG, JPEG, and PNG."
    if len(job_description.split()) < MIN_JD_WORDS:
        return "Job description too short", f"Provide at least {MIN_JD_WORDS} words so the comparison is meaningful."
    return None


# ----------------------------------------------------------------------------
# Multi-Page Views
# ----------------------------------------------------------------------------
def page_dashboard() -> None:
    markup(
        """
        <div class="page-head">
            <h1>Executive Dashboard</h1>
            <p>Real-time overview of your Hybrid AI Talent Intelligence workspace, session screening
            history, and active matching engines.</p>
        </div>
        """
    )

    history: List[ScreeningResult] = st.session_state.get(HISTORY_KEY, [])
    bulk_data = st.session_state.get(BULK_KEY)
    bulk_count = len(bulk_data[0]) if bulk_data else 0

    avg_score = round(sum(r.score for r in history) / len(history), 1) if history else 0.0
    canva_count = sum(1 for r in history if r.canva_detection.status == "Likely Canva")

    markup(
        f"""
        <div class="metrics">
            <div class="metric"><span>Single Screened</span><b>{len(history)}</b></div>
            <div class="metric"><span>Bulk Ranked</span><b>{bulk_count}</b></div>
            <div class="metric"><span>Avg Hybrid Score</span><b>{avg_score:.1f}%</b></div>
            <div class="metric"><span>Canva Detected</span><b>{canva_count}</b></div>
            <div class="metric"><span>IT Roles Indexed</span><b>{len(ROLE_DATABASE)}</b></div>
        </div>
        """
    )

    st.write("")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        with panel():
            markup(
                '<div class="panel-title">Active Hybrid Matching Stack</div>'
                '<div class="panel-sub">3-Layer evaluation pipeline running on every candidate resume.</div>'
            )
            st.markdown(
                """
                - **Layer 1 (45%):** Lexical TF-IDF Cosine Similarity for exact frameworks & tools
                - **Layer 2 (35%):** Dense Semantic / Domain Concept-Cluster Matching
                - **Layer 3 (20%):** Weighted Core vs. Supporting Skill Graph Coverage
                - **Authenticity Guard:** PDF Metadata (Canva, Overleaf/LaTeX, Word, Docs) + Hidden Text Stuffing Check
                """
            )
    with c2:
        with panel():
            markup(
                '<div class="panel-title">Recent Session Activity</div>'
                '<div class="panel-sub">Latest candidates analyzed in this session.</div>'
            )
            if not history:
                st.info("No candidates screened yet. Open **Single Screening** or **Bulk Leaderboard** from the sidebar.")
            else:
                rows = [
                    {
                        "Candidate": r.profile.name,
                        "Hybrid Score": f"{r.score:.1f}%",
                        "ATS Health": f"{r.ats_audit.health_score}/100",
                        "Source Tool": r.canva_detection.detected_tool,
                        "Best IT Fit": r.recommended_roles[0].title if r.recommended_roles else "N/A",
                    }
                    for r in reversed(history[-8:])
                ]
                st.dataframe(rows, use_container_width=True, hide_index=True)


def page_screening() -> None:
    markup(
        """
        <div class="page-head">
            <h1>Single Candidate Screening</h1>
            <p>Upload a candidate resume (PDF, DOCX, TXT, JPG, JPEG, PNG) and paste a job description
            to compute Hybrid Match Score, inspect Canva/LaTeX/Word metadata, detect hidden ATS keyword
            stuffing, and discover top-5 suitable IT roles.</p>
        </div>
        """
    )

    left, right = st.columns(2, gap="large")
    with left:
        with panel():
            markup(
                '<div class="panel-title">Candidate Resume</div>'
                '<div class="panel-sub">Upload PDF, DOCX, TXT, JPG, JPEG, or PNG.</div>'
            )
            uploaded = st.file_uploader(
                "Resume file",
                type=SUPPORTED_EXTS,
                label_visibility="collapsed",
            )
            if uploaded is not None:
                size_kb = len(uploaded.getvalue()) / 1024
                markup(
                    f'<div class="file-meta">Selected: <b>{html.escape(uploaded.name)}</b> '
                    f"({size_kb:,.1f} KB)</div>"
                )
            else:
                st.caption(f"Supported: PDF, DOCX, TXT, JPG, JPEG, PNG (max {MAX_FILE_MB} MB).")

    with right:
        with panel():
            markup(
                '<div class="panel-title">Target Job Description</div>'
                '<div class="panel-sub">Paste the role requirements, responsibilities and skills.</div>'
            )
            job_description = st.text_area(
                "Job description",
                height=170,
                label_visibility="collapsed",
                placeholder=(
                    "Example: We are hiring a Python / AI Engineer with experience in FastAPI, "
                    "machine learning, SQL, Docker, and cloud deployment..."
                ),
            )
            st.caption(f"{len(job_description.split()):,} words")

    st.write("")
    _, centre, _ = st.columns([1, 1.2, 1])
    with centre:
        analyze = st.button("Run Hybrid Screening", type="primary")

    if analyze:
        problem = validate_inputs(uploaded, job_description)
        if problem:
            st.session_state.pop(RESULT_KEY, None)
            notice("warning", *problem)
        else:
            try:
                with st.spinner("Running hybrid matching, metadata forensics, ATS audit, and IT role mapping..."):
                    res = run_screening(uploaded, job_description)
                    st.session_state[RESULT_KEY] = res
                    history = st.session_state.setdefault(HISTORY_KEY, [])
                    history.append(res)
            except ScreeningError as exc:
                st.session_state.pop(RESULT_KEY, None)
                notice("error", "Unable to analyze resume", str(exc))
            except Exception as exc:
                st.session_state.pop(RESULT_KEY, None)
                notice(
                    "error",
                    "Unexpected error",
                    "Something went wrong while processing the resume. Please try again or use a different file.",
                )
                with st.expander("Technical details"):
                    st.exception(exc)

    result = st.session_state.get(RESULT_KEY)
    if result is not None:
        render_results(result)


def page_bulk_screening() -> None:
    markup(
        """
        <div class="page-head">
            <h1>Bulk Resume Leaderboard</h1>
            <p>Upload multiple candidate resumes against a single job description to automatically rank
            candidates by Hybrid Score, ATS health, Canva/tool origin, and duplicate/plagiarism flags.</p>
        </div>
        """
    )

    left, right = st.columns(2, gap="large")
    with left:
        with panel():
            markup(
                '<div class="panel-title">Multiple Resumes</div>'
                '<div class="panel-sub">Select 2 or more resumes (PDF, DOCX, TXT, JPG, JPEG, PNG).</div>'
            )
            files = st.file_uploader(
                "Bulk resumes",
                type=SUPPORTED_EXTS,
                accept_multiple_files=True,
                label_visibility="collapsed",
            )
            if files:
                st.caption(f"{len(files)} resume(s) ready for batch ranking.")

    with right:
        with panel():
            markup(
                '<div class="panel-title">Target Job Description</div>'
                '<div class="panel-sub">Paste the job description to benchmark all candidates.</div>'
            )
            bulk_jd = st.text_area(
                "Bulk job description",
                height=170,
                label_visibility="collapsed",
                placeholder="Paste job description here...",
            )

    st.write("")
    _, centre, _ = st.columns([1, 1.2, 1])
    with centre:
        run_bulk = st.button("Rank All Candidates", type="primary")

    if run_bulk:
        if not files:
            notice("warning", "No resumes uploaded", "Upload at least one resume to run bulk screening.")
        elif len(bulk_jd.split()) < MIN_JD_WORDS:
            notice("warning", "Job description too short", f"Enter at least {MIN_JD_WORDS} words.")
        else:
            parsed_results: List[ScreeningResult] = []
            errors: List[str] = []
            with st.spinner(f"Screening {len(files)} candidate resumes..."):
                for f in files:
                    try:
                        parsed_results.append(run_screening(f, bulk_jd))
                    except Exception as exc:
                        errors.append(f"{f.name}: {exc}")

            duplicate_notes: Dict[str, str] = {}
            for i in range(len(parsed_results)):
                matches = []
                for j in range(len(parsed_results)):
                    if i == j:
                        continue
                    overlap = compute_text_overlap(parsed_results[i].resume_text, parsed_results[j].resume_text)
                    if overlap >= 75.0:
                        matches.append(f"{parsed_results[j].file_name} ({overlap:.0f}%)")
                duplicate_notes[parsed_results[i].file_name] = (
                    f"High Overlap: {', '.join(matches)}" if matches else "Unique"
                )

            ranked_rows = []
            for res in parsed_results:
                hb = res.hybrid_breakdown
                top_role = (
                    f"{res.recommended_roles[0].title} ({res.recommended_roles[0].suitability:.0f}%)"
                    if res.recommended_roles
                    else "N/A"
                )
                ranked_rows.append(
                    {
                        "Candidate": res.profile.name,
                        "File": res.file_name,
                        "Hybrid Score (%)": hb.hybrid_score,
                        "TF-IDF (%)": hb.lexical_tfidf_score,
                        "Semantic (%)": hb.semantic_score,
                        "ATS Score": res.ats_audit.health_score,
                        "Canva Status": res.canva_detection.status,
                        "Source Tool": res.canva_detection.detected_tool,
                        "Authenticity / Duplicate": (
                            "Hidden Text Flagged"
                            if res.canva_detection.hidden_text_flagged
                            else duplicate_notes.get(res.file_name, "Unique")
                        ),
                        "Top IT Role Fit": top_role,
                        "Matched JD Skills": ", ".join(res.matched) or "None",
                        "Missing JD Skills": ", ".join(res.missing) or "None",
                    }
                )

            ranked_rows.sort(key=lambda r: (r["Hybrid Score (%)"], r["ATS Score"]), reverse=True)
            for idx, r in enumerate(ranked_rows, start=1):
                r["Rank"] = idx
            st.session_state[BULK_KEY] = (ranked_rows, errors)

    if BULK_KEY in st.session_state:
        ranked_rows, errors = st.session_state[BULK_KEY]
        if errors:
            notice("warning", "Some files could not be processed", " | ".join(errors))
        if ranked_rows:
            cols_order = [
                "Rank", "Candidate", "Hybrid Score (%)", "TF-IDF (%)", "Semantic (%)",
                "ATS Score", "Canva Status", "Source Tool", "Authenticity / Duplicate",
                "Top IT Role Fit", "Matched JD Skills", "Missing JD Skills", "File",
            ]
            ordered = [{k: row[k] for k in cols_order} for row in ranked_rows]
            st.dataframe(ordered, use_container_width=True, hide_index=True)

            csv_buf = io.StringIO()
            writer = csv.DictWriter(csv_buf, fieldnames=cols_order)
            writer.writeheader()
            writer.writerows(ordered)
            st.download_button(
                label="Export Ranked Leaderboard (.csv)",
                data=csv_buf.getvalue().encode("utf-8"),
                file_name="ResumeIQ_Hybrid_Bulk_Leaderboard.csv",
                mime="text/csv",
            )


def page_role_explorer() -> None:
    markup(
        f"""
        <div class="page-head">
            <h1>IT Role & Skill Catalog</h1>
            <p>Explore all {len(ROLE_DATABASE)} supported IT & Software career paths and the weighted
            core and supporting skills used by the recommendation engine.</p>
        </div>
        """
    )

    domains = ["All Domains"] + sorted({str(spec["domain"]) for spec in ROLE_DATABASE.values()})
    c1, c2 = st.columns([1, 2], gap="medium")
    with c1:
        selected_domain = st.selectbox("Filter by IT Domain", domains)
    with c2:
        search_q = st.text_input("Search role or skill", placeholder="e.g., Kubernetes, React, PyTorch, Security...")

    for role_title, spec in ROLE_DATABASE.items():
        domain = str(spec["domain"])
        if selected_domain != "All Domains" and domain != selected_domain:
            continue
        core_skills: List[str] = spec["core"]  # type: ignore[assignment]
        supp_skills: List[str] = spec["supporting"]  # type: ignore[assignment]
        if search_q.strip():
            q = search_q.strip().lower()
            haystack = f"{role_title} {domain} {' '.join(core_skills)} {' '.join(supp_skills)}".lower()
            if q not in haystack:
                continue

        core_html = "".join(f'<span class="chip matched">{html.escape(s)}</span>' for s in core_skills)
        supp_html = "".join(f'<span class="chip learn">{html.escape(s)}</span>' for s in supp_skills)
        markup(
            f"""
            <div class="role-card">
                <div class="role-top">
                    <div>
                        <span class="role-title">{html.escape(role_title)}</span>
                        <span class="role-domain">{html.escape(domain)}</span>
                    </div>
                </div>
                <div class="role-desc">{html.escape(str(spec['summary']))}</div>
                <div class="role-grid" style="grid-template-columns: 1fr 1fr;">
                    <div>
                        <div class="role-col-label">Core Skills (2x Weight)</div>
                        <div class="chips">{core_html}</div>
                    </div>
                    <div>
                        <div class="role-col-label">Supporting Skills (1x Weight)</div>
                        <div class="chips">{supp_html}</div>
                    </div>
                </div>
            </div>
            """
        )


def page_methodology() -> None:
    steps = [
        (
            "Stage 1: Multi-Format Ingestion & Layout-Aware Profile Extraction",
            "Extracts text and metadata from PDF, DOCX, TXT, and OCR-supported image resumes (JPG/JPEG/PNG). Uses font-size and top-of-page bounding-box ranking to accurately extract candidate names from multi-column Canva templates alongside cropped circular portraits.",
        ),
        (
            "Stage 2: Hybrid 3-Layer Matching Engine",
            "Combines Lexical TF-IDF Cosine Similarity (45%), Dense Semantic / Domain Concept-Cluster Similarity (35%), and Weighted JD Skill Coverage (20%) so candidates are evaluated on both exact tools and conceptual domain relevance.",
        ),
        (
            "Stage 3: Authoring Tool & Anti-Spoofing Forensics",
            "Inspects PDF Creator/Producer metadata, XMP streams, and vector clip paths to identify Canva, Overleaf/LaTeX, Microsoft Word, or Google Docs, while scanning text spans for hidden white-text or microscopic keyword stuffing.",
        ),
        (
            "Stage 4: 22-Role IT Career Recommender & Batch Plagiarism Check",
            "Maps extracted technical skills against 22 IT & Software roles to recommend top-5 career fits with learning roadmaps, generates tailored interview questions, and flags duplicate resumes in bulk uploads.",
        ),
    ]
    rows = "".join(
        f'<div class="step"><div class="step-n">{i}</div><div>'
        f'<div class="step-title">{title}</div><div class="step-body">{body}</div></div></div>'
        for i, (title, body) in enumerate(steps, start=1)
    )
    markup(
        """
        <div class="page-head">
            <h1>Hybrid Architecture & Methodology</h1>
            <p>Technical breakdown of the ResumeIQ multi-stage screening and intelligence pipeline.</p>
        </div>
        """
    )
    with panel():
        markup(rows)


# ----------------------------------------------------------------------------
# Sidebar Router & Entrypoint
# ----------------------------------------------------------------------------
def main() -> None:
    with st.sidebar:
        markup(
            f"""
            <div class="sb-brand">
                <div class="sb-mark">RQ</div>
                <div>
                    <div class="sb-title">{APP_NAME}</div>
                    <div class="sb-sub">{APP_TAGLINE}</div>
                </div>
            </div>
            """
        )
        page = st.radio(
            "Navigation",
            [
                "Dashboard Overview",
                "Single Screening",
                "Bulk Leaderboard",
                "IT Role & Skill Catalog",
                "Hybrid Architecture",
            ],
            label_visibility="collapsed",
        )
        st.markdown("---")
        st.caption(f"Indexed IT Roles: **{len(ROLE_DATABASE)}**")
        st.caption("Formats: **PDF, DOCX, TXT, JPG, PNG**")
        st.caption("Theme: **Lavender Dark Pro**")

    if page == "Dashboard Overview":
        page_dashboard()
    elif page == "Single Screening":
        page_screening()
    elif page == "Bulk Leaderboard":
        page_bulk_screening()
    elif page == "IT Role & Skill Catalog":
        page_role_explorer()
    else:
        page_methodology()

    markup(f'<div class="app-footer">{APP_NAME} · {APP_TAGLINE} · Lavender Dark Pro</div>')


main()