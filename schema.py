"""Data models. The LLM is forced to answer in this exact shape."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Severity = Literal["critical", "high", "medium", "low", "info"]
Category = Literal[
    "bug", "security", "performance", "readability",
    "maintainability", "testing", "style",
]

SEVERITY_ORDER = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}


class Issue(BaseModel):
    line_start: Optional[int] = Field(None, description="First line affected (1-based)")
    line_end: Optional[int] = Field(None, description="Last line affected")
    severity: Severity
    category: Category
    title: str = Field(description="Short headline, under 80 characters")
    explanation: str = Field(description="Why this is a problem, in plain language")
    suggestion: str = Field(description="How to fix it. Include a short code snippet if useful")


class FileReview(BaseModel):
    summary: str = Field(description="2-3 sentence overall assessment")
    score: int = Field(ge=1, le=10, description="Overall quality, 10 is best")
    issues: list[Issue] = Field(default_factory=list)


class ReviewResult(BaseModel):
    """A review tied to a file (or to a diff)."""
    target: str
    review: FileReview

    def worst_severity(self) -> int:
        if not self.review.issues:
            return -1
        return max(SEVERITY_ORDER[i.severity] for i in self.review.issues)
