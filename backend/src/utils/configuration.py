"""Configuration loading, project paths, and JSON/YAML helpers."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = PROJECT_ROOT / "config"
DATA_DIR = PROJECT_ROOT / "data"
PROCESSED_DIR = DATA_DIR / "processed"
RESULTS_DIR = PROJECT_ROOT / "results"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
EXPERIMENTS_DIR = PROJECT_ROOT / "experiments"


def ensure_dir(path: str | Path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def _absolute(path: str | Path) -> Path:
    p = Path(path)
    return p if p.is_absolute() else PROJECT_ROOT / p


def load_yaml(path: str | Path) -> dict[str, Any]:
    with _absolute(path).open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Expected a mapping in {path}")
    return data


def save_yaml(data: dict[str, Any], path: str | Path) -> Path:
    p = _absolute(path)
    ensure_dir(p.parent)
    with p.open("w", encoding="utf-8") as fh:
        yaml.safe_dump(data, fh, sort_keys=False, default_flow_style=False)
    return p


def save_json(data: Any, path: str | Path) -> Path:
    p = _absolute(path)
    ensure_dir(p.parent)
    with p.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, default=str)
    return p


def load_json(path: str | Path) -> Any:
    with _absolute(path).open("r", encoding="utf-8") as fh:
        return json.load(fh)


def get_class_names() -> dict[int, str]:
    names = load_yaml(CONFIG_DIR / "dataset.yaml").get("names", {})
    if isinstance(names, list):
        return {i: str(n) for i, n in enumerate(names)}
    return {int(k): str(v) for k, v in names.items()}


def resolve_project_path(value: str | Path) -> Path:
    return _absolute(value).resolve()


def relative_to_project(path: str | Path) -> str:
    try:
        return Path(path).resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return str(path)


def copy_config_snapshot(destination: str | Path) -> Path:
    dest = ensure_dir(destination)
    for name in ("dataset.yaml", "model_config.yaml", "training_config.yaml",
                 "optimization_config.yaml", "evaluation_config.yaml"):
        src = CONFIG_DIR / name
        if src.exists():
            (dest / name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    return dest


ULTRALYTICS_CONFIG_DIR = PROJECT_ROOT / ".ultralytics_cfg"


def prepare_runtime() -> None:
    """Point Ultralytics at a project-local settings dir and use relative paths."""
    import os

    ULTRALYTICS_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("YOLO_CONFIG_DIR", str(ULTRALYTICS_CONFIG_DIR))
    os.environ.setdefault("MPLBACKEND", "Agg")
    threads = str(min(8, os.cpu_count() or 4))
    os.environ.setdefault("OMP_NUM_THREADS", threads)
    os.environ.setdefault("MKL_NUM_THREADS", threads)
    os.chdir(PROJECT_ROOT)
    try:
        import torch
        torch.set_num_threads(int(threads))
    except Exception:
        pass
