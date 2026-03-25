"""Deterministic export formats for evaluation rows."""

from __future__ import annotations

import csv
import io
import json
from typing import Any, Literal

FormatName = Literal["table", "csv", "json", "markdown"]


def rows_to_table_data(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flatten DB rows for Streamlit dataframe."""
    out: list[dict[str, Any]] = []
    for r in rows:
        out.append(
            {
                "run_id": r.get("run_id"),
                "status": r.get("status"),
                "repo_url": r.get("repo_url"),
                "task_family": _task_family(r),
                "qa_pre_status": r.get("qa_pre_status"),
                "qa_post_status": r.get("qa_post_status"),
                "qa_pre_sharpness_mean": r.get("qa_pre_sharpness_mean"),
                "qa_post_sharpness_mean": r.get("qa_post_sharpness_mean"),
                "qa_pre_assets": r.get("qa_pre_assets"),
                "qa_post_assets": r.get("qa_post_assets"),
                "error_summary": r.get("error_summary"),
                "updated_at": r.get("updated_at"),
            }
        )
    return out


def _task_family(row: dict[str, Any]) -> str:
    raw = row.get("categorisation_json")
    if not raw:
        return ""
    try:
        return str(json.loads(raw).get("task_family", ""))
    except Exception:
        return ""


def format_as_csv(rows: list[dict[str, Any]]) -> str:
    data = rows_to_table_data(rows)
    if not data:
        return ""
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(data[0].keys()))
    w.writeheader()
    w.writerows(data)
    return buf.getvalue()


def format_as_markdown(rows: list[dict[str, Any]]) -> str:
    data = rows_to_table_data(rows)
    if not data:
        return ""
    headers = list(data[0].keys())
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in data:
        lines.append("| " + " | ".join(str(row.get(h, "")) for h in headers) + " |")
    return "\n".join(lines)


def format_as_json(rows: list[dict[str, Any]]) -> str:
    return json.dumps(rows_to_table_data(rows), indent=2)
