from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, List, Set, Tuple


@dataclass
class HybridScoreBreakdown:
    hybrid_score: float
    lexical_tfidf_score: float
    semantic_score: float
    skill_coverage_score: float
    semantic_engine: str


@dataclass
class ATSAuditResult:
    health_score: int
    sections_found: List[str] = field(default_factory=list)
    sections_missing: List[str] = field(default_factory=list)
    action_verbs_count: int = 0
    quantified_metrics_count: int = 0
    experience_years: str = "Not specified"
    education_summary: str = "Not detected"
    github_url: str = ""
    tips: List[str] = field(default_factory=list)


CONCEPT_CLUSTERS: Dict[str, Set[str]] = {
    "backend_api": {
        "api", "apis", "rest", "restful", "endpoint", "endpoints", "backend",
        "server", "microservice", "microservices", "fastapi", "flask", "django",
        "spring", "node", "express",
    },
    "ml_ai": {
        "ml", "ai", "machine", "learning", "deep", "neural", "model", "models",
        "training", "inference", "pytorch", "tensorflow", "scikit", "nlp", "llm",
        "transformer", "vision", "prediction",
    },
    "data_analytics": {
        "data", "sql", "database", "analytics", "analysis", "dashboard",
        "visualization", "tableau", "powerbi", "pandas", "numpy", "etl",
        "warehouse", "pipeline", "statistics", "metrics",
    },
    "frontend_web": {
        "frontend", "ui", "ux", "web", "html", "css", "javascript", "typescript",
        "react", "next", "vue", "responsive", "component", "browser",
    },
    "cloud_devops": {
        "cloud", "aws", "azure", "gcp", "docker", "kubernetes", "container",
        "ci", "cd", "deployment", "linux", "terraform", "jenkins",
        "infrastructure", "scalability",
    },
    "testing_qa": {
        "test", "testing", "qa", "quality", "automation", "selenium", "pytest",
        "junit", "unit", "integration", "bug", "debugging",
    },
    "security": {
        "security", "cybersecurity", "encryption", "authentication", "authorization",
        "oauth", "jwt", "firewall", "vulnerability", "network", "tcp",
    },
    "software_core": {
        "software", "algorithm", "algorithms", "structure", "structures", "oop",
        "object", "oriented", "git", "agile", "scrum", "architecture", "system",
    },
}


def compute_semantic_similarity(resume_text: str, job_description: str) -> Tuple[float, str]:
    """Compute Domain Concept-Cluster Cosine Similarity (0-100%) safely without heavy model downloads."""
    tokens_r = re.findall(r"[a-z0-9]+", (resume_text or "").lower())
    tokens_j = re.findall(r"[a-z0-9]+", (job_description or "").lower())
    if not tokens_r or not tokens_j:
        return 0.0, "Domain Concept-Cluster Engine"

    vec_r: Counter = Counter()
    vec_j: Counter = Counter()

    for tok in tokens_r:
        vec_r[f"tok:{tok}"] += 1.0
        for cname, cwords in CONCEPT_CLUSTERS.items():
            if tok in cwords:
                vec_r[f"concept:{cname}"] += 2.5

    for tok in tokens_j:
        vec_j[f"tok:{tok}"] += 1.0
        for cname, cwords in CONCEPT_CLUSTERS.items():
            if tok in cwords:
                vec_j[f"concept:{cname}"] += 2.5

    common = set(vec_r.keys()) & set(vec_j.keys())
    dot = sum(vec_r[k] * vec_j[k] for k in common)
    norm_r = math.sqrt(sum(v * v for v in vec_r.values()))
    norm_j = math.sqrt(sum(v * v for v in vec_j.values()))
    if norm_r == 0.0 or norm_j == 0.0:
        return 0.0, "Domain Concept-Cluster Engine"

    sim = (dot / (norm_r * norm_j)) * 100.0
    return round(max(0.0, min(100.0, sim)), 1), "Domain Concept-Cluster Engine"


def compute_hybrid_score(
    lexical_tfidf: float,
    resume_text: str,
    job_description: str,
    matched_count: int,
    missing_count: int,
) -> HybridScoreBreakdown:
    semantic_score, engine_name = compute_semantic_similarity(resume_text, job_description)
    total_skills = matched_count + missing_count
    skill_cov = (matched_count / total_skills * 100.0) if total_skills > 0 else semantic_score

    hybrid = (0.45 * float(lexical_tfidf)) + (0.35 * semantic_score) + (0.20 * skill_cov)
    return HybridScoreBreakdown(
        hybrid_score=round(max(0.0, min(100.0, hybrid)), 1),
        lexical_tfidf_score=round(float(lexical_tfidf), 1),
        semantic_score=round(semantic_score, 1),
        skill_coverage_score=round(skill_cov, 1),
        semantic_engine=engine_name,
    )


SECTION_PATTERNS: Dict[str, List[str]] = {
    "Summary / Objective": [r"\bsummary\b", r"\bobjective\b", r"\babout me\b", r"\bprofile\b"],
    "Skills": [r"\bskills\b", r"\btechnical skills\b", r"\btechnologies\b", r"\bcore competencies\b"],
    "Experience / Internships": [r"\bexperience\b", r"\bwork experience\b", r"\binternship\b", r"\bemployment\b"],
    "Projects": [r"\bprojects\b", r"\bpersonal projects\b", r"\bacademic projects\b"],
    "Education": [r"\beducation\b", r"\bacademic\b", r"\bqualification\b", r"\buniversity\b", r"\bcollege\b"],
    "Certifications / Achievements": [r"\bcertifications?\b", r"\bachievements?\b", r"\bawards?\b", r"\bhonors?\b"],
}

ACTION_VERBS = {
    "developed", "built", "designed", "implemented", "engineered", "created", "deployed",
    "optimized", "improved", "reduced", "increased", "automated", "led", "managed",
    "architected", "integrated", "analyzed", "trained", "evaluated", "collaborated",
    "delivered", "launched", "streamlined", "resolved", "tested", "maintained",
}

DEGREE_RE = re.compile(
    r"(B\.?\s?Tech|B\.?\s?E\.?|B\.?\s?Sc|M\.?\s?Tech|M\.?\s?Sc|MCA|BCA|MBA|Ph\.?\s?D|Bachelor(?:'s)?|Master(?:'s)?)",
    re.IGNORECASE,
)
EXP_RE = re.compile(r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s*(?:of)?\s*(?:experience)?", re.IGNORECASE)
GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_\-]+", re.IGNORECASE)


def audit_resume_ats(resume_text: str, has_email: bool, has_phone: bool) -> ATSAuditResult:
    safe_text = resume_text or ""
    text_lower = safe_text.lower()
    words = safe_text.split()
    word_count = len(words)

    sections_found: List[str] = []
    sections_missing: List[str] = []
    for sec_name, patterns in SECTION_PATTERNS.items():
        if any(re.search(pat, text_lower) for pat in patterns):
            sections_found.append(sec_name)
        else:
            sections_missing.append(sec_name)

    action_verbs_count = sum(1 for w in re.findall(r"[a-z]+", text_lower) if w in ACTION_VERBS)
    quantified_metrics = re.findall(
        r"\b\d+(?:\.\d+)?\s*(?:%|x|ms|s|kb|mb|gb|lakhs?|crores?|users?|clients?|requests?)\b",
        text_lower,
    )
    quantified_metrics_count = len(quantified_metrics)

    exp_match = EXP_RE.search(safe_text)
    experience_years = f"{exp_match.group(1)}+ years" if exp_match else "Fresher / Not explicitly stated"

    degrees = list(dict.fromkeys(m.group(0).strip() for m in DEGREE_RE.finditer(safe_text)))
    education_summary = ", ".join(degrees[:3]) if degrees else "Not explicitly detected"

    gh_match = GITHUB_RE.search(safe_text)
    github_url = gh_match.group(0) if gh_match else ""

    score = 0
    score += int((len(sections_found) / len(SECTION_PATTERNS)) * 40)
    score += 15 if (has_email and has_phone) else (8 if (has_email or has_phone) else 0)
    score += min(action_verbs_count * 2, 20)
    score += min(quantified_metrics_count * 4, 15)
    if 180 <= word_count <= 950:
        score += 10
    elif word_count >= 100:
        score += 5

    tips: List[str] = []
    if sections_missing:
        tips.append(f"Add missing standard sections: {', '.join(sections_missing[:3])}.")
    if action_verbs_count < 6:
        tips.append("Use stronger action verbs (e.g., Developed, Optimized, Deployed, Engineered).")
    if quantified_metrics_count < 2:
        tips.append("Include measurable impact numbers (e.g., 'Improved accuracy by 18%', 'Reduced latency by 120ms').")
    if not github_url:
        tips.append("Include a clickable GitHub or portfolio link to showcase technical projects.")
    if word_count < 180:
        tips.append("Resume content is brief; expand project descriptions and technical stack details.")
    elif word_count > 1000:
        tips.append("Consider tightening verbose bullet points to keep the resume concise (1-2 pages).")
    if not tips:
        tips.append("Strong ATS structure with clear sections, action verbs, and measurable results.")

    return ATSAuditResult(
        health_score=min(score, 100),
        sections_found=sections_found,
        sections_missing=sections_missing,
        action_verbs_count=action_verbs_count,
        quantified_metrics_count=quantified_metrics_count,
        experience_years=experience_years,
        education_summary=education_summary,
        github_url=github_url,
        tips=tips,
    )


def generate_interview_questions(
    matched_skills: List[str],
    missing_skills: List[str],
    top_role: str,
) -> List[Dict[str, str]]:
    questions: List[Dict[str, str]] = []

    for skill in matched_skills[:3]:
        questions.append(
            {
                "category": f"Technical Verification ({skill})",
                "question": f"Walk through a real project where you used {skill}. What architectural trade-offs or debugging challenges did you face?",
            }
        )

    for skill in missing_skills[:3]:
        questions.append(
            {
                "category": f"Skill Gap & Ramp-Up ({skill})",
                "question": f"This role requires {skill}, which wasn't prominent on your resume. How would you approach building or deploying a production feature with {skill}?",
            }
        )

    questions.append(
        {
            "category": f"Role Fit ({top_role})",
            "question": f"For a {top_role} position, how do you balance code quality, testing, and delivery speed when working under tight deadlines?",
        }
    )

    return questions[:6]


def compute_text_overlap(text_a: str, text_b: str) -> float:
    words_a = re.findall(r"[a-z0-9]+", (text_a or "").lower())
    words_b = re.findall(r"[a-z0-9]+", (text_b or "").lower())
    if len(words_a) < 20 or len(words_b) < 20:
        return 0.0
    shingles_a: Set[str] = {" ".join(words_a[i : i + 4]) for i in range(len(words_a) - 3)}
    shingles_b: Set[str] = {" ".join(words_b[i : i + 4]) for i in range(len(words_b) - 3)}
    if not shingles_a or not shingles_b:
        return 0.0
    inter = len(shingles_a & shingles_b)
    union = len(shingles_a | shingles_b)
    return round((inter / union) * 100, 1) if union else 0.0