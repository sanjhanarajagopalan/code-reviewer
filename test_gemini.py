import json

import pytest

from code_reviewer import llm
from code_reviewer.llm import GeminiBackend, make_backend

GOOD = {"summary": "ok", "score": 7, "issues": [
    {"line_start": 1, "line_end": 1, "severity": "high", "category": "bug",
     "title": "t", "explanation": "e", "suggestion": "s"}]}


class FakeResp:
    def __init__(self, status=200, payload=None, text=""):
        self.status_code, self._p, self.text = status, payload, text

    def json(self):
        return self._p

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def wrap(text):
    return {"candidates": [{"content": {"parts": [{"text": text}]}}]}


@pytest.fixture(autouse=True)
def key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)


def test_parses_good_answer(monkeypatch):
    import httpx
    monkeypatch.setattr(httpx, "post", lambda *a, **k: FakeResp(payload=wrap(json.dumps(GOOD))))
    r = GeminiBackend().review("sys", "user")
    assert r.score == 7 and r.issues[0].severity == "high"


def test_strips_markdown_fences(monkeypatch):
    import httpx
    fenced = "```json\n" + json.dumps(GOOD) + "\n```"
    monkeypatch.setattr(httpx, "post", lambda *a, **k: FakeResp(payload=wrap(fenced)))
    assert GeminiBackend().review("s", "u").score == 7


def test_retries_when_rate_limited(monkeypatch):
    import httpx
    answers = [FakeResp(429), FakeResp(payload=wrap(json.dumps(GOOD)))]
    monkeypatch.setattr(httpx, "post", lambda *a, **k: answers.pop(0))
    assert GeminiBackend().review("s", "u").score == 7


def test_404_gives_helpful_message(monkeypatch):
    import httpx
    monkeypatch.setattr(httpx, "post", lambda *a, **k: FakeResp(404))
    with pytest.raises(RuntimeError, match="GEMINI_MODEL"):
        GeminiBackend().review("s", "u")


def test_bad_json_raises(monkeypatch):
    import httpx
    monkeypatch.setattr(httpx, "post", lambda *a, **k: FakeResp(payload=wrap("not json")))
    with pytest.raises(RuntimeError, match="JSON"):
        GeminiBackend().review("s", "u")


def test_make_backend_picks_gemini_when_only_gemini_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("PROVIDER", raising=False)
    assert isinstance(make_backend(), GeminiBackend)


def test_missing_key_exits(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    with pytest.raises(SystemExit):
        GeminiBackend()
