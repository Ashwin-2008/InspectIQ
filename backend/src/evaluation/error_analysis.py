"""Categorise detection failures and export qualitative evidence images."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from src.evaluation.metrics import iou_xyxy
from src.preprocessing.visualization import COLORS
from src.utils.configuration import RESULTS_DIR, ensure_dir, load_json, load_yaml, save_json
from src.utils.configuration import prepare_runtime

prepare_runtime()

CLASS_NAMES = ["crazing", "inclusion", "patches", "pitted_surface",
               "rolled-in_scale", "scratches"]


def _font(size=12):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except Exception:
        return ImageFont.load_default()


def annotate(image_path, gts, preds, threshold, output_path, title=""):
    image = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(image)
    for gt in gts:
        draw.rectangle([gt["xmin"], gt["ymin"], gt["xmax"], gt["ymax"]],
                       outline="#00ff66", width=1)
        draw.text((gt["xmin"] + 1, gt["ymin"] + 1),
                  "GT " + CLASS_NAMES[gt["class_id"]][:11], fill="#00ff66", font=_font(9))
    for pred in preds:
        if pred["confidence"] < threshold:
            continue
        color = COLORS[pred["class_id"] % len(COLORS)]
        draw.rectangle([pred["xmin"], pred["ymin"], pred["xmax"], pred["ymax"]],
                       outline=color, width=2)
        draw.text((pred["xmin"] + 1, max(0, pred["ymin"] - 11)),
                  f"{CLASS_NAMES[pred['class_id']][:10]} {pred['confidence']:.2f}",
                  fill=color, font=_font(8))
    out = ensure_dir(Path(output_path).parent) / Path(output_path).name
    image.save(out)
    return out



def analyse_predictions(metrics_path, output_dir=None, limit=12):
    payload = load_json(metrics_path)
    threshold = payload["operating_confidence"]
    name = payload["model"]
    out = ensure_dir(output_dir or (RESULTS_DIR / "error_analysis" / f"{name}_test"))
    for sub in ("correct", "false_negative", "false_positive", "misclassification"):
        ensure_dir(out / sub)
    counts = Counter()
    per_class_fn, per_class_fp = Counter(), Counter()
    examples = defaultdict(list)
    contrast = defaultdict(lambda: {"tp": [], "fn": []})
    for image in payload["predictions"]:
        gts = image["ground_truths"]
        preds = [p for p in image["predictions"] if p["confidence"] >= threshold]
        used_gt, used_pred, matched_gt = set(), set(), set()
        for pred_i, pred in enumerate(sorted(preds, key=lambda p: -p["confidence"])):
            options = [(iou_xyxy(pred, gt), gi) for gi, gt in enumerate(gts)
                       if gi not in used_gt and gt["class_id"] == pred["class_id"]]
            best_iou, best_gi = max(options) if options else (0.0, None)
            if best_gi is not None and best_iou >= 0.5:
                used_gt.add(best_gi)
                matched_gt.add(best_gi)
                used_pred.add(pred_i)
        missed = []
        for gi, gt in enumerate(gts):
            if gi in used_gt:
                continue
            options = [(iou_xyxy(p, gt), pi) for pi, p in enumerate(preds)
                       if pi not in used_pred]
            best_iou, best_pi = max(options) if options else (0.0, None)
            if best_pi is not None and best_iou >= 0.5 and \
                    preds[best_pi]["class_id"] != gt["class_id"]:
                used_pred.add(best_pi)
                counts["misclassification"] += 1
                examples["misclassification"].append((image["image_path"], gts, preds))
            else:
                if best_pi is not None and best_iou >= 0.5:
                    used_pred.add(best_pi)
                missed.append(gt)
                counts["false_negative"] += 1
                per_class_fn[CLASS_NAMES[gt["class_id"]]] += 1
                examples["false_negative"].append((image["image_path"], gts, preds))
        for pi, pred in enumerate(preds):
            if pi not in used_pred:
                counts["false_positive"] += 1
                per_class_fp[CLASS_NAMES[pred["class_id"]]] += 1
                examples["false_positive"].append((image["image_path"], gts, preds))
        if matched_gt:
            counts["correct"] += 1
            examples["correct"].append((image["image_path"], gts, preds))
    return payload, threshold, out, counts, per_class_fn, per_class_fp, examples



def contact_sheet(paths, output_path, cols=4, thumb=260):
    if not paths:
        return None
    rows = (len(paths) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * thumb, rows * thumb), "white")
    for idx, path in enumerate(paths):
        with Image.open(path) as image:
            image = image.convert("RGB")
            image.thumbnail((thumb, thumb))
            x = (idx % cols) * thumb + (thumb - image.width) // 2
            y = (idx // cols) * thumb + (thumb - image.height) // 2
            sheet.paste(image, (x, y))
    sheet.save(output_path)
    return output_path


def run_error_analysis(metrics_path, limit=12):
    payload, threshold, out, counts, class_fn, class_fp, examples = \
        analyse_predictions(metrics_path, limit=limit)
    saved = defaultdict(list)
    for kind in ("correct", "false_negative", "false_positive", "misclassification"):
        seen = set()
        for image_path, gts, preds in examples[kind]:
            if image_path in seen or len(saved[kind]) >= limit:
                continue
            seen.add(image_path)
            filename = f"{Path(image_path).stem}_{kind}.jpg"
            path = annotate(image_path, gts, preds, threshold, out / kind / filename)
            saved[kind].append(str(path))
        contact_sheet([Path(p) for p in saved[kind]], out / f"{kind}_contact_sheet.jpg")
    summary = {"model": payload["model"], "split": "test",
               "operating_confidence": threshold,
               "false_negative_boxes": counts["false_negative"],
               "false_positive_boxes": counts["false_positive"],
               "misclassification_boxes": counts["misclassification"],
               "images_with_a_correct_detection": counts["correct"],
               "false_negatives_by_class": dict(class_fn),
               "false_positives_by_class": dict(class_fp),
               "examples": saved}
    save_json(summary, out / "error_analysis_summary.json")
    lines = ["# Error analysis - " + payload["model"], "",
             f"Operating confidence: {threshold:.3f}", "",
             f"- False-negative boxes: **{counts['false_negative']}**",
             f"- False-positive boxes: **{counts['false_positive']}**",
             f"- Misclassified boxes: **{counts['misclassification']}**", "",
             "## False negatives by class", ""]
    for name in CLASS_NAMES:
        lines.append(f"- {name}: {class_fn[name]}")
    lines += ["", "Qualitative examples are in the per-type folders and contact sheets."]
    (out / "error_analysis.md").write_text("\n".join(lines), encoding="utf-8")
    return summary



if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--metrics", required=True)
    parser.add_argument("--limit", type=int, default=12)
    args = parser.parse_args()
    print(run_error_analysis(args.metrics, args.limit))
