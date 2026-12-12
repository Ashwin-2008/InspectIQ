"""Generate the final measured-results reports from saved artifacts."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.utils.configuration import (ARTIFACTS_DIR, PROJECT_ROOT, RESULTS_DIR,
                                     load_json, save_json)


def _read(name, split):
    path = RESULTS_DIR / "evaluation" / name / f"{name}_{split}_metrics.json"
    return load_json(path) if path.exists() else None


def _cal(name):
    path = RESULTS_DIR / "evaluation" / name / f"{name}_calibration.json"
    return load_json(path) if path.exists() else None


def _bench(name):
    path = RESULTS_DIR / "benchmarks" / f"{name}_latency.json"
    return load_json(path) if path.exists() else None


def _experiments():
    path = RESULTS_DIR / "training_logs" / "experiments.json"
    return load_json(path)["experiments"] if path.exists() else []



def build_comparison(names: list[str], champion: str):
    exps = {e["experiment"]: e for e in _experiments()}
    rows, details = [], {}
    for name in names:
        val, test, cal, bench = _read(name, "val"), _read(name, "test"), _cal(name), _bench(name)
        exp = exps.get(name, {})
        if not val:
            continue
        o, m = val["overall"], val["map"]
        pt = (bench or {}).get("pytorch", {}).get("end_to_end", {})
        rows.append({"Model": name,
                     "ParamsM": round((exp.get("architecture_summary") or {}).get("parameters", 0) / 1e6, 2),
                     "SizeMB": val["model_size_mb"],
                     "TrainMin": round(exp.get("training_duration_sec", 0) / 60, 1),
                     "mAP50": m.get("map50"), "mAP50-95": m.get("map50_95"),
                     "Precision": o["precision"], "Recall": o["recall"],
                     "F1": o["f1"], "FNR": o["false_negative_rate"],
                     "Conf": val["operating_confidence"],
                     "p50ms": pt.get("median_ms"), "p95ms": pt.get("p95_ms")})
        details[name] = {"val": val, "test": test, "cal": cal, "bench": bench, "exp": exp}
    table = pd.DataFrame(rows)
    out = PROJECT_ROOT / "MODEL_COMPARISON.md"
    if table.empty:
        out.write_text("# Model comparison\n\nNo validation results found.\n", encoding="utf-8")
        return table
    lines = ["# InspectIQ Model Comparison", "",
             "All model selection and threshold calibration used validation data only. "
             "The test result is reported solely for the frozen champion.", "",
             "| " + " | ".join(table.columns) + " |",
             "|" + "|".join(["---"] * len(table.columns)) + "|"]
    for _, row in table.iterrows():
        cells = [f"{v:.4f}" if isinstance(v, float) else str(v) for v in row.values]
        lines.append("| " + " | ".join(cells) + " |")
    lines += ["", "## Interpretation", "",
              "Industrial priority is recall/FNR, not raw mAP alone. The champion was "
              "selected by validation score (0.45 recall + 0.25 F1 + 0.20 mAP50 + "
              "0.10 mAP50-95) with a precision gate; the complete ranking is in "
              "results/model_selection.json.", ""]
    chosen = details.get(champion)
    if chosen and chosen["test"]:
        tm, to = chosen["test"]["map"], chosen["test"]["overall"]
        tc = chosen["test"]["operating_confidence"]
        lines += ["## Frozen champion held-out test result", "",
                  f"**{champion}** at validation-calibrated confidence **{tc:.3f}**: "
                  f"mAP50 **{tm['map50']:.4f}**, mAP50-95 **{tm['map50_95']:.4f}**, "
                  f"precision **{to['precision']:.4f}**, recall **{to['recall']:.4f}**, "
                  f"F1 **{to['f1']:.4f}**, FNR **{to['false_negative_rate']:.4f}**.", "",
                  "| Test class | Precision | Recall | F1 | FN | FNR |",
                  "|---|---:|---:|---:|---:|---:|"]
        for cls, m in chosen["test"]["per_class"].items():
            lines.append(f"| {cls} | {m['precision']:.4f} | {m['recall']:.4f} | "
                         f"{m['f1']:.4f} | {m['fn']} | {m['false_negative_rate']:.4f} |")
    lines += ["", "## Deployment trade-off", "",
              "Smaller models reduce CPU latency and size but can lose fine-texture "
              "recall. The final recommendation weighs per-class recall, false "
              "negatives, and measured latency.", ""]
    out.write_text("\n".join(lines), encoding="utf-8")
    return table



def plot_comparison(table):
    if table.empty:
        return
    fig, ax = plt.subplots(figsize=(8.0, 4.2))
    x = list(range(len(table)))
    width = 0.27
    ax.bar([i - width for i in x], table["Recall"], width, label="Recall")
    ax.bar(x, table["F1"], width, label="F1")
    ax.bar([i + width for i in x], table["mAP50"], width, label="mAP50")
    ax.set_xticks(x, table["Model"], rotation=15)
    ax.set_ylim(0, 1.05)
    ax.legend()
    fig.tight_layout()
    out = RESULTS_DIR / "model_comparison" / "validation_comparison.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--champion", required=True)
    args = parser.parse_args()
    table = build_comparison(args.models, args.champion)
    plot_comparison(table)
    print(table.to_string(index=False))



def build_tracking():
    exps = _experiments()
    lines = ["# Experiment Tracking", "",
             "Validation metrics are the best-checkpoint values recorded by the "
             "trainer. The test set is never used for any decision.", "",
             "| Experiment | Model | imgsz | Epochs (done/req) | Best epoch | "
             "Duration (min) | P | R | mAP50 | mAP50-95 | F1 |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for e in exps:
        m = e.get("val_metrics", {})
        p, r = m.get("metrics/precision(B)"), m.get("metrics/recall(B)")
        lines.append(f"| {e['experiment']} | {e.get('architecture')} | {e.get('imgsz')} | "
                     f"{e.get('epochs_completed')}/{e.get('epochs_requested')} | "
                     f"{e.get('best_epoch')} | {round(e.get('training_duration_sec', 0)/60, 1)} | "
                     f"{p:.4f} | {r:.4f} | {m.get('metrics/mAP50(B)'):.4f} | "
                     f"{m.get('metrics/mAP50-95(B)'):.4f} | {m.get('f1'):.4f} |")
    lines += ["", "## Controlled optimization decisions", ""]
    for path in sorted((RESULTS_DIR / "training_logs").glob("*_comparison.json")):
        c = load_json(path)
        cmp = c["comparison"]
        lines += [f"- {c['candidate']} vs {c['baseline']}: promote="
                  f"**{cmp['promote']}**; delta={json.dumps(cmp['delta'])}."]
    lines += ["", "## Policy", "",
              "- Baseline: identical seed, split, optimizer, augmentation, and budget; "
              "only architecture size changes.",
              "- Optimization: one controlled factor at a time around the champion.",
              "- Champion selection and operating point: validation only.",
              "- Test: one final evaluation of the frozen champion.", ""]
    out = PROJECT_ROOT / "EXPERIMENT_TRACKING.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out
