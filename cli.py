"""Command line interface."""
from __future__ import annotations

import argparse
import sys

from . import report
from .git_utils import get_diff
from .llm import make_backend
from .reviewer import CodeReviewer
from .schema import SEVERITY_ORDER


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="code-reviewer", description="LLM code reviewer")
    p.add_argument("paths", nargs="*", help="Files or folders to review")
    p.add_argument("--diff", action="store_true", help="Review the current git diff")
    p.add_argument("--staged", action="store_true", help="With --diff: only staged changes")
    p.add_argument("--base", help="With --diff: compare against this branch, e.g. main")
    p.add_argument("--focus", help='Extra focus, e.g. "security" or "performance"')
    p.add_argument("--format", choices=["terminal", "markdown", "json"], default="terminal")
    p.add_argument("--output", "-o", help="Write markdown/json to this file")
    p.add_argument("--min-severity", choices=list(SEVERITY_ORDER), default="info")
    p.add_argument("--fail-on", choices=list(SEVERITY_ORDER),
                   help="Exit with code 1 if an issue at or above this level is found (for CI)")
    p.add_argument("--provider", choices=["gemini", "anthropic"], help="Which AI to use")
    p.add_argument("--model", help="Override the model name")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.paths and not args.diff:
        print("Give some paths to review, or use --diff.", file=sys.stderr)
        return 2

    reviewer = CodeReviewer(make_backend(args.provider, args.model), focus=args.focus)
    if args.diff:
        diff = get_diff(staged=args.staged, base=args.base)
        if not diff.strip():
            print("No changes to review.")
            return 0
        results = [reviewer.review_diff(diff)]
    else:
        results = reviewer.review_paths(args.paths)

    if args.format == "terminal":
        report.to_terminal(results, args.min_severity)
    else:
        text = (report.to_markdown(results, args.min_severity)
                if args.format == "markdown" else report.to_json(results))
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(text)
            print(f"Saved to {args.output}")
        else:
            print(text)

    if args.fail_on:
        limit = SEVERITY_ORDER[args.fail_on]
        if any(r.worst_severity() >= limit for r in results):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
