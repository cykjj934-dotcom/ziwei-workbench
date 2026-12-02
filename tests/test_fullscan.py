"""全量时间域引擎测试：与 scan/fastscan 差分、流派真进入计算、规则可回溯、查询。"""
import random
from datetime import date, datetime, timedelta

import pytest

from ziwei_e import constants as C
from ziwei_e.chart import chart_from_datetime
from ziwei_e.daily import SchoolConfig, Static, LayerFacts
from ziwei_e.fastscan import FastScan
from ziwei_e.fullscan import FullScan
from ziwei_e.scan import scan


@pytest.fixture(scope="module")
def chart():
    return chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男")


@pytest.fixture(scope="module")
def full(chart):
    return FullScan(chart, date(2026, 1, 1), date(2028, 12, 31)).build()


def test_rules_have_proof_and_conditions(full):
    for rec in full.records[:: 17]:
        for r in rec.rules:
            assert r.conditions and r.evidence and r.proof and r.source, r.id
            assert r.scope in ("日", "日时", "月日时", "年", "层", "大限", "本命／日时")


def test_background_levels_zero(full):
    for rec in full.records[:: 23]:
        for s in rec.signals:
            if s.layer in ("大限", "流年", "流月"):
                assert s.level == 0
            assert 0 <= s.level <= 4
        assert 0 <= rec.max_level <= 4


def test_d06_condition_is_exact(chart, full):
    static = full.static
    for rec in full.records[:: 5]:
        yr = rec.layers["流年"]["soul"]
        expect = any(yr == C.shift(e["target"], C.PALACE_NAMES.index(e["job"]))
                     for e in static.decadal(rec.layers["大限"]["soul"])["yingqi"])
        got = any(r.id == "D06" for r in rec.rules)
        assert expect == got, rec.date


def test_diff_fastscan_echo_equals_fullscan_formed(chart, full):
    fast = FastScan(chart, date(2026, 1, 1), date(2028, 12, 31)).build()
    rng = random.Random(11)
    for _ in range(40):
        i = rng.randrange(len(full.records))
        assert bool(fast.records[i].echo) == bool(full.records[i].echo), full.records[i].date


def test_diff_scan_day_signals_equal_fullscan(chart, full):
    rng = random.Random(5)
    for _ in range(8):
        d = date(2026, 1, 1) + timedelta(days=rng.randrange(700))
        s = scan(chart, d, d).records[0]
        a = {(x["hua"], x["star"], x["target_name"]) for x in s["signals"] if "流日" in x["levels"]}
        rec = full.records[full._index[d.isoformat()]]
        b = {(sig.hua, sig.star, sig.target_name) for sig in rec.signals if sig.layer == "流日"}
        assert a == b, d


def test_school_enters_computation(chart):
    base = Static(chart, SchoolConfig(sihua="tongxing"))
    bx = Static(chart, SchoolConfig(sihua="beixiang"))
    zz = Static(chart, SchoolConfig(sihua="zhongzhou"))
    assert base.hua_target["庚"]["忌"][0] == "天同"
    assert bx.hua_target["庚"]["忌"][0] == "天相"      # 钦天北派天相忌真进入计算
    assert base.hua_target["戊"]["科"][0] == "右弼"
    assert zz.hua_target["戊"]["科"][0] == "太阳"      # 中州戊科真进入计算
    assert base.cache_key != bx.cache_key and base.cache_key != zz.cache_key
    # 自化宽口径把视同自化并入
    wide = Static(chart, SchoolConfig(self_hua_mode="wide"))
    assert any(len(wide.self_hua[b]) > len(base.self_hua[b]) for b in C.BRANCHES)


def test_fullscan_deterministic(chart):
    a = FullScan(chart, date(2027, 5, 1), date(2027, 5, 20)).build()
    b = FullScan(chart, date(2027, 5, 1), date(2027, 5, 20)).build()
    assert [r.to_dict() for r in a.records] == [r.to_dict() for r in b.records]


def test_queries(full):
    d06 = full.find_rule("D06")
    assert d06 and all(x in full._index for x in d06)
    ji_days = full.find_signal("流日", "忌", target_name="疾厄")
    assert ji_days
    ctx = full.context("2027-06-07")
    assert set(ctx) >= {"links", "month", "year", "decadal"}
    assert full.get("1900-01-01") is None


def test_explain_structure(full):
    rec = full.get("2026-11-27")
    e = rec["explanation"]
    for k in ("formed", "max_level", "level_note", "trigger", "why", "techniques", "limits",
              "preconditions", "background", "disclaimer"):
        assert k in e, k
    assert e["trigger"]["day_ganzhi"] == "乙巳"


def test_iter_hours(chart):
    fs = FullScan(chart, date(2026, 11, 27), date(2026, 11, 28))
    rows = list(fs.iter_hours())
    assert len(rows) == 2 and all(len(r[1]) == 12 for r in rows)
    assert rows[0][1][0]["t"] == "子" and rows[0][1][0]["L"] >= 1
