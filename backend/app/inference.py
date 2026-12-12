"""Reusable YOLO11 preprocessing, ONNX inference, postprocessing and annotation."""
from __future__ import annotations

import io
import threading
import time
from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

from .config import CLASS_NAMES, MODELS_DIR

SEVERITY_COLORS = {
    "high": (239, 68, 68),
    "medium": (245, 158, 11),
    "low": (34, 197, 94),
}


def letterbox(image: np.ndarray, size: int):
    height, width = image.shape[:2]
    scale = min(size / width, size / height)
    new_w, new_h = max(1, round(width * scale)), max(1, round(height * scale))
    resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
    canvas = np.full((size, size, 3), 114, dtype=np.uint8)
    pad_x = (size - new_w) // 2
    pad_y = (size - new_h) // 2
    canvas[pad_y:pad_y + new_h, pad_x:pad_x + new_w] = resized
    return canvas, scale, pad_x, pad_y


def nms(boxes: np.ndarray, scores: np.ndarray, iou_threshold: float = 0.45) -> list[int]:
    if len(boxes) == 0:
        return []
    x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    areas = np.maximum(0, x2 - x1) * np.maximum(0, y2 - y1)
    order = scores.argsort()[::-1]
    keep = []
    while order.size:
        i = order[0]
        keep.append(int(i))
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        inter = np.maximum(0, xx2 - xx1) * np.maximum(0, yy2 - yy1)
        union = areas[i] + areas[order[1:]] - inter + 1e-9
        iou = inter / union
        order = order[1:][iou <= iou_threshold]
    return keep


@dataclass
class LoadedModel:
    model_id: str
    imgsz: int
    session: ort.InferenceSession
    input_name: str
    output_name: str
    lock: threading.Lock
    loaded_at: float


class ModelCache:
    """Process-local cache. A checkpoint is loaded once, not once per image."""

    def __init__(self, max_loaded: int = 3) -> None:
        self._models: dict[str, LoadedModel] = {}
        self._lock = threading.Lock()
        self._max_loaded = max_loaded

    def get(self, model_id: str, imgsz: int) -> LoadedModel:
        key = f"{model_id}:{imgsz}"
        with self._lock:
            cached = self._models.get(key)
            if cached:
                return cached
            path = MODELS_DIR / f"{model_id}.onnx"
            if not path.exists():
                raise FileNotFoundError(f"ONNX model not found for {model_id}")
            if len(self._models) >= self._max_loaded:
                oldest = min(self._models, key=lambda item: self._models[item].loaded_at)
                self._models.pop(oldest, None)
            options = ort.SessionOptions()
            options.intra_op_num_threads = 2
            options.inter_op_num_threads = 1
            options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            session = ort.InferenceSession(str(path), sess_options=options,
                                           providers=["CPUExecutionProvider"])
            inputs = session.get_inputs()
            if len(inputs) != 1:
                raise RuntimeError("Expected a single ONNX input")
            model = LoadedModel(
                model_id=model_id, imgsz=imgsz, session=session,
                input_name=inputs[0].name, output_name=session.get_outputs()[0].name,
                lock=threading.Lock(), loaded_at=time.time(),
            )
            # Warm up outside the per-request path.
            dummy = np.zeros((1, 3, imgsz, imgsz), dtype=np.float32)
            session.run([model.output_name], {model.input_name: dummy})
            self._models[key] = model
            return model

    def status(self) -> list[dict]:
        with self._lock:
            return [{
                "key": key, "loaded_at": value.loaded_at,
                "model_id": value.model_id, "imgsz": value.imgsz,
            } for key, value in self._models.items()]


CACHE = ModelCache()


def load_image(data: bytes) -> np.ndarray:
    image = Image.open(io.BytesIO(data))
    image = ImageOps.exif_transpose(image).convert("RGB")
    if image.width < 16 or image.height < 16:
        raise ValueError("Image is too small")
    if image.width > 8192 or image.height > 8192:
        raise ValueError("Image dimensions exceed 8192 px")
    return np.asarray(image)


def preprocess(image: np.ndarray, imgsz: int) -> tuple[np.ndarray, dict]:
    height, width = image.shape[:2]
    canvas, scale, pad_x, pad_y = letterbox(image, imgsz)
    blob = np.ascontiguousarray((canvas.astype(np.float32) / 255.0).transpose(2, 0, 1)[None])
    return blob, {
        "width": width, "height": height, "scale": scale,
        "pad_x": pad_x, "pad_y": pad_y, "imgsz": imgsz,
    }


def run_inference(model_id: str, imgsz: int, blob: np.ndarray) -> tuple[np.ndarray, float]:
    model = CACHE.get(model_id, imgsz)
    started = time.perf_counter()
    with model.lock:
        output = model.session.run([model.output_name], {model.input_name: blob})[0]
    return np.asarray(output), (time.perf_counter() - started) * 1000


def postprocess(output: np.ndarray, meta: dict, confidence: float,
                iou: float = 0.45, max_det: int = 100) -> list[dict]:
    prediction = output
    if prediction.ndim == 3:
        prediction = prediction[0]
    # Raw YOLO exports are (channels, anchors); squeeze/create-style exports are (anchors, channels).
    if prediction.shape[0] < prediction.shape[1]:
        prediction = prediction.T
    if prediction.shape[1] < 5:
        raise RuntimeError(f"Unexpected model output shape {prediction.shape}")

    boxes_xywh = prediction[:, :4]
    class_scores = prediction[:, 4:4 + len(CLASS_NAMES)]
    class_ids = class_scores.argmax(axis=1)
    scores = class_scores[np.arange(len(class_scores)), class_ids]
    keep = scores >= confidence
    boxes_xywh, scores, class_ids = boxes_xywh[keep], scores[keep], class_ids[keep]

    detections: list[dict] = []
    if len(boxes_xywh):
        width, height = meta["width"], meta["height"]
        cx, cy, bw, bh = (boxes_xywh[:, i] for i in range(4))
        boxes = np.stack([cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2], axis=1)
        boxes[:, [0, 2]] = (boxes[:, [0, 2]] - meta["pad_x"]) / meta["scale"]
        boxes[:, [1, 3]] = (boxes[:, [1, 3]] - meta["pad_y"]) / meta["scale"]
        boxes[:, [0, 2]] = np.clip(boxes[:, [0, 2]], 0, width)
        boxes[:, [1, 3]] = np.clip(boxes[:, [1, 3]], 0, height)
        selected: list[int] = []
        for cls in np.unique(class_ids):
            idx = np.where(class_ids == cls)[0]
            selected.extend(idx[i] for i in nms(boxes[idx], scores[idx], iou))
        selected.sort(key=lambda index: float(scores[index]), reverse=True)
        for index in selected[:max_det]:
            x1, y1, x2, y2 = (float(value) for value in boxes[index])
            if x2 - x1 < 1 or y2 - y1 < 1:
                continue
            detections.append({
                "id": f"det-{len(detections) + 1:03d}",
                "class": CLASS_NAMES[int(class_ids[index])],
                "class_id": int(class_ids[index]),
                "confidence": round(float(scores[index]), 5),
                "x": round(x1 / width, 6),
                "y": round(y1 / height, 6),
                "width": round((x2 - x1) / width, 6),
                "height": round((y2 - y1) / height, 6),
                "bbox": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                "pixel_box": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
            })
    return detections


def predict(model_id: str, imgsz: int, data: bytes, confidence: float,
            iou: float = 0.45, max_det: int = 100) -> dict:
    started = time.perf_counter()
    image = load_image(data)
    preprocess_started = time.perf_counter()
    blob, meta = preprocess(image, imgsz)
    preprocess_ms = (time.perf_counter() - preprocess_started) * 1000
    output, inference_ms = run_inference(model_id, imgsz, blob)
    post_started = time.perf_counter()
    detections = postprocess(output, meta, confidence, iou, max_det)
    postprocess_ms = (time.perf_counter() - post_started) * 1000
    return {
        "detections": detections,
        "inference_ms": round(inference_ms, 2),
        "preprocess_ms": round(preprocess_ms, 2),
        "postprocess_ms": round(postprocess_ms, 2),
        "total_ms": round((time.perf_counter() - started) * 1000, 2),
        "image": {"width": meta["width"], "height": meta["height"]},
    }


def predict_image(model_id: str, imgsz: int, image: np.ndarray,
                  confidence: float) -> tuple[dict, np.ndarray]:
    started = time.perf_counter()
    preprocess_started = time.perf_counter()
    blob, meta = preprocess(image, imgsz)
    preprocess_ms = (time.perf_counter() - preprocess_started) * 1000
    output, inference_ms = run_inference(model_id, imgsz, blob)
    postprocess_started = time.perf_counter()
    detections = postprocess(output, meta, confidence)
    postprocess_ms = (time.perf_counter() - postprocess_started) * 1000
    return {
        "detections": detections,
        "inference_ms": round(inference_ms, 2),
        "preprocess_ms": round(preprocess_ms, 2),
        "postprocess_ms": round(postprocess_ms, 2),
        "total_ms": round((time.perf_counter() - started) * 1000, 2),
        "image": {"width": meta["width"], "height": meta["height"]},
    }, image


def annotate(image: np.ndarray, detections: list[dict], decision: str | None = None) -> np.ndarray:
    """Draw boxes, class labels, confidence and an advisory decision banner."""
    canvas = image.copy()
    height, width = canvas.shape[:2]
    thickness = max(2, round(max(width, height) / 320))
    for detection in detections:
        color = SEVERITY_COLORS.get(detection.get("severity", "medium"), (81, 69, 229))
        x1, y1, x2, y2 = (int(round(value)) for value in detection.get("pixel_box", detection.get("bbox")))
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, thickness)
        label = f"{detection['class']} {detection['confidence'] * 100:.0f}%"
        (text_w, text_h), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
        top = max(0, y1 - text_h - baseline - 6)
        cv2.rectangle(canvas, (x1, top), (x1 + text_w + 8, y1), color, -1)
        cv2.putText(canvas, label, (x1 + 4, y1 - baseline - 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 255), 1, cv2.LINE_AA)

    if decision:
        colors = {"PASS": (34, 197, 94), "MANUAL_REVIEW": (245, 158, 11), "REJECT": (239, 68, 68)}
        banner_color = colors.get(decision, (100, 116, 139))
        label = f"INSPECTIQ  {decision.replace('_', ' ')}  |  {len(detections)} DEFECTS"
        cv2.rectangle(canvas, (0, 0), (width, 32), banner_color, -1)
        cv2.putText(canvas, label, (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                    (255, 255, 255), 1, cv2.LINE_AA)
    return canvas


def encode_jpeg(image: np.ndarray, quality: int = 88) -> bytes:
    ok, buffer = cv2.imencode(".jpg", cv2.cvtColor(image, cv2.COLOR_RGB2BGR),
                              [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        raise ValueError("Could not encode annotated image")
    return buffer.tobytes()


def synthetic_steel_frame(size: int = 640, seed: int = 0) -> np.ndarray:
    """Deterministic synthetic steel surface.

    Used only by the connectivity demo so an operator can verify that the
    inference path is live without a real capture. Nothing about the scene is
    real production data and results are never persisted.
    """
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    base = 128 + 10 * np.sin(xx / 23.0) + 8 * np.cos(yy / 17.0)
    grain = rng.normal(0, 9, size=(size, size))
    canvas = np.clip(base + grain, 70, 190).astype(np.uint8)

    # Rolling direction streaks.
    for _ in range(24):
        x0 = int(rng.integers(0, size))
        y0 = int(rng.integers(0, size))
        x1 = int(np.clip(x0 + rng.integers(-140, 140), 0, size - 1))
        y1 = int(np.clip(y0 + rng.integers(-24, 24), 0, size - 1))
        cv2.line(canvas, (x0, y0), (x1, y1), int(rng.integers(150, 178)), thickness=1, lineType=cv2.LINE_AA)

    # Dark irregular patches similar to scale / inclusion texture.
    for _ in range(5):
        cx, cy = int(rng.integers(80, size - 80)), int(rng.integers(80, size - 80))
        radius = int(rng.integers(24, 60))
        axes = (radius, int(radius * rng.uniform(0.6, 1.4)))
        angle = float(rng.uniform(0, 180))
        overlay = canvas.copy()
        cv2.ellipse(overlay, (cx, cy), axes, angle, 0, 360, int(rng.integers(60, 96)), -1)
        canvas = cv2.addWeighted(overlay, 0.55, canvas, 0.45, 0)

    # Fine crazing-like cracks.
    for _ in range(9):
        points = []
        x, y = int(rng.integers(0, size)), int(rng.integers(0, size))
        for _ in range(int(rng.integers(3, 6))):
            x = int(np.clip(x + rng.integers(-90, 90), 0, size - 1))
            y = int(np.clip(y + rng.integers(-90, 90), 0, size - 1))
            points.append((x, y))
        cv2.polylines(canvas, [np.array(points)], False, int(rng.integers(30, 60)), 2, cv2.LINE_AA)

    # Bright inclusions.
    for _ in range(14):
        cx, cy = int(rng.integers(10, size - 10)), int(rng.integers(10, size - 10))
        radius = int(rng.integers(3, 10))
        cv2.circle(canvas, (cx, cy), radius, int(rng.integers(170, 215)), -1, cv2.LINE_AA)

    canvas = cv2.GaussianBlur(canvas, (3, 3), 0)
    return cv2.cvtColor(canvas, cv2.COLOR_GRAY2RGB)
