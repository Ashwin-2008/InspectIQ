# InspectIQ — Training Report

## Dataset
- Source: NEU-DET, six surface-defect classes, 1,800 grayscale 200×200 images.
- Processed split: **1,260 train / 271 validation / 269 test** images.
- Instances: **2,962 / 622 / 605** boxes.
- Split policy: stratified group split after exact SHA-256 and perceptual dHash (Hamming ≤ 4) duplicate grouping. No group crosses splits.
- Known limitation: duplicate groups are large and span classes, so per-class counts are skewed (e.g. `pitted_surface` train = 168, `inclusion` train = 229). This is recorded rather than hidden.

## Completed model
| Field | Value |
|---|---|
| Experiment | `yolov11n_baseline` |
| Architecture | YOLO11n, 2.58 M parameters |
| Pretrained init | `yolo11n.pt` |
| Epochs | 10 / 10 |
| Input | 256 × 256, batch 24 |
| Optimizer | AdamW, lr0 0.001, cosine, warmup 3 |
| Training wall time | 6,460.8 s (includes a ~77 min host suspension; active compute ≈ 1,813 s) |
| Best epoch | 10 |
| Validation P / R / F1 | 0.7169 / 0.7492 / 0.7327 |
| Validation mAP@50 / mAP@50:95 | 0.7353 / 0.3847 |
| Calibrated confidence | 0.175 (F2, precision floor 0.70, validation only) |
| Confusion counts | TP 466 · FP 184 · FN 156 |
| ONNX | 9.94 MB, opset 12, parity passed |

## Interrupted runs
The local host is a 4-core AMD Ryzen 3 5300U with no CUDA and shut down under sustained training load.

- `yolov11s_baseline`: stopped after epoch 3 (mAP@50:95 0.1866). Not eligible for selection.
- `yolov11m_baseline`: stopped before epoch 1. No checkpoint.

These are retained as failed experiments. No metrics were invented for them.

## Colab continuation
`backend/colab/InspectIQ_Colab_Train.ipynb` trains all three models on a T4 for 20 epochs at 320 px, calibrates on validation, selects a champion with the validation-only industrial score, runs the held-out test exactly once, exports ONNX, and downloads an importable ZIP.

Upload `backend/colab/inspectiq_colab_bundle.zip` when the notebook asks. After download:

```powershell
cd backend
..\.venv2\Scripts\python.exe -m tools.import_artifacts ..\inspectiq_trained_models.zip --replace
```

Then restart the API. The registry discovers the new checkpoints and ONNX files automatically.

## Evaluation protocol
- IoU 0.5, class-aware greedy matching, no cross-class matches.
- Operating confidence is selected on validation only (maximum F2 subject to precision ≥ 0.70).
- The test split is frozen: evaluate exactly once after the champion is fixed.
- Industrial priority is recall/FNR over mAP; per-class recall and false negatives are reported.

## Limitations
- NEU-DET is a small, lab-scale dataset; performance on production cameras and unseen defect types is not guaranteed.
- Grayscale 200×200 source images limit fine defect localization.
- INT8, TensorRT, and OpenVINO were not validated on this host.
- The current deployed ONNX model is the Nano baseline; Small and Medium await the Colab run.
