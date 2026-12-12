"""Controlled, validation-only optimization of the champion architecture."""
from __future__ import annotations

import argparse
from pathlib import Path

from src.training.experiment_runner import run_experiment
from src.utils.configuration import RESULTS_DIR, load_json, load_yaml, save_json


def candidate_profiles() -> dict:
    return load_yaml("config/training_config.yaml").get("experiments", {})


def compare_validation(baseline: dict, candidate: dict) -> dict:
    b, c = baseline.get("val_metrics", {}), candidate.get("val_metrics", {})
    keys = ["metrics/mAP50(B)", "metrics/mAP50-95(B)", "metrics/precision(B)",
            "metrics/recall(B)", "f1"]
    delta = {key: (None if b.get(key) is None or c.get(key) is None
                   else round(float(c[key]) - float(b[key]), 5)) for key in keys}
    major_recall_drop = delta["metrics/recall(B)"] is not None and delta["metrics/recall(B)"] < -0.03
    improved = (delta["metrics/mAP50-95(B)"] or 0) > 0.002 and not major_recall_drop
    return {"delta": delta, "promote": bool(improved),
            "rule": "Promote only if mAP50-95 improves by >0.002 without >0.03 recall loss."}


def run_profile(model_key: str, profile_name: str, baseline_experiment: str) -> dict:
    profiles = candidate_profiles()
    if profile_name not in profiles:
        raise KeyError(f"Unknown profile {profile_name}; options {sorted(profiles)}")
    overrides = dict(profiles[profile_name])
    overrides.pop("description", None)
    candidate_name = f"yolov11{model_key[0]}_{profile_name}"
    record = run_experiment(model_key, candidate_name, overrides)
    baseline_path = RESULTS_DIR / "training_logs" / "experiments.json"
    index = load_json(baseline_path)
    baseline = next((e for e in index["experiments"]
                     if e["experiment"] == baseline_experiment), None)
    comparison = compare_validation(baseline or {}, record)
    save_json({"candidate": candidate_name, "profile": profile_name,
               "baseline": baseline_experiment, "comparison": comparison},
              RESULTS_DIR / "training_logs" / f"{candidate_name}_comparison.json")
    return {"record": record, "comparison": comparison}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, choices=["nano", "small", "medium"])
    parser.add_argument("--profile", required=True)
    parser.add_argument("--baseline", required=True)
    args = parser.parse_args()
    result = run_profile(args.model, args.profile, args.baseline)
    print(result["comparison"])
