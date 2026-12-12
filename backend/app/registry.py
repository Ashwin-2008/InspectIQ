"""Disk discovery + registry synchronization for trained inspection models."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from . import storage
from .config import (CHECKPOINT_DIR, CLASS_NAMES, DEFAULT_CHAMPION_MODEL,
                     DEFAULT_ACTIVE_MODEL, MODEL_CATALOG, MODELS_DIR, RESULTS_DIR)


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _calibration_path(model_id: str) -> Path:
    directory = RESULTS_DIR / "evaluation" / model_id
    canonical = directory / f"{model_id}_calibration.json"
    # The downloaded Colab results were preserved with this suffix during the
    # non-destructive merge and are the authoritative Colab evaluation.
    imported = sorted(directory.glob(f"{model_id}_calibration.from-results-zip-*.json"))
    return imported[-1] if imported else canonical


def _metrics(model_id: str) -> tuple[dict, dict, dict]:
    calibration = _read_json(_calibration_path(model_id))
    test = _read_json(RESULTS_DIR / "evaluation" / f"{model_id}_test" / f"{model_id}_test_metrics.json")
    benchmark = _read_json(RESULTS_DIR / "benchmarks" / f"{model_id}_latency.json")
    overall = test.get("overall") or {}
    map_metrics = test.get("map") or {}
    metrics = {
        "precision": overall.get("precision"),
        "recall": overall.get("recall"),
        "f1": overall.get("f1"),
        "map50": map_metrics.get("map50"),
        "map50_95": map_metrics.get("map50_95"),
        "false_negative_rate": overall.get("false_negative_rate"),
        "split": "test",
        "image_count": test.get("image_count"),
        "per_class": test.get("per_class", {}),
        "per_class_map50_95": map_metrics.get("per_class_map50_95", {}),
    }
    validation = {
        "precision": calibration.get("validation_precision"),
        "recall": calibration.get("validation_recall"),
        "f2": calibration.get("validation_f2"),
        "split": "validation",
        "image_count": calibration.get("images"),
    }
    latency = {
        "p50_ms": (benchmark.get("onnx") or {}).get("end_to_end", {}).get("median_ms"),
        "p95_ms": (benchmark.get("onnx") or {}).get("end_to_end", {}).get("p95_ms"),
        "fps": (benchmark.get("onnx") or {}).get("throughput_fps"),
        "source": "measured" if benchmark else None,
    }
    return metrics, validation, latency


def discover_models() -> list[dict]:
    models: list[dict] = []
    for model_id, catalog in MODEL_CATALOG.items():
        checkpoint = CHECKPOINT_DIR / catalog["checkpoint"]
        onnx_path = MODELS_DIR / catalog["onnx"]
        calibration = _read_json(_calibration_path(model_id))
        test_path = RESULTS_DIR / "evaluation" / f"{model_id}_test" / f"{model_id}_test_metrics.json"
        metrics, validation, latency = _metrics(model_id)
        checkpoint_size = round(checkpoint.stat().st_size / 1048576, 3) if checkpoint.exists() else None
        onnx_size = round(onnx_path.stat().st_size / 1048576, 3) if onnx_path.exists() else None
        available = onnx_path.exists() and checkpoint.exists()
        status = "available" if available else ("onnx_missing" if checkpoint.exists() else "checkpoint_missing")
        mtime = checkpoint.stat().st_mtime if checkpoint.exists() else onnx_path.stat().st_mtime if onnx_path.exists() else None
        registered_at = (
            datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat() if mtime else None
        )
        models.append({
            "id": model_id,
            "name": catalog["name"],
            "architecture": catalog["architecture"],
            "version": catalog["version"],
            "params_m": catalog["params_m"],
            "imgsz": catalog["imgsz"],
            "checkpoint_path": str(checkpoint.relative_to(CHECKPOINT_DIR.parent.parent)) if checkpoint.exists() else None,
            "onnx_path": str(onnx_path.relative_to(MODELS_DIR.parent.parent)) if onnx_path.exists() else None,
            "checkpoint_size_mb": checkpoint_size,
            "onnx_size_mb": onnx_size,
            "size_mb": onnx_size or checkpoint_size,
            "supported_industry": catalog["industry"],
            "classes": CLASS_NAMES,
            "confidence_threshold": calibration.get("threshold"),
            "metrics": metrics,
            "validation": validation,
            "latency": latency,
            "training": {
                "dataset": catalog["trained_on"],
                "epochs": catalog["trained_epochs"],
                "input_size": catalog["imgsz"],
                "pretrained": True,
            },
            "evaluation": {
                "test_metrics_path": str(test_path.relative_to(RESULTS_DIR.parent)) if test_path.exists() else None,
                "calibration_path": str(_calibration_path(model_id).relative_to(RESULTS_DIR.parent)) if calibration else None,
            },
            "registered_at": registered_at,
            "status": status,
            "is_champion": model_id == DEFAULT_CHAMPION_MODEL,
            "sha256": _sha256(checkpoint),
            "onnx_sha256": _sha256(onnx_path),
        })
    return models


def refresh_registry() -> list[dict]:
    storage.sync_models(discover_models())
    return storage.list_models()


def list_models() -> list[dict]:
    models = storage.list_models()
    if not models:
        models = refresh_registry()
    return models


def get_model(model_id: str) -> dict | None:
    return storage.get_model(model_id)


def model_path(model_id: str) -> Path | None:
    model = storage.get_model(model_id)
    if not model or not model["onnx_path"]:
        return None
    path = MODELS_DIR.parent.parent / model["onnx_path"]
    return path if path.exists() else None


def checkpoint_path(model_id: str) -> Path | None:
    model = storage.get_model(model_id)
    if not model or not model["checkpoint_path"]:
        return None
    path = CHECKPOINT_DIR.parent.parent / model["checkpoint_path"]
    return path if path.exists() else None


def get_active_model() -> dict | None:
    model = storage.get_active_model()
    if model:
        return model
    models = refresh_registry()
    return next((item for item in models if item["id"] == DEFAULT_ACTIVE_MODEL), None) or (
        models[0] if models else None
    )


def service_metadata() -> dict:
    active = get_active_model()
    return {
        "name": "InspectIQ Industrial Visual Quality Assurance",
        "version": "1.0.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": {"name": "NEU-DET", "classes": 6, "images": 1800},
        "champion": DEFAULT_CHAMPION_MODEL,
        "active_model": active["id"] if active else None,
        "class_names": CLASS_NAMES,
        "policy": "Provisional human-review gate; configurable via config/decision_rules.yaml",
    }
