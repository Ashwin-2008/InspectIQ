from collections import Counter

from src.data.dataset_splitter import make_split

CLASSES = ["crazing", "inclusion", "patches", "pitted_surface",
           "rolled-in_scale", "scratches"]


def _inventory():
    rows = []
    for cls in CLASSES:
        for idx in range(30):
            path = f"{cls}/{idx}.jpg"
            group = f"dup-{cls}-{idx}" if idx < 2 else path
            rows.append({"path": path, "class_name": cls, "duplicate_group": group,
                         "source_split": "original-train"})
    return rows


def test_split_is_disjoint_and_preserves_all_images():
    inventory = _inventory()
    manifest = make_split(inventory, seed=42)
    assigned = [row["path"] for split in manifest["images"].values() for row in split]
    assert len(assigned) == len(inventory)
    assert len(set(assigned)) == len(inventory)
    for split in ("train", "val", "test"):
        assert len(manifest["images"][split]) > 0


def test_duplicate_groups_never_cross_splits():
    manifest = make_split(_inventory(), seed=42)
    group_to_split = {}
    for split, rows in manifest["images"].items():
        for row in rows:
            group = row["duplicate_group"]
            assert group_to_split.setdefault(group, split) == split


def test_stratification_keeps_classes_in_each_split():
    manifest = make_split(_inventory(), seed=42)
    for split in ("train", "val", "test"):
        counts = Counter(row["class_name"] for row in manifest["images"][split])
        assert set(counts) == set(CLASSES)
