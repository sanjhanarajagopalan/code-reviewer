# Code Reviewer (LLM)

A command-line tool that sends your code to Claude and prints a structured review:
bugs, security problems, performance, readability and missing tests, each with a
severity, line numbers and a suggested fix.

## Setup

1. Create a virtual environment: `python -m venv .venv` then activate it.
2. Install: `pip install -e ".[dev]"`
3. Set a key. Free option (Gemini): get a key at https://aistudio.google.com, then
   `set GEMINI_API_KEY=your-key` (Mac/Linux: `export GEMINI_API_KEY=your-key`).
   Paid option (Claude): `set ANTHROPIC_API_KEY=your-key`.
   The tool uses Gemini if only a Gemini key is set. To force one, use `set PROVIDER=gemini`
   or `--provider anthropic`. Change the model with `GEMINI_MODEL` or `--model`.

## Use

    code-reviewer examples/bad_code.py
    code-reviewer src/ --focus security
    code-reviewer --diff                      # uncommitted changes
    code-reviewer --diff --staged             # staged changes only
    code-reviewer --diff --base main          # your branch vs main
    code-reviewer src/ --format markdown -o review.md
    code-reviewer src/ --fail-on high         # exit code 1 in CI if a high issue exists

## Run as a web API

1. Install (as above), then start the server: `code-reviewer-api`
2. Open http://localhost:8000/docs to try it in your browser.
3. Send code from any app:

       curl -X POST http://localhost:8000/review \
         -H "Content-Type: application/json" \
         -d '{"code": "def f(x):\n    return 1/x", "filename": "f.py", "focus": "bugs"}'

Endpoints:

- `GET /health` checks the server is running.
- `POST /review` takes `code`, `filename`, `focus`, `min_severity` and returns the review.
- `POST /review/diff` takes a `diff` (output of `git diff`) and returns the review.

Optional protection: set `SERVICE_API_KEY=somesecret` before starting, and callers must send
the header `X-API-Key: somesecret`. Set `PORT` to change the port (default 8000).

## How it works

1. Collect files (skips node_modules, .git, binaries, huge files).
2. Add line numbers to every line so the model can cite them accurately.
3. Split very large files into chunks (original line numbers are kept).
4. Call the model with a forced tool call, so the answer always matches the schema.
5. Validate with Pydantic, merge chunks, sort by severity, print the report.

## Project layout

    src/code_reviewer/
      schema.py     result data models
      prompts.py    system prompt and prompt builders
      llm.py        Anthropic API wrapper
      reviewer.py   file collection, chunking, review logic
      git_utils.py  git diff
      report.py     terminal / markdown / json output
      cli.py        command line
      api.py        REST API (FastAPI)
    tests/          tests with a fake model (no API key needed)

## Test

    pytest

## Ideas to extend

- Add a GitHub Action that runs `--diff --base origin/main --fail-on high`.
- Add a small eval set of buggy files with known issues to measure recall.
- Cache results by file hash to save cost.
