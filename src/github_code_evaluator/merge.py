"""Assemble metrics.json from categorisation, QA blobs, and metrics tools."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from github_code_evaluator.schemas import (
    Categorisation,
    MetricsDocument,
    OperationalMetrics,
    QaBundle,
    QaStageResult,
)


def build_metrics_document(
    run_id: str,
    *,
    repo_url: str | None,
    search_prompt: str | None,
    categorisation: dict[str, Any] | None,
    qa_pre: dict[str, Any] | None,
    qa_post: dict[str, Any] | None,
    tool_outputs: dict[str, Any],
    duration_seconds: float | None = None,
) -> MetricsDocument:
    cat = Categorisation.model_validate(categorisation) if categorisation else None
    qa_bundle: QaBundle | None = None
    if qa_pre is not None or qa_post is not None:
        qa_bundle = QaBundle(
            pre=QaStageResult.model_validate(qa_pre) if qa_pre else None,
            post=QaStageResult.model_validate(qa_post) if qa_post else None,
        )
    op = OperationalMetrics()
    flags = tool_outputs.get("operational_flags")
    if isinstance(flags, dict):
        op.setup_success = bool(flags.get("setup_success", False))
        op.run_success = bool(flags.get("run_success", False))
        op.error_summary = flags.get("error_summary")
        op.error_stage = flags.get("error_stage")
    if duration_seconds is not None:
        op.duration_seconds = duration_seconds
    return MetricsDocument(
        run_id=run_id,
        repo_url=repo_url,
        search_prompt=search_prompt,
        categorisation=cat,
        operational=op,
        qa=qa_bundle,
        tool_outputs=tool_outputs,
    )


def write_metrics_json(run_dir: Path, doc: MetricsDocument) -> Path:
    path = run_dir / "metrics.json"
    path.write_text(doc.model_dump_json(indent=2), encoding="utf-8")
    return path


def load_tool_outputs_from_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))
