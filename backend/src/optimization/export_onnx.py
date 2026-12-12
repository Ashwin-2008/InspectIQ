"""Export a trained checkpoint to ONNX and verify numerical parity."""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import numpy as np

from src.preprocessing.image_preprocessor import preprocess_image
from src.utils.configuration import (ARTIFACTS_DIR, CONFIG_DIR, RESULTS_DIR,
                                     ensure_dir, load_yaml, save_json)
from src.utils.configuration import prepare_runtime

prepare_runtime()
from src.utils.reproducibility import sha256_file


def select_reference_image() -> Path:
    candidates = sorted((Path("data/processed/images/val")).glob("*.jpg"))
    if not candidates:
        raise FileNotFoundError("No processed test image found")
    return candidates[0]


def export_onnx(model_path, output_path, imgsz=320, opset=12):
    from ultralytics import YOLO
    source = Path(model_path)
    model = YOLO(str(source))
    exported = model.export(format="onnx", imgsz=imgsz, opset=opset, simplify=True,
                            dynamic=False, batch=1, device="cpu", half=False,
                            int8=False, nms=False)
    exported = Path(exported)
    if not exported.exists():
        raise FileNotFoundError(f"Ultralytics returned missing path {exported}")
    output = Path(output_path)
    ensure_dir(output.parent)
    if exported.resolve() != output.resolve():
        shutil.copy2(exported, output)
    return output



def validate_onnx(onnx_path, torch_path, imgsz=320, image=None):
    import onnx
    import onnxruntime as ort
    import torch
    from ultralytics import YOLO
    onnx_path, torch_path = Path(onnx_path), Path(torch_path)
    onnx_model = onnx.load(str(onnx_path))
    onnx.checker.check_model(onnx_model)
    providers = [p for p in ("CUDAExecutionProvider", "CPUExecutionProvider")
                 if p in ort.get_available_providers()]
    session = ort.InferenceSession(str(onnx_path), providers=providers)
    input_meta = session.get_inputs()[0]
    image = Path(image) if image else select_reference_image()
    tensor, _ = preprocess_image(image, imgsz)
    tensor = np.ascontiguousarray(tensor)
    yolo = YOLO(str(torch_path))
    yolo.model.fuse()
    with torch.inference_mode():
        torch_out = yolo.model(torch.from_numpy(tensor))
    if isinstance(torch_out, (list, tuple)):
        torch_out = torch_out[0]
    torch_array = torch_out.cpu().numpy()
    onnx_out = session.run(None, {input_meta.name: tensor})[0]
    if torch_array.shape != onnx_out.shape:
        raise ValueError(f"Output shape mismatch: torch {torch_array.shape} "
                         f"vs onnx {onnx_out.shape}")
    diff = np.abs(torch_array - onnx_out)
    denom = np.maximum(np.abs(torch_array), 1e-6)
    parity = {"max_abs_diff": float(diff.max()),
              "mean_abs_diff": float(diff.mean()),
              "max_relative_diff": float((diff / denom).max()),
              "allclose_atol_1e5": bool(np.allclose(torch_array, onnx_out, atol=1e-5,
                                                    rtol=1e-4))}
    try:
        from ultralytics.utils.nms import non_max_suppression
    except ImportError:
        from ultralytics.utils.ops import non_max_suppression
    t_det = non_max_suppression(torch.from_numpy(torch_array), conf_thres=0.25,
                                iou_thres=0.45, max_det=100)[0]
    o_det = non_max_suppression(torch.from_numpy(onnx_out), conf_thres=0.25,
                                iou_thres=0.45, max_det=100)[0]
    parity["torch_detections"] = 0 if t_det is None else int(len(t_det))
    parity["onnx_detections"] = 0 if o_det is None else int(len(o_det))
    parity["detection_count_match"] = parity["torch_detections"] == parity["onnx_detections"]
    return {"onnx_path": str(onnx_path), "torch_path": str(torch_path),
            "imgsz": imgsz, "input_name": input_meta.name,
            "input_shape": input_meta.shape, "providers": session.get_providers(),
            "opsets": [{"domain": op.domain, "version": op.version}
                       for op in onnx_model.opset_import],
            "onnx_size_mb": round(onnx_path.stat().st_size / 1048576, 3),
            "onnx_sha256": sha256_file(onnx_path), "parity": parity,
            "reference_image": str(image), "passed": bool(
                parity["allclose_atol_1e5"] and parity["detection_count_match"])}



def main():
    cfg = load_yaml(CONFIG_DIR / "optimization_config.yaml")["onnx"]
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--imgsz", type=int, default=int(cfg.get("imgsz", 320)))
    parser.add_argument("--opset", type=int, default=int(cfg.get("opset", 12)))
    parser.add_argument("--image", default=None)
    args = parser.parse_args()
    onnx_path = ARTIFACTS_DIR / "models" / f"{args.name}.onnx"
    export_onnx(args.model, onnx_path, args.imgsz, args.opset)
    validation = validate_onnx(onnx_path, args.model, args.imgsz, args.image)
    out = ensure_dir(RESULTS_DIR / "optimization")
    save_json(validation, out / f"{args.name}_onnx_validation.json")
    save_json(validation, onnx_path.with_suffix(".onnx.json"))
    if not validation["passed"]:
        raise SystemExit(f"ONNX parity validation failed: {validation['parity']}")
    print({k: validation[k] for k in ("onnx_path", "onnx_size_mb", "providers", "passed")})


if __name__ == "__main__":
    main()
