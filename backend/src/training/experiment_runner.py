"""Run one controlled YOLO training experiment and record its artifacts."""
from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from pathlib import Path

from src.models.model_factory import architecture_summary, create_model, model_spec
from src.models.model_registry import register_checkpoint
from src.preprocessing.augmentation import augmentation_config
from src.training.callbacks import EpochJsonlLogger
from src.utils.configuration import (ARTIFACTS_DIR, CONFIG_DIR, EXPERIMENTS_DIR,
                                     PROCESSED_DIR, PROJECT_ROOT, RESULTS_DIR,
                                     copy_config_snapshot, ensure_dir, load_json,
                                     load_yaml, prepare_runtime, save_json, save_yaml)
from src.utils.hardware_info import hardware_info
from src.utils.logging_utils import get_logger
from src.utils.reproducibility import seed_everything, sha256_file

DEFAULT_DATASET = PROCESSED_DIR / "dataset.yaml"

def _sequential_label_cache() -> None:
    """Avoid multiprocessing pipes that are blocked in restricted Windows hosts."""
    import ultralytics.data.base as base_module
    import ultralytics.data.dataset as dataset_module

    class _SequentialPool:
        def __init__(self, *args, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def imap(self, func, iterable):
            return map(func, iterable)

    dataset_module.ThreadPool = _SequentialPool
    base_module.ThreadPool = _SequentialPool



def training_arguments(name: str, model_key: str, overrides: dict) -> dict:
    cfg = load_yaml(CONFIG_DIR / "training_config.yaml")
    baseline = dict(cfg["baseline"])
    augment = dict(baseline.pop("augment", {}))
    augment.update(overrides.pop("augment", {}))
    args = dict(baseline)
    args.update(overrides)
    args.update({
        "data": str(DEFAULT_DATASET), "project": str(EXPERIMENTS_DIR), "name": name,
        "exist_ok": False, "seed": int(overrides.get("seed", cfg["seed"])),
        "deterministic": bool(cfg["deterministic"]), "device": cfg.get("device", "cpu"),
        "workers": int(cfg.get("workers", 4)), "cache": cfg.get("cache", "ram"),
        "amp": bool(cfg.get("amp", False)), "pretrained": True,
    })
    args.pop("augment", None)
    args.update(augmentation_config({"baseline": {"augment": augment}}))
    args["augment_config"] = augment
    return args



def _results_rows(path: Path) -> list[dict]:
    import csv
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    cleaned = []
    for row in rows:
        cleaned.append({k.strip(): (float(v) if v not in ("", None) else None)
                        for k, v in row.items() if k is not None})
    return cleaned


def _best_row(rows: list[dict]) -> dict:
    key = "metrics/mAP50-95(B)"
    candidates = [r for r in rows if r.get(key) is not None]
    return max(candidates, key=lambda r: r[key]) if candidates else (rows[-1] if rows else {})



def run_experiment(model_key: str, name: str, overrides: dict | None = None,
                   resume: bool = False) -> dict:
    prepare_runtime()
    _sequential_label_cache()
    cfg = load_yaml(CONFIG_DIR / "training_config.yaml")
    overrides = dict(overrides or {})
    args = training_arguments(name, model_key, overrides)
    augment = args.pop("augment_config")
    exp_dir = EXPERIMENTS_DIR / name
    if exp_dir.exists() and not resume:
        raise FileExistsError(f"Experiment {exp_dir} already exists; refusing to overwrite")
    ensure_dir(EXPERIMENTS_DIR)
    seed_everything(int(args["seed"]), bool(args["deterministic"]))
    logger = get_logger(f"train.{name}", RESULTS_DIR / "training_logs" / f"{name}.log")
    logger.info("Starting experiment %s with %s", name, model_key)
    if resume:
        from ultralytics import YOLO
        last_path = exp_dir / "weights" / "last.pt"
        if not last_path.exists():
            raise FileNotFoundError(f"Cannot resume; missing {last_path}")
        model, spec = YOLO(str(last_path)), model_spec(model_key)
        args["resume"] = True
    else:
        model, spec = create_model(model_key)
    initial_summary = architecture_summary(model)
    EpochJsonlLogger.attach(model, exp_dir / "epoch_metrics.jsonl")
    save_yaml({"model_key": model_key, "model_spec": spec,
               "architecture": initial_summary, "training_args": args,
               "augmentation": augment, "overrides": overrides},
              RESULTS_DIR / "training_logs" / f"{name}_resolved.yaml")
    started = datetime.now(timezone.utc).isoformat()
    t0 = time.perf_counter()
    try:
        result = model.train(**args)
    except Exception:
        logger.exception("Training failed for %s", name)
        save_json({"experiment": name, "status": "failed",
                   "model_key": model_key, "started": started},
                  RESULTS_DIR / "training_logs" / f"{name}_failed.json")
        raise
    duration = time.perf_counter() - t0
    summary = architecture_summary(model)
    trainer = getattr(model, "trainer", None)
    save_dir = Path(getattr(trainer, "save_dir", exp_dir))
    best = save_dir / "weights" / "best.pt"
    last = save_dir / "weights" / "last.pt"
    rows = _results_rows(save_dir / "results.csv")
    best_metrics = _best_row(rows)
    if not best.exists():
        raise FileNotFoundError(f"Expected best checkpoint at {best}")
    best_size_mb = best.stat().st_size / (1024 * 1024)
    metrics = {k: best_metrics.get(k) for k in (
        "metrics/precision(B)", "metrics/recall(B)", "metrics/mAP50(B)",
        "metrics/mAP50-95(B)", "train/box_loss", "train/cls_loss", "train/dfl_loss")}
    precision, recall = metrics["metrics/precision(B)"], metrics["metrics/recall(B)"]
    if precision is not None and recall is not None and precision + recall > 0:
        metrics["f1"] = 2 * precision * recall / (precision + recall)
    else:
        metrics["f1"] = None
    record = {
        "model_id": f"inspectiq-steel-{name}",
        "experiment": name, "model_key": model_key, "architecture": spec["id"],
        "model_family": spec["family"], "pretrained_checkpoint": spec["weights"],
        "status": "completed", "started": started,
        "finished": datetime.now(timezone.utc).isoformat(),
        "training_duration_sec": round(duration, 2),
        "epochs_requested": int(args["epochs"]), "epochs_completed": len(rows),
        "best_epoch": int(best_metrics.get("epoch", 0)) if best_metrics else None,
        "imgsz": int(args["imgsz"]), "batch": int(args["batch"]),
        "optimizer": args.get("optimizer"), "lr0": args.get("lr0"),
        "seed": int(args["seed"]), "device": args["device"],
        "dataset_version": "NEU-DET-processed-v1.0.0",
        "augmentation": augment, "val_metrics": metrics,
        "checkpoint": str(best), "last_checkpoint": str(last),
        "checkpoint_mb": round(best_size_mb, 3),
        "checkpoint_sha256": sha256_file(best), "architecture_summary": summary,
        "hardware": hardware_info(),
    }
    save_yaml({"experiment": name, "resolved_args": vars(trainer.args)
               if hasattr(trainer, "args") and hasattr(trainer.args, "__dict__")
               else args, "augmentation": augment},
              save_dir / "resolved_training.yaml")
    copy_config_snapshot(save_dir)
    record = register_checkpoint(record, best,
                                 ARTIFACTS_DIR / "checkpoints" / f"{name}_best.pt")
    save_json(record, save_dir / "experiment_record.json")
    index_path = RESULTS_DIR / "training_logs" / "experiments.json"
    index = load_json(index_path) if index_path.exists() else {"experiments": []}
    index["experiments"] = [e for e in index["experiments"] if e.get("experiment") != name]
    index["experiments"].append(record)
    save_json(index, index_path)
    logger.info("Completed %s: mAP50=%.4f mAP50-95=%.4f duration=%.1fs",
                name, metrics["metrics/mAP50(B)"] or 0,
                metrics["metrics/mAP50-95(B)"] or 0, duration)
    return record
