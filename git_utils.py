"""Get diffs from git."""
from __future__ import annotations

import subprocess


def get_diff(staged: bool = False, base: str | None = None) -> str:
    cmd = ["git", "diff", "--unified=3"]
    if staged:
        cmd.append("--staged")
    elif base:
        cmd.append(f"{base}...HEAD")
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, check=True)
    except FileNotFoundError:
        raise SystemExit("git is not installed")
    except subprocess.CalledProcessError as e:
        raise SystemExit(f"git diff failed: {e.stderr.strip()}")
    return out.stdout
