"""Import the artifact ZIP downloaded from Colab into the backend.

Usage:
    python -m tools.import_artifacts path/to/inspectiq_trained_models.zip --replace
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))


def copy_tree(source: Path, target: Path, replace: bool) -> int:
    copied = 0
    for path in source.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(source)
        destination = target / relative
        if destination.exists() and not replace:
            print(f"skip existing {destination}")
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
        copied += 1
    return copied


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--replace", action="store_true",
                        help="Overwrite existing checkpoints, ONNX files and metrics")
    args = parser.parse_args()
    if not args.bundle.exists():
        raise SystemExit(f"Bundle not found: {args.bundle}")

    with tempfile.TemporaryDirectory(prefix="inspectiq-import-") as tmp:
        with zipfile.ZipFile(args.bundle) as archive:
            names = archive.namelist()
            if not any(name.startswith("artifacts/") for name in names):
                raise SystemExit("Bundle does not contain an artifacts/ directory")
            archive.extractall(tmp)
        root = Path(tmp)
        artifacts = root / "artifacts"
        copied = copy_tree(artifacts, BACKEND / "artifacts", args.replace)
        results = root / "results"
        if results.exists():
            copied += copy_tree(results, BACKEND / "results", args.replace)
        print(f"imported {copied} files")

    manifest = BACKEND / "artifacts" / "model_manifest.json"
    if manifest.exists():
        data = json.loads(manifest.read_text(encoding="utf-8"))
        models = [m["name"] for m in data.get("models", []) if m.get("checkpoint")]
        print("checkpoints:", models)
        print("champion:", data.get("champion"))
        if data.get("champion") not in models:
            raise SystemExit("Imported manifest champion is missing from the model list")
    else:
        print("warning: bundle did not contain artifacts/model_manifest.json")

    onnx = sorted((BACKEND / "artifacts" / "models").glob("*.onnx"))
    print("onnx models:", [p.name for p in onnx])
    if not onnx:
        raise SystemExit("No ONNX models were imported")


if __name__ == "__main__":
    main()
