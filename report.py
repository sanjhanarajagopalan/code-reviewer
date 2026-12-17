"""Turn results into terminal, Markdown or JSON output."""
from __future__ import annotations

import json

from rich.console import Console
from rich.panel import Panel

from .schema import SEVERITY_ORDER, Issue, ReviewResult

COLORS = {"critical": "bold red", "high": "red", "medium": "yellow", "low": "cyan", "info": "dim"}


def _sorted(issues: list[Issue], min_severity: str) -> list[Issue]:
    keep = [i for i in issues if SEVERITY_ORDER[i.severity] >= SEVERITY_ORDER[min_severity]]
    return sorted(keep, key=lambda i: -SEVERITY_ORDER[i.severity])


def _lines(i: Issue) -> str:
    if i.line_start is None:
        return ""
    if i.line_end and i.line_end != i.line_start:
        return f"lines {i.line_start}-{i.line_end}"
    return f"line {i.line_start}"


def to_terminal(results: list[ReviewResult], min_severity: str = "info") -> None:
    console = Console()
    for r in results:
        console.print(Panel(f"{r.review.summary}\n[bold]Score:[/bold] {r.review.score}/10",
                            title=r.target))
        for i in _sorted(r.review.issues, min_severity):
            c = COLORS[i.severity]
            console.print(f"[{c}]{i.severity.upper()}[/{c}] [{i.category}] {i.title} ({_lines(i)})")
            console.print(f"  {i.explanation}")
            console.print(f"  [green]Fix:[/green] {i.suggestion}\n")


def to_markdown(results: list[ReviewResult], min_severity: str = "info") -> str:
    out = ["# Code Review Report\n"]
    for r in results:
        out.append(f"## {r.target}\n\n**Score:** {r.review.score}/10\n\n{r.review.summary}\n")
        for n, i in enumerate(_sorted(r.review.issues, min_severity), 1):
            out.append(f"### {n}. [{i.severity.upper()}] {i.title}\n"
                       f"- Category: {i.category}\n- Where: {_lines(i) or 'general'}\n\n"
                       f"{i.explanation}\n\n**Suggested fix:** {i.suggestion}\n")
    return "\n".join(out)


def to_json(results: list[ReviewResult]) -> str:
    return json.dumps([r.model_dump() for r in results], indent=2)
