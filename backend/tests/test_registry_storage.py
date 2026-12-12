"""Registry, decision policy, persistence, analytics and media contract tests."""
from __future__ import annotations

import json

import numpy as np
import pytest

from app import storage
from app.config import CLASS_NAMES
from app.decision import evaluate
from app.inference import postprocess, synthetic_steel_frame
from app.registry import discover_models, get_active_model, list_models


@pytest.fixture()
def client():
    from app.main import app
    from fastapi.testclient import TestClient

    with TestClient(app) as test_client:
        yield test_client


def _detection(**overrides):
    base = {
        "id": "det-001", "class": "scratches", "class_id": 5, "confidence": 0.62,
        "x": 0.1, "y": 0.1, "width": 0.1, "height": 0.1,
        "bbox": [10.0, 10.0, 60.0, 60.0], "pixel_box": [10.0, 10.0, 60.0, 60.0],
    }
    base.update(overrides)
    return base


def test_all_three_checkpoints_are_registered():
    models = list_models()
    assert len(models) == 3
    found = {model["id"]: model for model in models}
    assert "yolov11m_baseline" in found
    assert all(model["available"] for model in models)
    # Real filesystem sizes, not invented numbers.
    assert found["yolov11n_baseline"]["onnx_size_mb"] == pytest.approx(9.944, abs=0.01)
    assert found["yolov11s_baseline"]["onnx_size_mb"] == pytest.approx(36.006, abs=0.01)
    assert found["yolov11m_baseline"]["onnx_size_mb"] == pytest.approx(76.534, abs=0.01)
    assert found["yolov11n_baseline"]["confidence_threshold"] == pytest.approx(0.15)
    assert found["yolov11s_baseline"]["confidence_threshold"] == pytest.approx(0.175)
    assert found["yolov11m_baseline"]["confidence_threshold"] == pytest.approx(0.175)


def test_champion_flag_is_medium_and_single_active():
    from app.config import DEFAULT_CHAMPION_MODEL

    models = {model["id"]: model for model in list_models()}
    assert models[DEFAULT_CHAMPION_MODEL]["is_champion"] is True
    assert sum(1 for model in models.values() if model["is_champion"]) == 1
    assert sum(1 for model in models.values() if model["is_active"]) == 1
    active = get_active_model()
    assert active["is_active"] is True


def test_activation_roundtrip_and_persistence():
    original = get_active_model()["id"]
    try:
        storage.activate_model("yolov11n_baseline")
        assert get_active_model()["id"] == "yolov11n_baseline"
        assert storage.get_model("yolov11n_baseline")["is_active"] is True
        assert sum(1 for model in list_models() if model["is_active"]) == 1
    finally:
        storage.activate_model(original)
    assert get_active_model()["id"] == original


def test_disk_discovery_matches_registry():
    disk = {model["id"]: model for model in discover_models()}
    registry = {model["id"]: model for model in list_models()}
    assert set(disk) <= set(registry)
    for model_id, model in disk.items():
        assert registry[model_id]["onnx_sha256"] == model["onnx_sha256"]


def test_decision_engine_uses_threshold_not_confidence_labels():
    clear = evaluate([_detection(confidence=0.71)], 0.15)
    assert clear["decision"] in {"MANUAL_REVIEW", "REJECT"}
    assert clear["severity"] in {"low", "medium", "high"}

    empty = evaluate([], 0.15)
    assert empty["decision"] == "PASS"
    assert empty["severity"] == "none"

    near_threshold = evaluate([_detection(confidence=0.16)], 0.15)
    assert near_threshold["requires_human_confirmation"] is True
    assert any("threshold" in reason for reason in near_threshold["reasons"])


def test_known_classes_only():
    detections = [_detection(confidence=0.7)]
    assert evaluate(detections, 0.15)["detections"][0]["class"] in CLASS_NAMES


def test_postprocess_returns_normalized_boxes():
    raw = np.zeros((1, 4 + len(CLASS_NAMES), 8400), dtype=np.float32)
    raw[0, :4, 500] = [128, 100, 40, 40]
    raw[0, 4 + CLASS_NAMES.index("patches"), 500] = 0.9
    meta = {"width": 200, "height": 200, "scale": 0.78125, "pad_x": 0, "pad_y": 44, "imgsz": 256}
    detections = postprocess(raw, meta, 0.1)
    assert len(detections) == 1
    detection = detections[0]
    assert detection["class"] == "patches"
    assert 0.0 <= detection["x"] <= 1.0 and 0.0 <= detection["width"] <= 1.0
    assert detection["bbox"][2] > detection["bbox"][0]


def test_synthetic_demo_frame_is_valid_image():
    frame = synthetic_steel_frame(size=256, seed=3)
    assert frame.shape == (256, 256, 3)
    assert frame.dtype == np.uint8
    assert synthetic_steel_frame(size=256, seed=3).tolist() == frame.tolist()


def test_inspection_storage_crud():
    record = {
        "id": "INS-TEST-CRUD", "created_at": "2026-01-01T00:00:00+00:00",
        "source_type": "image", "industry": "Steel manufacturing", "product": None,
        "production_batch": None, "inspection_profile": "test", "original_filename": "t.jpg",
        "image_path": None, "annotated_path": None, "image_width": 200, "image_height": 200,
        "decision": "MANUAL_REVIEW", "severity": "high", "requires_human_confirmation": True,
        "reasons": ["test"], "defects": [], "detections": [],
        "model_id": "yolov11m_baseline", "model_name": "YOLO11 Medium", "model_version": "1.0.0",
        "confidence_threshold": 0.175, "processing_ms": 10.0, "inference_ms": 9.0,
        "policy_version": "provisional-1.0", "review_status": "PENDING",
    }
    created = storage.create_inspection(record)
    assert created["id"] == "INS-TEST-CRUD"
    assert storage.get_inspection("INS-TEST-CRUD")["decision"] == "MANUAL_REVIEW"
    items, total = storage.list_inspections({"limit": 5})
    assert total >= 1 and items[0]["id"]
    reviewed = storage.review_inspection("INS-TEST-CRUD", "REJECT", "QA", "checked")
    assert reviewed["final_decision"] == "REJECT"
    assert reviewed["review_status"] == "COMPLETED"
    try:
        storage.delete_inspection("INS-TEST-CRUD")
        assert storage.get_inspection("INS-TEST-CRUD") is None
    finally:
        storage.delete_inspection("INS-TEST-CRUD")


def test_analytics_shape():
    summary = storage.analytics_summary()
    for key in ("total_inspections", "pass_count", "review_count", "reject_count",
                "by_decision", "inspections_last_7d"):
        assert key in summary
    defects = storage.analytics_defects()
    for key in ("by_class", "recent_defects", "timeline"):
        assert key in defects


def test_api_registry_and_activation_contract(client):
    body = client.get("/api/models").json()
    assert {model["id"] for model in body["models"]} == {
        "yolov11n_baseline", "yolov11s_baseline", "yolov11m_baseline"}
    active_id = body["active_model"]
    switch = client.post("/api/models/yolov11s_baseline/activate", data={})
    assert switch.status_code == 200
    try:
        assert client.get("/api/models/active").json()["id"] == "yolov11s_baseline"
    finally:
        client.post(f"/api/models/{active_id}/activate", data={})
    assert client.get("/api/models/active").json()["id"] == active_id


def test_api_benchmark_measures_real_latency(client):
    response = client.get("/api/benchmark?model_id=yolov11n_baseline&runs=2")
    assert response.status_code == 200
    body = response.json()
    assert body["model_id"] == "yolov11n_baseline"
    assert body["runs"] == 2
    assert body["p50_ms"] > 0 and body["p95_ms"] >= body["min_ms"]
    assert body["p50_ms"] <= body["max_ms"]


def test_api_demo_does_not_persist(client):
    before = client.get("/api/analytics/summary").json()["total_inspections"]
    response = client.post("/api/demo/inspection", data={"model_id": "yolov11n_baseline"})
    assert response.status_code == 200
    body = response.json()
    assert body["demo"] is True and body["persisted"] is False
    assert body["image_url"].startswith("data:image/jpeg;base64,")
    after = client.get("/api/analytics/summary").json()["total_inspections"]
    assert before == after


def test_api_capabilities_are_honest(client):
    capabilities = client.get("/api/capabilities").json()
    assert capabilities["image_inspection"]["available"] is True
    assert capabilities["video_inspection"]["available"] is True
    assert capabilities["camera_inspection"]["available"] is False


def test_api_rejects_non_image_upload(client):
    response = client.post("/api/inspections/image",
                           files={"file": ("notes.txt", b"hello", "text/plain")})
    assert response.status_code == 415


def test_api_validation_error_for_unknown_model(client):
    response = client.post("/api/demo/inspection", data={"model_id": "nope"})
    assert response.status_code == 422
