"""Metrics tool registry — operational metrics only (no image/video QA)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from github_code_evaluator.metrics.tools import logs as logs_tool
from github_code_evaluator.metrics.tools import report as report_tool
from github_code_evaluator.metrics.tools import run_brief as run_brief_tool


class MetricTool(Protocol):
    name: str

    def run(self, ctx: "RunContext") -> dict[str, Any]: ...


@dataclass
class RunContext:
    run_id: str
    run_dir: Path
    repo_root: Path
    categorisation_path: Path | None
    report_path: Path | None
    run_brief_path: Path | None
    stderr_text: str
    eval_exit_code: int | None
    setup_exit_code: int | None


def default_tools() -> list[MetricTool]:
    return [
        report_tool.ParseReportTool(),
        run_brief_tool.ParseRunBriefTool(),
        logs_tool.AnalyzeStderrTool(),
        logs_tool.OperationalFlagsTool(),
    ]


def run_all_tools(ctx: RunContext) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for t in default_tools():
        out[t.name] = t.run(ctx)
    return out
