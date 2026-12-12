# InspectIQ — Experiment Tracking

| ID | Model | Input | Epochs | Status | Best val mAP@50:95 | Notes |
|---|---|---:|---:|---|---:|---|
| `smoke_nano2` | YOLO11n | 256 | 1 | completed | 0.0410 | Pipeline smoke test; excluded from comparison |
| `yolov11n_baseline` | YOLO11n | 256 | 10 | completed | 0.3847 | Calibrated at 0.175; ONNX exported |
| `yolov11s_baseline` | YOLO11s | 256 | 3/10 | interrupted | 0.1866 | Host shutdown; not eligible |
| `yolov11m_baseline` | YOLO11m | 256 | 0/10 | interrupted | — | Host shutdown before epoch 1 |
| `opt_320` | champion | 320 | 6 | planned | — | Resolution experiment |
| `opt_no_mosaic` | champion | 256 | 6 | planned | — | Whole-defect context experiment |

## Reproducibility
- Seed 42, deterministic mode, CPU, `workers: 0`, RAM cache.
- Augmentation: HSV value jitter 0.15, rotation 3°, translation 0.05, scale 0.20, horizontal flip 0.5, mosaic 0.20 (disabled for `opt_no_mosaic`).
- Every run writes resolved config, per-epoch JSONL, results CSV, and a registry record.
- Checkpoints are copied to `artifacts/checkpoints/{experiment}_best.pt`.
- ONNX parity is verified against PyTorch on a validation image before an export is accepted.

## Colab run matrix
| Model | Epochs | Input | Batch | Expected artifact |
|---|---:|---:|---:|---|
| YOLO11n | 20 | 320 | 32 | `yolov11n_baseline.onnx` |
| YOLO11s | 20 | 320 | 32 | `yolov11s_baseline.onnx` |
| YOLO11m | 20 | 320 | 32 | `yolov11m_baseline.onnx` |

The notebook stops if the test split is evaluated before champion selection, and the champion is evaluated on test exactly once.
