"""Thin wrapper around the Anthropic API using forced tool use for structured output."""
from __future__ import annotations

import json
import os
import re
import time
from typing import Protocol

from .schema import FileReview

DEFAULT_MODEL = "claude-sonnet-5-5"
TOOL_NAME = "submit_review"


class ReviewBackend(Protocol):
    def review(self, system: str, user: str) -> FileReview: ...


class AnthropicBackend:
    def __init__(self, model: str | None = None, max_tokens: int = 4096):
        import anthropic  # imported here so tests do not need an API key

        self.client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
        self.model = model or os.getenv("CODE_REVIEWER_MODEL", DEFAULT_MODEL)
        self.max_tokens = max_tokens

    def review(self, system: str, user: str) -> FileReview:
        tool = {
            "name": TOOL_NAME,
            "description": "Submit the finished code review.",
            "input_schema": FileReview.model_json_schema(),
        }
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            tools=[tool],
            tool_choice={"type": "tool", "name": TOOL_NAME},
            messages=[{"role": "user", "content": user}],
        )
        for block in resp.content:
            if block.type == "tool_use" and block.name == TOOL_NAME:
                return FileReview.model_validate(block.input)
        raise RuntimeError("Model did not return a review")


GEMINI_DEFAULT_MODEL = "gemini-3.8-flash"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

JSON_INSTRUCTIONS = """

Reply with ONLY one JSON object, no markdown fences, in exactly this shape:
{
  "summary": "2-3 sentence overall assessment",
  "score": 7,
  "issues": [
    {
      "line_start": 12,
      "line_end": 14,
      "severity": "critical | high | medium | low | info",
      "category": "bug | security | performance | readability | maintainability | testing | style",
      "title": "short headline",
      "explanation": "why it is a problem",
      "suggestion": "how to fix it"
    }
  ]
}
score is an integer from 1 to 10. If there are no problems, use an empty issues list."""


def _parse_json(text: str) -> FileReview:
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    return FileReview.model_validate(json.loads(text))


class GeminiBackend:
    """Free-tier friendly backend using the Gemini REST API."""

    def __init__(self, model: str | None = None, retries: int = 4):
        self.key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not self.key:
            raise SystemExit("Set GEMINI_API_KEY first (free key: aistudio.google.com)")
        self.model = model or os.getenv("GEMINI_MODEL", GEMINI_DEFAULT_MODEL)
        self.retries = retries

    def _call(self, system: str, user: str) -> str:
        import httpx

        body = {
            "systemInstruction": {"parts": [{"text": system + JSON_INSTRUCTIONS}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
        }
        url = GEMINI_URL.format(model=self.model)
        for attempt in range(self.retries):
            r = httpx.post(url, json=body, headers={"x-goog-api-key": self.key}, timeout=120)
            if r.status_code in (429, 500, 503) and attempt < self.retries - 1:
                time.sleep(2 ** (attempt + 1))  # free tier is rate limited: wait and retry
                continue
            if r.status_code == 404:
                raise RuntimeError(
                    f"Model '{self.model}' not found. Set GEMINI_MODEL to a model shown in "
                    "Google AI Studio (for example gemini-3.8-flash).")
            if r.status_code in (400, 403) and "API key" in r.text:
                raise RuntimeError("Gemini rejected the API key. Check GEMINI_API_KEY.")
            r.raise_for_status()
            data = r.json()
            try:
                return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
            except (KeyError, IndexError):
                raise RuntimeError(f"Gemini returned no answer: {str(data)[:300]}")
        raise RuntimeError("Gemini is busy or rate limited. Wait a minute and try again.")

    def review(self, system: str, user: str) -> FileReview:
        last_err: Exception | None = None
        for _ in range(2):  # one retry if the JSON is malformed
            text = self._call(system, user)
            try:
                return _parse_json(text)
            except Exception as e:  # noqa: BLE001
                last_err = e
        raise RuntimeError(f"Could not read the model's answer as JSON: {last_err}")


def make_backend(provider: str | None = None, model: str | None = None) -> ReviewBackend:
    """Pick the backend. PROVIDER env var or --provider: 'gemini' or 'anthropic'."""
    provider = (provider or os.getenv("PROVIDER") or "").lower()
    if not provider:
        has_gemini = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        provider = "gemini" if has_gemini and not os.getenv("ANTHROPIC_API_KEY") else "anthropic"
    if provider == "gemini":
        return GeminiBackend(model=model)
    if provider == "anthropic":
        return AnthropicBackend(model=model)
    raise SystemExit(f"Unknown provider '{provider}'. Use 'gemini' or 'anthropic'.")
