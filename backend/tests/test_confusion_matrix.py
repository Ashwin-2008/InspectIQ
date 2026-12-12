import numpy as np

from src.evaluation.confusion_matrix import build_confusion_matrix

NAMES = ["crazing", "inclusion", "patches", "pitted_surface",
         "rolled-in_scale", "scratches"]


def _box(cls, x, conf=0.9):
    return {"class_id": cls, "xmin": x, "ymin": 0, "xmax": x + 10, "ymax": 10,
            "confidence": conf}


def test_confusion_contains_correct_and_misclassified_boxes():
    images = [
        {"image_id": "a", "ground_truths": [_box(0, 0)], "predictions": [_box(0, 0)]},
        {"image_id": "b", "ground_truths": [_box(1, 20)], "predictions": [_box(0, 20)]},
        {"image_id": "c", "ground_truths": [], "predictions": [_box(2, 40)]},
    ]
    matrix, labels = build_confusion_matrix(images, NAMES, threshold=0.5)
    assert matrix.shape == (7, 7)
    assert len(labels) == 7
    assert matrix[0, 0] == 1
    assert matrix[1, 0] == 1
    assert matrix[6, 2] == 1
    assert matrix.sum() == 3


def test_unmatched_ground_truth_goes_to_background_column():
    images = [{"image_id": "a", "ground_truths": [_box(3, 0)], "predictions": []}]
    matrix, _ = build_confusion_matrix(images, NAMES, threshold=0.5)
    assert matrix[3, 6] == 1
    assert np.trace(matrix) == 0
