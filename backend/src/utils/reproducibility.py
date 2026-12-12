"""Reproducible seeds, hashes, and dataset fingerprints."""
from __future__ import annotations

import hashlib
import os
import random
from pathlib import Path
from typing import Iterable

import numpy as np


def seed_everything(seed: int = 42, deterministic: bool = True) -> None:
    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    np.random.seed(seed)
    try:
        import torch
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
        if deterministic:
            torch.backends.cudnn.deterministic = True
            torch.backends.cudnn.benchmark = False
            os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    except ImportError:
        pass


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fingerprint(paths: Iterable[str | Path]) -> str:
    """Stable fingerprint over relative paths and file hashes."""
    entries = sorted((str(Path(p).name), sha256_file(p)) for p in paths)
    digest = hashlib.sha256()
    for name, value in entries:
        digest.update(f"{name}:{value}\n".encode("utf-8"))
    return digest.hexdigest()


def file_inventory(root: str | Path, suffixes: set[str] | None = None) -> list[dict]:
    root = Path(root)
    rows = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if suffixes and p.suffix.lower() not in suffixes:
            continue
        rows.append({"path": p.relative_to(root).as_posix(), "bytes": p.stat().st_size,
                     "sha256": sha256_file(p)})
    return rows
