# Merge report — imported Colab result folders

Phase 1 of the continuation work: the extracted folders at the repository root were inspected and
their contents registered inside `backend/` **without deleting, replacing or overwriting any
original file**. The root folders are still present and untouched:

```
evaluation/        (root, original extract)
model_comparison/  (root, original extract)
training_logs/     (root, original extract)
backend/           (existing project)
```

## Method

1. Enumerated every file in `evaluation/`, `model_comparison/` and `training_logs/`.
2. Computed SHA-256 for each source file and for the existing `backend/...` counterpart.
3. Applied one rule per pair:
   - **identical hash** → nothing written (counted as `duplicate`),
   - **different hash** → the incoming file is written **next to** the existing one with a
     `.from-results-zip-<hash8>` suffix so both versions survive (counted as `conflict-preserved`),
   - **no counterpart** → normal import (counted as `new`).
4. Wrote a machine-readable manifest: `backend/results/imported/results_merge.json`.

## Result

| Outcome | Count |
|---|---:|
| Identical (already present, untouched) | 26 |
| Conflicts (both versions kept side by side) | 10 |
| Brand new files imported | 0 |

No file was deleted, renamed or overwritten. The root extracts remain the source of truth for the
historical numbers.

## Effect on the registry

The only merge result that changes runtime behaviour is the calibration file:

```
backend/results/evaluation/yolov11n_baseline/
    yolov11n_baseline_calibration.from-results-zip-19abfd91.json
```

This is the Colab-run calibration for Nano and is authoritative over the earlier local sweep:

| Source | Threshold | Validation precision | Validation recall | Validation F2 |
|---|---:|---:|---:|---:|
| imported (Colab, authoritative) | **0.150** | 0.704718 | 0.744373 | 0.736089 |
| local sweep file (kept for comparison) | 0.175 | — | — | — |

`backend/app/registry.py` prefers the imported calibration record, so Nano is registered with
gate 0.150 while Small and Medium use 0.175 from their own calibration files.

## Verification

- `git`-free sanity check: both versions of every conflict are still present on disk.
- Registry reload after merge: `3 models discovered, 3 available`.
- `py -3.11 -m pytest` (38 tests) passes with the merged numbers; tests assert the exact file sizes
  and thresholds so a silent overwrite would fail the suite.
