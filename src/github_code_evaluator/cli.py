"""CLI for github-code-eval."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from github_code_evaluator.formatting.output_formatter import format_as_csv
from github_code_evaluator.runner import PipelineConfig, run_pipeline
from github_code_evaluator.storage.sqlite_store import DataManagerSQLite


def main() -> None:
    p = argparse.ArgumentParser(prog="github-code-eval", description="Evaluate GitHub ML repos")
    p.add_argument("--prompt", type=str, help="Natural language search (requires OpenClaw)")
    p.add_argument("--repo-url", type=str, help="Direct clone URL")
    p.add_argument("--skip-search", action="store_true", help="Use --repo-url only")
    p.add_argument("--skip-eval", action="store_true", help="Skip eval OpenClaw step")
    p.add_argument("--skip-openclaw", action="store_true", help="Use fallbacks only (no LLM)")
    p.add_argument(
        "--topic-gate",
        action="store_true",
        help="Require VLA/VLM/diffusion-like keywords in README/repo",
    )
    p.add_argument("--compare", action="store_true", help="Run CompareMethods after metrics")
    p.add_argument("--compare-k", type=int, default=10)
    p.add_argument("--agent", type=str, default="main")
    p.add_argument("--timeout", type=int, default=600)
    p.add_argument("--export-csv", type=str, help="Export DB rows to CSV path")
    args = p.parse_args()

    if args.export_csv:
        db = DataManagerSQLite()
        csv = format_as_csv(db.list_runs())
        Path(args.export_csv).write_text(csv, encoding="utf-8")
        print(f"Wrote {args.export_csv}")
        return

    cfg = PipelineConfig(
        prompt=args.prompt,
        repo_url=args.repo_url,
        skip_search=args.skip_search,
        skip_eval=args.skip_eval,
        skip_openclaw=args.skip_openclaw,
        enforce_topic=args.topic_gate,
        run_compare=args.compare,
        compare_k=args.compare_k,
        agent_id=args.agent,
        openclaw_timeout=args.timeout,
    )

    try:
        out = run_pipeline(cfg)
    except SystemExit as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
