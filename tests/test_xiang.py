"""象法层测试：双象语义/三象/法象/太极/理则一六/规则引擎。"""
from datetime import datetime

import pytest

from ziwei_e.chart import chart_from_datetime
from ziwei_e.feixing import FlyingGraph
from ziwei_e import xiang
from ziwei_e.rule_engine import RuleEngine


@pytest.fixture(scope="module")
def chart():
    return chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男")


@pytest.fixture(scope="module")
def fg(chart):
    return FlyingGraph(chart)


def test_dual_pairs(chart, fg):
    pairs = xiang.dual_pairs(chart, fg)
    assert pairs
    for d in pairs:
        for p in d["pairs"]:
            assert p["族属"] in ("同族", "不同族", "同象叠")
            assert p["scenario"] in xiang.SCENARIOS or p["scenario"] == "混合双象"
            assert p["财官"] and p["婚恋"]


def test_dual_table_completeness():
    keys = {frozenset(k) for k in
            [("禄", "权"), ("禄", "科"), ("权", "科"), ("禄", "忌"), ("权", "忌"), ("科", "忌")]}
    assert set(xiang.DUAL_TABLE) == keys


def test_triple(chart, fg):
    tri = xiang.triple_palaces(chart, fg)
    for t in tri:
        assert t["count"] >= 3
        assert len(t["huas"]) == t["count"]


def test_faxiang(chart, fg):
    fx = xiang.faxiang_guizong(chart, fg)
    assert fx
    for f in fx:
        assert f["kind"] in ("自化", "视同自化")
        # 本盘四化四星俱全，所有自化都应能归宗
        assert f["guizong"] is not None


def test_taiji(chart):
    ov = xiang.taiji_overlap(chart, "午")
    assert len(ov) == 12
    assert sum(1 for x in ov if x["is_taiji"]) == 1
    lq = xiang.liuqin_convert(chart, chart.branch_by_name("夫妻"), chart.branch_by_name("官禄"))
    assert lq["converted"] == "迁移"  # 以夫妻为太极，官禄位=夫妻之迁移


def test_principle_one(fg):
    rows = xiang.principle_one(fg)
    assert len(rows) == 48
    assert all("=" in r["formula"] for r in rows)


def test_principle_six(chart):
    res = xiang.principle_six(chart, [("本命", chart.soul), ("大限", "午"), ("流年", "午")])
    assert res["order"] == ["本命", "大限", "流年"]
    assert len(res["rows"]) == 12
    for r in res["rows"]:
        assert r["primary_layer"] == "本命"


def test_rule_engine(chart, fg):
    eng = RuleEngine(chart, fg)
    s = eng.summary("大限", "午")
    assert s["count"]["total"] >= 17
    for r in s["rules"]:
        assert r["status"] in ("fired", "not_met", "blocked")
        if r["status"] == "fired":
            assert r["evidence"], r["id"]
        if r["status"] == "blocked":
            assert r["requires"], r["id"]
        assert r["tests"]


def test_rule_engine_blocked_without_decadal(chart, fg):
    s = RuleEngine(chart, fg).summary("大限", None)
    blocked = [r for r in s["rules"] if r["status"] == "blocked"]
    assert blocked
    assert all(r["requires"] for r in blocked)
