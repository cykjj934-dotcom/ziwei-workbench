"""第三轮研究落地测试：回归太极 / 天地人三盘 / 中州命主 / 四化覆盖 / 梁氏流月法。"""
from datetime import datetime

import pytest

from ziwei_e import constants as C
from ziwei_e import xiang
from ziwei_e.chart import chart_from_datetime, rebase_chart
from ziwei_e.daily import SchoolConfig, Static
from ziwei_e.feixing import FlyingGraph
from ziwei_e.layers import build_horoscope


@pytest.fixture(scope="module")
def chart():
    return chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男")


def test_huigui_taiji_uses_natal_name(chart):
    fg = FlyingGraph(chart)
    r = xiang.huigui_taiji(chart, fg, chart.branch_by_name("兄弟"), "忌")
    assert r["landing_natal"] == "官禄"
    assert r["landing_rotated_DO_NOT_USE"] == "仆役"   # 误读方向被显式标出
    assert "入本命官禄" in r["formula"]


def test_sanpan_three_traditions(chart):
    l = xiang.sanpan(chart, "liang", "午", "午")
    assert l["天盘"]["soul"] == "巳" and l["地盘"]["soul"] == "午" and l["人盘"]["soul"] == "午"
    cai = xiang.sanpan(chart, "cai")
    assert cai["palaces"]["子"] == "天盘" and cai["palaces"]["丑"] == "地盘" and cai["palaces"]["寅"] == "人盘"
    w = xiang.sanpan(chart, "wang")
    assert w["地盘"]["to"] == chart.body and w["人盘"]["to"] == chart.branch_by_name("福德")


def test_rebase_recomputes_ju_and_ziwei(chart):
    rb = rebase_chart(chart, chart.body)
    assert rb.ju_name != chart.ju_name or rb.soul != chart.soul
    assert rb.palaces[rb.body].name == "命宫"
    assert sum(len(p.major()) for p in rb.palaces.values()) == sum(len(p.major()) for p in chart.palaces.values())


def test_zhongzhou_soul_star_by_year_branch(chart):
    cz = chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男", school="zhongzhou")
    assert cz.soul_star == "贪狼" and cz.meta["soul_star_method"] == "年支"
    assert chart.soul_star == "武曲" and chart.meta["soul_star_method"] == "命宫支"
    forced = chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男", soul_star_method="nianzhi")
    assert forced.soul_star == "贪狼"


def test_sihua_overrides(chart):
    a = Static(chart, SchoolConfig(sihua="zhongzhou"))
    b = Static(chart, SchoolConfig(sihua="zhongzhou", sihua_overrides=(("庚", ("太阳", "武曲", "天同", "太阴")),)))
    assert a.hua_target["庚"]["科"][0] == "天府"
    assert b.hua_target["庚"]["科"][0] == "天同" and b.hua_target["庚"]["忌"][0] == "太阴"
    assert a.cache_key != b.cache_key


def test_liang_monthly_method(chart):
    h = build_horoscope(chart, datetime(2027, 7, 7, 12, 0), monthly_method="liang")
    # 丁未年取流年子女宫辰作正月；该日农历六月，辰顺五宫至酉。
    assert h.monthly.extra["annual_first_month"] == "辰"
    assert h.monthly.extra["civil_lunar_month"] == 6
    assert h.monthly.soul_branch == "酉"


def test_helo_and_triple_selection(chart):
    from ziwei_e import xiang
    assert xiang.helo_partner("命宫") == ("疾厄", "一六共宗")
    assert xiang.helo_partner("田宅") == ("财帛", "五十同途")
    tri = xiang.triple_palaces(chart, FlyingGraph(chart))
    assert all("valid_has_ji" in t and "groups" in t for t in tri)


def test_jueming_has_rescue_field(chart):
    pats = {p["id"]: p for p in FlyingGraph(chart).patterns("午")}
    assert any("救应" in c["desc"] for c in pats["jueming"]["conditions"])


def test_explain_has_huigui_and_sanpan():
    from ziwei_e.fullscan import FullScan
    from datetime import date
    c = chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男")
    e = FullScan(c, date(2026, 11, 26), date(2026, 11, 28)).build().get("2026-11-27")["explanation"]
    assert e["huigui_taiji"] and "按本命" in e["huigui_taiji"][0]
    assert e["naming"]["primary"] == "命宫"
    assert e["sanpan_cai"] in ("天盘", "地盘", "人盘")
