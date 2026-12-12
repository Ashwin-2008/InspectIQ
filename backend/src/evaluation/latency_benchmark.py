"""Batch-1 latency benchmark for PyTorch and ONNX Runtime deployments."""
from __future__ import annotations

import argparse
import os
import statistics
import time
from pathlib import Path

import numpy as np
import pandas as pd
import psutil

from src.preprocessing.image_preprocessor import preprocess_image
from src.utils.configuration import RESULTS_DIR, ensure_dir, save_json
from src.utils.configuration import prepare_runtime

prepare_runtime()
from src.utils.hardware_info import hardware_info

CLASS_NAMES = ["crazing", "inclusion", "patches", "pitted_surface",
               "rolled-in_scale", "scratches"]


def stats(values):
    values = list(values)
    return {"mean_ms": round(statistics.mean(values), 3),
            "median_ms": round(statistics.median(values), 3),
            "p95_ms": round(float(np.percentile(values, 95)), 3),
            "min_ms": round(min(values), 3), "max_ms": round(max(values), 3)}


def select_image(image: str | Path | None) -> Path:
    if image:
        return Path(image)
    candidates = sorted((Path("data/processed/images/test")).glob("*.jpg"))
    if not candidates:
        raise FileNotFoundError("No test image available for benchmarking")
    return candidates[0]



def _raw_tensor(output):
    if isinstance(output, (list, tuple)):
        return output[0]
    if isinstance(output, dict):
        return next(iter(output.values()))
    return output


def benchmark_pytorch(model_path, imgsz=320, warmup=10, reps=50, image_path=None):
    import torch
    from ultralytics import YOLO
    try:
        from ultralytics.utils.nms import non_max_suppression
    except ImportError:
        from ultralytics.utils.ops import non_max_suppression
    image_path = select_image(image_path)
    torch.set_num_threads(os.cpu_count() or 4)
    load_times = []
    for _ in range(3):
        start = time.perf_counter()
        yolo = YOLO(str(model_path))
        load_times.append((time.perf_counter() - start) * 1000)
        del yolo
    model = YOLO(str(model_path))
    model.model.fuse()
    torch_model = model.model.float().eval()
    tensor_np, meta = preprocess_image(image_path, imgsz)
    tensor = torch.from_numpy(np.ascontiguousarray(tensor_np))
    with torch.inference_mode():
        for _ in range(warmup):
            _ = _raw_tensor(torch_model(tensor))
        rows = []
        rss_before = psutil.Process().memory_info().rss
        for _ in range(reps):
            t0 = time.perf_counter()
            prepared, _ = preprocess_image(image_path, imgsz)
            t1 = time.perf_counter()
            with torch.inference_mode():
                raw = _raw_tensor(torch_model(torch.from_numpy(
                    np.ascontiguousarray(prepared))))
            t2 = time.perf_counter()
            detections = non_max_suppression(raw, conf_thres=0.25, iou_thres=0.45,
                                             max_det=100)[0]
            t3 = time.perf_counter()
            rows.append(((t1 - t0) * 1000, (t2 - t1) * 1000, (t3 - t2) * 1000,
                         (t3 - t0) * 1000, 0 if detections is None else len(detections)))
        rss_after = psutil.Process().memory_info().rss
    pre = [r[0] for r in rows]
    inf = [r[1] for r in rows]
    post = [r[2] for r in rows]
    total = [r[3] for r in rows]
    return {"runtime": "pytorch", "model": str(model_path), "device": "cpu",
            "imgsz": imgsz, "batch": 1, "reps": reps, "warmup": warmup,
            "model_size_mb": round(Path(model_path).stat().st_size / 1048576, 3),
            "model_load_ms": round(statistics.median(load_times), 3),
            "preprocess": stats(pre), "inference": stats(inf),
            "postprocess_nms": stats(post), "end_to_end": stats(total),
            "throughput_fps": round(1000 / statistics.median(total), 2),
            "detections_per_image": round(statistics.mean(r[4] for r in rows), 2),
            "process_rss_mb_during": round(rss_after / 1048576, 2),
            "rss_delta_mb": round((rss_after - rss_before) / 1048576, 2),
            "torch_threads": torch.get_num_threads(), "image": str(image_path)}



def benchmark_onnx(model_path, imgsz=320, warmup=10, reps=50, image_path=None):
    import torch
    import onnxruntime as ort
    try:
        from ultralytics.utils.nms import non_max_suppression
    except ImportError:
        from ultralytics.utils.ops import non_max_suppression
    image_path = select_image(image_path)
    providers = [p for p in ("CUDAExecutionProvider", "CPUExecutionProvider")
                 if p in ort.get_available_providers()]
    start = time.perf_counter()
    session = ort.InferenceSession(str(model_path), providers=providers)
    load_ms = (time.perf_counter() - start) * 1000
    input_meta = session.get_inputs()[0]
    tensor_np, meta = preprocess_image(image_path, imgsz)
    for _ in range(warmup):
        session.run(None, {input_meta.name: np.ascontiguousarray(tensor_np)})
    rows = []
    rss_before = psutil.Process().memory_info().rss
    for _ in range(reps):
        t0 = time.perf_counter()
        prepared, _ = preprocess_image(image_path, imgsz)
        t1 = time.perf_counter()
        outputs = session.run(None, {input_meta.name: np.ascontiguousarray(prepared)})
        t2 = time.perf_counter()
        detections = non_max_suppression(torch.from_numpy(outputs[0]), conf_thres=0.25,
                                         iou_thres=0.45, max_det=100)[0]
        t3 = time.perf_counter()
        rows.append(((t1 - t0) * 1000, (t2 - t1) * 1000, (t3 - t2) * 1000,
                     (t3 - t0) * 1000, 0 if detections is None else len(detections)))
    rss_after = psutil.Process().memory_info().rss
    return {"runtime": "onnxruntime", "model": str(model_path),
            "providers": session.get_providers(), "imgsz": imgsz, "batch": 1,
            "reps": reps, "warmup": warmup,
            "model_size_mb": round(Path(model_path).stat().st_size / 1048576, 3),
            "model_load_ms": round(load_ms, 3),
            "preprocess": stats([r[0] for r in rows]),
            "inference": stats([r[1] for r in rows]),
            "postprocess_nms": stats([r[2] for r in rows]),
            "end_to_end": stats([r[3] for r in rows]),
            "throughput_fps": round(1000 / statistics.median([r[3] for r in rows]), 2),
            "detections_per_image": round(statistics.mean(r[4] for r in rows), 2),
            "process_rss_mb_during": round(rss_after / 1048576, 2),
            "rss_delta_mb": round((rss_after - rss_before) / 1048576, 2),
            "input_shape": input_meta.shape, "image": str(image_path)}



def run_benchmarks(name, torch_model=None, onnx_model=None, imgsz=320, reps=50,
                   warmup=10, image=None, out_dir=None):
    out = ensure_dir(out_dir or (RESULTS_DIR / "benchmarks"))
    results = {"name": name, "timestamp": __import__("datetime").datetime.now(
        __import__("datetime").timezone.utc).isoformat(),
        "hardware": hardware_info(), "pytorch": None, "onnx": None}
    if torch_model:
        results["pytorch"] = benchmark_pytorch(torch_model, imgsz, warmup, reps, image)
    if onnx_model:
        results["onnx"] = benchmark_onnx(onnx_model, imgsz, warmup, reps, image)
    save_json(results, out / f"{name}_latency.json")
    rows = []
    for runtime in ("pytorch", "onnx"):
        item = results[runtime]
        if item:
            rows.append({"runtime": runtime, "model_size_mb": item["model_size_mb"],
                         "load_ms": item["model_load_ms"],
                         "preprocess_p50": item["preprocess"]["median_ms"],
                         "inference_p50": item["inference"]["median_ms"],
                         "inference_p95": item["inference"]["p95_ms"],
                         "end_to_end_p50": item["end_to_end"]["median_ms"],
                         "end_to_end_p95": item["end_to_end"]["p95_ms"],
                         "fps": item["throughput_fps"]})
    pd.DataFrame(rows).to_csv(out / f"{name}_latency.csv", index=False)
    return results



def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)
    parser.add_argument("--torch", default=None)
    parser.add_argument("--onnx", default=None)
    parser.add_argument("--imgsz", type=int, default=320)
    parser.add_argument("--reps", type=int, default=50)
    parser.add_argument("--warmup", type=int, default=10)
    parser.add_argument("--image", default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()
    if not args.torch and not args.onnx:
        raise SystemExit("Provide --torch and/or --onnx")
    result = run_benchmarks(args.name, args.torch, args.onnx, args.imgsz, args.reps,
                            args.warmup, args.image, args.out)
    for runtime in ("pytorch", "onnx"):
        if result[runtime]:
            item = result[runtime]
            print(f"{runtime}: p50={item['end_to_end']['median_ms']}ms "
                  f"p95={item['end_to_end']['p95_ms']}ms fps={item['throughput_fps']}")


if __name__ == "__main__":
    main()
