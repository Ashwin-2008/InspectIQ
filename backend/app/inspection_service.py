"""Inspection orchestration: inference, policy, media and persistence."""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import storage
from .config import INSPECTION_DIR
from .decision import evaluate
from .inference import annotate, encode_jpeg, load_image, predict
from .registry import get_active_model, get_model

SAFE_ID = re.compile(r"[^A-Za-z0-9_-]")


def inspection_id(prefix: str = "INS") -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"{prefix}-{stamp}-{uuid.uuid4().hex[:8].upper()}"


def _save_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def save_uploaded_image(identifier: str, data: bytes, suffix: str = ".jpg") -> str:
    suffix = suffix if suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"} else ".jpg"
    path = INSPECTION_DIR / f"{identifier}_original{suffix}"
    _save_bytes(path, data)
    return str(path.relative_to(INSPECTION_DIR.parent.parent))


def save_annotated(identifier: str, image) -> str:
    path = INSPECTION_DIR / f"{identifier}_annotated.jpg"
    _save_bytes(path, encode_jpeg(image))
    return str(path.relative_to(INSPECTION_DIR.parent.parent))


def media_url(path: str | None, inspection_id_value: str, kind: str) -> str | None:
    if not path:
        return None
    return f"/inspection-media/{Path(path).name}"


def serialize(record: dict) -> dict:
    """Add public media URLs without leaking absolute filesystem paths."""
    if not record:
        return record
    record = dict(record)
    record["image_url"] = media_url(record.get("image_path"), record["id"], "original")
    record["annotated_url"] = media_url(record.get("annotated_path"), record["id"], "annotated")
    record["video_url"] = media_url(record.get("video_path"), record["id"], "video")
    return record


def resolve_model(model_id: str | None) -> dict:
    model = get_model(model_id) if model_id else get_active_model()
    if not model:
        raise ValueError(f"Unknown model '{model_id}'")
    if not model["available"]:
        raise ValueError(f"Model '{model['id']}' is not available")
    if not model["onnx_path"]:
        raise ValueError(f"Model '{model['id']}' has no deployable ONNX artifact")
    return model


def run_image(model_id: str | None, data: bytes, confidence: float | None = None,
              original_filename: str | None = None, suffix: str = ".jpg",
              industry: str = "Steel manufacturing", product: str | None = None,
              production_batch: str | None = None,
              inspection_profile: str = "Steel surface · default",
              source_type: str = "image") -> dict:
    model = resolve_model(model_id)
    threshold = float(confidence if confidence is not None else model["confidence_threshold"] or 0.25)
    threshold = max(0.01, min(0.95, threshold))
    result = predict(model["id"], int(model["imgsz"]), data, threshold)
    image = load_image(data)
    decision = evaluate(result["detections"], threshold)
    annotated = annotate(image, decision["detections"], decision["decision"])
    identifier = inspection_id()
    image_path = save_uploaded_image(identifier, data, suffix)
    annotated_path = save_annotated(identifier, annotated)
    created_at = datetime.now(timezone.utc).isoformat()
    defects = [
        {
            "id": item.get("id"),
            "class": item["class"],
            "confidence": item["confidence"],
            "bbox": item.get("bbox"),
            "severity": item.get("severity"),
            "uncertain": item.get("uncertain"),
            "area_ratio": item.get("area_ratio"),
        }
        for item in decision["detections"]
    ]
    record = {
        "id": identifier,
        "created_at": created_at,
        "source_type": source_type,
        "industry": industry,
        "product": product,
        "production_batch": production_batch,
        "inspection_profile": inspection_profile,
        "original_filename": original_filename,
        "image_path": image_path,
        "annotated_path": annotated_path,
        "image_width": result["image"]["width"],
        "image_height": result["image"]["height"],
        "decision": decision["decision"],
        "severity": decision["severity"],
        "requires_human_confirmation": decision["requires_human_confirmation"],
        "reasons": decision["reasons"],
        "defects": defects,
        "detections": decision["detections"],
        "model_id": model["id"],
        "model_name": model["name"],
        "model_version": model["version"],
        "confidence_threshold": round(threshold, 4),
        "processing_ms": result["total_ms"],
        "inference_ms": result["inference_ms"],
        "policy_version": decision["policy_version"],
        "review_status": "PENDING",
    }
    return serialize(storage.create_inspection(record))


def run_sample(model_id: str | None = None, confidence: float | None = None) -> dict:
    from .config import SAMPLE_DIR

    samples = sorted(SAMPLE_DIR.glob("*.jpg"))
    if not samples:
        raise FileNotFoundError("No validation sample is installed")
    sample = samples[0]
    record = run_image(model_id, sample.read_bytes(), confidence,
                       original_filename=sample.name, suffix=".jpg",
                       source_type="sample")
    from .inference import predict as legacy_predict

    model = get_model(record["model_id"])
    preview = legacy_predict(record["model_id"], int(model["imgsz"]), sample.read_bytes(),
                             float(record["confidence_threshold"]))
    preview.update({"model": record["model_id"], "runtime": "onnx-cpu",
                    "confidence": record["confidence_threshold"], "sample": sample.name,
                    "inspection": record})
    import base64
    preview["image_url"] = "data:image/jpeg;base64," + base64.b64encode(sample.read_bytes()).decode("ascii")
    return preview


def run_demo(model_id: str | None = None, confidence: float | None = None) -> dict:
    """Inspect a synthetic scene for connectivity demos. Never persisted."""
    import base64

    from .inference import predict_image, synthetic_steel_frame

    model = resolve_model(model_id)
    threshold = float(confidence if confidence is not None else model["confidence_threshold"] or 0.25)
    threshold = max(0.01, min(0.95, threshold))
    scene = synthetic_steel_frame()
    result, rgb = predict_image(model["id"], int(model["imgsz"]), scene, threshold)
    decision = evaluate(result["detections"], threshold)
    annotated = annotate(rgb, decision["detections"], decision["decision"])
    return {
        "demo": True,
        "persisted": False,
        "notice": "Synthetic demo scene rendered in memory. Not a production inspection.",
        "sample": "synthetic-steel-frame",
        "model": model["id"],
        "model_name": model["name"],
        "model_version": model["version"],
        "runtime": "onnx-cpu",
        "confidence": round(threshold, 4),
        "detections": decision["detections"],
        "decision": decision["decision"],
        "severity": decision["severity"],
        "reasons": decision["reasons"],
        "requires_human_confirmation": decision["requires_human_confirmation"],
        "policy_version": decision["policy_version"],
        "inference_ms": result["inference_ms"],
        "preprocess_ms": result["preprocess_ms"],
        "postprocess_ms": result["postprocess_ms"],
        "total_ms": result["total_ms"],
        "image": result["image"],
        "image_url": "data:image/jpeg;base64," + base64.b64encode(encode_jpeg(rgb)).decode("ascii"),
        "annotated_url": "data:image/jpeg;base64," + base64.b64encode(encode_jpeg(annotated)).decode("ascii"),
    }


def benchmark(model_id: str | None = None, runs: int = 5) -> dict:
    """Measure real ONNX Runtime latency for a registered checkpoint."""
    import statistics
    import time

    import numpy as np

    from .inference import run_inference, synthetic_steel_frame
    from .inference import preprocess

    model = resolve_model(model_id)
    imgsz = int(model["imgsz"])
    scene = synthetic_steel_frame(seed=1)
    blob, _ = preprocess(scene, imgsz)
    # Warm-up so the first measurement does not include session creation.
    run_inference(model["id"], imgsz, blob)
    timings: list[float] = []
    for index in range(max(1, runs)):
        sample = blob if index % 2 == 0 else np.ascontiguousarray(blob.copy())
        _, single = run_inference(model["id"], imgsz, sample)
        timings.append(round(single, 2))
    raw = [value for value in timings if value > 0]
    ordered = sorted(raw)
    p50 = statistics.median(ordered) if ordered else 0.0
    p95 = ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))] if ordered else 0.0
    started = time.perf_counter()
    model_full = {**model, "latency": {"p50_ms": round(p50, 2), "p95_ms": round(p95, 2),
                                        "runs": len(raw), "imgsz": imgsz,
                                        "fps": round(1000 / p50, 2) if p50 else None,
                                        "measured_at": datetime.now(timezone.utc).isoformat(),
                                        "measured_seconds": round(time.perf_counter() - started, 3)}}
    storage.update_model_latency(model["id"], model_full["latency"])
    return {
        "model_id": model["id"],
        "model_name": model["name"],
        "imgsz": imgsz,
        "runs": len(raw),
        "timings_ms": timings,
        "p50_ms": round(p50, 2),
        "p95_ms": round(p95, 2),
        "min_ms": round(min(raw), 2) if raw else None,
        "max_ms": round(max(raw), 2) if raw else None,
        "fps": round(1000 / p50, 2) if p50 else None,
        "runtime": "onnxruntime-cpu",
        "input": "synthetic 640px frame",
        "measured_at": model_full["latency"]["measured_at"],
    }


def _decision_from_frames(decisions: list[dict]) -> dict:
    if not decisions:
        return {"decision": "PASS", "severity": "none",
                "reasons": ["No sampled frame contained a detection."],
                "requires_human_confirmation": True, "detections": [],
                "uncertain_detections": 0, "policy_version": "provisional-1.0"}
    order = {"PASS": 0, "MANUAL_REVIEW": 1, "REJECT": 2}
    worst = max(decisions, key=lambda item: order.get(item["decision"], 1))
    severities = [item.get("severity", "none") for item in decisions]
    severity_order = {"none": 0, "low": 1, "medium": 2, "high": 3}
    severity = max(severities, key=lambda item: severity_order.get(item, 0))
    detections = []
    for frame in decisions:
        detections.extend(frame.get("detections", []))
    return {
        "decision": worst["decision"],
        "severity": severity,
        "reasons": [f"Aggregate of {len(decisions)} sampled frames; worst-case decision retained."],
        "requires_human_confirmation": True,
        "detections": detections[:200],
        "uncertain_detections": sum(len(frame.get("detections", [])) for frame in decisions),
        "policy_version": worst.get("policy_version", "provisional-1.0"),
    }


def run_video(model_id: str | None, data: bytes, filename: str, confidence: float | None = None,
              sample_fps: float = 1.0, max_frames: int = 48, max_seconds: float = 60.0,
              industry: str = "Steel manufacturing", product: str | None = None,
              production_batch: str | None = None) -> dict:
    """Sample frames, inspect them with the same pipeline, and aggregate a summary."""
    import tempfile
    import time

    import cv2

    from .inference import predict_image

    model = resolve_model(model_id)
    threshold = float(confidence if confidence is not None else model["confidence_threshold"] or 0.25)
    threshold = max(0.01, min(0.95, threshold))
    identifier = inspection_id("VID")
    safe_name = SAFE_ID.sub("_", Path(filename).name)[-80:]
    suffix = Path(safe_name).suffix.lower() or ".mp4"
    video_path = INSPECTION_DIR / f"{identifier}_video{suffix}"
    INSPECTION_DIR.mkdir(parents=True, exist_ok=True)
    video_path.write_bytes(data)
    started = time.perf_counter()

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as temp:
        temp.write(data)
        temp_path = Path(temp.name)
    capture = cv2.VideoCapture(str(temp_path))
    if not capture.isOpened():
        temp_path.unlink(missing_ok=True)
        raise ValueError("Could not decode the uploaded video")
    fps = float(capture.get(cv2.CAP_PROP_FPS) or 25.0)
    source_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration = source_frames / fps if fps > 0 else 0.0
    interval = max(1, int(round(fps / max(0.1, sample_fps))))
    frame_index = 0
    sampled = 0
    decisions: list[dict] = []
    frame_rows: list[dict] = []
    annotated_first = None
    original_first = None
    try:
        while sampled < max_frames:
            ok, frame = capture.read()
            if not ok:
                break
            if frame_index % interval != 0:
                frame_index += 1
                continue
            timestamp = frame_index / fps if fps else 0.0
            if timestamp > max_seconds:
                break
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result, _ = predict_image(model["id"], int(model["imgsz"]), rgb, threshold)
            decision = evaluate(result["detections"], threshold)
            decisions.append(decision)
            if annotated_first is None:
                original_first = rgb.copy()
                annotated_first = annotate(rgb, decision["detections"], decision["decision"])
            frame_rows.append({
                "frame": frame_index,
                "timestamp_s": round(timestamp, 2),
                "decision": decision["decision"],
                "severity": decision["severity"],
                "defects": len(decision["detections"]),
                "top_confidence": max((item["confidence"] for item in decision["detections"]), default=None),
                "inference_ms": result["inference_ms"],
            })
            sampled += 1
            frame_index += 1
    finally:
        capture.release()
        temp_path.unlink(missing_ok=True)

    if not frame_rows:
        video_path.unlink(missing_ok=True)
        raise ValueError("No frames could be extracted from the video")

    aggregate = _decision_from_frames(decisions)
    image_path = None
    annotated_path = None
    if original_first is not None:
        from .inference import encode_jpeg
        image_path = str((INSPECTION_DIR / f"{identifier}_original.jpg").relative_to(INSPECTION_DIR.parent.parent))
        (INSPECTION_DIR / f"{identifier}_original.jpg").write_bytes(encode_jpeg(original_first))
        annotated_path = save_annotated(identifier, annotated_first)
    defects = [
        {"class": item["class"], "confidence": item["confidence"],
         "bbox": item.get("bbox"), "severity": item.get("severity"),
         "uncertain": item.get("uncertain"), "area_ratio": item.get("area_ratio")}
        for item in aggregate["detections"][:120]
    ]
    processing_ms = round((time.perf_counter() - started) * 1000, 2)
    summary = {
        "source_fps": round(fps, 2),
        "duration_s": round(duration, 2),
        "source_frames": source_frames,
        "sampled_frames": sampled,
        "sample_fps": sample_fps,
        "max_frames": max_frames,
        "timeline": frame_rows,
        "reject_frames": sum(1 for row in frame_rows if row["decision"] == "REJECT"),
        "review_frames": sum(1 for row in frame_rows if row["decision"] == "MANUAL_REVIEW"),
        "pass_frames": sum(1 for row in frame_rows if row["decision"] == "PASS"),
    }
    record = {
        "id": identifier,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_type": "video",
        "industry": industry,
        "product": product,
        "production_batch": production_batch,
        "inspection_profile": "Steel surface · video sampled",
        "original_filename": safe_name,
        "image_path": image_path,
        "annotated_path": annotated_path,
        "image_width": int(original_first.shape[1]) if original_first is not None else None,
        "image_height": int(original_first.shape[0]) if original_first is not None else None,
        "decision": aggregate["decision"],
        "severity": aggregate["severity"],
        "requires_human_confirmation": True,
        "reasons": aggregate["reasons"],
        "defects": defects,
        "detections": aggregate["detections"],
        "model_id": model["id"],
        "model_name": model["name"],
        "model_version": model["version"],
        "confidence_threshold": round(threshold, 4),
        "processing_ms": processing_ms,
        "inference_ms": round(sum(row["inference_ms"] for row in frame_rows) / len(frame_rows), 2),
        "policy_version": aggregate["policy_version"],
        "video_path": str(video_path.relative_to(INSPECTION_DIR.parent.parent)),
        "video_summary": summary,
        "review_status": "PENDING",
    }
    return serialize(storage.create_inspection(record))
