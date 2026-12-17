"""REST API. Start with:  code-reviewer-api   (docs at http://localhost:8000/docs)"""
from __future__ import annotations

import os
from functools import lru_cache

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from .llm import ReviewBackend, make_backend
from .reviewer import MAX_FILE_BYTES, CodeReviewer
from .schema import SEVERITY_ORDER, ReviewResult

app = FastAPI(title="Code Reviewer API", version="0.1.0")


class CodeRequest(BaseModel):
    code: str = Field(min_length=1, description="The source code to review")
    filename: str = Field("snippet.py", description="Used to tell the model the language")
    focus: str | None = Field(None, description='e.g. "security" or "performance"')
    min_severity: str = Field("info", description="Hide issues below this level")


class DiffRequest(BaseModel):
    diff: str = Field(min_length=1, description="Output of `git diff`")
    focus: str | None = None
    min_severity: str = "info"


@lru_cache
def get_backend() -> ReviewBackend:
    return make_backend()


def check_key(x_api_key: str | None = Header(default=None)) -> None:
    """If SERVICE_API_KEY is set, callers must send it in the X-API-Key header."""
    expected = os.getenv("SERVICE_API_KEY")
    if expected and x_api_key != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")


def _filter(result: ReviewResult, min_severity: str) -> ReviewResult:
    if min_severity not in SEVERITY_ORDER:
        raise HTTPException(status_code=422, detail=f"min_severity must be one of {list(SEVERITY_ORDER)}")
    floor = SEVERITY_ORDER[min_severity]
    result.review.issues = sorted(
        (i for i in result.review.issues if SEVERITY_ORDER[i.severity] >= floor),
        key=lambda i: -SEVERITY_ORDER[i.severity],
    )
    return result


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/review", response_model=ReviewResult, dependencies=[Depends(check_key)])
def review_code(req: CodeRequest, backend: ReviewBackend = Depends(get_backend)):
    if len(req.code.encode()) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="Code is too large")
    result = CodeReviewer(backend, focus=req.focus).review_code(req.filename, req.code)
    return _filter(result, req.min_severity)


@app.post("/review/diff", response_model=ReviewResult, dependencies=[Depends(check_key)])
def review_diff(req: DiffRequest, backend: ReviewBackend = Depends(get_backend)):
    if len(req.diff.encode()) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="Diff is too large")
    result = CodeReviewer(backend, focus=req.focus).review_diff(req.diff)
    return _filter(result, req.min_severity)


def run() -> None:
    import uvicorn
    uvicorn.run("code_reviewer.api:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
