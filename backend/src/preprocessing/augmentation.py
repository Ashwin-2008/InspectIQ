"""Validate the conservative industrial augmentation policy."""
from __future__ import annotations

ALLOWED_KEYS = {
    "hsv_h", "hsv_s", "hsv_v", "degrees", "translate", "scale", "shear",
    "perspective", "flipud", "fliplr", "mosaic", "mixup", "copy_paste", "erasing",
}

# Bounds justify preserving defect identity: geometry stays modest and colour
# transforms are disabled because NEU-DET is grayscale and defect contrast matters.
BOUNDS = {
    "degrees": (0.0, 10.0), "translate": (0.0, 0.15), "scale": (0.0, 0.35),
    "shear": (0.0, 0.0), "perspective": (0.0, 0.0), "flipud": (0.0, 0.0),
    "fliplr": (0.0, 0.5), "mosaic": (0.0, 0.35), "mixup": (0.0, 0.0),
    "hsv_h": (0.0, 0.0), "hsv_s": (0.0, 0.0), "hsv_v": (0.0, 0.2),
}


def validate_augmentation(augment: dict) -> dict:
    unknown = set(augment) - ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Unknown augmentation keys: {sorted(unknown)}")
    for key, value in augment.items():
        if key in BOUNDS:
            low, high = BOUNDS[key]
            if not low <= float(value) <= high:
                raise ValueError(f"Augmentation {key}={value} outside safe range [{low}, {high}]")
    return augment


def augmentation_config(training: dict, overrides: dict | None = None) -> dict:
    augment = dict(training.get("baseline", {}).get("augment", {}))
    augment.update(overrides or {})
    return validate_augmentation(augment)
