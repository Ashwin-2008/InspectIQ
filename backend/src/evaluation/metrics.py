"""Detection matching, per-class metrics, and operating-point selection."""
from __future__ import annotations


def iou_xyxy(a: dict, b: dict) -> float:
    ix1 = max(a["xmin"], b["xmin"])
    iy1 = max(a["ymin"], b["ymin"])
    ix2 = min(a["xmax"], b["xmax"])
    iy2 = min(a["ymax"], b["ymax"])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0:
        return 0.0
    area_a = max(0.0, a["xmax"] - a["xmin"]) * max(0.0, a["ymax"] - a["ymin"])
    area_b = max(0.0, b["xmax"] - b["xmin"]) * max(0.0, b["ymax"] - b["ymin"])
    return inter / (area_a + area_b - inter)


def match_image(predictions: list[dict], ground_truths: list[dict],
                iou_threshold: float = 0.5) -> dict:
    """Greedy class-aware matching at one confidence threshold."""
    used, tp, fp, conf_tp, conf_fp, pairs = set(), 0, 0, [], [], []
    for pred in sorted(predictions, key=lambda p: -p["confidence"]):
        candidates = [(iou_xyxy(pred, gt), idx) for idx, gt in enumerate(ground_truths)
                      if idx not in used and gt["class_id"] == pred["class_id"]]
        best_iou, best_idx = max(candidates) if candidates else (0.0, None)
        if best_idx is not None and best_iou >= iou_threshold:
            used.add(best_idx)
            tp += 1
            conf_tp.append(pred["confidence"])
            pairs.append({"prediction": pred, "gt": ground_truths[best_idx],
                          "iou": round(float(best_iou), 5)})
        else:
            fp += 1
            conf_fp.append(pred["confidence"])
    return {"tp": tp, "fp": fp, "fn": len(ground_truths) - len(used),
            "confidence_tp": conf_tp, "confidence_fp": conf_fp, "matched": pairs}



def evaluate_at_threshold(images: list[dict], class_names: list[str],
                          threshold: float, iou_threshold: float = 0.5) -> dict:
    per_class = {name: {"tp": 0, "fp": 0, "fn": 0, "confidence_tp": [],
                        "confidence_fp": []} for name in class_names}
    image_matches = []
    for image in images:
        row = {"image_id": image.get("image_id"), "classes": {}}
        for class_id, name in enumerate(class_names):
            preds = [p for p in image["predictions"]
                     if p["class_id"] == class_id and p["confidence"] >= threshold]
            gts = [g for g in image["ground_truths"] if g["class_id"] == class_id]
            match = match_image(preds, gts, iou_threshold)
            for key in ("tp", "fp", "fn"):
                per_class[name][key] += match[key]
            per_class[name]["confidence_tp"].extend(match["confidence_tp"])
            per_class[name]["confidence_fp"].extend(match["confidence_fp"])
            row["classes"][name] = match
        image_matches.append(row)
    result = {"threshold": threshold, "iou_threshold": iou_threshold}
    totals = {"tp": 0, "fp": 0, "fn": 0}
    for name, counts in per_class.items():
        tp, fp, fn = counts["tp"], counts["fp"], counts["fn"]
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        result[name] = {"tp": tp, "fp": fp, "fn": fn,
                        "precision": round(precision, 6), "recall": round(recall, 6),
                        "f1": round(2 * precision * recall / (precision + recall), 6)
                        if precision + recall else 0.0,
                        "false_negative_rate": round(fn / (tp + fn), 6) if tp + fn else None,
                        "mean_confidence_tp": round(sum(counts["confidence_tp"]) /
                                                   len(counts["confidence_tp"]), 6)
                        if counts["confidence_tp"] else None}
        for key in totals:
            totals[key] += counts[key]
    tp, fp, fn = totals["tp"], totals["fp"], totals["fn"]
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    result["overall"] = {"tp": tp, "fp": fp, "fn": fn,
                         "precision": round(precision, 6), "recall": round(recall, 6),
                         "f1": round(2 * precision * recall / (precision + recall), 6)
                         if precision + recall else 0.0,
                         "false_negative_rate": round(fn / (tp + fn), 6) if tp + fn else None}
    result["image_matches"] = image_matches
    return result



def confidence_sweep(images: list[dict], class_names: list[str],
                     start: float = 0.05, stop: float = 0.75, step: float = 0.025,
                     beta: float = 2.0, iou_threshold: float = 0.5) -> list[dict]:
    thresholds, value = [], start
    while value <= stop + 1e-9:
        thresholds.append(round(value, 4))
        value += step
    rows = []
    for threshold in thresholds:
        metrics = evaluate_at_threshold(images, class_names, threshold, iou_threshold)
        overall = metrics["overall"]
        p, r = overall["precision"], overall["recall"]
        fbeta = ((1 + beta ** 2) * p * r / (beta ** 2 * p + r)) if p + r else 0.0
        rows.append({"threshold": threshold, "precision": p, "recall": r,
                     "f1": overall["f1"], f"f{beta:g}": round(fbeta, 6),
                     "tp": overall["tp"], "fp": overall["fp"], "fn": overall["fn"]})
    return rows


def select_operating_point(curves: list[dict], beta: float = 2.0,
                           min_precision: float = 0.70) -> dict:
    key = f"f{beta:g}"
    feasible = [r for r in curves if r["precision"] >= min_precision]
    pool = feasible or curves
    chosen = max(pool, key=lambda r: (r[key], r["recall"], r["threshold"]))
    return {"threshold": chosen["threshold"], "mode": "precision_floored"
            if feasible else "max_fbeta_no_feasible_floor",
            "min_precision": min_precision, "beta": beta,
            "validation_precision": chosen["precision"],
            "validation_recall": chosen["recall"], "validation_f2": chosen[key]}
