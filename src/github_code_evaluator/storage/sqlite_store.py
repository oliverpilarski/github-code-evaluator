"""SQLite persistence for evaluation runs."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from github_code_evaluator.schemas import qa_aggregate_to_denorm


def default_db_path() -> Path:
    root = Path(__file__).resolve().parents[3]
    env = __import__("os").environ.get("GITHUB_CODE_EVAL_DB")
    if env:
        return Path(env).expanduser()
    return root / "data" / "evaluations.db"


class DataManagerSQLite:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL")
        except sqlite3.Error:
            pass
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS evaluations (
                    run_id TEXT PRIMARY KEY,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    status TEXT NOT NULL,
                    repo_url TEXT,
                    search_prompt TEXT,
                    search_agent_reply TEXT,
                    run_dir TEXT,
                    categorisation_json TEXT,
                    metrics_json TEXT,
                    qa_pre_status TEXT,
                    qa_post_status TEXT,
                    qa_pre_sharpness_mean REAL,
                    qa_post_sharpness_mean REAL,
                    qa_pre_assets INTEGER,
                    qa_post_assets INTEGER,
                    error_summary TEXT,
                    duration_seconds REAL
                )
                """
            )

    def upsert_row(
        self,
        run_id: str,
        *,
        status: str,
        repo_url: str | None = None,
        search_prompt: str | None = None,
        search_agent_reply: str | None = None,
        run_dir: str | None = None,
        categorisation_json: str | None = None,
        metrics_json: str | None = None,
        error_summary: str | None = None,
        duration_seconds: float | None = None,
    ) -> None:
        now = time.time()
        qa_extra: dict[str, Any] = {}
        if metrics_json:
            try:
                m = json.loads(metrics_json)
                qa = m.get("qa")
                if qa:
                    from github_code_evaluator.schemas import QaBundle

                    bundle = QaBundle.model_validate(qa) if isinstance(qa, dict) else None
                    if bundle:
                        qa_extra = qa_aggregate_to_denorm(bundle)
            except Exception:
                pass

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO evaluations (
                    run_id, created_at, updated_at, status, repo_url, search_prompt,
                    search_agent_reply, run_dir, categorisation_json, metrics_json,
                    qa_pre_status, qa_post_status, qa_pre_sharpness_mean, qa_post_sharpness_mean,
                    qa_pre_assets, qa_post_assets, error_summary, duration_seconds
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    created_at = evaluations.created_at,
                    updated_at = excluded.updated_at,
                    status = excluded.status,
                    repo_url = COALESCE(excluded.repo_url, evaluations.repo_url),
                    search_prompt = COALESCE(excluded.search_prompt, evaluations.search_prompt),
                    search_agent_reply = COALESCE(excluded.search_agent_reply, evaluations.search_agent_reply),
                    run_dir = COALESCE(excluded.run_dir, evaluations.run_dir),
                    categorisation_json = COALESCE(excluded.categorisation_json, evaluations.categorisation_json),
                    metrics_json = COALESCE(excluded.metrics_json, evaluations.metrics_json),
                    qa_pre_status = COALESCE(excluded.qa_pre_status, evaluations.qa_pre_status),
                    qa_post_status = COALESCE(excluded.qa_post_status, evaluations.qa_post_status),
                    qa_pre_sharpness_mean = COALESCE(excluded.qa_pre_sharpness_mean, evaluations.qa_pre_sharpness_mean),
                    qa_post_sharpness_mean = COALESCE(excluded.qa_post_sharpness_mean, evaluations.qa_post_sharpness_mean),
                    qa_pre_assets = COALESCE(excluded.qa_pre_assets, evaluations.qa_pre_assets),
                    qa_post_assets = COALESCE(excluded.qa_post_assets, evaluations.qa_post_assets),
                    error_summary = COALESCE(excluded.error_summary, evaluations.error_summary),
                    duration_seconds = COALESCE(excluded.duration_seconds, evaluations.duration_seconds)
                """,
                (
                    run_id,
                    now,
                    now,
                    status,
                    repo_url,
                    search_prompt,
                    search_agent_reply,
                    run_dir,
                    categorisation_json,
                    metrics_json,
                    qa_extra.get("qa_pre_status"),
                    qa_extra.get("qa_post_status"),
                    qa_extra.get("qa_pre_sharpness_mean"),
                    qa_extra.get("qa_post_sharpness_mean"),
                    qa_extra.get("qa_pre_assets"),
                    qa_extra.get("qa_post_assets"),
                    error_summary,
                    duration_seconds,
                ),
            )

    def list_runs(self, limit: int = 200) -> list[dict[str, Any]]:
        with self._connect() as conn:
            cur = conn.execute(
                """
                SELECT * FROM evaluations ORDER BY updated_at DESC LIMIT ?
                """,
                (limit,),
            )
            return [dict(r) for r in cur.fetchall()]

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            cur = conn.execute("SELECT * FROM evaluations WHERE run_id = ?", (run_id,))
            row = cur.fetchone()
            return dict(row) if row else None
