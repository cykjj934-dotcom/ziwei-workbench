"""合成黄金盘，保留原断言的宫职、主星和生年四化结构。"""
from datetime import datetime

import pytest

from ziwei_e.chart import chart_from_datetime
from ziwei_e.feixing import FlyingGraph


@pytest.fixture(scope="module")
def chart():
    return chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男")


def test_soul_body_ju(chart):
    assert chart.soul == "巳"
    assert chart.body == "未"
    assert chart.ju == 5 and chart.ju_name == "土五局"
    assert chart.soul_star == "武曲"
    assert chart.body_star == "火星"
    assert chart.laiyin == ["午"]
    assert chart.direction == "顺"          # 子年阳、男 → 顺行
    assert chart.doujun_birth == "酉"


def test_palace_stems(chart):
    expect = {"巳": "丁", "辰": "丙", "卯": "乙", "寅": "甲", "丑": "乙", "子": "甲",
              "亥": "癸", "戌": "壬", "酉": "辛", "申": "庚", "未": "己", "午": "戊"}
    for b, stem in expect.items():
        assert chart.palaces[b].stem == stem, b


def test_major_stars(chart):
    assert set(chart.palaces["巳"].major()) == {"紫微", "七杀"}
    assert set(chart.palaces["亥"].major()) == {"天府"}
    assert set(chart.palaces["酉"].major()) == {"廉贞", "破军"}
    assert set(chart.palaces["子"].major()) == {"天同", "太阴"}
    assert set(chart.palaces["丑"].major()) == {"武曲", "贪狼"}
    assert set(chart.palaces["辰"].major()) == {"天机", "天梁"}
    assert set(chart.palaces["卯"].major()) == {"天相"}
    assert set(chart.palaces["寅"].major()) == {"太阳", "巨门"}
    assert chart.palaces["午"].major() == []
    assert chart.palaces["未"].major() == []
    assert chart.palaces["申"].major() == []
    assert chart.palaces["戌"].major() == []


def test_brightness(chart):
    assert chart.palaces["巳"].stars[0].brightness in ("旺", "平")  # 紫微旺/七杀平
    names = {s.name: s.brightness for s in chart.palaces["巳"].stars}
    assert names["紫微"] == "旺" and names["七杀"] == "平"
    assert {s.name: s.brightness for s in chart.palaces["酉"].stars}["破军"] == "陷"
    assert {s.name: s.brightness for s in chart.palaces["子"].stars}["太阴"] == "庙"


def test_sihua(chart):
    assert chart.sihua == {"禄": "贪狼", "权": "太阴", "科": "右弼", "忌": "天机"}
    assert chart.sihua_landing() == {"禄": "财帛", "权": "疾厄", "科": "疾厄", "忌": "兄弟"}


def test_decadal(chart):
    ranges = {p.branch: p.decadal for p in chart.palaces.values()}
    assert ranges["巳"] == "5-14"
    assert ranges["午"] == "15-24"
    assert ranges["未"] == "25-34"
    assert ranges["申"] == "35-44"
    assert ranges["酉"] == "45-54"
    # 顺行：命→父母→福德→田宅→官禄
    assert chart.decadal_at_age(18)["branch"] == "午"


def test_ages_and_selfhua(chart):
    # 小限：子年 → 戌起，男顺行；1 岁在戌
    assert 1 in chart.palaces["戌"].ages
    fg = FlyingGraph(chart)
    assert [h.hua for h in fg.self_hua("寅")] == ["忌"]     # 子女甲干太阳自化忌
    assert [h.hua for h in fg.self_hua("辰")] == ["权"]     # 兄弟丙干天机自化权


def test_48_flights(chart):
    fg = FlyingGraph(chart)
    flights = fg.all_flights()
    assert len(flights) == 48
    assert len({(f.source, f.hua) for f in flights}) == 48
    assert all(f.star for f in flights)
