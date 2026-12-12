"""Convert audited NEU-DET VOC annotations into a YOLO dataset."""
from __future__ import annotations

import shutil
from pathlib import Path

from src.data.annotation_validator import CLASS_NAMES
from src.data.dataset_splitter import make_split, write_split
from src.utils.configuration import (DATA_DIR, PROCESSED_DIR, ensure_dir, load_json,
                                     save_json, save_yaml)
from src.utils.reproducibility import sha256_file


def yolo_line(box, class_id: int) -> str:
    if isinstance(box, dict):
        cx, cy, width, height = box["to_yolo"] if "to_yolo" in box else (
            ((box["xmin"] + box["xmax"]) / 2) / box["image_width"],
            ((box["ymin"] + box["ymax"]) / 2) / box["image_height"],
            (box["xmax"] - box["xmin"]) / box["image_width"],
            (box["ymax"] - box["ymin"]) / box["image_height"])
    else:
        cx, cy, width, height = box
    if not all(0.0 <= v <= 1.0 for v in (cx, cy, width, height)):
        raise ValueError(f"Normalised box outside [0,1]: {(cx, cy, width, height)}")
    if width <= 0 or height <= 0:
        raise ValueError("Empty normalised box")
    return f"{class_id} {cx:.6f} {cy:.6f} {width:.6f} {height:.6f}"


def build_processed_dataset(inventory_path=None, seed: int = 42) -> dict:
    if (PROCESSED_DIR / "dataset_manifest.json").exists():
        raise FileExistsError(
            f"Processed dataset already exists at {PROCESSED_DIR}; refusing to overwrite.")
    inventory_path = inventory_path or DATA_DIR / "dataset_analysis" / "image_inventory.json"
    inventory = load_json(inventory_path)
    manifest = make_split(inventory, seed=seed)
    by_path = {row["path"]: row for row in inventory}
    names = {i: name for i, name in enumerate(CLASS_NAMES)}
    for split in ("train", "val", "test"):
        ensure_dir(PROCESSED_DIR / "images" / split)
        ensure_dir(PROCESSED_DIR / "labels" / split)
    processed = []
    for split, entries in manifest["images"].items():
        for entry in entries:
            row = by_path[entry["path"]]
            source = Path(row["path"])
            class_name = row["class_name"]
            dest_image = PROCESSED_DIR / "images" / split / source.name
            dest_label = PROCESSED_DIR / "labels" / split / f"{source.stem}.txt"
            if dest_image.exists() or dest_label.exists():
                raise FileExistsError(f"Refusing to overwrite {dest_image}")
            shutil.copy2(source, dest_image)
            lines = []
            for box in row["boxes"]:
                if box["class_name"] not in CLASS_NAMES:
                    raise ValueError(f"Unknown box class in {source.name}")
                lines.append(yolo_line(box, CLASS_NAMES.index(box["class_name"])))
            class_id = CLASS_NAMES.index(class_name)
            class_ids = sorted({CLASS_NAMES.index(b["class_name"]) for b in row["boxes"]})
            dest_label.write_text("\n".join(lines) + "\n", encoding="utf-8")
            processed.append({"split": split,
                              "image": dest_image.relative_to(PROCESSED_DIR).as_posix(),
                              "label": dest_label.relative_to(PROCESSED_DIR).as_posix(),
                              "source_image": row["path"],
                              "source_annotation": row["annotation_path"],
                              "class_id": class_id, "class_name": class_name,
                              "class_ids_present": class_ids,
                              "boxes": len(lines), "image_sha256": row["sha256"],
                              "label_sha256": sha256_file(dest_label)})
    write_split(manifest, PROCESSED_DIR)
    save_yaml({"path": PROCESSED_DIR.resolve().as_posix(), "train": "images/train",
               "val": "images/val", "test": "images/test", "nc": len(CLASS_NAMES),
               "names": names}, PROCESSED_DIR / "dataset.yaml")
    result = {"dataset_version": "NEU-DET-processed-v1.0.0",
              "source": "NEU-DET (original train+validation pooled)",
              "seed": seed, "class_names": names,
              "counts": {s: sum(p["split"] == s for p in processed)
                         for s in ("train", "val", "test")},
              "box_counts": {s: sum(p["boxes"] for p in processed if p["split"] == s)
                             for s in ("train", "val", "test")},
              "images": processed}
    save_json(result, PROCESSED_DIR / "dataset_manifest.json")
    save_json({"dataset_version": "NEU-DET-processed-v1.0.0", "seed": seed,
               "split_manifest": manifest, "counts": result["counts"],
               "box_counts": result["box_counts"], "class_names": names,
               "source": "C:/Users/ASHWIN/Downloads/Dataset/NEU/NEU-DET (read-only)"},
              DATA_DIR / "dataset_versions" / "processed_neu_det_v1.json")
    return result



if __name__ == "__main__":
    result = build_processed_dataset()
    print(f"Processed dataset: {result['counts']}")
