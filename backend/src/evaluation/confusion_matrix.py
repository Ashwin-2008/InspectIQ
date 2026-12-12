"""Detection confusion matrix including background and class confusion."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import seaborn as sns
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.evaluation.metrics import iou_xyxy
from src.utils.configuration import ensure_dir


def build_confusion_matrix(images: list[dict], class_names: list[str],
                           threshold: float, iou_threshold: float = 0.5):
    n = len(class_names)
    matrix = np.zeros((n + 1, n + 1), dtype=int)
    for image in images:
        preds = sorted([p for p in image["predictions"] if p["confidence"] >= threshold],
                       key=lambda p: -p["confidence"])
        gts = list(image["ground_truths"])
        used_gt, used_pred = set(), set()
        for p_idx, pred in enumerate(preds):
            candidates = [(iou_xyxy(pred, gt), idx) for idx, gt in enumerate(gts)
                          if idx not in used_gt]
            best_iou, best_idx = max(candidates) if candidates else (0.0, None)
            if best_idx is not None and best_iou >= iou_threshold:
                matrix[gts[best_idx]["class_id"], pred["class_id"]] += 1
                used_gt.add(best_idx)
                used_pred.add(p_idx)
            else:
                matrix[n, pred["class_id"]] += 1
                used_pred.add(p_idx)
        for idx in range(len(gts)):
            if idx not in used_gt:
                matrix[gts[idx]["class_id"], n] += 1
    labels = class_names + ["background"]
    return matrix, labels


def save_confusion_matrix(matrix, labels, output_dir, title="Validation confusion matrix"):
    out = ensure_dir(output_dir)
    df = pd.DataFrame(matrix, index=[f"gt_{x}" for x in labels],
                      columns=[f"pred_{x}" for x in labels])
    df.to_csv(out / "confusion_matrix.csv")
    fig, ax = plt.subplots(figsize=(8.2, 6.6))
    sns.heatmap(matrix, annot=True, fmt="d", cmap="Blues", cbar=False,
                xticklabels=labels, yticklabels=labels, ax=ax)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Ground truth")
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(out / "confusion_matrix.png", dpi=160)
    plt.close(fig)
    return out / "confusion_matrix.png"
