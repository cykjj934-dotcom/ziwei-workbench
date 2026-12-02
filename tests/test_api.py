"""本地 API 冒烟测试（不经网络，直接调 dispatch）。"""
from ziwei_e.api import dispatch


def test_health():
    assert dispatch("/health", {})["ok"] is True


def test_chart_endpoint():
    d = dispatch("/chart", {"date": "2008-12-17 14:07", "gender": "男"})
    assert d["soul_branch"] == "巳" and d["ju_name"] == "土五局"


def test_fly_and_graph():
    r = dispatch("/fly", {"date": "2008-12-17 14:07", "palace": "命宫"})
    assert r["palace"] == "命宫" and r["trace"]["termination"]
    g = dispatch("/graph", {"date": "2008-12-17 14:07"})
    assert len(g["edges"]) == 48 and len(g["nodes"]) == 12


def test_patterns_endpoint():
    r = dispatch("/patterns", {"date": "2008-12-17 14:07", "ref": "2026-11-27"})
    assert r["decadal"] == "戊午"
    assert len(r["patterns"]) == 13
