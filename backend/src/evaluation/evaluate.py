"""Evaluate a trained InspectIQ detector at an industrial operating point."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image

from src.evaluation.confusion_matrix import build_confusion_matrix, save_confusion_matrix
from src.evaluation.metrics import (confidence_sweep, evaluate_at_threshold,
                                    select_operating_point)
from src.utils.configuration import (ARTIFACTS_DIR, CONFIG_DIR, PROCESSED_DIR, RESULTS_DIR,
                                     ensure_dir, load_json, load_yaml, save_json,
                                     relative_to_project)
from src.utils.configuration import prepare_runtime

prepare_runtime()
from src.utils.logging_utils import get_logger

CLASS_NAMES = ["crazing", "inclusion", "patches", "pitted_surface",
               "rolled-in_scale", "scratches"]


def load_ground_truth(split: str) -> list[dict]:
    images = []
    image_dir = PROCESSED_DIR / "images" / split
    label_dir = PROCESSED_DIR / "labels" / split
    for image_path in sorted(image_dir.glob("*.jpg")):
        with Image.open(image_path) as img:
            width, height = img.size
        gts = []
        label_path = label_dir / f"{image_path.stem}.txt"
        if label_path.exists():
            for line in label_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                cls, cx, cy, bw, bh = line.split()
                cx, cy, bw, bh = map(float, (cx, cy, bw, bh))
                gts.append({"class_id": int(cls),
                            "xmin": (cx - bw / 2) * width, "ymin": (cy - bh / 2) * height,
                            "xmax": (cx + bw / 2) * width, "ymax": (cy + bh / 2) * height})
        images.append({"image_id": image_path.stem, "image_path": str(image_path),
                       "width": width, "height": height, "ground_truths": gts,
                       "predictions": []})
    return images



def collect_predictions(model_path: str | Path, images: list[dict], imgsz: int = 320,
                        conf: float = 0.01, iou: float = 0.45) -> dict:
    from ultralytics import YOLO
    model = YOLO(str(model_path))
    if list(model.names.values()) != CLASS_NAMES:
        raise ValueError(f"Model classes {list(model.names.values())} do not match {CLASS_NAMES}")
    results = model.predict([item["image_path"] for item in images], imgsz=imgsz,
                            conf=conf, iou=iou, device="cpu", verbose=False, stream=True)
    for item, result in zip(images, results):
        boxes = result.boxes
        if boxes is None or len(boxes) == 0:
            item["predictions"] = []
            continue
        xyxy = boxes.xyxy.cpu().numpy()
        cls = boxes.cls.cpu().numpy().astype(int)
        confs = boxes.conf.cpu().numpy()
        item["predictions"] = [
            {"class_id": int(c), "class_name": CLASS_NAMES[int(c)],
             "confidence": round(float(p), 6), "xmin": float(b[0]), "ymin": float(b[1]),
             "xmax": float(b[2]), "ymax": float(b[3])}
            for b, c, p in zip(xyxy, cls, confs)]
    return {"model": str(model_path), "class_names": list(model.names.values()),
            "images": images}



def run_map(model_path: str | Path, split: str, imgsz: int = 320,
            out_dir: str | Path | None = None) -> dict:
    from ultralytics import YOLO
    out_dir = ensure_dir(out_dir or (RESULTS_DIR / "evaluation" / "ultralytics_val"))
    model = YOLO(str(model_path))
    metrics = model.val(data=str(PROCESSED_DIR / "dataset.yaml"), split=split,
                        imgsz=imgsz, conf=0.001, iou=0.6, plots=False,
                        project=str(out_dir), name=split, exist_ok=True, verbose=False)
    box = metrics.box
    ap_index = [int(i) for i in getattr(box, "ap_class_index", [])]
    maps = [float(x) for x in getattr(box, "maps", [])]
    per_class = {CLASS_NAMES[i]: round(maps[pos], 6) for pos, i in enumerate(ap_index)
                 if i < len(CLASS_NAMES) and pos < len(maps)}
    return {"map50": round(float(box.map50), 6), "map50_95": round(float(box.map), 6),
            "per_class_map50_95": per_class,
            "fitness": round(float(getattr(metrics, "fitness", 0.0)), 6)}



def calibration_settings() -> dict:
    return load_yaml(CONFIG_DIR / "evaluation_config.yaml")


def plot_calibration(curves: list[dict], chosen: dict, out_path: Path) -> None:
    df = pd.DataFrame(curves)
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    ax.plot(df["threshold"], df["precision"], label="Precision", color="#4363d8")
    ax.plot(df["threshold"], df["recall"], label="Recall", color="#e6194b")
    ax.plot(df["threshold"], df["f2"], label="F2", color="#3cb44b")
    ax.axvline(chosen["threshold"], color="black", linestyle="--",
               label=f"Operating point {chosen['threshold']:.3f}")
    ax.set_xlabel("Confidence threshold")
    ax.set_ylabel("Score")
    ax.set_title("Validation precision/recall/F2 calibration")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    ensure_dir(out_path.parent)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def calibrate(images: list[dict], name: str, out_dir: str | Path) -> dict:
    cfg = calibration_settings()
    sweep = cfg["confidence_sweep"]
    sel = cfg["industrial_selection"]
    curves = confidence_sweep(images, CLASS_NAMES, sweep["start"], sweep["stop"],
                              sweep["step"], beta=sel["beta"], iou_threshold=cfg["iou_match"])
    chosen = select_operating_point(curves, beta=sel["beta"],
                                    min_precision=sel["min_precision"])
    out = ensure_dir(out_dir)
    pd.DataFrame(curves).to_csv(out / f"{name}_validation_confidence_sweep.csv", index=False)
    plot_calibration(curves, chosen, out / f"{name}_validation_calibration.png")
    chosen.update({"model": name, "split": "val", "images": len(images),
                   "selection_config": sel})
    save_json(chosen, out / f"{name}_calibration.json")
    return chosen



def plot_operating_point(metrics: dict, images: list[dict], name: str, split: str,
                         out_dir: Path) -> None:
    names = CLASS_NAMES
    p = [metrics[n]["precision"] for n in names]
    r = [metrics[n]["recall"] for n in names]
    f1 = [metrics[n]["f1"] for n in names]
    x = np.arange(len(names))
    width = 0.26
    fig, ax = plt.subplots(figsize=(8.4, 4.4))
    ax.bar(x - width, p, width, label="Precision", color="#4363d8")
    ax.bar(x, r, width, label="Recall", color="#e6194b")
    ax.bar(x + width, f1, width, label="F1", color="#3cb44b")
    ax.set_xticks(x, [n.replace("_", " ") for n in names], rotation=20)
    ax.set_ylim(0, 1.05)
    ax.set_title(f"{name} - {split} operating point")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_dir / f"{name}_{split}_per_class_metrics.png", dpi=150)
    plt.close(fig)
    tp_conf, fp_conf = [], []
    for image in metrics["image_matches"]:
        for cls in image["classes"].values():
            tp_conf.extend(cls["confidence_tp"])
            fp_conf.extend(cls["confidence_fp"])
    fig, ax = plt.subplots(figsize=(7.4, 4.2))
    bins = np.linspace(0, 1, 31)
    ax.hist(tp_conf, bins=bins, alpha=0.65, label="True positives", color="#3cb44b")
    ax.hist(fp_conf, bins=bins, alpha=0.65, label="False positives", color="#e6194b")
    ax.set_xlabel("Confidence")
    ax.set_ylabel("Box count")
    ax.set_title(f"{name} - {split} confidence distribution")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_dir / f"{name}_{split}_confidence_histogram.png", dpi=150)
    plt.close(fig)



def evaluate_and_save(model_path: str | Path, split: str, threshold: float, name: str,
                      imgsz: int = 320, out_dir: str | Path | None = None,
                      compute_map: bool = True) -> dict:
    if split == "test" and not compute_map:
        raise ValueError("Final test evaluation must include mAP.")
    out = ensure_dir(out_dir or (RESULTS_DIR / "evaluation" / name))
    images = load_ground_truth(split)
    collect_predictions(model_path, images, imgsz=imgsz)
    metrics = evaluate_at_threshold(images, CLASS_NAMES, threshold, iou_threshold=0.5)
    matrix, labels = build_confusion_matrix(images, CLASS_NAMES, threshold, 0.5)
    save_confusion_matrix(matrix, labels, out / "confusion_matrix",
                          title=f"{name} - {split} confusion matrix @ {threshold:.3f}")
    plot_operating_point(metrics, images, name, split, out)
    map_metrics = run_map(model_path, split, imgsz, out / "ultralytics_val") if compute_map else {}
    size_mb = Path(model_path).stat().st_size / (1024 * 1024)
    result = {"model": name, "model_path": str(model_path), "split": split,
              "image_count": len(images), "operating_confidence": threshold,
              "iou_match": 0.5, "model_size_mb": round(size_mb, 3),
              "map": map_metrics, "overall": metrics["overall"],
              "per_class": {n: metrics[n] for n in CLASS_NAMES},
              "confusion_matrix": matrix.tolist(), "confusion_labels": labels,
              "predictions": [{"image_id": im["image_id"], "image_path": im["image_path"],
                               "ground_truths": im["ground_truths"],
                               "predictions": im["predictions"]} for im in images]}
    save_json(result, out / f"{name}_{split}_metrics.json")
    table = ["| Class | Precision | Recall | F1 | FN | FN rate |",
             "|---|---:|---:|---:|---:|---:|"]
    for cls in CLASS_NAMES:
        m = metrics[cls]
        table.append(f"| {cls} | {m['precision']:.4f} | {m['recall']:.4f} | "
                     f"{m['f1']:.4f} | {m['fn']} | {m['false_negative_rate']:.4f} |")
    o = metrics["overall"]
    table.append(f"| **Overall** | {o['precision']:.4f} | {o['recall']:.4f} | "
                 f"{o['f1']:.4f} | {o['fn']} | {o['false_negative_rate']:.4f} |")
    lines = [f"# {name} - {split} evaluation", "",
             f"Operating confidence: **{threshold:.3f}** | images: **{len(images)}** | "
             f"model: {size_mb:.2f} MB", "",
             f"mAP@50: **{map_metrics.get('map50')}** | "
             f"mAP@50:95: **{map_metrics.get('map50_95')}**", "", *table, "",
             "![Confusion matrix](confusion_matrix/confusion_matrix.png)",
             f"![Per-class metrics]({name}_{split}_per_class_metrics.png)",
             f"![Confidence]({name}_{split}_confidence_histogram.png)", ""]
    (out / f"{name}_{split}_report.md").write_text("\n".join(lines), encoding="utf-8")
    return result



def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate an InspectIQ detector")
    parser.add_argument("--model", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--split", default="val", choices=["val", "test"])
    parser.add_argument("--imgsz", type=int, default=320)
    parser.add_argument("--conf", type=float, default=None)
    parser.add_argument("--calibrate", action="store_true")
    parser.add_argument("--out", default=None)
    parser.add_argument("--no-map", action="store_true")
    args = parser.parse_args()
    out = ensure_dir(args.out or (RESULTS_DIR / "evaluation" / args.name))
    if args.calibrate:
        if args.split != "val":
            raise SystemExit("Calibration is validation-only; test must remain untouched.")
        images = load_ground_truth("val")
        collect_predictions(args.model, images, imgsz=args.imgsz)
        chosen = calibrate(images, args.name, out)
        print(json.dumps(chosen, indent=2))
        return
    if args.split == "test" and args.conf is None:
        raise SystemExit("A validation-calibrated --conf is required for the final test run.")
    threshold = args.conf if args.conf is not None else 0.25
    result = evaluate_and_save(args.model, args.split, threshold, args.name,
                               imgsz=args.imgsz, out_dir=out, compute_map=not args.no_map)
    print(json.dumps({"model": args.name, "split": args.split,
                      "mAP50": result["map"].get("map50"),
                      "mAP50-95": result["map"].get("map50_95"),
                      "overall": result["overall"]}, indent=2))


if __name__ == "__main__":
    main()
