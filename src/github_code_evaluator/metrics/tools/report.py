"""Parse REPORT.md for operational hints (no pixel data)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from github_code_evaluator.metrics.registry import RunContext


class ParseReportTool:
    name = "parse_report_md"

    def run(self, ctx: RunContext) -> dict[str, Any]:
        p = ctx.report_path
        if not p or not p.is_file():
            return {"found": False}
        text = p.read_text(encoding="utf-8", errors="replace")
        lower = text.lower()
        success_hints = ("success", "completed", "ok", "passed")
        fail_hints = ("error", "failed", "traceback", "exception")
        pos = sum(1 for h in success_hints if h in lower)
        neg = sum(1 for h in fail_hints if h in lower)
        paths = re.findall(r"[`\"]?([\w/.\-]+\.(?:png|jpg|jpeg|mp4))[`\"]?", text)
        return {
            "found": True,
            "length_chars": len(text),
            "success_hints": pos,
            "fail_hints": neg,
            "suggested_media_paths": paths[:10],
        }
