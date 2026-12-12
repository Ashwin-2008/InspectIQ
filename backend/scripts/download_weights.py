from pathlib import Path
import requests
base="https://github.com/ultralytics/assets/releases/download/v8.3.0/"
out=Path("artifacts/pretrained"); out.mkdir(parents=True, exist_ok=True)
for w in ["yolo11n.pt","yolo11s.pt","yolo11m.pt"]:
    p=out/w
    if not p.exists():
        r=requests.get(base+w, timeout=120)
        r.raise_for_status()
        p.write_bytes(r.content)
    print(w, p.stat().st_size)