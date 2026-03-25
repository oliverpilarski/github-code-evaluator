"""Invoke openclaw CLI for local agent turns."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


def find_openclaw() -> str | None:
    env = os.environ.get("OPENCLAW_BIN")
    if env and Path(env).expanduser().is_file():
        return env
    return shutil.which("openclaw")


def run_agent(
    message: str,
    *,
    agent: str | None = None,
    thinking: str | None = None,
    timeout_sec: int = 600,
) -> tuple[int, str, str]:
    exe = find_openclaw()
    if not exe:
        return -1, "", "openclaw not found in PATH"
    cmd = [exe, "agent", "--local", "--message", message]
    if agent:
        cmd.extend(["--agent", agent])
    if thinking:
        cmd.extend(["--thinking", thinking])
    r = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        env=os.environ.copy(),
    )
    out = (r.stdout or "") + (r.stderr or "")
    return r.returncode, out, r.stderr or ""
