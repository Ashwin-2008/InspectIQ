from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = BACKEND_ROOT / "artifacts" / "models"
CHECKPOINT_DIR = BACKEND_ROOT / "artifacts" / "checkpoints"
INSPECTION_DIR = BACKEND_ROOT / "artifacts" / "inspections"
DB_PATH = BACKEND_ROOT / "artifacts" / "inspectiq.db"
RESULTS_DIR = BACKEND_ROOT / "results"
CONFIG_DIR = BACKEND_ROOT / "config"
DECISION_RULES = CONFIG_DIR / "decision_rules.yaml"
SAMPLE_DIR = BACKEND_ROOT / "data" / "processed" / "images" / "val"
FRONTEND_DIST = BACKEND_ROOT.parent / "frontend" / "dist"

CLASS_NAMES = ["crazing", "inclusion", "patches", "pitted_surface", "rolled-in_scale", "scratches"]
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_VIDEO_BYTES = 60 * 1024 * 1024
DEFAULT_ACTIVE_MODEL = "yolov11m_baseline"
DEFAULT_CHAMPION_MODEL = "yolov11m_baseline"

MODEL_CATALOG = {
    "yolov11n_baseline": {
        "name": "YOLO11 Nano", "architecture": "YOLO11n", "params_m": 2.58,
        "imgsz": 256, "version": "1.0.0", "trained_epochs": 20,
        "trained_on": "NEU-DET (Colab T4)", "industry": "Steel manufacturing",
        "checkpoint": "yolov11n_baseline_best.pt", "onnx": "yolov11n_baseline.onnx",
        "role": "baseline",
    },
    "yolov11s_baseline": {
        "name": "YOLO11 Small", "architecture": "YOLO11s", "params_m": 9.41,
        "imgsz": 256, "version": "1.0.0", "trained_epochs": 20,
        "trained_on": "NEU-DET (Colab T4)", "industry": "Steel manufacturing",
        "checkpoint": "yolov11s_baseline_best.pt", "onnx": "yolov11s_baseline.onnx",
        "role": "baseline",
    },
    "yolov11m_baseline": {
        "name": "YOLO11 Medium", "architecture": "YOLO11m", "params_m": 20.03,
        "imgsz": 256, "version": "1.0.0", "trained_epochs": 20,
        "trained_on": "NEU-DET (Colab T4)", "industry": "Steel manufacturing",
        "checkpoint": "yolov11m_baseline_best.pt", "onnx": "yolov11m_baseline.onnx",
        "role": "champion",
    },
}
