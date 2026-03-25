"""Pydantic models for handoffs, QA aggregates, and DB denormalization."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Categorisation(BaseModel):
    schema_version: str = "1"
    input_modalities: list[str] = Field(default_factory=list)
    output_modalities: list[str] = Field(default_factory=list)
    task_family: str = "unknown"
    confidence: float = 0.0
    io_summary: str = ""
    evidence: list[str] = Field(default_factory=list)


class QaAggregate(BaseModel):
    """Stable keys for result tables (from QA Agent only)."""

    status: str = "null"  # ok | skipped | failed | null
    sharpness_mean: float | None = None
    assets: int | None = None
    skipped_reason: str | None = None


class QaStageResult(BaseModel):
    schema_version: str = "1"
    aggregate: QaAggregate = Field(default_factory=QaAggregate)
    per_asset: list[dict[str, Any]] = Field(default_factory=list)


class QaBundle(BaseModel):
    pre: QaStageResult | None = None
    post: QaStageResult | None = None


class OperationalMetrics(BaseModel):
    setup_success: bool = False
    run_success: bool = False
    duration_seconds: float | None = None
    error_stage: str | None = None
    error_summary: str | None = None
    qa_pre_skipped: bool | None = None
    qa_post_skipped: bool | None = None


class MetricsDocument(BaseModel):
    schema_version: str = "1"
    run_id: str
    repo_url: str | None = None
    search_prompt: str | None = None
    categorisation: Categorisation | None = None
    operational: OperationalMetrics = Field(default_factory=OperationalMetrics)
    qa: QaBundle | None = None
    tool_outputs: dict[str, Any] = Field(default_factory=dict)
    notes: str | None = None


def qa_aggregate_to_denorm(
    qa: QaBundle | None,
) -> dict[str, str | float | int | None]:
    """Map metrics_json.qa to SQLite denormalized columns."""
    if qa is None:
        return {
            "qa_pre_status": None,
            "qa_post_status": None,
            "qa_pre_sharpness_mean": None,
            "qa_post_sharpness_mean": None,
            "qa_pre_assets": None,
            "qa_post_assets": None,
        }
    pre = qa.pre.aggregate if qa.pre else None
    post = qa.post.aggregate if qa.post else None
    return {
        "qa_pre_status": pre.status if pre else None,
        "qa_post_status": post.status if post else None,
        "qa_pre_sharpness_mean": pre.sharpness_mean if pre else None,
        "qa_post_sharpness_mean": post.sharpness_mean if post else None,
        "qa_pre_assets": pre.assets if pre else None,
        "qa_post_assets": post.assets if post else None,
    }
