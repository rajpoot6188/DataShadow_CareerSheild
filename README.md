# Datashadow CareerGuard (CareerShield)

A privacy-first, zero-retention Private Resume Analyzer built with a **FastAPI** backend (PDF, DOCX, TXT, and Markdown parsing) and a responsive **HTML/Tailwind/Chart.js** frontend.

## Features
- **Zero-Retention Processing**: All resume parsing, ATS scoring, keyword gap analysis, and PII redaction happen strictly in memory—nothing is saved to disk or sent to third-party APIs.
- **5-Pillar ATS & Readiness Score**: Evaluates Keyword Match, Impact & Quantification, Structure & ATS Compatibility, Readability, and Privacy Hygiene.
- **CareerShield PII & Bias Redaction**: Detects emails, phone numbers, addresses, profile URLs, and age-bias indicators with a 1-click anonymized preview.
- **Dual-Mode Frontend**: Automatically uses the local FastAPI `/api/analyze` endpoint when served by `uvicorn`, or runs the built-in client-side analyzer when opened standalone.

## Quick Start (Local)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app:app --reload --port 8000
```

Open `http://127.0.0.1:8000` in your browser.
