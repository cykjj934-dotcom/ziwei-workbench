"""运限层测试：斗君、流年换年、流月、关系矩阵、真太阳时。"""
from datetime import datetime

import pytest

from ziwei_e.calendar import BirthData, true_solar_time, shichen_index
from ziwei_e.chart import chart_from_datetime
from ziwei_e.layers import build_horoscope, relations


@pytest.fixture(scope="module")
def chart():
    return chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男")


def test_true_solar_time_shichen():
    dt = datetime(2008, 12, 17, 14, 7)
    eff, corr = true_solar_time(dt, 110.0)   # 合成经度
    assert -45 < corr < -20
    assert shichen_index(eff) == 7            # 未时
    bd = BirthData(dt, "男", longitude=110.0, true_solar=True)
    assert bd.time_index == 7
    assert (bd.year_stem, bd.year_branch) == ("戊", "子")


def test_age_and_decadal(chart):
    h = build_horoscope(chart, datetime(2026, 11, 27, 12, 0))
    assert h.age == 19                        # 2026-2008+1
    assert h.decadal.branch == "午"
    assert h.decadal.ganzhi == "戊午"
    assert h.yearly.ganzhi == "丙午"


def test_doujun_progression(chart):
    # 生年斗君酉 → 2026 午年（+18）→ 卯；流月十一月（农历）→ 卯+10 = 丑
    h = build_horoscope(chart, datetime(2026, 12, 20, 12, 0))
    assert h.monthly.extra["doujun"] == "卯"
    assert h.monthly.soul_branch == "丑"


def test_liunian_boundary_lichun(chart):
    before = build_horoscope(chart, datetime(2027, 2, 3, 12, 0), liunian_divide="lichun")
    after = build_horoscope(chart, datetime(2027, 2, 5, 12, 0), liunian_divide="lichun")
    assert before.yearly.ganzhi == "丙午"
    assert after.yearly.ganzhi == "丁未"


def test_relations():
    assert "冲" in relations("子", "午")
    assert "六合" in relations("子", "丑")
    assert "穿" in relations("子", "未")
    assert "刑" in relations("子", "卯")
    assert "三合拱" in relations("亥", "卯")
    assert "伏吟" in relations("卯", "卯")
    assert "破" in relations("卯", "午")


def test_liuri_methods(chart):
    d = datetime(2026, 12, 1, 12, 0)
    a = build_horoscope(chart, d, liuri_method="zhi")
    b = build_horoscope(chart, d, liuri_method="tradition")
    assert a.daily.soul_branch == a.daily.branch            # 日支法
    assert b.daily.extra["method"] == "tradition"


def test_layer_mapping(chart):
    h = build_horoscope(chart, datetime(2026, 11, 27, 12, 0))
    assert h.yearly.palace_map[h.yearly.branch] == "命宫"
    assert set(h.yearly.palace_map.values()) == set(
        ["命宫", "兄弟", "夫妻", "子女", "财帛", "疾厄", "迁移", "仆役", "官禄", "田宅", "福德", "父母"])


def test_hour_gan_wushudun(chart):
    # 五鼠遁：甲己日甲子时、乙庚日丙子时…（取任意日验证公式）
    h = build_horoscope(chart, datetime(2026, 11, 27, 23, 30))
    expect = {"甲": "甲", "己": "甲", "乙": "丙", "庚": "丙", "丙": "戊", "辛": "戊",
              "丁": "庚", "壬": "庚", "戊": "壬", "癸": "壬"}[h.daily.stem]
    assert h.hourly.stem == expect


def test_layer_stars_present(chart):
    h = build_horoscope(chart, datetime(2026, 11, 27, 12, 0), monthly_method="zhixing")
    assert h.monthly.stars and h.daily.stars and h.hourly.stars
    assert h.monthly.extra["method"] == "zhixing"


def test_minor_limit_mutagen(chart):
    h = build_horoscope(chart, datetime(2026, 11, 27, 12, 0))
    from ziwei_e.layers import minor_limit_context
    ml = minor_limit_context(chart, h)
    assert set(ml["mutagen"]) == {"禄", "权", "科", "忌"}
    assert ml["stem"] + ml["branch"] in [p.stem + b for b, p in chart.palaces.items()]


def test_leap_month_liuyue():
    from ziwei_e.calendar import month_index_for_palace
    # 2020 闰四月：初一 2020-05-23；十六 2020-06-07
    assert month_index_for_palace(datetime(2020, 5, 25, 12, 0)) == 4
    assert month_index_for_palace(datetime(2020, 6, 10, 12, 0)) == 5
