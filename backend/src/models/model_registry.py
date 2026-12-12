"""Persistent registry for trained checkpoints and metadata."""
from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path

from src.utils.configuration import ARTIFACTS_DIR, ensure_dir, load_json, save_json
from src.utils.reproducibility import sha256_file

REGISTRY_PATH = ARTIFACTS_DIR / "model_registry.json"


def load_registry() -> dict:
    if REGISTRY_PATH.exists():
        return load_json(REGISTRY_PATH)
    return {"models": [], "updated_at": None}


def register_checkpoint(record: dict, checkpoint: str | Path | None = None,
                        destination: str | Path | None = None) -> dict:
    entry = dict(record)
    if checkpoint:
        source = Path(checkpoint)
        if not source.exists():
            raise FileNotFoundError(source)
        if destination:
            dest = ensure_dir(Path(destination).parent) / Path(destination).name
            shutil.copy2(source, dest)
            entry["checkpoint"] = str(dest)
        else:
            entry["checkpoint"] = str(source)
        entry["size_bytes"] = Path(entry["checkpoint"]).stat().st_size
        entry["sha256"] = sha256_file(entry["checkpoint"])
    entry["registered_at"] = datetime.now(timezone.utc).isoformat()
    registry = load_registry()
    registry["models"] = [m for m in registry["models"]
                          if m.get("model_id") != entry.get("model_id")]
    registry["models"].append(entry)
    registry["updated_at"] = entry["registered_at"]
    save_json(registry, REGISTRY_PATH)
    return entry
