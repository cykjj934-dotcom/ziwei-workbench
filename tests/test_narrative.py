"""组合推理 + 十段式叙述 + 全书格局 + 运行时覆盖 的测试。"""
from datetime import date, datetime

import pytest

from ziwei_e import compose, narrative, patterns_quanshu, runtime_coverage
from ziwei_e.chart import chart_from_datetime
from ziwei_e.fullscan import FullScan


@pytest.fixture(scope="module")
def rec():
    c = chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男")
    fs = FullScan(c, date(2026, 11, 26), date(2026, 11, 28)).build()
    r = fs.get("2026-11-27")
    r["context"] = fs.context("2026-11-27", 15)
    return c, r


@pytest.fixture(scope="module")
def combo_rec():
    """取一段有组合成立的区间（组合不是每天都成立）。"""
    c = chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男")
    fs = FullScan(c, date(2026, 1, 1), date(2026, 3, 31)).build()
    hit = next(r for r in fs.records if r.combos).to_dict()
    return c, hit


def test_composition_shared_evidence(combo_rec):
    """第五轮：组合必须有**结构化共享证据**，成员必须是真规则或真组合。

    - 禁止"无证据也成立"（旧实现问题 B）
    - 禁止成员是未知 ID（旧实现问题 A：可达性检查）
    """
    c, r = combo_rec
    assert r["combos"], "该区间应有成立的组合"
    known = {"D01", "D02", "D03", "D04", "D05", "D06", "D07", "D08", "D09", "D10",
             "D11", "D12", "D13", "D14", "D15",
             "C01", "C02", "C03", "C04", "C05", "C06", "C07", "C08", "C09"}
    for co in r["combos"]:
        assert set(co["members"]) <= known, co["id"]
        assert co["shared_evidence"], f"{co['id']} 无共享证据却被生成（禁止恒成立）"
        assert co["shared_keys"], f"{co['id']} 缺结构化证据键"
        assert co["source"] and co["chain"]
        assert co["required_members"], f"{co['id']} 未声明必要成员"


def test_composition_no_empty_shared(combo_rec):
    """没有任何共享证据的日期**不得**产生组合（第五轮问题 B 回归）。"""
    c, r = combo_rec
    for co in r["combos"]:
        assert len(co["shared_evidence"]) >= 1


def test_composition_required_members_are_fired(combo_rec):
    """组合的必要成员必须在当日确实成立（否则组合不可达）。"""
    c, r = combo_rec
    fired = {x["id"] for x in r["rules"]}
    for co in r["combos"]:
        for m in co["required_members"]:
            assert m in fired, f"{co['id']} 的必要成员 {m} 当日未成立"


def test_narrative_ten_sections(rec):
    c, r = rec
    n = narrative.build(c, r)
    assert set(n["sections"]) == set(range(1, 11))
    assert n["sections"][1]["五行局"] == "土五局"
    assert n["sections"][10]["飞星规则证明"]
    txt = narrative.render(n)
    for i in range(1, 11):
        assert f"{i}. " in txt
    assert "不作医学诊断" in txt and "不推定死亡年月" in txt


def test_quanshu_patterns_are_structural(rec):
    c, _ = rec
    pats = patterns_quanshu.evaluate(c)
    assert len(pats) == 12
    for p in pats:
        assert p["source"] and isinstance(p["hit"], bool)
        assert p["school"] == "全书/中州"


def test_runtime_tracker_counts(rec):
    c, r = rec
    t = runtime_coverage.RuntimeTracker(batch=True)
    with runtime_coverage.use_tracker(t):
        fs = FullScan(c, date(2027, 1, 1), date(2027, 1, 7)).build()
    rep = t.report()
    assert "D12" in rep and rep["D12"]["calls"] == 7
    assert rep["D12"]["batch"] == 7
    assert rep["D02"]["proof"] > 0
