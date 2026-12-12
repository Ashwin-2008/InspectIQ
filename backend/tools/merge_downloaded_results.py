"""Merge downloaded evaluation artifacts without overwriting anything.

The Colab results ZIP is often extracted at the repository root, producing
``evaluation/``, ``model_comparison/`` and ``training_logs/`` next to the
existing project.  This utility compares every file by SHA-256 and:

* skips byte-identical duplicates;
* copies genuinely new files into ``backend/results/<section>``;
* keeps conflicting files side by side, appending a short hash suffix;
* writes a full provenance manifest.

Run with ``--apply`` to copy.  The default is a read-only dry run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND = PROJECT_ROOT / "backend"
RESULTS = BACKEND / "results"
SECTIONS = ("evaluation", "model_comparison", "training_logs")
MANIFEST = RESULTS / "imported" / "results_merge.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def collect() -> list[dict]:
    rows: list[dict] = []
    for section in SECTIONS:
        source_root = PROJECT_ROOT / section
        if not source_root.is_dir():
            continue
        target_root = RESULTS / section
        for source in sorted(source_root.rglob("*")):
            if not source.is_file():
                continue
            relative = source.relative_to(source_root)
            target = target_root / relative
            source_hash = sha256(source)
            row = {
                "section": section,
                "source": str(source.relative_to(PROJECT_ROOT)),
                "relative": str(relative),
                "size": source.stat().st_size,
                "sha256": source_hash,
                "target": str(target.relative_to(BACKEND)),
                "status": "new",
            }
            if target.exists():
                target_hash = sha256(target)
                if target_hash == source_hash:
                    row["status"] = "duplicate"
                    row["target_sha256"] = target_hash
                else:
                    row["status"] = "conflict"
                    row["target_sha256"] = target_hash
                    suffix = source_hash[:8]
                    preserved = target.with_name(f"{target.stem}.from-results-zip-{suffix}{target.suffix}")
                    row["preserved_target"] = str(preserved.relative_to(BACKEND))
                    if preserved.exists() and sha256(preserved) == source_hash:
                        row["status"] = "conflict-preserved"
            rows.append(row)
    return rows


def apply(rows: list[dict]) -> None:
    for row in rows:
        source = PROJECT_ROOT / row["source"]
        if row["status"] == "new":
            destination = BACKEND / row["target"]
        elif row["status"] == "conflict":
            destination = BACKEND / row["preserved_target"]
        else:
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    rows = collect()
    if args.apply:
        apply(rows)
        for row in rows:
            if row["status"] == "new":
                row["status"] = "added"
            elif row["status"] == "conflict":
                row["status"] = "conflict-preserved"
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "applied": args.apply,
        "source_root": str(PROJECT_ROOT),
        "counts": counts,
        "files": rows,
    }
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"counts": counts, "manifest": str(MANIFEST)}, indent=2))


if __name__ == "__main__":
    main()
