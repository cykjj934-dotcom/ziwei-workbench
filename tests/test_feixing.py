"""飞星图运算测试：转化链、终止条件、交会、理则、棋谱。"""
from datetime import datetime

import pytest

from ziwei_e.chart import chart_from_datetime
from ziwei_e.feixing import FlyingGraph


@pytest.fixture(scope="module")
def chart():
    return chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男")


@pytest.fixture(scope="module")
def fg(chart):
    return FlyingGraph(chart)


def test_zhuan_ji_terminates(fg):
    tr = fg.zhuan_ji("巳", "禄", 5)   # 命宫丁干禄太阴 → 疾厄(子)；子甲干忌太阳 → 子女(寅)自化忌
    assert tr.termination
    assert tr.steps[0].source == "巳"
    assert len(tr.steps) >= 2
    assert tr.termination_code in {"self", "cycle", "first_turn_end", "missing_target"}
    assert not tr.truncated and len(tr.steps) <= 2


def test_ji_zhuan_ji_self_stop(fg):
    # 命宫丁忌巨门 → 子女(寅)；寅宫甲干忌太阳仍在寅（自化忌）→ 立即终止
    tr = fg.zhui_ji("巳", 3)
    assert tr.steps[0].star == "巨门"
    assert "自化忌终止" in tr.termination


def test_zhui_lu_same_star_rule(fg):
    tr = fg.zhui_lu("巳", 3)
    # 追禄须同星曜：第二跳若星不同则断链
    if len(tr.steps) > 1:
        assert tr.steps[1].star == tr.steps[0].star
    else:
        assert "断链" in tr.termination or "自化" in tr.termination


def test_no_infinite_loop(fg):
    for b in "子丑寅卯辰巳午未申酉戌亥":
        for mode in ("zhuan_ji", "zhui_ji", "zhui_lu"):
            tr = getattr(fg, mode)(b, max_depth=8)
            assert tr.termination != "", (b, mode)


def test_lu_ji_jiaohui_structure(fg):
    pairs = fg.lu_ji_jiaohui()
    assert isinstance(pairs, list)
    for p in pairs:
        assert p["lu_from"] != p["ji_from"]
        assert p["type"] == "同星禄忌交会"


def test_cycles_exclude_self(fg):
    pats = {p["id"]: p for p in fg.patterns("午")}
    assert pats["xunhuan"]["hit"] in (True, False)
    for ev in pats["xunhuan"]["evidence"]:
        a, b = ev.split("⇄")
        assert a != b, "自化忌不得登记为循环忌"


def test_patterns_require_decadal(fg):
    no_dec = {p["id"]: p for p in fg.patterns(None)}
    assert "大限宫位" in no_dec["fangong"]["requires"]
    with_dec = {p["id"]: p for p in fg.patterns("午")}
    assert with_dec["fangong"]["requires"] == []


def test_patterns_hit_shape(fg):
    pats = fg.patterns("午")
    assert len(pats) >= 12
    assert len({p["name"] for p in pats}) == len(pats)
    for p in pats:
        assert p["hit"] in (True, False, None)
        assert isinstance(p["conditions"], list)
        assert p["name"]


def test_principles(fg):
    res = fg.principle_checks("午")
    rules = {r["rule"] for r in res}
    assert "理则三/五" in rules
    assert "理则七" in rules
    assert "理则八" in rules
    assert "理则四" in rules


def test_decadal_mapping(fg):
    m = fg.decadal_palace_names("午")
    assert m["命宫"] == "午" and m["夫妻"] == "辰" and m["官禄"] == "戌"
