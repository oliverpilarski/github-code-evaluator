"""End-to-end evaluation pipeline."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from github_code_evaluator.categoriser_fallback import categorise_from_readme
from github_code_evaluator.compare.compare_methods import compare_with_peers
from github_code_evaluator.merge import build_metrics_document, write_metrics_json
from github_code_evaluator.metrics.registry import RunContext, run_all_tools
from github_code_evaluator.openclaw_util import find_openclaw, run_agent
from github_code_evaluator.parse_repo_url import parse_github_repo_url
from github_code_evaluator.qa.qa_media import load_qa_json, run_post_qa, run_pre_qa
from github_code_evaluator.storage.sqlite_store import DataManagerSQLite, default_db_path


@dataclass
class PipelineConfig:
    prompt: str | None = None
    repo_url: str | None = None
    skip_search: bool = False
    skip_eval: bool = False
    skip_openclaw: bool = False
    topic_keywords: tuple[str, ...] = ("vla", "vlm", "diffusion", "vision", "robot", "policy")
    enforce_topic: bool = False  # set True to require VLA/VLM/diffusion-like keywords
    qa_input_glob: str | None = None
    compare_k: int = 10
    run_compare: bool = False
    agent_id: str = "main"
    openclaw_timeout: int = 600


def _slug(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "-", s)[:80]


def _topic_ok(repo_url: str, readme_snip: str) -> bool:
    blob = (repo_url + " " + readme_snip).lower()
    return any(k in blob for k in ("vla", "vlm", "diffusion", "vision", "robot", "policy", "lerobot"))


def run_pipeline(cfg: PipelineConfig, *, db: DataManagerSQLite | None = None) -> dict:
    db = db or DataManagerSQLite()
    t0 = time.time()
    run_id = f"{int(t0)}-{_slug(cfg.repo_url or cfg.prompt or 'run')}-{uuid.uuid4().hex[:6]}"
    root = Path(__file__).resolve().parents[2]
    run_dir = (root / "runs" / run_id).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)

    repo_url = cfg.repo_url
    search_text = ""

    db.upsert_row(
        run_id,
        status="pending_search",
        run_dir=str(run_dir),
        search_prompt=cfg.prompt,
    )

    if not cfg.skip_search and cfg.prompt and not cfg.repo_url:
        if cfg.skip_openclaw or not find_openclaw():
            raise SystemExit(
                "Search requires openclaw in PATH or set --repo-url. "
                "Install OpenClaw or pass --repo-url https://github.com/org/repo"
            )
        msg = (
            "Use skill github-repo-search. User request:\n"
            f"{cfg.prompt}\n"
            "Reply with one line: GITHUB_REPO_URL=https://github.com/owner/repo"
        )
        code, out, _ = run_agent(msg, agent=cfg.agent_id, timeout_sec=cfg.openclaw_timeout)
        search_text = out
        repo_url = parse_github_repo_url(out)
        if not repo_url:
            db.upsert_row(run_id, status="failed", search_agent_reply=out[:8000])
            raise SystemExit(f"Could not parse repo URL from search output (code={code})")

    if not repo_url:
        raise SystemExit("No repo URL: use --repo-url or --prompt with OpenClaw search")

    db.upsert_row(
        run_id,
        status="search_ok",
        repo_url=repo_url,
        search_agent_reply=search_text[:8000] if search_text else None,
        run_dir=str(run_dir),
    )

    readme_probe = ""
    try:
        # shallow probe after we know url — full clone next
        pass
    except Exception:
        pass

    repo_dir = run_dir / "repo"
    if repo_dir.exists():
        shutil.rmtree(repo_dir)
    r = subprocess.run(
        ["git", "clone", "--depth", "1", repo_url, str(repo_dir)],
        capture_output=True,
        text=True,
        timeout=600,
    )
    if r.returncode != 0:
        db.upsert_row(run_id, status="failed", error_summary=r.stderr[:2000])
        raise SystemExit(f"git clone failed: {r.stderr}")

    readme_path = repo_dir / "README.md"
    if readme_path.is_file():
        readme_probe = readme_path.read_text(encoding="utf-8", errors="replace")[:8000]

    if cfg.enforce_topic and not _topic_ok(repo_url, readme_probe):
        db.upsert_row(run_id, status="failed", error_summary="topic_gate: README/repo does not match keywords")
        raise SystemExit("Topic gate rejected repo (use --no-topic-gate to disable)")

    db.upsert_row(run_id, status="cloned", repo_url=repo_url, run_dir=str(run_dir))

    cat_path = run_dir / "categorisation.json"
    cat: dict
    if cfg.skip_openclaw or not find_openclaw():
        cat = categorise_from_readme(repo_dir)
    else:
        msg = (
            "Use skill ml-repo-categoriser. Repo root:\n"
            f"{repo_dir}\n"
            "Write categorisation.json in the RUN directory (not inside repo):\n"
            f"{run_dir}\n"
            "End with CATEGORISATION_JSON_PATH=" + str(cat_path)
        )
        code, out, _ = run_agent(msg, agent=cfg.agent_id, timeout_sec=cfg.openclaw_timeout)
        if not cat_path.is_file():
            cat = categorise_from_readme(repo_dir)
        else:
            cat = json.loads(cat_path.read_text(encoding="utf-8"))

    cat_path.write_text(json.dumps(cat, indent=2), encoding="utf-8")
    db.upsert_row(
        run_id,
        status="categorised",
        categorisation_json=json.dumps(cat),
        repo_url=repo_url,
        run_dir=str(run_dir),
    )

    pre = run_pre_qa(
        repo_dir,
        run_dir,
        cat.get("input_modalities", []),
        glob_override=cfg.qa_input_glob,
    )
    qa_pre_dict = json.loads(json.dumps(pre.model_dump()))

    eval_ec: int | None = None
    stderr_log = ""
    report_path = run_dir / "REPORT.md"
    brief_path = run_dir / "RUN_BRIEF.md"
    brief_path.write_text(
        f"repo_url: {repo_url}\nrun_id: {run_id}\n",
        encoding="utf-8",
    )

    if not cfg.skip_eval:
        db.upsert_row(run_id, status="evaluating", run_dir=str(run_dir))
        if cfg.skip_openclaw or not find_openclaw():
            report_path.write_text(
                "# Eval skipped\nNo openclaw in PATH; set OPENCLAW_BIN or install openclaw.\n",
                encoding="utf-8",
            )
            eval_ec = 1
        else:
            msg = (
                "Use skill ml-repo-runner. Clone at:\n"
                f"{repo_dir}\n"
                "Follow README to create venv under run dir if needed, run minimal smoke, "
                f"write REPORT.md to:\n{report_path}\n"
            )
            code, out, err = run_agent(msg, agent=cfg.agent_id, timeout_sec=cfg.openclaw_timeout)
            stderr_log = err or ""
            eval_ec = code
            if not report_path.is_file():
                report_path.write_text(f"# Agent output\n```\n{out[:12000]}\n```\n", encoding="utf-8")
    else:
        report_path.write_text("# Eval skipped by config\n", encoding="utf-8")
        eval_ec = 0

    post = run_post_qa(run_dir)
    qa_post_dict = json.loads(json.dumps(post.model_dump()))

    ctx = RunContext(
        run_id=run_id,
        run_dir=run_dir,
        repo_root=repo_dir,
        categorisation_path=cat_path,
        report_path=report_path if report_path.is_file() else None,
        run_brief_path=brief_path,
        stderr_text=stderr_log,
        eval_exit_code=eval_ec,
        setup_exit_code=0,
    )
    tool_outputs = run_all_tools(ctx)
    duration = time.time() - t0

    doc = build_metrics_document(
        run_id,
        repo_url=repo_url,
        search_prompt=cfg.prompt,
        categorisation=cat,
        qa_pre=qa_pre_dict,
        qa_post=qa_post_dict,
        tool_outputs=tool_outputs,
        duration_seconds=duration,
    )
    write_metrics_json(run_dir, doc)
    metrics_str = doc.model_dump_json()

    db.upsert_row(
        run_id,
        status="metrics_ok",
        repo_url=repo_url,
        search_prompt=cfg.prompt,
        search_agent_reply=search_text[:8000] if search_text else None,
        run_dir=str(run_dir),
        categorisation_json=json.dumps(cat),
        metrics_json=metrics_str,
        error_summary=doc.operational.error_summary,
        duration_seconds=duration,
    )

    cmp_out = None
    if cfg.run_compare:
        cmp_out = compare_with_peers(run_id, db=db, k=cfg.compare_k)

    return {
        "run_id": run_id,
        "run_dir": str(run_dir),
        "repo_url": repo_url,
        "metrics_path": str(run_dir / "metrics.json"),
        "comparison": cmp_out,
    }
