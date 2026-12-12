"""Dataset statistics and analysis tables."""
from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from src.utils.configuration import ensure_dir, save_json
from src.preprocessing.visualization import plot_class_examples, plot_dataset_overview


def q(values: list[float], p: float) -> float | None:
    return float(np.percentile(values, p)) if values else None


def build_statistics(records, image_scan, class_names, duplicate_groups, audit) -> dict:
    image_counts = Counter(s["class_name"] for s in image_scan)
    object_counts, per_image = Counter(), []
    class_boxes = defaultdict(list)
    for rec in records:
        per_image.append(len(rec["boxes"]))
        for box in rec["boxes"]:
            object_counts[box.class_name] += 1
            class_boxes[box.class_name].append(box)
    per_class = {}
    for name in class_names:
        boxes = class_boxes[name]
        areas = [b.area_fraction * 100 for b in boxes]
        per_class[name] = {
            "images": image_counts[name], "objects": object_counts[name],
            "box_area_pct_mean": round(float(np.mean(areas)), 3) if areas else None,
            "box_area_pct_median": round(float(np.median(areas)), 3) if areas else None,
            "box_area_pct_min": round(min(areas), 3) if areas else None,
            "box_area_pct_max": round(max(areas), 3) if areas else None,
            "small_boxes_lt_1pct": sum(a < 1.0 for a in areas),
        }
    counts = [v for v in image_counts.values() if v > 0]
    imbalance = max(counts) / min(counts) if counts else None
    all_areas = [b.area_fraction * 100 for rec in records for b in rec["boxes"]]
    return {
        "total_images": len(image_scan),
        "total_annotated_objects": sum(object_counts.values()),
        "image_counts_per_class": dict(image_counts),
        "object_counts_per_class": dict(object_counts),
        "class_imbalance_max_min_ratio": round(imbalance, 4) if imbalance else None,
        "image_dimensions": dict(Counter(f"{s['width']}x{s['height']}" for s in image_scan)),
        "image_modes": dict(Counter(s["mode"] for s in image_scan)),
        "image_formats": dict(Counter(s["format"] for s in image_scan)),
        "corrupted_images": [s for s in image_scan if s.get("corrupt")],
        "objects_per_image_distribution": dict(Counter(per_image)),
        "box_area_fraction_pct_quantiles": {"p05": q(all_areas, 5),
                                            "p50": q(all_areas, 50),
                                            "p95": q(all_areas, 95)},
        "per_class": per_class, "duplicate_groups": duplicate_groups,
        "duplicate_image_count": sum(g["size"] for g in duplicate_groups),
        "annotation_audit": {k: v for k, v in audit.items() if k != "records"},
    }



def write_box_table(records, path) -> Path:
    rows = []
    for rec in records:
        for box in rec["boxes"]:
            row = box.to_dict()
            row.update({"image": Path(rec["image_path"]).name,
                        "source_split": rec.get("source_split", "")})
            rows.append(row)
    out = Path(path)
    ensure_dir(out.parent)
    pd.DataFrame(rows).to_csv(out, index=False)
    return out



def write_summary_report(stats, records, class_names, out_dir) -> tuple[Path, Path]:
    out = ensure_dir(out_dir)
    save_json(stats, out / "dataset_statistics.json")
    write_box_table(records, out / "bounding_boxes.csv")
    plot_dataset_overview(records, class_names, out / "class_and_box_distribution.png")
    plot_class_examples(records, class_names, out / "class_examples.png")
    lines = ["# NEU-DET Dataset Statistical Summary", "",
             f"- Total images: **{stats['total_images']}**",
             f"- Total annotated objects: **{stats['total_annotated_objects']}**",
             f"- Dimensions: {stats['image_dimensions']}",
             f"- Modes: {stats['image_modes']}",
             f"- Formats: {stats['image_formats']}",
             f"- Class imbalance max/min: {stats['class_imbalance_max_min_ratio']}",
             f"- Corrupted images: {len(stats['corrupted_images'])}",
             f"- Duplicate groups: {len(stats['duplicate_groups'])}", "",
             "## Class summary", "",
             "| Class | Images | Objects | Mean box area % | Small boxes <1% |",
             "|---|---:|---:|---:|---:|"]
    for name in class_names:
        row = stats["per_class"][name]
        lines.append(f"| {name} | {row['images']} | {row['objects']} | "
                     f"{row['box_area_pct_mean']} | {row['small_boxes_lt_1pct']} |")
    lines += ["", "![Dataset overview](class_and_box_distribution.png)", "",
              "![Classes](class_examples.png)", ""]
    report = out / "dataset_statistics.md"
    report.write_text("\n".join(lines), encoding="utf-8")
    return report, out / "dataset_statistics.json"
