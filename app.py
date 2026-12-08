from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from analyzer import analyze_resume, extract_text_from_bytes, scan_and_redact_pii

app = FastAPI(
    title="Datashadow CareerGuard (CareerShield) API",
    description="Zero-retention, local-first private resume analysis and PII redaction backend.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

FRONTEND_INDEX = Path(__file__).resolve().parent.parent / "frontend" / "index.html"


class TextAnalyzeRequest(BaseModel):
    resume_text: str
    job_description: str = ""


@app.get("/api/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "app": "Datashadow CareerGuard (CareerShield)",
        "privacy": "zero-retention-in-memory",
    }


@app.post("/api/analyze")
async def analyze_endpoint(
    resume_text: Optional[str] = Form(default=None),
    job_description: str = Form(default=""),
    file: Optional[UploadFile] = File(default=None),
) -> JSONResponse:
    extracted_text = (resume_text or "").strip()

    if file is not None:
        raw = await file.read()
        if not raw:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")
        if len(raw) > 5 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="File exceeds 5 MB limit.")
        extracted_text = extract_text_from_bytes(file.filename or "resume.txt", raw)

    if len(extracted_text) < 40:
        raise HTTPException(
            status_code=400,
            detail="Please provide at least 40 characters of resume text or upload a readable PDF/DOCX/TXT file.",
        )

    result = analyze_resume(extracted_text, job_description)
    result["extracted_text"] = extracted_text
    return JSONResponse(content=result)


@app.post("/api/analyze-json")
def analyze_json_endpoint(payload: TextAnalyzeRequest) -> JSONResponse:
    if len(payload.resume_text.strip()) < 40:
        raise HTTPException(status_code=400, detail="Resume text must be at least 40 characters.")
    result = analyze_resume(payload.resume_text, payload.job_description)
    result["extracted_text"] = payload.resume_text.strip()
    return JSONResponse(content=result)


@app.post("/api/redact")
def redact_endpoint(payload: TextAnalyzeRequest) -> JSONResponse:
    findings, redacted = scan_and_redact_pii(payload.resume_text)
    return JSONResponse(content={"findings": findings, "redacted_text": redacted})


@app.get("/")
def serve_frontend() -> FileResponse:
    if not FRONTEND_INDEX.exists():
        raise HTTPException(status_code=404, detail="Frontend index.html not found.")
    return FileResponse(FRONTEND_INDEX)
