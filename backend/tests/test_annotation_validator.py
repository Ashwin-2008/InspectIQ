from src.data.annotation_validator import parse_voc_annotation

XML = """<?xml version="1.0"?>
<annotation><filename>{filename}</filename><size><width>200</width><height>200</height>
<depth>1</depth></size><object><name>{cls}</name>
<bndbox><xmin>{x1}</xmin><ymin>{y1}</ymin><xmax>{x2}</xmax><ymax>{y2}</ymax></bndbox>
</object></annotation>"""


def _write(tmp_path, **kwargs):
    path = tmp_path / "sample.xml"
    path.write_text(XML.format(**kwargs), encoding="utf-8")
    return path


def test_parse_valid_voc_box(tmp_path):
    parsed = parse_voc_annotation(_write(tmp_path, filename="a.jpg", cls="crazing",
                                         x1=20, y1=30, x2=120, y2=130))
    assert parsed["valid"] is True
    assert parsed["image_size"] == [200, 200]
    box = parsed["boxes"][0]
    assert box.class_name == "crazing"
    assert box.to_yolo() == (0.35, 0.4, 0.5, 0.5)


def test_out_of_bounds_and_unknown_class_are_invalid(tmp_path):
    outside = parse_voc_annotation(_write(tmp_path, filename="a.jpg", cls="crazing",
                                          x1=10, y1=10, x2=220, y2=100))
    assert outside["valid"] is False
    assert "outside image" in outside["errors"][0]
    unknown = parse_voc_annotation(_write(tmp_path, filename="b.jpg", cls="crack",
                                          x1=10, y1=10, x2=20, y2=20))
    assert unknown["valid"] is False
    assert any("unknown class" in error for error in unknown["errors"])
