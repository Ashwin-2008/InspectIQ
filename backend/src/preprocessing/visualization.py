"""Dataset and prediction visualizations."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from src.utils.configuration import ensure_dir

COLORS = ["#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4", "#00bcd4"]


def _font(size: int = 14):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except Exception:
        return ImageFont.load_default()


def draw_boxes(image_path: str | Path, boxes: list[dict], output_path: str | Path,
               title: str | None = None) -> Path:
    """Draw xyxy boxes; each needs class_id, class_name and optional confidence."""
    image = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(image)
    for box in boxes:
        color = COLORS[int(box.get("class_id", 0)) % len(COLORS)]
        xyxy = [box["xmin"], box["ymin"], box["xmax"], box["ymax"]]
        draw.rectangle(xyxy, outline=color, width=2)
        label = box.get("class_name", str(box.get("class_id")))
        if box.get("confidence") is not None:
            label += f" {float(box['confidence']):.2f}"
        draw.text((xyxy[0] + 2, max(0, xyxy[1] - 14)), label, fill=color, font=_font(12))
    out = Path(output_path)
    ensure_dir(out.parent)
    image.save(out)
    return out



def plot_dataset_overview(records: list[dict], class_names: list[str],
                          output_path: str | Path) -> Path:
    counts = {name: 0 for name in class_names}
    areas, widths, heights = [], [], []
    for record in records:
        for box in record.get("boxes", []):
            counts[box.class_name] += 1
            areas.append(box.area_fraction * 100)
            widths.append(box.width)
            heights.append(box.height)
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
    axes[0].bar(list(counts), list(counts.values()), color="#4363d8")
    axes[0].set_title("Annotated defects per class")
    axes[0].tick_params(axis="x", rotation=30)
    axes[1].hist(areas, bins=25, color="#e6194b")
    axes[1].set_title("Box area (% of image)")
    axes[1].set_xlabel("area fraction (%)")
    axes[2].scatter(widths, heights, s=9, alpha=0.4, color="#3cb44b")
    axes[2].set_title("Bounding-box dimensions")
    axes[2].set_xlabel("width (px)")
    axes[2].set_ylabel("height (px)")
    fig.tight_layout()
    out = Path(output_path)
    ensure_dir(out.parent)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out



def plot_class_examples(records: list[dict], class_names: list[str],
                        output_path: str | Path, per_class: int = 3) -> Path:
    selected = {name: [] for name in class_names}
    for record in records:
        if not record.get("boxes"):
            continue
        name = record["boxes"][0].class_name
        if len(selected[name]) < per_class:
            selected[name].append(record)
    fig, axes = plt.subplots(len(class_names), per_class,
                             figsize=(3.0 * per_class, 2.3 * len(class_names)))
    axes = np.atleast_2d(axes)
    for row, name in enumerate(class_names):
        for col in range(per_class):
            ax = axes[row, col]
            ax.axis("off")
            if col >= len(selected[name]):
                continue
            record = selected[name][col]
            ax.imshow(Image.open(record["image_path"]).convert("RGB"))
            for box in record["boxes"]:
                ax.add_patch(Rectangle((box.xmin, box.ymin), box.width, box.height,
                                       fill=False, edgecolor="#00ff66", linewidth=1.4))
            ax.set_title(name.replace("_", " "), fontsize=8)
    fig.tight_layout()
    out = Path(output_path)
    ensure_dir(out.parent)
    fig.savefig(out, dpi=140)
    plt.close(fig)
    return out
