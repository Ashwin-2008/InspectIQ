"""Select the champion from validation-only measurements."""
from __future__ import annotations

import argparse
from pathlib import Path

from src.utils.configuration import RESULTS_DIR, ensure_dir, load_json, save_json


def load_candidates(names: list[str]) -> list[dict]:
    rows = []
    for name in names:
        root = RESULTS_DIR / "evaluation" / name
        metrics_path = root / f"{name}_val_metrics.json"
        cal_path = root / f"{name}_calibration.json"
        if not metrics_path.exists() or not cal_path.exists():
            raise FileNotFoundError(f"Missing validation artifacts for {name}")
        metrics, cal = load_json(metrics_path), load_json(cal_path)
        rows.append({"name": name, "metrics": metrics, "calibration": cal,
                     "overall": metrics["overall"], "per_class": metrics["per_class"],
                     "map50": metrics["map"]["map50"],
                     "map50_95": metrics["map"]["map50_95"],
                     "size_mb": metrics["model_size_mb"]})
    return rows


def select(rows: list[dict]) -> dict:
    for row in rows:
        o = row["overall"]
        row["selection_score"] = round(
            0.45 * o["recall"] + 0.25 * o["f1"] + 0.20 * row["map50"] +
            0.10 * row["map50_95"], 6)
        row["precision_floor_met"] = o["precision"] >= 0.70
    ranked = sorted(rows, key=lambda r: (r["precision_floor_met"], r["selection_score"],
                                         r["overall"]["recall"]), reverse=True)
    champion = ranked[0]
    return {"criterion": ("Validation-only industrial rank: 0.45 recall + 0.25 F1 + "
                          "0.20 mAP50 + 0.10 mAP50-95; precision floor 0.70 used as "
                          "a deployability gate, not as a test signal."),
            "ranking": [{"name": r["name"], "score": r["selection_score"],
                         "precision_floor_met": r["precision_floor_met"],
                         "overall": r["overall"], "map50": r["map50"],
                         "map50_95": r["map50_95"], "size_mb": r["size_mb"]}
                        for r in ranked],
            "champion": champion["name"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", required=True)
    args = parser.parse_args()
    result = select(load_candidates(args.models))
    save_json(result, RESULTS_DIR / "model_selection.json")
    print(result)
