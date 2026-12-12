"""Pascal VOC annotation parsing and strict bounding-box validation."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, asdict
from pathlib import Path

CLASS_NAMES = ["crazing", "inclusion", "patches", "pitted_surface",
               "rolled-in_scale", "scratches"]


@dataclass(frozen=True)
class DefectBox:
    class_id: int
    class_name: str
    xmin: float
    ymin: float
    xmax: float
    ymax: float
    image_width: int
    image_height: int

    @property
    def width(self) -> float:
        return self.xmax - self.xmin

    @property
    def height(self) -> float:
        return self.ymax - self.ymin

    @property
    def area_pixels(self) -> float:
        return self.width * self.height

    @property
    def area_fraction(self) -> float:
        return self.area_pixels / float(self.image_width * self.image_height)

    def to_yolo(self) -> tuple[float, float, float, float]:
        return ((self.xmin + self.xmax) / 2 / self.image_width,
                (self.ymin + self.ymax) / 2 / self.image_height,
                self.width / self.image_width, self.height / self.image_height)

    def to_dict(self) -> dict:
        return asdict(self)


def _image_size(root: ET.Element) -> tuple[int, int]:
    size = root.find("size")
    if size is None:
        raise ValueError("missing <size>")
    return int(float(size.findtext("width"))), int(float(size.findtext("height")))


def parse_voc_annotation(xml_path: str | Path,
                         class_names: dict[int, str] | None = None) -> dict:
    """Parse one VOC XML file into boxes and validation errors."""
    mapping = class_names or {i: name for i, name in enumerate(CLASS_NAMES)}
    name_to_id = {name: idx for idx, name in mapping.items()}
    path = Path(xml_path)
    try:
        root = ET.parse(path).getroot()
        width, height = _image_size(root)
    except Exception as exc:
        return {"path": str(path), "filename": None, "image_size": None, "boxes": [],
                "valid": False, "errors": [f"XML/size failure: {exc}"]}
    errors: list[str] = []
    if width <= 0 or height <= 0:
        errors.append(f"invalid image size {width}x{height}")
    boxes: list[DefectBox] = []
    objects = root.findall("object")
    if not objects:
        errors.append("annotation has no <object> entries")
    for idx, obj in enumerate(objects):
        cls = (obj.findtext("name") or "").strip()
        if cls not in name_to_id:
            errors.append(f"object {idx}: unknown class '{cls}'")
            continue
        try:
            xmin = float(obj.findtext("bndbox/xmin"))
            ymin = float(obj.findtext("bndbox/ymin"))
            xmax = float(obj.findtext("bndbox/xmax"))
            ymax = float(obj.findtext("bndbox/ymax"))
        except Exception:
            errors.append(f"object {idx}: missing or non-numeric bndbox")
            continue
        if not (xmax > xmin and ymax > ymin):
            errors.append(f"object {idx}: non-positive box")
            continue
        if xmin < 0 or ymin < 0 or xmax > width or ymax > height:
            errors.append(f"object {idx}: outside image {width}x{height}")
            continue
        boxes.append(DefectBox(name_to_id[cls], cls, xmin, ymin, xmax, ymax, width, height))
    return {"path": str(path), "filename": (root.findtext("filename") or "").strip(),
            "image_size": [width, height], "boxes": boxes,
            "valid": not errors and bool(boxes), "errors": errors}


def validate_annotation_pairs(image_dir: str | Path, annotation_dir: str | Path,
                              class_names: dict[int, str] | None = None) -> dict:
    """Match images to XML files and report missing, orphan, or invalid items."""
    image_dir, annotation_dir = Path(image_dir), Path(annotation_dir)
    mapping = class_names or {i: name for i, name in enumerate(CLASS_NAMES)}
    images = {p.stem: p for p in sorted(image_dir.rglob("*.jpg"))}
    anns = {p.stem: p for p in sorted(annotation_dir.glob("*.xml"))}
    missing = sorted(set(images) - set(anns))
    orphan = sorted(set(anns) - set(images))
    invalid, records = [], []
    for stem in sorted(set(images) & set(anns)):
        parsed = parse_voc_annotation(anns[stem], mapping)
        parsed["image_path"] = str(images[stem])
        parsed["source_folder"] = images[stem].parent.name
        if not parsed["valid"]:
            invalid.append({"stem": stem, "errors": parsed["errors"]})
        records.append(parsed)
    return {"image_count": len(images), "annotation_count": len(anns),
            "missing_annotations": missing, "orphan_annotations": orphan,
            "invalid_annotations": invalid, "records": records,
            "valid": not missing and not orphan and not invalid}


