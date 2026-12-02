"""快速预计算与性质测试：80 年索引、与 scan 一致性、不变量。"""
import json
import random
from datetime import date, datetime, timedelta

import pytest

from ziwei_e import constants as C
from ziwei_e.chart import chart_from_datetime
from ziwei_e.fastscan import FastScan, day_ganzhi
from ziwei_e.scan import scan


@pytest.fixture(scope="module")
def chart():
    return chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男")


@pytest.fixture(scope="module")
def fast(chart):
    return FastScan(chart, date(2008, 12, 17), date(2088, 12, 16)).build()


def test_day_ganzhi_baseline():
    assert day_ganzhi(date(2008, 12, 17)) == "辛卯"
    assert day_ganzhi(date(2026, 11, 27)) == "乙巳"


def test_80y_coverage(fast):
    s = fast.stats()
    assert s["days"] == 29220
    assert s["first"] == "2008-12-17" and s["last"] == "2088-12-16"


def test_fast_query(fast):
    r = fast.query("2026-11-27")
    assert r["daily"] == "乙巳" and r["age"] == 19
    assert fast.query("1900-01-01") is None


def test_fast_vs_scan_consistency(chart, fast):
    rng = random.Random(20261127)
    start = date(2010, 1, 1)
    days = [start + timedelta(days=rng.randint(0, 28000)) for _ in range(24)]
    for d in days:
        full = scan(chart, d, d).records[0]
        f = fast.query(d.isoformat())
        day_sigs = {(s["hua"], s["star"], s["target_name"]) for s in full["signals"] if "流日" in s["levels"]}
        fast_sigs = {(s["hua"], s["star"], s["target_name"]) for s in f["day_signals"]}
        assert day_sigs == fast_sigs, d
        assert full["status"].startswith("象义形成") == bool(f["echo"]), d


def test_hourly(fast):
    rows = fast.hourly(date(2026, 11, 27))
    assert len(rows) == 12
    assert rows[0]["time_branch"] == "子" and rows[11]["time_branch"] == "亥"
    assert all(len(r["signals"]) == 4 for r in rows)


def test_property_flights():
    c = chart_from_datetime(datetime(1975, 7, 8, 8, 0), "女")
    from ziwei_e.feixing import FlyingGraph
    fg = FlyingGraph(c)
    flights = fg.all_flights()
    assert len(flights) == 48
    per_branch = {b: len([f for f in flights if f.source == b]) for b in C.BRANCHES}
    assert set(per_branch.values()) == {4}
    per_hua = {h: len([f for f in flights if f.hua == h]) for h in C.HUA}
    assert set(per_hua.values()) == {12}


def test_property_decadal_coverage():
    for dt, g in [(datetime(1950, 2, 3, 3, 0), "男"), (datetime(1999, 9, 9, 21, 0), "女"),
                  (datetime(2010, 1, 1, 0, 30), "男")]:
        c = chart_from_datetime(dt, g)
        ages = {}
        for p in c.palaces.values():
            a, b = (int(x) for x in p.decadal.split("-"))
            assert b - a == 9
            for age in range(a, b + 1):
                assert age not in ages, f"大限重叠 {age}"
                ages[age] = p.branch
        assert sorted(ages) == list(range(c.ju, c.ju + 120))


def test_property_minor_limit_coverage():
    c = chart_from_datetime(datetime(1988, 8, 8, 12, 0), "女")
    seen = {}
    for p in c.palaces.values():
        for age in p.ages:
            if age <= 168:
                assert age not in seen
                seen[age] = p.branch
    assert sorted(seen)[:5] == [1, 2, 3, 4, 5]


def test_property_all_stems_used(fast):
    stems = {r.daily[0] for r in fast.records[:600]}
    assert stems == set(C.STEMS)
