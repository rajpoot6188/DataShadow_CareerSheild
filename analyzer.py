from __future__ import annotations

import io
import re
from dataclasses import dataclass
from typing import Any

from docx import Document
from pypdf import PdfReader

STRONG_ACTION_VERBS = {
    "accelerated", "achieved", "architected", "automated", "built", "championed",
    "consolidated", "created", "decreased", "delivered", "designed", "developed",
    "directed", "drove", "eliminated", "engineered", "established", "exceeded",
    "executed", "expanded", "generated", "implemented", "improved", "increased",
    "initiated", "launched", "led", "mentored", "migrated", "modernized",
    "negotiated", "optimized", "orchestrated", "overhauled", "pioneered",
    "reduced", "redesigned", "refactored", "resolved", "scaled", "shipped",
    "simplified", "spearheaded", "standardized", "streamlined", "transformed",
}

WEAK_PHRASES = [
    "responsible for", "duties included", "helped with", "assisted in",
    "worked on", "tasked with", "participated in", "involved in",
    "hardworking", "team player", "self-starter", "go-getter", "synergy",
    "detail-oriented", "results-driven", "thought leader",
]

SECTION_PATTERNS = {
    "summary": r"\b(summary|profile|objective|about me)\b",
    "experience": r"\b(experience|employment|work history|career history)\b",
    "education": r"\b(education|academic|degree|university|college)\b",
    "skills": r"\b(skills|technologies|technical skills|competencies|tools|stack)\b",
    "projects": r"\b(projects|portfolio|key initiatives)\b",
}

COMMON_SKILLS = [
    "python", "javascript", "typescript", "react", "node.js", "fastapi", "django",
    "flask", "sql", "postgresql", "mysql", "mongodb", "redis", "docker",
    "kubernetes", "aws", "gcp", "azure", "terraform", "ci/cd", "git", "graphql",
    "rest api", "microservices", "machine learning", "pandas", "numpy", "tableau",
    "power bi", "excel", "figma", "product strategy", "agile", "scrum", "jira",
    "a/b testing", "user research", "wireframing", "data analysis", "etl",
    "linux", "java", "c++", "go", "rust", "tailwind", "next.js", "html", "css",
]

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "your", "will", "have",
    "are", "was", "were", "been", "being", "into", "about", "using", "across",
    "within", "through", "over", "under", "more", "than", "such", "their", "them",
    "they", "what", "when", "where", "which", "while", "who", "whom", "work",
    "team", "teams", "role", "ability", "strong", "experience", "years", "year",
    "including", "required", "preferred", "plus", "must", "should", "can", "may",
    "all", "any", "both", "each", "few", "other", "some", "very", "just", "also",
    "well", "make", "made", "high", "level", "new", "good", "best", "help",
}

PII_PATTERNS = {
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "phone": re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}\b"),
    "linkedin": re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+/?", re.I),
    "github": re.compile(r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_-]+/?", re.I),
    "url": re.compile(r"https?://[^\s)>\]\"']+"),
    "address_hint": re.compile(r"\b\d{1,5}\s+[A-Za-z0-9.\s]{2,30}\s+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr)\b", re.I),
    "age_bias_year": re.compile(r"\b(?:19[6-9]\d|200[0-5])\b"),
}


def extract_text_from_bytes(filename: str, content: bytes) -> str:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()
    if lower.endswith(".docx"):
        doc = Document(io.BytesIO(content))
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(c.text.strip() for c in row.cells if c.text.strip())
                if row_text:
                    parts.append(row_text)
        return "\n".join(parts).strip()
    return content.decode("utf-8", errors="replace").strip()


def scan_and_redact_pii(text: str) -> tuple[dict[str, list[str]], str]:
    findings: dict[str, list[str]] = {}
    redacted = text

    replacements = [
        ("email", "[EMAIL REDACTED]"),
        ("phone", "[PHONE REDACTED]"),
        ("linkedin", "[LINKEDIN REDACTED]"),
        ("github", "[GITHUB REDACTED]"),
        ("address_hint", "[ADDRESS REDACTED]"),
    ]
    for key, token in replacements:
        matches = list(dict.fromkeys(PII_PATTERNS[key].findall(text)))
        if matches:
            findings[key] = matches
            redacted = PII_PATTERNS[key].sub(token, redacted)

    years = list(dict.fromkeys(PII_PATTERNS["age_bias_year"].findall(text)))
    if years:
        findings["graduation_or_early_years"] = years

    return findings, redacted


def extract_keywords(text: str) -> list[str]:
    lower = text.lower()
    found_skills = [skill for skill in COMMON_SKILLS if re.search(rf"(?<!\w){re.escape(skill)}(?!\w)", lower)]

    tokens = re.findall(r"\b[a-z][a-z0-9+#.-]{2,}\b", lower)
    freq: dict[str, int] = {}
    for tok in tokens:
        if tok in STOPWORDS or tok.isdigit():
            continue
        freq[tok] = freq.get(tok, 0) + 1

    top_tokens = [k for k, _ in sorted(freq.items(), key=lambda item: item[1], reverse=True)[:18]]
    combined = list(dict.fromkeys(found_skills + top_tokens))
    return combined[:25]


def analyze_bullets(lines: list[str]) -> dict[str, Any]:
    bullets = [
        re.sub(r"^[•\-*▪◦–—]+\s*", "", line.strip())
        for line in lines
        if re.match(r"^\s*(?:[•\-*▪◦–—]|\d+\.)\s+", line) and len(line.strip()) > 12
    ]
    if not bullets:
        bullets = [
            line.strip()
            for line in lines
            if 35 <= len(line.strip()) <= 240 and not line.strip().isupper()
        ][:12]

    quantified = []
    strong_verb_count = 0
    weak_bullets = []
    metric_re = re.compile(r"(\d+%|\$\d+|\d+\+|\b\d+(?:\.\d+)?x\b|\b\d{2,}\b)")

    for b in bullets:
        first_word = re.sub(r"[^a-z]", "", b.lower().split()[0]) if b.split() else ""
        has_strong = first_word in STRONG_ACTION_VERBS
        if has_strong:
            strong_verb_count += 1
        has_metric = bool(metric_re.search(b))
        if has_metric:
            quantified.append(b)
        lower_b = b.lower()
        matched_weak = [p for p in WEAK_PHRASES if p in lower_b]
        if matched_weak or (not has_metric and not has_strong):
            suggestion = (
                "Start with a strong action verb (e.g., Built, Reduced, Led) and add a measurable outcome (%, $, time saved)."
                if not matched_weak
                else f"Replace passive phrase '{matched_weak[0]}' with a direct action verb and quantify the result."
            )
            weak_bullets.append({
                "original": b,
                "issue": matched_weak[0] if matched_weak else "Missing metric or strong lead verb",
                "suggestion": suggestion,
            })

    total = len(bullets)
    return {
        "total_bullets": total,
        "quantified_count": len(quantified),
        "strong_verb_count": strong_verb_count,
        "weak_bullets": weak_bullets[:6],
    }


def analyze_resume(resume_text: str, job_description: str = "") -> dict[str, Any]:
    clean_text = resume_text.strip()
    lines = [ln for ln in clean_text.splitlines() if ln.strip()]
    words = re.findall(r"\b\w+\b", clean_text)
    word_count = len(words)

    lower_text = clean_text.lower()
    sections_found = {
        name: bool(re.search(pattern, lower_text))
        for name, pattern in SECTION_PATTERNS.items()
    }
    section_score = round((sum(sections_found.values()) / len(sections_found)) * 100)

    bullet_stats = analyze_bullets(lines)
    total_b = max(bullet_stats["total_bullets"], 1)
    quant_ratio = bullet_stats["quantified_count"] / total_b
    verb_ratio = bullet_stats["strong_verb_count"] / total_b
    impact_score = min(100, round(quant_ratio * 55 + verb_ratio * 45))

    # Keyword & JD match
    resume_skills = [s for s in COMMON_SKILLS if re.search(rf"(?<!\w){re.escape(s)}(?!\w)", lower_text)]
    matched_keywords: list[str] = []
    missing_keywords: list[str] = []

    if job_description.strip():
        jd_keywords = extract_keywords(job_description)
        for kw in jd_keywords:
            if re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", lower_text):
                matched_keywords.append(kw)
            else:
                missing_keywords.append(kw)
        denom = max(len(jd_keywords), 1)
        keyword_score = min(100, round((len(matched_keywords) / denom) * 100))
    else:
        matched_keywords = resume_skills[:12]
        keyword_score = min(100, 45 + len(resume_skills) * 6)

    # Readability & Length
    ideal_length = 300 <= word_count <= 950
    length_score = 92 if ideal_length else (68 if 180 <= word_count <= 1250 else 45)
    weak_phrase_hits = [p for p in WEAK_PHRASES if p in lower_text]
    readability_score = max(35, min(100, length_score - len(weak_phrase_hits) * 6))

    # Privacy & Bias Audit
    pii_findings, redacted_text = scan_and_redact_pii(clean_text)
    pii_count = sum(len(v) for v in pii_findings.values())
    privacy_score = max(40, 100 - min(50, pii_count * 10))

    overall_score = round(
        keyword_score * 0.30
        + impact_score * 0.25
        + section_score * 0.20
        + readability_score * 0.15
        + privacy_score * 0.10
    )

    quick_wins = []
    if missing_keywords:
        quick_wins.append(f"Incorporate missing target keywords naturally: {', '.join(missing_keywords[:5])}.")
    if bullet_stats["quantified_count"] < max(2, bullet_stats["total_bullets"] // 2):
        quick_wins.append("Add concrete metrics (%, $, latency, user counts) to at least half of your experience bullets.")
    missing_sections = [k.title() for k, present in sections_found.items() if not present]
    if missing_sections:
        quick_wins.append(f"Add or clearly label missing sections: {', '.join(missing_sections)}.")
    if weak_phrase_hits:
        quick_wins.append(f"Remove cliché/passive phrasing such as '{weak_phrase_hits[0]}'.")
    if not quick_wins:
        quick_wins.append("Strong baseline! Tailor your top 3 summary lines specifically to the target role.")

    return {
        "privacy_mode": "in-memory-zero-retention",
        "overall_score": overall_score,
        "pillar_scores": {
            "keyword_match": keyword_score,
            "impact_metrics": impact_score,
            "structure_ats": section_score,
            "readability": readability_score,
            "privacy_hygiene": privacy_score,
        },
        "stats": {
            "word_count": word_count,
            "estimated_read_minutes": max(1, round(word_count / 200)),
            "total_bullets": bullet_stats["total_bullets"],
            "quantified_bullets": bullet_stats["quantified_count"],
            "strong_verb_bullets": bullet_stats["strong_verb_count"],
        },
        "sections": sections_found,
        "keywords": {
            "matched": matched_keywords,
            "missing": missing_keywords,
            "detected_skills": resume_skills,
        },
        "bullet_coach": bullet_stats["weak_bullets"],
        "pii_audit": {
            "items": pii_findings,
            "total_detected": pii_count,
            "redacted_preview": redacted_text,
        },
        "quick_wins": quick_wins,
    }
