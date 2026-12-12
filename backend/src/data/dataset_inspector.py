"""Read-only audit of the supplied NEU/GC10/Kolektor dataset collection."""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from src.data.annotation_validator import CLASS_NAMES, parse_voc_annotation, validate_annotation_pairs
from src.data.data_statistics import build_statistics, write_summary_report
from src.utils.configuration import (DATA_DIR, PROJECT_ROOT, RESULTS_DIR, ensure_dir,
                                     save_json)
from src.utils.reproducibility import sha256_file

DATASET_ROOT = Path(r"C:\Users\ASHWIN\Downloads\Dataset\NEU")
PRIMARY = DATASET_ROOT / "NEU-DET"
CLASS_NAMES_LIST = list(CLASS_NAMES)


def dhash(path: str | Path, size: int = 8) -> str:
    with Image.open(path) as img:
        gray = ImageOps.grayscale(img).resize((size + 1, size), Image.Resampling.LANCZOS)
        arr = np.asarray(gray, dtype=np.int16)
    bits = (arr[:, 1:] > arr[:, :-1]).flatten()
    value = 0
    for bit in bits:
        value = (value << 1) | int(bit)
    return f"{value:016x}"


def image_scan(path: Path, class_name: str, split: str) -> dict:
    row = {"path": str(path), "class_name": class_name, "source_split": split,
           "bytes": path.stat().st_size, "sha256": sha256_file(path), "corrupt": None}
    try:
        with Image.open(path) as img:
            img.load()
            row.update({"width": img.width, "height": img.height, "mode": img.mode,
                        "format": img.format, "dhash": dhash(path)})
    except Exception as exc:
        row.update({"width": None, "height": None, "mode": None, "format": None,
                    "dhash": None, "corrupt": str(exc)})
    return row



def collect_primary() -> tuple[list[dict], list[dict], dict]:
    scans, records, errors = [], [], []
    for split in ("train", "validation"):
        image_dir = PRIMARY / split / "images"
        audit = validate_annotation_pairs(image_dir, PRIMARY / split / "annotations",
                                          {i: n for i, n in enumerate(CLASS_NAMES)})
        errors.extend(audit["invalid_annotations"])
        for rec in audit["records"]:
            rec["source_split"] = split
            rec["image_class"] = Path(rec["image_path"]).parent.name
            rec["primary_class"] = rec["image_class"]
            scan = image_scan(Path(rec["image_path"]), rec["image_class"], split)
            scan["annotation"] = rec
            scan["annotation_path"] = rec["path"]
            scan["box_count"] = len(rec["boxes"])
            scan["image_size"] = rec["image_size"]
            if not rec["valid"]:
                errors.append({"image": rec["image_path"], "errors": rec["errors"]})
            if scan["width"] and rec["image_size"] and [
                    scan["width"], scan["height"]] != rec["image_size"]:
                errors.append({"image": rec["image_path"],
                               "errors": ["image/annotation dimensions differ"]})
            scans.append(scan)
            records.append(rec)
    return scans, records, {"invalid_annotations": errors}


def find_duplicate_groups(scans: list[dict], max_hamming: int = 4) -> list[dict]:
    """Union exact and perceptual near-duplicates into leakage-safe groups."""
    parent = list(range(len(scans)))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra
    by_hash = defaultdict(list)
    for i, row in enumerate(scans):
        if row.get("sha256"):
            by_hash[row["sha256"]].append(i)
    for idxs in by_hash.values():
        for idx in idxs[1:]:
            union(idxs[0], idx)
    valid = [i for i, row in enumerate(scans) if row.get("dhash")]
    for pos, i in enumerate(valid):
        hi = int(scans[i]["dhash"], 16)
        for j in valid[pos + 1:]:
            if (hi ^ int(scans[j]["dhash"], 16)).bit_count() <= max_hamming:
                union(i, j)
    grouped = defaultdict(list)
    for i in range(len(scans)):
        grouped[find(i)].append(i)
    groups = []
    for gid, idxs in enumerate(grouped.values()):
        members = [scans[i] for i in idxs]
        for member in members:
            member["duplicate_group"] = gid
        if len(members) > 1:
            groups.append({"group_id": gid, "size": len(members),
                           "class_names": sorted({m["class_name"] for m in members}),
                           "members": [m["path"] for m in members]})
    return groups



def inventory_other_datasets() -> dict:
    import yaml
    gc10 = DATASET_ROOT / "GC10"
    gc_yaml = yaml.safe_load((gc10 / "data.yaml").read_text(encoding="utf-8"))
    gc_counts, gc_classes = {}, Counter()
    for split in ("train", "test"):
        images = list((gc10 / split / "images").glob("*.*"))
        labels = list((gc10 / split / "labels").glob("*.txt"))
        gc_counts[split] = {"images": len(images), "labels": len(labels)}
        for label in labels:
            for line in label.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    gc_classes[int(line.split()[0])] += 1
    kolektor = DATASET_ROOT / "Kolektor"
    ko_counts = {}
    for split in ("train", "test"):
        files = list((kolektor / split).glob("*.png"))
        masks = [p for p in files if p.stem.endswith("_GT")]
        ko_counts[split] = {"images": len(files) - len(masks), "segmentation_masks": len(masks)}
    return {
        "GC10": {"path": str(gc10), "content": "Steel strip surface defects, YOLO-format boxes",
                 "annotation_format": "YOLO TXT", "classes": gc_yaml.get("names"),
                 "splits": gc_counts, "label_object_counts": dict(gc_classes),
                 "data_yaml_val_entry": gc_yaml.get("val"),
                 "val_folder_present": (gc10 / "valid").exists(),
                 "usable_for_inspectiq_primary": False,
                 "reason": "Different 10-class GC10 steel dataset; outside the NEU-DET scope."},
        "Kolektor": {"path": str(kolektor), "content": "KolektorSDD surface-crack images plus GT masks",
                     "annotation_format": "segmentation mask PNG", "splits": ko_counts,
                     "usable_for_inspectiq_primary": False,
                     "reason": "Segmentation dataset with defective images/masks but no verified normal-only reference split; unsuitable for the required supervised NEU-DET 6-class detector and not used for unsupervised PatchCore training."},
    }



def run_audit():
    scans, records, audit = collect_primary_global()
    duplicates = find_duplicate_groups(scans)
    stats = build_statistics(records, scans, CLASS_NAMES_LIST, duplicates, audit)
    stats["top_level_folders"] = sorted(p.name for p in DATASET_ROOT.iterdir() if p.is_dir())
    stats["other_datasets"] = inventory_other_datasets()
    stats["dataset_identity"] = "NEU Surface Defect Database (NEU-DET), 6-class steel surface defects"
    stats["original_layout"] = {"train": {"images": 1440, "annotations": 1439},
                                "validation": {"images": 360, "annotations": 361},
                                "test": {"images": 0, "annotations": 0}}
    stats["original_alignment_note"] = ("crazing_240.jpg is in train/images while its XML is in "
                                        "validation/annotations; paired by unique stem across "
                                        "pooled splits without editing original files.")
    stats["split_policy"] = ("Original train+validation pooled; group-aware stratified 70/15/15 "
                             "train/val/test. No original test split existed.")
    stats["anomaly_detection_decision"] = ("Deferred: no normal-only reference image set is "
                                           "available for PatchCore/EfficientAD training.")
    stats["segmentation_decision"] = ("Deferred for NEU-DET (boxes, not masks). Kolektor masks "
                                      "are a different dataset and were not merged.")
    inventory = []
    for s in scans:
        row = {k: v for k, v in s.items() if k != "annotation"}
        row["boxes"] = [b.to_dict() for b in s["annotation"]["boxes"]]
        row["annotation_errors"] = s["annotation"]["errors"]
        row["class_id"] = CLASS_NAMES_LIST.index(s["class_name"])
        inventory.append(row)
    analysis_dir = ensure_dir(DATA_DIR / "dataset_analysis")
    save_json(inventory, analysis_dir / "image_inventory.json")
    save_json(stats, analysis_dir / "dataset_statistics.json")
    save_json(stats, RESULTS_DIR / "dataset_analysis" / "dataset_exploration.json")
    write_summary_report(stats, records, CLASS_NAMES_LIST, RESULTS_DIR / "dataset_analysis")
    return stats, inventory



def collect_primary_global():
    """Pair images and XML by unique stem across the pooled original splits."""
    images, anns, per_split, errors = {}, {}, {}, []
    for split in ("train", "validation"):
        split_images = {p.stem: (p, split) for p in (PRIMARY / split / "images").rglob("*.jpg")}
        split_anns = {p.stem: (p, split) for p in (PRIMARY / split / "annotations").glob("*.xml")}
        images.update(split_images)
        anns.update(split_anns)
        per_split[split] = {
            "images": len(split_images), "annotations": len(split_anns),
            "missing_annotations": sorted(set(split_images) - set(split_anns)),
            "orphan_annotations": sorted(set(split_anns) - set(split_images)),
        }
    scans, records = [], []
    for stem in sorted(set(images) & set(anns)):
        image_path, split = images[stem]
        xml_path, ann_split = anns[stem]
        rec = parse_voc_annotation(xml_path, {i: n for i, n in enumerate(CLASS_NAMES)})
        rec.update({"source_split": split, "annotation_source_split": ann_split,
                    "image_class": image_path.parent.name})
        rec["primary_class"] = rec["image_class"]
        rec["image_path"] = str(image_path)
        scan = image_scan(image_path, rec["image_class"], split)
        scan.update({"annotation": rec, "annotation_path": rec["path"],
                     "box_count": len(rec["boxes"]), "image_size": rec["image_size"]})
        if not rec["valid"]:
            errors.append({"image": rec["image_path"], "errors": rec["errors"]})
        if scan["width"] and rec["image_size"] and [
                scan["width"], scan["height"]] != rec["image_size"]:
            errors.append({"image": rec["image_path"],
                           "errors": ["image/annotation dimensions differ"]})
        scans.append(scan)
        records.append(rec)
    return scans, records, {"invalid_annotations": errors,
                            "per_original_split": per_split}



if __name__ == "__main__":
    stats, inventory = run_audit()
    print(json.dumps({"total_images": stats["total_images"],
                      "objects": stats["total_annotated_objects"],
                      "class_counts": stats["image_counts_per_class"],
                      "duplicate_groups": len(stats["duplicate_groups"]),
                      "invalid": len(stats["annotation_audit"]["invalid_annotations"])},
                     indent=2))
