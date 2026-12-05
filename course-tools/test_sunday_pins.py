import json
from pathlib import Path

import pytest
from shapely.geometry import Polygon

from project_sunday_pins import SOURCE, header, pin_section


def test_pin_uses_fractional_depth_and_measured_lateral_setback():
    poly=Polygon([(0,0),(20,0),(30,40),(0,40)])
    assert pin_section(poly,.75,"L",5)==pytest.approx((4.572,30))
    assert pin_section(poly,.75,"R",4)==pytest.approx((23.8424,30))


def test_impossible_pin_fails_rather_than_moving_it_to_a_flatter_spot():
    poly=Polygon([(0,0),(1,0),(1,10),(0,10)])
    with pytest.raises(ValueError,match="does not lie"):
        pin_section(poly,.33,"L",4)


def test_checked_in_runtime_table_tracks_the_transcribed_sheet_and_holes():
    source=json.loads(SOURCE.read_text())["holes"]
    assert [r["hole"] for r in source]==list(range(10,19))
    assert [(r["from_front"],r["side"],r["from_side"]) for r in (source[2],source[6],source[-1])]==[
        (22,"R",4),(30,"L",4),(9,"L",5)]
    path=Path(__file__).resolve().parents[1]/"unreal/Source/AIGolfer/GolfSundayPins.h"
    outs=[l for l in path.read_text().splitlines() if l.startswith("    {")]
    assert len(outs)==len(source)
    for line,row in zip(outs,source,strict=True):
        assert line.endswith(f"// {row['hole']}: {row['from_front']} up, {row['from_side']} {row['side']}")
    assert header([dict(row,delta_cm=[0,1]) for row in source]).count("    {")==9
