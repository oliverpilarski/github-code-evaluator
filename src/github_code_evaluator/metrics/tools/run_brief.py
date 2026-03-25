"""Parse RUN_BRIEF.md if present."""

from __future__ import annotations

from typing import Any

from github_code_evaluator.metrics.registry import RunContext


class ParseRunBriefTool:
    name = "parse_run_brief"

    def run(self, ctx: RunContext) -> dict[str, Any]:
        p = ctx.run_brief_path
        if not p or not p.is_file():
            return {"found": False}
        text = p.read_text(encoding="utf-8", errors="replace")
        return {"found": True, "length_chars": len(text), "head": text[:500]}
