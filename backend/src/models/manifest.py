"""Assemble the auditable deployment manifest and model card."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from src.utils.configuration import (ARTIFACTS_DIR, RESULTS_DIR, ensure_dir,
                                     load_json, save_json)
from src.utils.hardware_info import hardware_info
from src.utils.reproducibility import sha256_file


def _metrics(name: str, split: str):
    path = RESULTS_DIR / "evaluation" / name / f"{name}_{split}_metrics.json"
    return load_json(path) if path.exists() else None


def _calibration(name: str):
    path = RESULTS_DIR / "evaluation" / name / f"{name}_calibration.json"
    return load_json(path) if path.exists() else None


def _onnx(name: str):
    path = ARTIFACTS_DIR / "models" / f"{name}.onnx"
    meta = path.with_suffix(".onnx.json")
    return ({"path": str(path), "sha256": sha256_file(path),
             "size_mb": round(path.stat().st_size / 1048576, 3),
             "validation": load_json(meta) if meta.exists() else None}
            if path.exists() else None)



def build_manifest(model_names: list[str], champion: str, role_map: dict,
                   recommendation: str, output=None) -> dict:
    experiments = {row["experiment"]: row
                   for row in load_json(RESULTS_DIR / "training_logs" /
                                        "experiments.json")["experiments"]}
    champion_record = experiments.get(champion, {})
    input_size = int(champion_record.get("imgsz", 256))
    models = []
    for name in model_names:
        checkpoint = ARTIFACTS_DIR / "checkpoints" / f"{name}_best.pt"
        record = experiments.get(name, {})
        models.append({
            "name": name, "role": role_map.get(name, "baseline"),
            "checkpoint": str(checkpoint) if checkpoint.exists() else None,
            "checkpoint_sha256": sha256_file(checkpoint) if checkpoint.exists() else None,
            "checkpoint_mb": round(checkpoint.stat().st_size / 1048576, 3)
            if checkpoint.exists() else None,
            "architecture": record.get("architecture"),
            "parameters": record.get("architecture_summary", {}).get("parameters"),
            "training_duration_sec": record.get("training_duration_sec"),
            "best_epoch": record.get("best_epoch"),
            "epochs_completed": record.get("epochs_completed"),
            "imgsz": record.get("imgsz"), "seed": record.get("seed"),
            "validation": _metrics(name, "val"), "test": _metrics(name, "test"),
            "calibration": _calibration(name), "onnx": _onnx(name)})
    manifest = {
        "schema_version": "1.0.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": {"name": "NEU-DET", "classes": 6,
                    "processed_version": "NEU-DET-processed-v1.0.0",
                    "split": "group-aware stratified 70/15/15",
                    "test_policy": "held out until final champion evaluation"},
        "preprocessing": {"letterbox": True, "color_order": "RGB",
                          "normalization": "0-1", "input_size": input_size,
                          "batch": 1, "nms": "class-aware NMS, conf threshold from calibration"},
        "models": models, "champion": champion,
        "integration_recommendation": recommendation,
        "hardware": hardware_info(),
        "limitations": [
            "NEU-DET has 200x200 grayscale images; results do not guarantee "
            "performance on production cameras or unseen defect types.",
            "INT8/TensorRT were not validated because no accelerator or "
            "calibration study was completed.",
            "The original dataset had no test split; the test set was created "
            "once from pooled original data and used only at the end."]}
    path = Path(output) if output else ARTIFACTS_DIR / "model_manifest.json"
    save_json(manifest, path)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--champion", required=True)
    parser.add_argument("--recommendation", default="")
    args = parser.parse_args()
    roles = {name: ("champion" if name == args.champion else "baseline")
             for name in args.models}
    print(build_manifest(args.models, args.champion, roles, args.recommendation))
