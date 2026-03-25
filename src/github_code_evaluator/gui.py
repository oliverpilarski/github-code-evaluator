"""Streamlit GUI for github-code-eval."""

from __future__ import annotations

import json
import sys

import streamlit as st

from github_code_evaluator.formatting.output_formatter import (
    format_as_csv,
    format_as_json,
    format_as_markdown,
    rows_to_table_data,
)
from github_code_evaluator.runner import PipelineConfig, run_pipeline
from github_code_evaluator.storage.sqlite_store import DataManagerSQLite


def main() -> None:
    st.set_page_config(page_title="GitHub code evaluator", layout="wide")
    st.title("GitHub ML repo evaluator")

    db = DataManagerSQLite()

    with st.sidebar:
        st.subheader("New run")
        prompt = st.text_area("Search prompt (needs OpenClaw)", height=100)
        repo_url = st.text_input("Or direct repo URL", placeholder="https://github.com/org/repo")
        skip_eval = st.checkbox("Skip eval step", value=False)
        skip_openclaw = st.checkbox("Skip OpenClaw (fallbacks only)", value=False)
        compare = st.checkbox("Run CompareMethods after", value=False)
        if st.button("Run pipeline"):
            if not prompt.strip() and not repo_url.strip():
                st.error("Provide prompt or repo URL")
            else:
                cfg = PipelineConfig(
                    prompt=prompt.strip() or None,
                    repo_url=repo_url.strip() or None,
                    skip_eval=skip_eval,
                    skip_openclaw=skip_openclaw,
                    run_compare=compare,
                )
                with st.spinner("Running…"):
                    try:
                        out = run_pipeline(cfg, db=db)
                        st.success(json.dumps(out, indent=2))
                    except SystemExit as e:
                        st.error(str(e))
                    except Exception as e:
                        st.exception(e)

        fmt = st.selectbox("Table export format", ["table", "csv", "json", "markdown"])

    rows = db.list_runs(limit=200)
    data = rows_to_table_data(rows)
    if fmt == "table":
        st.dataframe(data, use_container_width=True)
    elif fmt == "csv":
        st.code(format_as_csv(rows), language="text")
    elif fmt == "json":
        st.code(format_as_json(rows), language="json")
    else:
        st.markdown(format_as_markdown(rows))

    st.subheader("Run detail (metrics JSON)")
    rid = st.text_input("run_id")
    if rid and st.button("Load metrics"):
        r = db.get_run(rid)
        if r and r.get("metrics_json"):
            st.json(json.loads(r["metrics_json"]))
        else:
            st.warning("No row / metrics")


def _cli_entry() -> None:
    import subprocess

    subprocess.run(
        [sys.executable, "-m", "streamlit", "run", str(__import__("pathlib").Path(__file__).resolve())],
        check=False,
    )


if __name__ == "__main__":
    main()
