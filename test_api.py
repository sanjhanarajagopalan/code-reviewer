from fastapi.testclient import TestClient

from code_reviewer.api import app, get_backend
from code_reviewer.schema import FileReview, Issue


class FakeBackend:
    def review(self, system, user):
        return FileReview(summary="ok", score=5, issues=[
            Issue(line_start=1, severity="low", category="style", title="a", explanation="e", suggestion="s"),
            Issue(line_start=2, severity="critical", category="security", title="b", explanation="e", suggestion="s"),
        ])


app.dependency_overrides[get_backend] = lambda: FakeBackend()
client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_review_sorts_and_filters():
    r = client.post("/review", json={"code": "x=1", "min_severity": "medium"})
    assert r.status_code == 200
    issues = r.json()["review"]["issues"]
    assert [i["severity"] for i in issues] == ["critical"]


def test_review_sorted_most_severe_first():
    issues = client.post("/review", json={"code": "x=1"}).json()["review"]["issues"]
    assert issues[0]["severity"] == "critical"


def test_empty_code_rejected():
    assert client.post("/review", json={"code": ""}).status_code == 422


def test_bad_severity_rejected():
    assert client.post("/review", json={"code": "x", "min_severity": "huge"}).status_code == 422


def test_api_key_enforced(monkeypatch):
    monkeypatch.setenv("SERVICE_API_KEY", "secret")
    assert client.post("/review", json={"code": "x=1"}).status_code == 401
    ok = client.post("/review", json={"code": "x=1"}, headers={"X-API-Key": "secret"})
    assert ok.status_code == 200


def test_diff_endpoint():
    r = client.post("/review/diff", json={"diff": "+print(1)"})
    assert r.status_code == 200 and r.json()["target"] == "git diff"
