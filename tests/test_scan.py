"""连续推演与解释层测试：逐日扫描、确定性、事件链、去重、无象义输出。"""
import json
from datetime import date, datetime

import pytest

from ziwei_e.chart import chart_from_datetime
from ziwei_e.interpret import merge_signals, render_signal, signal_key
from ziwei_e.scan import scan


@pytest.fixture(scope="module")
def chart():
    return chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男")


def test_scan_range(chart):
    res = scan(chart, date(2026, 11, 24), date(2026, 12, 7))
    assert len(res.records) == 14
    assert res.summary["days"] == 14
    assert (res.summary["formed"] + res.summary["single_layer"]
            + res.summary["not_formed"]) == 14


def test_scan_deterministic(chart):
    a = scan(chart, date(2026, 11, 24), date(2026, 12, 3)).to_dict()
    b = scan(chart, date(2026, 11, 24), date(2026, 12, 3)).to_dict()
    assert json.dumps(a, sort_keys=True, ensure_ascii=False) == json.dumps(b, sort_keys=True, ensure_ascii=False)


def test_scan_signals_have_evidence(chart):
    res = scan(chart, date(2026, 12, 1), date(2026, 12, 3))
    for r in res.records:
        for s in r["signals"]:
            assert s["level"] in ("大限", "流年", "流月", "流日")
            assert s["target_name"] in __import__("ziwei_e.constants", fromlist=["PALACE_NAMES"]).PALACE_NAMES
            assert s["conditions"]
            assert s["levels"]


def test_scan_boundaries(chart):
    # 立春 2027-02-04 换年
    res = scan(chart, date(2027, 2, 1), date(2027, 2, 8), liunian_divide="lichun")
    ys = [r["yearly"]["ganzhi"] for r in res.records]
    assert "丙午" in ys and "丁未" in ys
    bd = [b for b in res.summary["boundaries"] if b["layer"] == "yearly"]
    assert bd and bd[0]["date"] == "2027-02-04"


def test_merge_signals_dedupe():
    sigs = [
        {"level": "流年", "hua": "忌", "star": "太阴", "target": "子", "target_name": "疾厄", "sources": ["流年"]},
        {"level": "流月", "hua": "忌", "star": "太阴", "target": "子", "target_name": "疾厄", "sources": ["流月"]},
    ]
    m = merge_signals(sigs)
    assert len(m) == 1
    assert m[0]["levels"] == ["流年", "流月"]


def test_render_signal_text():
    s = {"levels": ["流日"], "level": "流日", "hua": "忌", "star": "太阴",
         "target": "子", "target_name": "疾厄", "source_name": "流日",
         "conditions": ["流日干=乙"]}
    txt = render_signal(s)
    assert "太阴" in txt and "疾厄" in txt
    assert "候选象优先序" in txt
    assert all(term not in txt for term in ("手术", "暗疾", "血光", "伤灾"))
    assert txt.index("睡眠") < txt.index("情绪")  # 太阴本象①睡眠优先


def test_no_signal_day_output(chart):
    res = scan(chart, date(2026, 11, 24), date(2026, 11, 24))
    txt = res.text()
    assert "【2026-11-24】" in txt
    if res.records[0]["status"] == "未形成明确象义":
        assert "未形成明确象义" in txt
