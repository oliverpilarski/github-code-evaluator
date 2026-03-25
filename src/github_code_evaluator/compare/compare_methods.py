"""Compare current run to SQLite cohort by task_family."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from github_code_evaluator.storage.sqlite_store import DataManagerSQLite


def compare_with_peers(
    run_id: str,
    *,
    db: DataManagerSQLite,
    k: int = 10,
) -> dict[str, Any]:
    row = db.get_run(run_id)
    if not row:
        return {"error": "run not found", "run_id": run_id}
    cat_raw = row.get("categorisation_json")
    if not cat_raw:
        return {"error": "no categorisation", "run_id": run_id}
    cat = json.loads(cat_raw)
    task = cat.get("task_family", "unknown")
    peers: list[dict[str, Any]] = []
    for r in db.list_runs(limit=500):
        if r["run_id"] == run_id:
            continue
        try:
            oc = json.loads(r["categorisation_json"] or "{}")
        except Exception:
            continue
        if oc.get("task_family") != task:
            continue
        peers.append(
            {
                "run_id": r["run_id"],
                "repo_url": r.get("repo_url"),
                "updated_at": r.get("updated_at"),
                "qa_pre_sharpness_mean": r.get("qa_pre_sharpness_mean"),
                "qa_post_sharpness_mean": r.get("qa_post_sharpness_mean"),
            }
        )
        if len(peers) >= k:
            break
    out = {
        "run_id": run_id,
        "task_family": task,
        "peers": peers,
        "diff_summary": {"peer_count": len(peers)},
    }
    run_dir = Path(row["run_dir"]) if row.get("run_dir") else None
    if run_dir:
        run_dir.mkdir(parents=True, exist_ok=True)
        p = run_dir / "comparison.json"
        p.write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out
