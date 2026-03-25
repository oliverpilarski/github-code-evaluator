"""Pre/post QA for images (and light video sampling when OpenCV available)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from github_code_evaluator.schemas import QaAggregate, QaStageResult

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
VIDEO_EXT = {".mp4", ".webm", ".avi", ".mov", ".mkv"}
SCAN_DIRS = ("examples", "assets", "samples", "demo", "docs")
MAX_FILES = 20
MAX_BYTES = 15 * 1024 * 1024


def _laplacian_variance(img_array: Any) -> float:
    import numpy as np

    try:
        import cv2

        if len(img_array.shape) == 3:
            gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
        else:
            gray = img_array
        return float(cv2.Laplacian(gray, cv2.CV_64F).var())
    except Exception:
        g = img_array.mean(axis=2) if img_array.ndim == 3 else img_array
        return float(np.asarray(g).std() * 100.0)


def _metrics_for_image(path: Path) -> dict[str, Any]:
    from PIL import Image
    import numpy as np

    with Image.open(path) as im:
        im = im.convert("RGB")
        arr = np.array(im)
        w, h = im.size
    sharp = _laplacian_variance(arr)
    mean_lum = float(arr.mean() / 255.0)
    return {
        "path": str(path),
        "width": w,
        "height": h,
        "sharpness_laplacian_var": sharp,
        "mean_luminance": mean_lum,
    }


def _scan_inputs(repo_root: Path, glob_override: str | None) -> list[Path]:
    found: list[Path] = []
    if glob_override:
        for p in repo_root.glob(glob_override):
            if p.is_file() and p.stat().st_size <= MAX_BYTES:
                found.append(p)
        return found[:MAX_FILES]

    for sub in SCAN_DIRS:
        d = repo_root / sub
        if not d.is_dir():
            continue
        for p in d.rglob("*"):
            if not p.is_file() or p.stat().st_size > MAX_BYTES:
                continue
            if p.suffix.lower() in IMAGE_EXT:
                found.append(p)
            if len(found) >= MAX_FILES:
                return found
    if len(found) < MAX_FILES:
        for p in repo_root.rglob("*"):
            if not p.is_file() or p.stat().st_size > MAX_BYTES:
                continue
            if p.suffix.lower() in IMAGE_EXT and p not in found:
                found.append(p)
            if len(found) >= MAX_FILES:
                break
    return found[:MAX_FILES]


def run_pre_qa(
    repo_root: Path,
    run_dir: Path,
    input_modalities: list[str],
    *,
    glob_override: str | None = None,
) -> QaStageResult:
    if not any(m in ("image", "video") for m in input_modalities):
        return QaStageResult(
            aggregate=QaAggregate(status="skipped", skipped_reason="no_image_or_video_input"),
        )

    assets: list[dict[str, Any]] = []
    images = _scan_inputs(repo_root, glob_override)
    for p in images:
        try:
            assets.append(_metrics_for_image(p))
        except Exception as e:
            assets.append({"path": str(p), "error": str(e)})

    if not assets:
        return QaStageResult(
            aggregate=QaAggregate(status="skipped", skipped_reason="no_image_or_video_input"),
        )

    sharp_vals = [a["sharpness_laplacian_var"] for a in assets if "sharpness_laplacian_var" in a]
    mean_sharp = sum(sharp_vals) / len(sharp_vals) if sharp_vals else None
    agg = QaAggregate(
        status="ok",
        sharpness_mean=mean_sharp,
        assets=len(assets),
    )
    out = QaStageResult(aggregate=agg, per_asset=assets)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "qa_pre.json").write_text(
        json.dumps(out.model_dump(), indent=2),
        encoding="utf-8",
    )
    return out


def _scan_outputs(run_dir: Path) -> list[Path]:
    out_dir = run_dir / "outputs"
    if not out_dir.is_dir():
        return []
    found: list[Path] = []
    for p in out_dir.rglob("*"):
        if p.is_file() and p.suffix.lower() in IMAGE_EXT and p.stat().st_size <= MAX_BYTES:
            found.append(p)
        if len(found) >= MAX_FILES:
            break
    return found


def run_post_qa(run_dir: Path) -> QaStageResult:
    images = _scan_outputs(run_dir)
    if not images:
        return QaStageResult(
            aggregate=QaAggregate(status="skipped", skipped_reason="no_output_media"),
        )
    assets: list[dict[str, Any]] = []
    for p in images:
        try:
            assets.append(_metrics_for_image(p))
        except Exception as e:
            assets.append({"path": str(p), "error": str(e)})
    sharp_vals = [a["sharpness_laplacian_var"] for a in assets if "sharpness_laplacian_var" in a]
    mean_sharp = sum(sharp_vals) / len(sharp_vals) if sharp_vals else None
    agg = QaAggregate(status="ok", sharpness_mean=mean_sharp, assets=len(assets))
    out = QaStageResult(aggregate=agg, per_asset=assets)
    (run_dir / "qa_post.json").write_text(json.dumps(out.model_dump(), indent=2), encoding="utf-8")
    return out


def load_qa_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
