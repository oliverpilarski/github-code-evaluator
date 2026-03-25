"""Parse GITHUB_REPO_URL= from OpenClaw search agent stdout."""

from __future__ import annotations

import re


def parse_github_repo_url(text: str) -> str | None:
    m = re.search(r"GITHUB_REPO_URL=(https://github\.com/[\w\.-]+/[\w\.-]+)/?", text, re.I)
    if m:
        return m.group(1).rstrip("/")
    m = re.search(r"(https://github\.com/[\w\.-]+/[\w\.-]+)", text)
    if m:
        return m.group(1).rstrip("/")
    return None
