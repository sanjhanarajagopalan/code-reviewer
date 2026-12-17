from code_reviewer.reviewer import (CodeReviewer, chunk_lines, collect_files,
                                    merge_reviews, number_lines)
from code_reviewer.schema import FileReview, Issue, ReviewResult
from code_reviewer import report


class FakeBackend:
    def __init__(self):
        self.calls = []

    def review(self, system, user):
        self.calls.append(user)
        return FileReview(
            summary="ok", score=6,
            issues=[Issue(line_start=2, severity="high", category="bug",
                          title="t", explanation="e", suggestion="s")],
        )


def test_number_lines():
    assert number_lines("a\nb", start=5) == "5: a\n6: b"


def test_chunking_keeps_original_line_numbers():
    code = "\n".join(f"line{i}" for i in range(1, 11))
    chunks = chunk_lines(code, max_chars=20)
    assert len(chunks) > 1
    assert chunks[0][0] == 1
    assert chunks[1][0] > 1


def test_review_file_calls_model_and_numbers_lines(tmp_path):
    f = tmp_path / "x.py"
    f.write_text("print(1)\nprint(2)\n")
    backend = FakeBackend()
    result = CodeReviewer(backend).review_file(f)
    assert "1: print(1)" in backend.calls[0]
    assert result.review.issues[0].severity == "high"


def test_collect_files_skips_ignored_dirs(tmp_path):
    (tmp_path / "a.py").write_text("x=1")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "b.js").write_text("x")
    (tmp_path / "notes.txt").write_text("hi")
    assert [p.name for p in collect_files([str(tmp_path)])] == ["a.py"]


def test_merge_reviews_averages_score():
    r1 = FileReview(summary="a", score=4, issues=[])
    r2 = FileReview(summary="b", score=8, issues=[])
    assert merge_reviews([r1, r2]).score == 6


def test_severity_filter_and_markdown(tmp_path):
    f = tmp_path / "x.py"
    f.write_text("x=1\ny=2\n")
    results = [CodeReviewer(FakeBackend()).review_file(f)]
    assert "[HIGH]" in report.to_markdown(results, "medium")
    assert "[HIGH]" not in report.to_markdown(results, "critical")
    assert results[0].worst_severity() == 3


def test_focus_is_sent_to_model(tmp_path):
    f = tmp_path / "x.py"
    f.write_text("x=1\n")
    backend = FakeBackend()
    CodeReviewer(backend, focus="security").review_file(f)
    assert "security" in backend.calls[0]
