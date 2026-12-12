

"""Build final measured-results reports from saved artifacts."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.utils.configuration import ARTIFACTS_DIR, PROJECT_ROOT, RESULTS_DIR, load_json


def _read(name, split):
    path = RESULTS_DIR / "evaluation" / name / (name + "_" + split + "_metrics.json")
    return load_json(path) if path.exists() else None


def _bench(name):
    path = RESULTS_DIR / "benchmarks" / (name + "_latency.json")
    return load_json(path) if path.exists() else None


def _experiments():
    path = RESULTS_DIR / "training_logs" / "experiments.json"
    if not path.exists():
        return []
    return [e for e in load_json(path)["experiments"]
            if not str(e.get("experiment", "")).startswith("smoke")]


def build_training_report(names, champion):
    sel_path = RESULTS_DIR / "model_selection.json"
    selection = load_json(sel_path) if sel_path.exists() else {}
    stats_path = RESULTS_DIR / "dataset_analysis" / "dataset_statistics.json"
    stats = load_json(stats_path) if stats_path.exists() else {}
    man_path = PROJECT_ROOT / "data" / "processed" / "dataset_manifest.json"
    manifest = load_json(man_path) if man_path.exists() else {}
    lines = ["# InspectIQ Training Report", "",
             "Generated from saved artifacts; every value is measured in this pipeline.",
             "", "## Dataset", ""]
    if stats:
        lines.append("- Images: **" + str(stats.get("total_images")) + "**")
        lines.append("- Annotated defects: **" + str(stats.get("total_annotated_objects")) + "**")
        lines.append("- Images per class: " + str(stats.get("image_counts_per_class")))
        lines.append("- Objects per class: " + str(stats.get("object_counts_per_class")))
        lines.append("- Image sizes: " + str(stats.get("image_dimensions")))
        lines.append("- Duplicate groups: **" + str(len(stats.get("duplicate_groups", []))) + "**")
        lines.append("- Corrupted images: " + str(len(stats.get("corrupted_images", []))))
        lines.append("")
    if manifest:
        lines.append("- Split counts: " + str(manifest["counts"]))
        lines.append("- Split boxes: " + str(manifest["box_counts"]))
        lines.append("")
    lines += ["## Setup", "",
              "- Architectures: YOLO11 Nano / Small / Medium, COCO-pretrained.",
              "- Device: CPU (no CUDA device present on this host).",
              "- Baselines share split, seed, optimizer, augmentation, and a 10-epoch budget.",
              "", "## Experiments", "",
              "| Experiment | Params (M) | Epochs | Best | Min | mAP50 | mAP50-95 | P | R | F1 |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for e in [x for x in _experiments() if x.get("experiment") in set(names)]:
        m = e.get("val_metrics", {})
        params = ((e.get("architecture_summary") or {}).get("parameters") or 0) / 1e6
        lines.append("| {} | {:.2f} | {}/{} | {} | {:.1f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} |".format(
            e["experiment"], params, e.get("epochs_completed"), e.get("epochs_requested"),
            e.get("best_epoch"), e.get("training_duration_sec", 0) / 60,
            m.get("metrics/mAP50(B)") or 0, m.get("metrics/mAP50-95(B)") or 0,
            m.get("metrics/precision(B)") or 0, m.get("metrics/recall(B)") or 0,
            m.get("f1") or 0))
    lines += ["", "## Validation operating-point results", "",
              "| Model | Conf | TP | FP | FN | P | R | F1 | FNR | mAP50 | mAP50-95 |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name in names:
        val = _read(name, "val")
        if not val:
            continue
        o, m = val["overall"], val["map"]
        lines.append("| {} | {:.3f} | {} | {} | {} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} |".format(
            name, val["operating_confidence"], o["tp"], o["fp"], o["fn"],
            o["precision"], o["recall"], o["f1"], o["false_negative_rate"],
            m["map50"], m["map50_95"]))
    lines += ["", "### Per-class validation performance", "",
              "| Model | Class | P | R | F1 | FN | FNR |",
              "|---|---|---:|---:|---:|---:|---:|"]
    for name in names:
        val = _read(name, "val")
        if not val:
            continue
        for cls, cm in val["per_class"].items():
            lines.append("| {} | {} | {:.4f} | {:.4f} | {:.4f} | {} | {:.4f} |".format(
                name, cls, cm["precision"], cm["recall"], cm["f1"], cm["fn"],
                cm["false_negative_rate"]))
    lines += ["", "## Champion selection (validation only)", ""]
    if selection:
        lines.append("Champion: **" + str(selection.get("champion")) + "**")
        lines.append("")
        lines.append(selection.get("criterion", ""))
        lines.append("")
        for row in selection.get("ranking", []):
            o = row["overall"]
            lines.append("- {}: score {:.4f}, P {:.4f}, R {:.4f}, F1 {:.4f}, mAP50 {:.4f}".format(
                row["name"], row["score"], o["precision"], o["recall"], o["f1"], row["map50"]))
    test = _read(champion, "test")
    if test:
        tm, to = test["map"], test["overall"]
        lines += ["", "## Frozen champion held-out test", "",
                  "**{}** at validation-calibrated confidence **{:.3f}**: mAP50 **{:.4f}**, mAP50-95 **{:.4f}**, precision **{:.4f}**, recall **{:.4f}**, F1 **{:.4f}**, FNR **{:.4f}**.".format(
                      champion, test["operating_confidence"], tm["map50"], tm["map50_95"],
                      to["precision"], to["recall"], to["f1"], to["false_negative_rate"]), "",
                  "| Test class | P | R | F1 | FN | FNR |",
                  "|---|---:|---:|---:|---:|---:|"]
        for cls, cm in test["per_class"].items():
            lines.append("| {} | {:.4f} | {:.4f} | {:.4f} | {} | {:.4f} |".format(
                cls, cm["precision"], cm["recall"], cm["f1"], cm["fn"],
                cm["false_negative_rate"]))
    lines += ["", "## Deployment measurements", ""]
    for name in names:
        bench = _bench(name) or {}
        pt = (bench.get("pytorch") or {}).get("end_to_end", {})
        onnx = (bench.get("onnx") or {}).get("end_to_end", {})
        if pt:
            lines.append("- {}: PyTorch p50 {:.2f} ms, p95 {:.2f} ms; ONNX p50 {:.2f} ms; ONNX FPS {:.1f}.".format(
                name, pt.get("median_ms", 0), pt.get("p95_ms", 0),
                onnx.get("median_ms", 0), (bench.get("onnx") or {}).get("throughput_fps", 0)))
    lines += ["", "CPU-only end-to-end batch-1 timing includes preprocessing, inference, and NMS.",
              "GPU, INT8, TensorRT, and OpenVINO were not validated and are not claimed.", ""]
    lines += ["## Limitations", "",
              "- CPU-only 10-epoch study on 1,260 training images; not a production qualification.",
              "- Group-aware split prevents leakage but leaves class skew from large duplicate groups.",
              "- NEU-DET is clean, centered, grayscale imagery; site shift is unmeasured.", ""]
    out = PROJECT_ROOT / "TRAINING_REPORT.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def build_tracking(names):
    exps = [x for x in _experiments() if x.get("experiment") in set(names)]
    lines = ["# Experiment Tracking", "",
             "Validation metrics are the best-checkpoint values recorded by the trainer. "
             "The test set is never used for any decision.", "",
             "| Experiment | Model | imgsz | Epochs (done/req) | Best | Min | P | R | mAP50 | mAP50-95 | F1 |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for e in exps:
        m = e.get("val_metrics", {})
        lines.append("| {} | {} | {} | {}/{} | {} | {:.1f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} |".format(
            e["experiment"], e.get("architecture"), e.get("imgsz"),
            e.get("epochs_completed"), e.get("epochs_requested"), e.get("best_epoch"),
            e.get("training_duration_sec", 0) / 60,
            m.get("metrics/precision(B)") or 0, m.get("metrics/recall(B)") or 0,
            m.get("metrics/mAP50(B)") or 0, m.get("metrics/mAP50-95(B)") or 0,
            m.get("f1") or 0))
    lines += ["", "## Controlled optimization decisions", ""]
    for path in sorted((RESULTS_DIR / "training_logs").glob("*_comparison.json")):
        c = load_json(path)
        cmp = c["comparison"]
        lines.append("- {} vs {}: promote=**{}**; delta={}".format(
            c["candidate"], c["baseline"], cmp["promote"], json.dumps(cmp["delta"])))
    lines += ["", "## Policy", "",
              "- Baseline: identical split, seed, optimizer, augmentation, and epoch "
              "budget; only architecture size changes.",
              "- Optimization: one controlled factor at a time around the champion.",
              "- Champion selection and operating point: validation only.",
              "- Test: one final evaluation of the frozen champion.", ""]
    out = PROJECT_ROOT / "EXPERIMENT_TRACKING.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def build_comparison(names, champion):
    exps = {e["experiment"]: e for e in _experiments()}
    rows = []
    for name in names:
        val = _read(name, "val")
        if not val:
            continue
        exp = exps.get(name, {})
        bench = _bench(name) or {}
        pt = (bench.get("pytorch") or {}).get("end_to_end") or {}
        o, m = val["overall"], val["map"]
        rows.append({"Model": name,
                     "ParamsM": round(((exp.get("architecture_summary") or {}).get("parameters") or 0) / 1e6, 2),
                     "SizeMB": val["model_size_mb"],
                     "TrainMin": round((exp.get("training_duration_sec") or 0) / 60, 1),
                     "mAP50": m.get("map50"), "mAP50-95": m.get("map50_95"),
                     "Precision": o["precision"], "Recall": o["recall"], "F1": o["f1"],
                     "FNR": o["false_negative_rate"], "Conf": val["operating_confidence"],
                     "p50ms": pt.get("median_ms"), "p95ms": pt.get("p95_ms")})
    table = pd.DataFrame(rows)
    out = PROJECT_ROOT / "MODEL_COMPARISON.md"
    if table.empty:
        out.write_text("# Model comparison\n\nNo validation results found yet.\n", encoding="utf-8")
        return table
    lines = ["# InspectIQ Model Comparison", "",
             "Model selection and threshold calibration used validation data only. The test result is reported solely for the frozen champion.", "",
             "| " + " | ".join(table.columns) + " |",
             "|" + "|".join(["---"] * len(table.columns)) + "|"]
    for _, row in table.iterrows():
        cells = ["{:.4f}".format(v) if isinstance(v, float) else str(v) for v in row.values]
        lines.append("| " + " | ".join(cells) + " |")
    lines += ["", "## Per-class validation recall / FNR", "",
              "| Class | " + " | ".join(names) + " |",
              "|---|" + "|".join(["---"] * len(names)) + "|"]
    class_names = []
    for name in names:
        val = _read(name, "val")
        if val:
            for cls in val.get("per_class", {}):
                if cls not in class_names:
                    class_names.append(cls)
    for cls in class_names:
        row = [cls]
        for name in names:
            val = _read(name, "val") or {}
            cm = val.get("per_class", {}).get(cls)
            row.append("n/a" if not cm else "{:.3f} / {:.3f}".format(
                cm["recall"], cm["false_negative_rate"]))
        lines.append("| " + " | ".join(row) + " |")
    lines += ["", "Cells are `recall / FNR`; the lowest per-class recall drives the industrial recommendation.", ""]
    lines += ["", "## Interpretation", "",
              "Industrial priority is defect recall and false-negative rate, not raw mAP alone. Champion selection scored validation runs with 0.45 recall + 0.25 F1 + 0.20 mAP50 + 0.10 mAP50-95 under a 0.70 precision gate; the full ranking is in results/model_selection.json.", ""]
    test = _read(champion, "test")
    if test:
        tm, to = test["map"], test["overall"]
        lines += ["## Frozen champion held-out test result", "",
                  "**{}** at validation-calibrated confidence **{:.3f}**: mAP50 **{:.4f}**, mAP50-95 **{:.4f}**, precision **{:.4f}**, recall **{:.4f}**, F1 **{:.4f}**, FNR **{:.4f}**.".format(
                      champion, test["operating_confidence"], tm["map50"], tm["map50_95"],
                      to["precision"], to["recall"], to["f1"], to["false_negative_rate"]), "",
                  "| Test class | Precision | Recall | F1 | FN | FNR |",
                  "|---|---:|---:|---:|---:|---:|"]
        for cls, m in test["per_class"].items():
            lines.append("| {} | {:.4f} | {:.4f} | {:.4f} | {} | {:.4f} |".format(
                cls, m["precision"], m["recall"], m["f1"], m["fn"], m["false_negative_rate"]))
    nano = next((n for n in names if n.endswith("n_baseline")), None)
    lines += ["", "## Integration recommendation", ""]
    lines.append("- Frozen champion for accuracy review: **" + champion + "**.")
    if nano and nano != champion:
        nv, cv = _read(nano, "val"), _read(champion, "val")
        if nv and cv:
            gap = cv["overall"]["f1"] - nv["overall"]["f1"]
            lines.append("- Throughput fallback: **{}** is {:.2f} MB versus {:.2f} MB and has validation F1 {:.4f} versus {:.4f} (gap {:.4f}).".format(
                nano, nv["model_size_mb"], cv["model_size_mb"], nv["overall"]["f1"],
                cv["overall"]["f1"], gap))
            if gap <= 0.03:
                lines.append("- If CPU latency dominates, Nano is the better trade-off at this data scale; validate its per-class recall before use.")
    lines += ["- Serve with ONNX Runtime CPU at batch 1; use the validation-calibrated confidence.",
              "- Keep human review for low-confidence and safety-critical misses; log model version, image hash, class, and confidence.",
              "- Recalibrate and revalidate on site imagery before autonomous rejection.", ""]
    lines += ["", "## Known limits", "",
              "- CPU-only measurement; GPU and INT8 latency are not claimed.",
              "- NEU-DET is a small grayscale benchmark; treat test numbers as an internal holdout estimate, not a production guarantee.", ""]
    out.write_text("\n".join(lines), encoding="utf-8")
    return table


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--champion", required=True)
    args = parser.parse_args()
    build_tracking(args.models)
    build_training_report(args.models, args.champion)
    build_comparison(args.models, args.champion)
    print("Reports written: TRAINING_REPORT.md, MODEL_COMPARISON.md, EXPERIMENT_TRACKING.md")


if __name__ == "__main__":
    main()
