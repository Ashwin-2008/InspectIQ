from src.evaluation.metrics import (confidence_sweep, evaluate_at_threshold,
                                    iou_xyxy, match_image, select_operating_point)


def _box(x1, y1, x2, y2, cls=0, conf=0.9):
    return {"xmin": x1, "ymin": y1, "xmax": x2, "ymax": y2,
            "class_id": cls, "confidence": conf}


def test_iou_identical_and_disjoint():
    box = _box(0, 0, 10, 10)
    assert iou_xyxy(box, box) == 1.0
    assert iou_xyxy(box, _box(20, 20, 30, 30)) == 0.0


def test_match_class_aware_and_nms_greedy():
    gts = [_box(0, 0, 10, 10, 0), _box(20, 20, 30, 30, 1)]
    preds = [_box(0, 0, 10, 10, 0, 0.9), _box(20, 20, 30, 30, 1, 0.8),
             _box(50, 50, 60, 60, 0, 0.7)]
    result = match_image(preds, gts)
    assert (result["tp"], result["fp"], result["fn"]) == (2, 1, 0)


def test_missed_gt_produces_false_negative():
    gts = [_box(0, 0, 10, 10)]
    assert match_image([], gts)["fn"] == 1


def test_threshold_sweep_and_precision_floor():
    images = [{"image_id": "a", "ground_truths": [_box(0, 0, 10, 10)],
               "predictions": [_box(0, 0, 10, 10, conf=0.8),
                               _box(20, 20, 30, 30, conf=0.2)]}]
    curves = confidence_sweep(images, ["crazing"], 0.1, 0.9, 0.1)
    assert curves[0]["recall"] == 1.0 and curves[-1]["recall"] == 0.0
    chosen = select_operating_point(curves, min_precision=0.5)
    assert chosen["validation_precision"] >= 0.5
