"""Capture hardware and software facts used to interpret benchmarks."""
from __future__ import annotations

import json
import os
import platform
import shutil
import sys
from pathlib import Path

import psutil


def hardware_info() -> dict:
    info = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "physical_cpus": psutil.cpu_count(logical=False),
        "ram_gb": round(psutil.virtual_memory().total / 1024 ** 3, 2),
        "python": sys.version,
        "python_executable": sys.executable,
        "disk_free_gb": round(shutil.disk_usage(Path.cwd()).free / 1024 ** 3, 2),
        "gpu": [],
        "torch": None,
        "torchvision": None,
        "ultralytics": None,
        "onnxruntime": None,
        "cpu_model": None,
    }
    try:
        import cpuinfo
        info["cpu_model"] = cpuinfo.get_cpu_info().get("brand_raw")
    except Exception:
        pass
    try:
        import torch
        import torchvision
        info["torch"] = torch.__version__
        info["torchvision"] = torchvision.__version__
        info["cuda_available"] = torch.cuda.is_available()
        info["cuda_version"] = torch.version.cuda
        info["mps_available"] = bool(getattr(torch.backends, "mps", None) and torch.backends.mps.is_available())
        if torch.cuda.is_available():
            for i in range(torch.cuda.device_count()):
                props = torch.cuda.get_device_properties(i)
                info["gpu"].append({"index": i, "name": props.name,
                                    "vram_gb": round(props.total_memory / 1024 ** 3, 2)})
    except Exception as exc:
        info["torch_error"] = str(exc)
    try:
        from importlib.metadata import version
        info["ultralytics"] = version("ultralytics")
    except Exception:
        pass
    try:
        import onnxruntime
        info["onnxruntime"] = onnxruntime.__version__
        info["onnxruntime_providers"] = onnxruntime.get_available_providers()
    except Exception:
        pass
    return info


def save_hardware_info(path: str | Path) -> dict:
    data = hardware_info()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data
