"""CLI for a single controlled InspectIQ training experiment."""
from __future__ import annotations

import argparse
import json
import os

from src.models.model_factory import model_catalog
from src.training.experiment_runner import run_experiment
from src.utils.configuration import CONFIG_DIR, load_yaml


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train one InspectIQ YOLO experiment")
    parser.add_argument("--model", required=True, choices=["nano", "small", "medium"])
    parser.add_argument("--name", required=True, help="Unique experiment name")
    parser.add_argument("--profile", default=None,
                        help="Named experiment profile from config/training_config.yaml")
    parser.add_argument("--epochs", type=int)
    parser.add_argument("--imgsz", type=int)
    parser.add_argument("--batch", type=int)
    parser.add_argument("--lr0", type=float)
    parser.add_argument("--patience", type=int)
    parser.add_argument("--optimizer")
    parser.add_argument("--device", default=None)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--augment-json", default=None)
    parser.add_argument("--resume", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    os.environ.setdefault("OMP_NUM_THREADS", str(os.cpu_count() or 4))
    cfg = load_yaml(CONFIG_DIR / "training_config.yaml")
    overrides = {}
    if args.profile:
        profiles = cfg.get("experiments", {})
        if args.profile not in profiles:
            raise SystemExit(f"Unknown profile {args.profile!r}; available: {sorted(profiles)}")
        profile = dict(profiles[args.profile])
        profile.pop("description", None)
        overrides.update(profile)
    for key in ("epochs", "imgsz", "batch", "lr0", "patience", "optimizer", "device", "seed"):
        value = getattr(args, key)
        if value is not None:
            overrides[key] = value
    if args.augment_json:
        overrides["augment"] = json.loads(args.augment_json)
    record = run_experiment(args.model, args.name, overrides, resume=args.resume)
    print(json.dumps({"experiment": record["experiment"],
                      "best_epoch": record["best_epoch"],
                      "metrics": record["val_metrics"],
                      "checkpoint": record["checkpoint"]}, indent=2))


if __name__ == "__main__":
    main()
