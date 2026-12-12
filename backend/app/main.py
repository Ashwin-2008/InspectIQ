from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import storage
from .config import (CLASS_NAMES, FRONTEND_DIST, INSPECTION_DIR, MAX_IMAGE_BYTES,
                     MAX_VIDEO_BYTES, MODELS_DIR, SAMPLE_DIR)
from .inference import CACHE, predict
from .inspection_service import (benchmark, run_demo, run_image, run_sample, run_video,
                                 serialize)
from .registry import (checkpoint_path, get_active_model, get_model, list_models,
                       model_path, refresh_registry, service_metadata)

app = FastAPI(
    title="InspectIQ API",
    version="1.0.0",
    description="Industrial visual quality assurance with YOLO11 + ONNX Runtime",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173",
                   "http://localhost:4173", "http://127.0.0.1:4173",
                   "http://localhost:8011", "http://127.0.0.1:8011"],
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["*"],
)

# Reconcile the disk model catalog with SQLite once at process start.
refresh_registry()


def _discover_onnx_files() -> list[Path]:
    return sorted(MODELS_DIR.glob("*.onnx"))


def _public_model(model: dict) -> dict:
    """Expose stable API fields while retaining the registry record."""
    return {
        **model,
        "checkpoint_available": bool(model.get("checkpoint_path")),
        "onnx_available": bool(model.get("onnx_path")),
        "metrics": model.get("metrics") or {},
        "validation": model.get("validation") or {},
        "latency": model.get("latency") or {},
    }


@app.get("/api/health")
def health():
    models = list_models()
    return {
        "status": "ok" if any(item["available"] for item in models) else "degraded",
        "service": "inspectiq-api",
        "version": "1.0.0",
        "models_available": sum(1 for item in models if item["available"]),
        "active_model": (get_active_model() or {}).get("id"),
        "runtime": "onnxruntime-cpu",
        "cache": CACHE.status(),
        "database": "sqlite",
        "timestamp": time.time(),
    }


@app.get("/api/capabilities")
def capabilities():
    return {
        "image_inspection": {"available": True},
        "video_inspection": {"available": True,
                             "formats": ["mp4", "avi", "mov", "mkv"],
                             "max_bytes": MAX_VIDEO_BYTES,
                             "sampling": "configurable frames/second, capped at 48 frames"},
        "camera_inspection": {"available": False, "status": "coming_soon",
                              "reason": "Local capture is not implemented or tested yet."},
        "cctv": {"available": False, "status": "future"},
        "rtsp": {"available": False, "status": "future"},
        "kafka": {"available": False, "status": "future"},
    }


@app.get("/api/models")
def models():
    records = [_public_model(item) for item in list_models()]
    return {
        "models": records,
        "active_model": (get_active_model() or {}).get("id"),
        "champion": service_metadata()["champion"],
        "service": service_metadata(),
    }


@app.get("/api/models/active")
def active_model():
    model = get_active_model()
    if not model:
        raise HTTPException(status_code=404, detail="No active model is registered")
    return _public_model(model)


@app.get("/api/models/{model_id}")
def model_detail(model_id: str):
    model = get_model(model_id)
    if model:
        return _public_model(model)
    raise HTTPException(status_code=404, detail="Model not found")


@app.post("/api/models/{model_id}/activate")
def activate(model_id: str):
    model = storage.activate_model(model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model is not available for activation")
    return {"active_model": _public_model(model),
            "message": f"{model['name']} is now the active inspection model."}


@app.get("/api/models/{model_id}/artifacts")
def model_artifacts(model_id: str):
    model = get_model(model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    checkpoint = checkpoint_path(model_id)
    onnx = model_path(model_id)
    return {
        "id": model_id,
        "checkpoint": {"name": checkpoint.name, "size_mb": round(checkpoint.stat().st_size / 1048576, 3)}
        if checkpoint else None,
        "onnx": {"name": onnx.name, "size_mb": round(onnx.stat().st_size / 1048576, 3)}
        if onnx else None,
        "classes": CLASS_NAMES,
    }


@app.get("/api/classes")
def classes():
    return {"classes": CLASS_NAMES}


@app.post("/api/inspections/image")
async def inspect_image(
    file: UploadFile = File(...),
    model_id: str | None = Form(None),
    confidence: float | None = Form(None),
    industry: str = Form("Steel manufacturing"),
    product: str | None = Form(None),
    production_batch: str | None = Form(None),
    inspection_profile: str = Form("Steel surface · default"),
):
    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(status_code=415, detail="Upload a JPG, PNG or WebP image")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty upload")
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds 8 MB")
    suffix = Path(file.filename or "upload.jpg").suffix.lower()
    try:
        return run_image(model_id, data, confidence, original_filename=file.filename,
                         suffix=suffix if suffix in {".jpg", ".jpeg", ".png", ".webp"} else ".jpg",
                         industry=industry, product=product,
                         production_batch=production_batch,
                         inspection_profile=inspection_profile)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/demo/inspection")
async def demo_inspection(model_id: str | None = Form(None), confidence: float | None = Form(None)):
    """Synthetic scene rendered in memory (never stored) for connectivity demos.

    This exists so the UI can be exercised without a real capture. It is
    labelled as a demo everywhere it appears and is excluded from analytics and
    inspection history.
    """
    try:
        return run_demo(model_id, confidence)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/benchmark")
def benchmark_model(model_id: str | None = None, runs: int = 5):
    """Measure real ONNX Runtime latency for the selected checkpoint."""
    runs = max(1, min(int(runs), 20))
    try:
        return benchmark(model_id, runs=runs)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/inspections/sample")
async def inspect_sample(model_id: str | None = Form(None), confidence: float | None = Form(None)):
    try:
        result = run_sample(model_id, confidence)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return result


@app.post("/api/inspections/video")
async def inspect_video(
    file: UploadFile = File(...),
    model_id: str | None = Form(None),
    confidence: float | None = Form(None),
    sample_fps: float = Form(1.0),
    max_frames: int = Form(48),
    industry: str = Form("Steel manufacturing"),
    product: str | None = Form(None),
    production_batch: str | None = Form(None),
):
    if not (file.content_type or "").startswith("video/"):
        raise HTTPException(status_code=415, detail="Upload an MP4, AVI, MOV or MKV video")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty upload")
    if len(data) > MAX_VIDEO_BYTES:
        raise HTTPException(status_code=413, detail="Video exceeds 60 MB")
    try:
        return run_video(model_id, data, file.filename or "upload.mp4", confidence,
                         sample_fps=max(0.1, min(float(sample_fps), 10.0)),
                         max_frames=max(1, min(int(max_frames), 120)),
                         industry=industry, product=product,
                         production_batch=production_batch)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/inspections")
def inspections(
    decision: str | None = None,
    model_id: str | None = None,
    product: str | None = None,
    production_batch: str | None = None,
    defect_class: str | None = None,
    severity: str | None = None,
    source_type: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = Query(25, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    records, total = storage.list_inspections({
        "decision": decision, "model_id": model_id, "product": product,
        "production_batch": production_batch, "defect_class": defect_class,
        "severity": severity, "source_type": source_type,
        "date_from": date_from, "date_to": date_to,
        "limit": limit, "offset": offset,
    })
    return {"items": [serialize(item) for item in records], "total": total,
            "limit": limit, "offset": offset}


@app.get("/api/inspections/{inspection_id}")
def inspection_detail(inspection_id: str):
    record = storage.get_inspection(inspection_id)
    if not record:
        raise HTTPException(status_code=404, detail="Inspection not found")
    return serialize(record)


@app.patch("/api/inspections/{inspection_id}/review")
def review_inspection(inspection_id: str, decision: str = Form(...),
                      reviewer: str = Form("Quality reviewer"),
                      notes: str | None = Form(None)):
    decision = decision.upper()
    if decision not in {"PASS", "REJECT", "MANUAL_REVIEW"}:
        raise HTTPException(status_code=422, detail="Decision must be PASS, REJECT or MANUAL_REVIEW")
    record = storage.review_inspection(inspection_id, decision, reviewer, notes)
    if not record:
        raise HTTPException(status_code=404, detail="Inspection not found")
    return serialize(record)


@app.get("/api/analytics/summary")
def analytics_summary():
    active = get_active_model()
    return {**storage.analytics_summary(),
            "active_model": _public_model(active) if active else None,
            "champion": service_metadata()["champion"]}


@app.get("/api/analytics/defects")
def analytics_defects():
    return storage.analytics_defects()


@app.get("/api/analytics/performance")
def analytics_performance():
    return {
        "models": [_public_model(model) for model in list_models()],
        "active_model": (get_active_model() or {}).get("id"),
        "champion": service_metadata()["champion"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


# Legacy preview endpoints retained for older clients. They do not create an
# inspection record; use /api/inspections/image for auditable inspections.
@app.post("/api/predict")
async def predict_upload(file: UploadFile = File(...),
                         model: str = Form(None),
                         confidence: float = Form(0.25)):
    selected = get_model(model) if model else get_active_model()
    if not selected or not selected["available"]:
        raise HTTPException(status_code=404, detail="Model not available")
    confidence = max(0.01, min(0.95, float(confidence)))
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty upload")
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds 8 MB")
    try:
        result = predict(selected["id"], int(selected["imgsz"]), data, confidence)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    result.update({"model": selected["id"], "model_version": selected["version"],
                   "runtime": "onnx-cpu", "confidence": confidence})
    return JSONResponse(result)


@app.post("/api/predict/sample")
async def predict_sample(model: str = Form(None), confidence: float = Form(0.25)):
    from .inspection_service import run_sample as sample_service

    selected = get_model(model) if model else get_active_model()
    if not selected:
        raise HTTPException(status_code=404, detail="Unknown model")
    try:
        return sample_service(selected["id"], confidence)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


if INSPECTION_DIR.exists():
    app.mount("/inspection-media", StaticFiles(directory=str(INSPECTION_DIR)), name="inspection-media")

if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
