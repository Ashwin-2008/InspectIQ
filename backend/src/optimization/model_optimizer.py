"""Deployment optimization plan with explicit hardware/calibration boundaries."""
from __future__ import annotations

from src.utils.configuration import CONFIG_DIR, load_yaml


def optimization_plan() -> dict:
    cfg = load_yaml(CONFIG_DIR / "optimization_config.yaml")
    return {
        "deployment_baseline": {"format": "PyTorch", "purpose": "reference"},
        "deployment_candidate": {"format": "ONNX", **cfg.get("onnx", {})},
        "quantization": {"status": "deferred",
                         "reason": "INT8 needs a representative calibration set and measured "
                                   "accuracy recovery; not claimed without validation."},
        "gpu_engines": {"status": "unavailable",
                        "reason": "No NVIDIA GPU or TensorRT runtime was detected."},
        "openvino": {"status": "not_selected",
                     "reason": "Not part of the validated deployment target for this build."},
    }


def quantization_blockers() -> list[str]:
    return ["calibration dataset export", "INT8 accuracy and latency validation",
            "target hardware runtime validation"]
