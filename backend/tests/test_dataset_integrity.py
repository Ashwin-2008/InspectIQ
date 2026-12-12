from collections import Counter, defaultdict
from pathlib import Path

import pytest

from src.data.dataset_inspector import dhash
from src.utils.configuration import PROCESSED_DIR, PROJECT_ROOT

CLASSES = ["crazing", "inclusion", "patches", "pitted_surface",
           "rolled-in_scale", "scratches"]


@pytest.mark.skipif(not (PROCESSED_DIR / "dataset_manifest.json").exists(),
                    reason="Processed dataset has not been built")
def test_processed_dataset_is_complete_and_valid():
    manifest = __import__("json").loads(
        (PROCESSED_DIR / "dataset_manifest.json").read_text(encoding="utf-8"))
    assert manifest["counts"] == {"train": 1260, "val": 271, "test": 269}
    assert sum(manifest["counts"].values()) == 1800
    for split in ("train", "val", "test"):
        images = sorted((PROCESSED_DIR / "images" / split).glob("*.jpg"))
        labels = sorted((PROCESSED_DIR / "labels" / split).glob("*.txt"))
        assert len(images) == len(labels) == manifest["counts"][split]
        for image in images:
            label = PROCESSED_DIR / "labels" / split / f"{image.stem}.txt"
            assert label.exists(), label
            for line in label.read_text(encoding="utf-8").splitlines():
                cls, cx, cy, w, h = line.split()
                assert 0 <= int(cls) < 6
                vals = [float(cx), float(cy), float(w), float(h)]
                assert all(0 <= v <= 1 for v in vals)
                assert vals[2] > 0 and vals[3] > 0


@pytest.mark.skipif(not (PROCESSED_DIR / "dataset_manifest.json").exists(),
                    reason="Processed dataset has not been built")
def test_no_perceptual_duplicate_leaks_across_splits():
    hashes = defaultdict(list)
    for split in ("train", "val", "test"):
        for image in (PROCESSED_DIR / "images" / split).glob("*.jpg"):
            hashes[dhash(image)].append(split)
    for value, splits in hashes.items():
        assert len(set(splits)) == 1, f"dHash {value} leaked across {set(splits)}"


@pytest.mark.skipif(not (PROCESSED_DIR / "dataset_manifest.json").exists(),
                    reason="Processed dataset has not been built")
def test_split_class_balance():
    manifest = __import__("json").loads(
        (PROCESSED_DIR / "dataset_manifest.json").read_text(encoding="utf-8"))
    counts = {split: Counter() for split in ("train", "val", "test")}
    for row in manifest["images"]:
        counts[row["split"]][row["class_name"]] += 1
    for split in ("train", "val", "test"):
        assert set(counts[split]) == set(CLASSES)
    for cls in CLASSES:
        assert 155 <= counts["train"][cls] <= 235, (cls, counts["train"][cls])
        assert 30 <= counts["val"][cls] <= 70, (cls, counts["val"][cls])
        assert 30 <= counts["test"][cls] <= 70, (cls, counts["test"][cls])

@pytest.mark.skipif(not (PROCESSED_DIR / "split_manifest.json").exists(),
                    reason="Split manifest has not been built")
def test_duplicate_groups_never_cross_splits():
    import json
    split = json.loads((PROCESSED_DIR / "split_manifest.json").read_text(encoding="utf-8"))
    placement = defaultdict(set)
    for name, rows in split["images"].items():
        for row in rows:
            placement[row["duplicate_group"]].add(name)
    leaking = {g: s for g, s in placement.items() if len(s) > 1}
    assert not leaking, leaking
