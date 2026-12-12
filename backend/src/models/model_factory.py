"""Construct Ultralytics models and report their architecture facts."""
from __future__ import annotations

from pathlib import Path

from src.utils.configuration import ARTIFACTS_DIR, CONFIG_DIR, load_yaml


def model_catalog() -> dict:
    return load_yaml(CONFIG_DIR / "model_config.yaml")


def model_spec(model_key: str) -> dict:
    cfg = model_catalog()
    models = cfg["models"]
    if model_key not in models:
        raise KeyError(f"Unknown model key {model_key!r}; choose from {sorted(models)}")
    spec = dict(models[model_key])
    spec.update({"model_key": model_key, "family": cfg["family"],
                 "framework": cfg["framework"], "default_imgsz": cfg["default_imgsz"]})
    return spec


def create_model(model_key: str, weights: str | Path | None = None):
    from ultralytics import YOLO
    spec = model_spec(model_key)
    local = ARTIFACTS_DIR / "pretrained" / spec["weights"]
    source = str(weights) if weights else (str(local) if local.exists() else spec["weights"])
    model = YOLO(source)
    return model, spec


def architecture_summary(model) -> dict:
    network = getattr(model, "model", None)
    layers = params = grads = None
    if network is not None:
        layers = len(list(network.modules()))
        params = sum(int(p.numel()) for p in network.parameters())
        grads = sum(int(p.numel()) for p in network.parameters() if p.requires_grad)
    return {"layers": layers, "parameters": params, "gradients": grads,
            "task": getattr(model, "task", None),
            "class_names": getattr(model, "names", None)}
