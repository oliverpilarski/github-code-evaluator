"""Heuristic categorisation from README when OpenClaw is skipped."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any


def categorise_from_readme(repo_root: Path) -> dict[str, Any]:
    readme = repo_root / "README.md"
    text = ""
    if readme.is_file():
        text = readme.read_text(encoding="utf-8", errors="replace")[:20000]
    lower = text.lower()
    inputs: list[str] = []
    outputs: list[str] = []
    if re.search(r"\bimage\b|\bvision\b", lower):
        inputs.append("image")
    if re.search(r"\bvideo\b", lower):
        inputs.append("video")
    if re.search(r"\btext\b|prompt|llm|language", lower):
        inputs.append("text_prompt")
    if re.search(r"\brobot\b|action|policy|vla|manip", lower):
        inputs.append("robot_state")
        outputs.append("action")
    if "diffusion" in lower:
        outputs.append("image")
    task = "other"
    if re.search(r"\bvla\b|vision.language.action|openvla", lower):
        task = "VLA"
    elif re.search(r"\bvlm\b|vision.language.model", lower):
        task = "VLM"
    elif "diffusion" in lower:
        task = "image_diffusion"
    conf = 0.4 if text else 0.1
    return {
        "schema_version": "1",
        "input_modalities": list(dict.fromkeys(inputs)) or ["other"],
        "output_modalities": list(dict.fromkeys(outputs)) or ["other"],
        "task_family": task,
        "confidence": conf,
        "io_summary": "heuristic from README",
        "evidence": ["README.md"],
    }
