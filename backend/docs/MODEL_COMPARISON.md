# InspectIQ — Model Comparison

All numbers below are measured artifacts, not estimates. Validation is used for calibration and selection; test is sealed until the champion is frozen.

| Model | Params | Input | Val P | Val R | Val F1 | mAP@50 | mAP@50:95 | ONNX | CPU p50 | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| YOLO11n | 2.58 M | 256 | 0.7169 | 0.7492 | 0.7327 | 0.7353 | 0.3847 | 9.94 MB | 15.0 ms | **Trained, calibrated, deployed** |
| YOLO11s | 9.41 M | 320 | — | — | — | — | — | — | — | Pending Colab |
| YOLO11m | 20.03 M | 320 | — | — | — | — | — | — | — | Pending Colab |

## Operating point
- Confidence **0.175** for Nano, chosen on validation by maximum F2 with precision ≥ 0.70.
- At this point: TP 466, FP 184, FN 156, FNR 0.2508.

## Per-class validation mAP@50:95 (Nano)
| Class | mAP@50:95 |
|---|---:|
| crazing | 0.1041 |
| inclusion | 0.4147 |
| patches | 0.6082 |
| pitted_surface | 0.5147 |
| rolled-in_scale | 0.2475 |
| scratches | 0.4187 |

`crazing` is the weakest class and should be the focus of additional data and augmentation. Selection must therefore weigh per-class recall, not only aggregate mAP.

## Deployment latency (AMD Ryzen 3 5300U, batch 1)
| Runtime | p50 | p95 | Throughput |
|---|---:|---:|---:|
| PyTorch CPU | 37.7 ms | 44.5 ms | 26.5 FPS |
| ONNX Runtime CPU | 15.0 ms | 16.3 ms | 66.5 FPS |

ONNX gives a **2.5×** end-to-end speed-up and is the production runtime.

## Selection rule
Validation-only score: `0.45 × recall + 0.25 × F1 + 0.20 × mAP@50 + 0.10 × mAP@50:95`, with precision ≥ 0.70 as a deployability gate.

The current app uses Nano because it is the only fully trained model. Once the Colab bundle is imported, rerun `src.evaluation.select_champion` and regenerate the manifest; the API and UI will surface the champion automatically.
