"""Ultralytics callbacks that persist per-epoch training telemetry."""
from __future__ import annotations

import json
import time
from pathlib import Path

from src.utils.configuration import ensure_dir


class EpochJsonlLogger:
    def __init__(self, log_path: str | Path):
        self.path = Path(log_path)
        self.started = time.perf_counter()
        self.last = self.started

    def __call__(self, trainer) -> None:
        now = time.perf_counter()
        epoch_time = getattr(trainer, "epoch_time", None)
        if not isinstance(epoch_time, (int, float)):
            epoch_time = now - self.last
        self.last = now
        metrics = {k: float(v) for k, v in getattr(trainer, "metrics", {}).items()
                   if isinstance(v, (int, float))}
        lr = None
        optimizer = getattr(trainer, "optimizer", None)
        if optimizer and optimizer.param_groups:
            lr = float(optimizer.param_groups[0].get("lr", 0.0))
        row = {"epoch": int(getattr(trainer, "epoch", -1)) + 1,
               "epoch_time_s": round(float(epoch_time), 3),
               "elapsed_s": round(now - self.started, 3),
               "lr": lr, "metrics": metrics,
               "best_fitness": getattr(trainer, "best_fitness", None)}
        ensure_dir(self.path.parent)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")

    @staticmethod
    def attach(model, log_path: str | Path) -> EpochJsonlLogger:
        logger = EpochJsonlLogger(log_path)
        model.add_callback("on_fit_epoch_end", logger)
        return logger
