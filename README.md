# InspectIQ

**InspectIQ — AI-powered industrial visual quality assurance.**

A YOLO11 + ONNX Runtime inspection service (CPU) behind a dark navy industrial SaaS console.
Upload a surface frame or a short video, run inference, and get an annotated result with a
traceable model version, decision gate, severity and processing time. Every stored inspection
keeps the model ID, model version and confidence threshold that produced it.

![stack](https://img.shields.io/badge/YOLO11-ONNX-5145e5) ![stack](https://img.shields.io/badge/FastAPI-Python%203.11-63c8ff) ![stack](https://img.shields.io/badge/React-Vite%206-0b0e10)

## Repository layout

```
InspectIQ/
├── backend/
│   ├── app/                  # FastAPI service: registry, inference, decision, storage
│   ├── src/                  # training, evaluation, optimization pipeline
│   ├── config/               # dataset, model, training, evaluation, decision rules
│   ├── data/processed/       # leakage-safe NEU-DET splits (train/val/test)
│   ├── artifacts/
│   │   ├── checkpoints/      # PyTorch .pt checkpoints (all three models)
│   │   ├── models/           # deployable ONNX models
│   │   ├── inspections/      # stored original/annotated media + uploaded video
│   │   └── inspectiq.db      # SQLite registry + inspection history (WAL)
│   ├── results/              # metrics, calibration, confusion matrices + imported Colab results
│   ├── experiments/          # per-run Ultralytics outputs
│   ├── tests/                # pipeline, API, registry and persistence tests
│   ├── tools/                # Colab artifact importer
│   ├── colab/                # self-contained T4 training notebook + data bundle
│   ├── docs/                 # training report, comparison, experiment log, merge report
│   ├── scripts/              # reproducibility entrypoints
│   └── requirements*.txt
├── frontend/
│   ├── src/
│   │   ├── pages/            # console screens (see Frontend pages)
│   │   ├── components/       # sidebar, inspection studio, viewer, charts, design system
│   │   ├── api.js
│   │   ├── App.jsx
│   │   └── styles.css
│   ├── scripts/              # source verification + sandbox helpers
│   ├── public/
│   └── vite.config.js
├── README.md
└── .gitignore
```

## Model status / registry

All three checkpoints are on disk, load successfully and are registered automatically
(`backend/app/registry.py` discovers `artifacts/checkpoints/*.pt` + `artifacts/models/*.onnx`).

| Model | Registry id | Checkpoint | ONNX | Gate | Val P / R / F2 | Test mAP50 | Test mAP50-95 |
|---|---|---|---:|---:|---|---:|---:|
| YOLO11 Nano | `yolov11n_baseline` | 5.43 MB | 9.94 MB | 0.150 | 0.7047 / 0.7444 / 0.7361 | 0.7447 | 0.4076 |
| YOLO11 Small | `yolov11s_baseline` | 19.14 MB | 36.01 MB | 0.175 | 0.7402 / 0.7556 / 0.7525 | 0.7569 | 0.4094 |
| YOLO11 Medium **provisional champion** | `yolov11m_baseline` | 40.48 MB | 76.53 MB | 0.175 | 0.7098 / 0.7669 / 0.7547 | 0.7600 | 0.4072 |

These are the historical held-out test metrics and validation calibration values that were
produced by the training runs. They are not a guarantee for future images or production
conditions. Medium is the **provisional** champion (highest test mAP50 and validation F2);
any registered model can be activated from **Model Registry**, and every inspection records
the exact model version used.

## Run locally

### Backend

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-api.txt

$env:YOLO_CONFIG_DIR = (Resolve-Path ".ultralytics_cfg").Path
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

This checkout also has a prepared environment at the repository root:

```powershell
cd backend
.\..\.venv2\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

or simply `.\run_api.ps1`.

### Frontend (development)

```powershell
cd frontend
npm install
npm run dev
```

Vite serves `http://localhost:5173`; `/api` and `/inspection-media` are proxied to `:8000`.

### Production-style single server

```powershell
cd frontend
npm install
npm run build
cd ..\backend
.\run_api.ps1
```

FastAPI serves `frontend/dist` at `http://127.0.0.1:8000`.

> Windows note: `vite build` spawns the esbuild service as a child process. In a locked-down
> sandbox that denies process spawning it fails with `spawn EPERM`. Run the build in a normal
> terminal. `node scripts/verify-source.mjs` is the sandbox-safe gate (imports, named exports,
> icon usage) and exits non-zero on any unresolved reference.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Service, runtime, active model, cache state |
| GET | `/api/capabilities` | Feature contract (image, video, camera/live readiness) |
| GET | `/api/models` | Registry: id, role, sizes, metrics, threshold, latency, SHA-256 |
| GET | `/api/models/active` | The model used for new inspections |
| GET | `/api/models/{id}` | Single model record |
| POST | `/api/models/{id}/activate` | Switch the active inspection model |
| GET | `/api/models/{id}/artifacts` | Checkpoint/ONNX presence and hashes |
| GET | `/api/benchmark?model_id=&runs=` | Measured ONNX Runtime latency (p50/p95/FPS) |
| GET | `/api/classes` | Six NEU-DET classes |
| POST | `/api/inspections/image` | Multipart image inspection (stored + annotated) |
| POST | `/api/inspections/sample` | Bundled validation sample inspection |
| POST | `/api/inspections/video` | Video, sampled frames, per-frame timeline |
| POST | `/api/demo/inspection` | Synthetic in-memory scene; never stored |
| GET | `/api/inspections` | History with filters (`decision`, `model_id`, `source_type`, `search`, paging) |
| GET | `/api/inspections/{id}` | Full record incl. detections, reasons, review state |
| PATCH | `/api/inspections/{id}/review` | Record the human decision (`PASS`/`MANUAL_REVIEW`/`REJECT`) |
| GET | `/api/analytics/summary` | KPI aggregates from stored inspections |
| GET | `/api/analytics/defects` | Per-class defects + timeline |
| GET | `/api/analytics/performance` | Per-model evaluation metrics and volume |
| GET | `/inspection-media/{file}` | Original, annotated and video media |

## Frontend pages

`Dashboard` · `Image Inspection` · `Video Inspection` · `Inspection History` ·
`Inspection Detail` (review form) · `Defect Analytics` · `Human Review` · `Reports` (CSV export) ·
`Model Registry` · `Model Performance` · `Industries` · `Products` · `Production Batches` ·
`Inspection Profiles` · `Organization` · `Users` · `Settings`

`Live Camera`, `CCTV`, `RTSP` and `Kafka` are listed but explicitly marked as not implemented —
they show an availability notice instead of a simulated feed.

## Models and evaluation

- Dataset: NEU-DET, six classes, 1,800 images; processed split **1,260 / 271 / 269**.
- Leakage control: exact SHA-256 + dHash duplicate groups (Hamming ≤ 4), stratified group split.
- Operating point: validation-only maximum F2 with a precision floor. Nano calibrates to **0.150**;
  Small and Medium calibrate to **0.175**. These are authoritative over the local sweep files.
- Held-out test is sealed until the champion is frozen and is evaluated exactly once.
- Training was executed on a Colab T4; the imported result folders are preserved under
  `backend/results/` and `backend/docs/MERGE_REPORT.md` records the merge.

Full reports: [training](backend/docs/TRAINING_REPORT.md) · [comparison](backend/docs/MODEL_COMPARISON.md) · [experiment log](backend/docs/EXPERIMENT_TRACKING.md) · [merge report](backend/docs/MERGE_REPORT.md).

## Tests

```powershell
cd backend
$env:YOLO_CONFIG_DIR = (Resolve-Path ".ultralytics_cfg").Path
..\.venv2\Scripts\python.exe -m pytest -q
```

38 tests cover split invariants, metrics, letterbox/NMS/postprocessing, ONNX parity, the model
registry (all three checkpoints, activation round-trip, champion flag), the decision policy,
SQLite persistence and review flow, analytics shape, benchmark endpoint, demo non-persistence,
capabilities contract and upload validation.

```powershell
cd frontend
node scripts/verify-source.mjs   # imports, named exports, icon usage
```

## Integration recommendation

Deploy the calibrated ONNX model behind a synchronous API, but keep a **human-review gate** for
high-severity or threshold-adjacent detections. Start in shadow mode against live frames, log
confidence distributions and per-class false negatives, and only then add automated line actions.
Recalibrate the confidence threshold on production data; NEU-DET is lab-scale and does not
represent every mill condition.

## Limitations

- Grayscale 200×200 source images limit fine localization; the models were trained at 256 px.
- Large duplicate groups create class skew in the split; per-class recall matters more than aggregate mAP.
- The historical test metrics come from Colab runs; they were not reproduced on this host.
- INT8, TensorRT and OpenVINO were not validated on this CPU-only host.
- Camera/live-stream ingestion, product and batch master data, organisation/users administration
  are UI placeholders with honest "not implemented" states.
- Authentication/authorisation is not implemented; the API assumes a trusted network.
