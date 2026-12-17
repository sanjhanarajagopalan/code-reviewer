"""Core logic: collect files, chunk big ones, call the model, merge results."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

from .llm import ReviewBackend
from .prompts import SYSTEM_PROMPT, diff_prompt, file_prompt
from .schema import FileReview, ReviewResult

CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".go", ".rs", ".c", ".cpp",
    ".h", ".cs", ".rb", ".php", ".kt", ".swift", ".sql", ".sh",
}
IGNORED_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}
MAX_CHARS_PER_CHUNK = 24_000
MAX_FILE_BYTES = 500_000


def number_lines(code: str, start: int = 1) -> str:
    return "\n".join(f"{i}: {line}" for i, line in enumerate(code.splitlines(), start))


def chunk_lines(code: str, max_chars: int = MAX_CHARS_PER_CHUNK) -> list[tuple[int, str]]:
    """Split code into chunks at line boundaries. Returns (start_line, text) pairs."""
    chunks: list[tuple[int, str]] = []
    current: list[str] = []
    size = 0
    start = 1
    for idx, line in enumerate(code.splitlines(), 1):
        if current and size + len(line) + 1 > max_chars:
            chunks.append((start, "\n".join(current)))
            current, size, start = [], 0, idx
        current.append(line)
        size += len(line) + 1
    if current:
        chunks.append((start, "\n".join(current)))
    return chunks or [(1, "")]


def collect_files(paths: Iterable[str]) -> list[Path]:
    found: list[Path] = []
    for p in map(Path, paths):
        if p.is_file():
            found.append(p)
        elif p.is_dir():
            for f in sorted(p.rglob("*")):
                if (f.is_file() and f.suffix in CODE_EXTENSIONS
                        and not (set(f.parts) & IGNORED_DIRS)):
                    found.append(f)
        else:
            raise FileNotFoundError(f"No such file or folder: {p}")
    return found


def merge_reviews(reviews: list[FileReview]) -> FileReview:
    if len(reviews) == 1:
        return reviews[0]
    issues = [i for r in reviews for i in r.issues]
    return FileReview(
        summary=" ".join(r.summary for r in reviews),
        score=round(sum(r.score for r in reviews) / len(reviews)),
        issues=issues,
    )


class CodeReviewer:
    def __init__(self, backend: ReviewBackend, focus: str | None = None):
        self.backend = backend
        self.focus = focus

    def review_file(self, path: Path) -> ReviewResult | None:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        try:
            code = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return None  # binary file
        return self.review_code(str(path), code)

    def review_code(self, name: str, code: str) -> ReviewResult:
        """Review code that is already in memory (used by the web API)."""
        chunks = chunk_lines(code)
        parts: list[FileReview] = []
        for n, (start, text) in enumerate(chunks, 1):
            note = (f"(Part {n} of {len(chunks)}; line numbers are from the full file.)\n"
                    if len(chunks) > 1 else "")
            prompt = file_prompt(name, number_lines(text, start), self.focus, note)
            parts.append(self.backend.review(SYSTEM_PROMPT, prompt))
        return ReviewResult(target=name, review=merge_reviews(parts))

    def review_paths(self, paths: Iterable[str]) -> list[ReviewResult]:
        results = []
        for f in collect_files(paths):
            r = self.review_file(f)
            if r:
                results.append(r)
        return results

    def review_diff(self, diff: str) -> ReviewResult:
        review = self.backend.review(SYSTEM_PROMPT, diff_prompt(diff, self.focus))
        return ReviewResult(target="git diff", review=review)
