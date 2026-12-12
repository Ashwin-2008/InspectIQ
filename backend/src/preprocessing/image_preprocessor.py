"""Letterbox preprocessing shared by PyTorch, ONNX, and tests."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np


def letterbox(image: np.ndarray, new_shape=(320, 320), color=(114, 114, 114)):
    """Resize with preserved aspect ratio and pad to a square."""
    if isinstance(new_shape, int):
        new_shape = (new_shape, new_shape)
    h, w = image.shape[:2]
    r = min(new_shape[0] / h, new_shape[1] / w)
    new_w, new_h = int(round(w * r)), int(round(h * r))
    resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
    dw, dh = (new_shape[1] - new_w) / 2, (new_shape[0] - new_h) / 2
    top, bottom = int(round(dh - 0.1)), int(round(dh + 0.1))
    left, right = int(round(dw - 0.1)), int(round(dw + 0.1))
    padded = cv2.copyMakeBorder(resized, top, bottom, left, right,
                                cv2.BORDER_CONSTANT, value=color)
    return padded, r, (left, top)


def preprocess_image(path: str | Path, imgsz: int = 320):
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"Could not read image: {path}")
    padded, ratio, pad = letterbox(image, (imgsz, imgsz))
    rgb = cv2.cvtColor(padded, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    tensor = np.transpose(rgb, (2, 0, 1))[None]
    return tensor, {"original_shape": image.shape[:2], "ratio": ratio, "padding": pad,
                    "input_shape": (imgsz, imgsz)}


def scale_boxes_to_original(boxes: np.ndarray, meta: dict) -> np.ndarray:
    """Undo letterbox scale/padding for xyxy boxes in the network input space."""
    boxes = boxes.copy().astype(np.float32)
    left, top = meta["padding"]
    ratio = meta["ratio"]
    boxes[:, [0, 2]] = (boxes[:, [0, 2]] - left) / ratio
    boxes[:, [1, 3]] = (boxes[:, [1, 3]] - top) / ratio
    h, w = meta["original_shape"]
    boxes[:, [0, 2]] = boxes[:, [0, 2]].clip(0, w)
    boxes[:, [1, 3]] = boxes[:, [1, 3]].clip(0, h)
    return boxes
