"""Stderr analysis and operational flags (no media)."""

from __future__ import annotations

from typing import Any

from github_code_evaluator.metrics.registry import RunContext


class AnalyzeStderrTool:
    name = "analyze_stderr"

    def run(self, ctx: RunContext) -> dict[str, Any]:
        t = ctx.stderr_text or ""
        lines = t.splitlines()
        last_err = ""
        for line in reversed(lines):
            if any(x in line.lower() for x in ("error", "exception", "traceback")):
                last_err = line[:500]
                break
        return {
            "line_count": len(lines),
            "last_error_line": last_err or None,
        }


class OperationalFlagsTool:
    name = "operational_flags"

    def run(self, ctx: RunContext) -> dict[str, Any]:
        ec = ctx.eval_exit_code
        setup = ctx.setup_exit_code
        run_ok = ec == 0 if ec is not None else False
        setup_ok = setup == 0 if setup is not None else True
        err = None
        if not run_ok:
            err = f"eval_exit_code={ec}"
        return {
            "setup_success": setup_ok,
            "run_success": run_ok,
            "error_summary": err,
            "error_stage": "eval" if not run_ok else None,
        }
