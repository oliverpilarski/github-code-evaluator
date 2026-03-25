# github-code-evaluator

Clone and evaluate machine-learning repositories (VLA/VLM/diffusion) with OpenClaw agents, QA, metrics, SQLite storage, and an optional Streamlit GUI.

## Requirements

- Python 3.11+

## Install

From the project root:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

Optional QA extras (OpenCV):

```bash
pip install -e ".[qa]"
```

## Usage

### CLI

```bash
github-code-eval --repo-url https://github.com/org/repo --skip-openclaw
```

Search with a prompt (needs OpenClaw):

```bash
github-code-eval --prompt "your search"
```

Export stored runs to CSV:

```bash
github-code-eval --export-csv runs.csv
```

### GUI

```bash
github-code-eval-gui
```

### Environment

- `GITHUB_CODE_EVAL_DB`: optional path for the SQLite database used by the evaluator.

## Development

```bash
pip install -e ".[dev]"
ruff check .
pytest
```
