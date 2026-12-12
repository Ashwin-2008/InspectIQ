"""API contract tests for the InspectIQ inference service."""
from __future__ import annotations

import numpy as np

from app.inference import letterbox, nms
from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_letterbox_square():
    image = np.zeros((100, 200, 3), dtype=np.uint8)
    canvas, scale, pad_x, pad_y = letterbox(image, 256)
    assert canvas.shape == (256, 256, 3)
    assert scale == 1.28
    assert (pad_x, pad_y) == (0, 64)


def test_nms_suppresses_overlap():
    boxes = np.array([[0, 0, 10, 10], [1, 1, 11, 11], [50, 50, 60, 60]], dtype=float)
    scores = np.array([0.9, 0.8, 0.7])
    keep = nms(boxes, scores)
    assert keep == [0, 2]


def test_health_contract():
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["runtime"] == "onnxruntime-cpu"
    assert body["status"] in {"ok", "degraded"}


def test_models_contract():
    response = client.get("/api/models")
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body["models"], list)
    assert all("available" in model for model in body["models"])


def test_unknown_model_returns_404():
    response = client.post("/api/predict/sample", data={"model": "does-not-exist"})
    assert response.status_code == 404
