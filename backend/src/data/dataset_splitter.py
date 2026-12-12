"""Create a leakage-safe stratified train/validation/test split."""
from __future__ import annotations

import random
from collections import Counter, defaultdict
from pathlib import Path

from src.utils.configuration import ensure_dir, save_json

SPLIT_RATIOS = {"train": 0.70, "val": 0.15, "test": 0.15}


def group_inventory(inventory: list[dict]) -> dict:
    groups = defaultdict(list)
    for row in inventory:
        groups[row.get("duplicate_group", row["path"])].append(row)
    result = {}
    for gid, rows in groups.items():
        classes = Counter(r["class_name"] for r in rows)
        result[gid] = {"group_id": gid, "rows": rows,
                       "class_name": classes.most_common(1)[0][0], "size": len(rows)}
    return result


def allocate_groups(inventory: list[dict], seed: int = 42) -> tuple[dict, dict]:
    groups = group_inventory(inventory)
    by_class = defaultdict(list)
    for group in groups.values():
        by_class[group["class_name"]].append(group)
    rng = random.Random(seed)
    assigned = {"train": [], "val": [], "test": []}
    diagnostics = {}
    for cls in sorted(by_class):
        units = by_class[cls][:]
        rng.shuffle(units)
        units.sort(key=lambda g: (-g["size"], str(g["group_id"])))
        total = sum(g["size"] for g in units)
        # "test" is filled before "val" so the held-out set gets full-size groups
        # instead of the leftover images the greedy pass could not fit.
        target = {"train": int(round(total * SPLIT_RATIOS["train"])),
                  "test": int(round(total * SPLIT_RATIOS["test"]))}
        target["val"] = total - target["train"] - target["test"]
        counts = {k: 0 for k in SPLIT_RATIOS}
        for unit in units:
            feasible = [s for s in SPLIT_RATIOS if counts[s] + unit["size"] <= target[s]]
            if feasible:
                split = max(feasible, key=lambda s: (target[s] - counts[s], -list(SPLIT_RATIOS).index(s)))
            else:
                split = max(SPLIT_RATIOS, key=lambda s: target[s] - counts[s])
            assigned[split].extend(unit["rows"])
            counts[split] += unit["size"]
        diagnostics[cls] = {"target": target, "actual": counts,
                            "group_count": len(units), "images": total}
    return assigned, diagnostics



def make_split(inventory: list[dict], seed: int = 42) -> dict:
    assigned, diagnostics = allocate_groups(inventory, seed)
    seen = set()
    for split, rows in assigned.items():
        for row in rows:
            if row["path"] in seen:
                raise ValueError(f"Leakage: {row['path']} assigned twice")
            seen.add(row["path"])
            row["split"] = split
    if len(seen) != len(inventory):
        raise ValueError(f"Split lost images: {len(seen)} of {len(inventory)}")
    per_class = {s: dict(Counter(r["class_name"] for r in rows))
                 for s, rows in assigned.items()}
    manifest = {"seed": seed, "ratios": SPLIT_RATIOS, "group_aware": True,
                "per_split": {s: len(rows) for s, rows in assigned.items()},
                "per_class": per_class, "diagnostics": diagnostics, "images": {}}
    for split, rows in assigned.items():
        manifest["images"][split] = [
            {"path": r["path"], "class_name": r["class_name"],
             "source_split": r.get("source_split"),
             "duplicate_group": r.get("duplicate_group", r["path"])} for r in rows]
    return manifest


def write_split(manifest: dict, processed_dir: str | Path) -> Path:
    path = ensure_dir(processed_dir) / "split_manifest.json"
    save_json(manifest, path)
    return path
