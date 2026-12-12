import numpy as np

from src.preprocessing.image_preprocessor import (letterbox, preprocess_image,
                                                  scale_boxes_to_original)


def test_letterbox_preserves_aspect_ratio():
    image = np.zeros((100, 200, 3), dtype=np.uint8)
    padded, ratio, (left, top) = letterbox(image, (320, 320))
    assert padded.shape == (320, 320, 3)
    assert ratio == 1.6
    assert top == 80 and left == 0


def test_scale_boxes_undoes_padding():
    image = np.zeros((100, 200, 3), dtype=np.uint8)
    _, ratio, (left, top) = letterbox(image, (320, 320))
    boxes = np.array([[left, top, left + 200 * ratio, top + 100 * ratio]],
                     dtype=np.float32)
    restored = scale_boxes_to_original(boxes, {
        "original_shape": (100, 200), "ratio": ratio, "padding": (left, top)})
    assert np.allclose(restored, [[0, 0, 200, 100]])
