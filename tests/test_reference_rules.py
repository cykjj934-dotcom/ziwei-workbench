"""独立参考验证：人工构造最小命盘，期望值按原著定义手算，不使用生产代码答案。

目的：避免"快慢引擎共用内核→一致性"被误当作正确性证明。
"""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime

import pytest

from ziwei_e import constants as C
from ziwei_e.chart import Chart, Star, chart_from_datetime
from ziwei_e.daily import LayerFacts, SchoolConfig, Static
from ziwei_e.feixing import FlyingGraph
from ziwei_e import xiang


def mini(palace_stems: dict[str, str], star_pos: dict[str, list[str]],
         sihua: dict[str, str], soul: str = "子",
         year_stem: str = "庚") -> Chart:
    """手工构造最小盘：宫干、星位、生年四化全部指定；不跑排盘算法。

    第五轮架构纪律：生年四化**不是自由字段**，而由「生年干 + 配置四化表」推出
    （见 daily.Static.birth_hua）。因此手工盘必须给定 year_stem，
    且所声明的生年四化必须与该干在默认表中的四化一致，否则断言不成立。
    """
    base = chart_from_datetime(datetime(2000, 1, 1, 12, 0), "男")
    palaces = {}
    for i, job in enumerate(C.PALACE_NAMES):
        b = C.shift(soul, -i)
        pal = base.palaces[b]
        pal.name = job
        pal.stem = palace_stems.get(b, "甲")
        pal.stars = []
        for nm in star_pos.get(b, []):
            pal.stars.append(Star(name=nm, kind="major", branch=b, brightness="", mutagen=""))
        palaces[b] = pal
    bmap = {s.name: b for b, p in palaces.items() for s in p.stars}
    for h, star in sihua.items():
        if star in bmap:
            for s in palaces[bmap[star]].stars:
                if s.name == star:
                    s.mutagen = h
    # 生年四化在手工盘中由 **Static(chart, SchoolConfig(birth_sihua_override=...))** 显式指定，
    # 避免污染"生年干 + 四化表"这一生产路径的唯一事实源。
    return replace(base, palaces=palaces, soul=soul, sihua=dict(sihua),
                   year_ganzhi=year_stem + "子")


def cfg_for(sihua: dict) -> SchoolConfig:
    """手工盘专用配置：显式指定生年四化（仅参考验证用）。"""
    return SchoolConfig(birth_sihua_override=tuple(sihua.items()))


STEMS_ALL = {b: "甲" for b in C.BRANCHES}


def test_reference_huigui_taiji():
    """梁若瑜原文例：兄弟忌入夫妻 → 按本命夫妻解，不能解成'他的兄弟'。"""
    stems = dict(STEMS_ALL); stems["辰"] = "丙"      # 兄弟宫（命在子→兄弟戌? 指定命在寅更方便）
    chart = mini({**stems, "戌": "乙"}, {"酉": ["廉贞"]}, {}, soul="子", year_stem="戊")
    # 以命在子：兄弟宫 = 子-1 = 亥；直接指定亥宫宫干乙（乙忌太阴），太阴放酉（本命财帛）
    pal = chart.palaces["亥"]; pal.stem = "乙"
    for s in chart.palaces["酉"].stars:
        if s.name == "廉贞":
            s.name = "太阴"
    fg = FlyingGraph(chart)
    r = xiang.huigui_taiji(chart, fg, "亥", "忌")
    assert r["star"] == "太阴"
    assert r["landing_natal"] == "子女"        # 子命逆布：子命亥兄戌夫酉子
    assert r["landing_rotated_DO_NOT_USE"] == "夫妻"   # 以亥(兄弟)为太极时酉被叫夫妻——误读方向


def test_reference_d02_same_position_ji():
    """同位忌：流日乙干化忌太阴，太阴恰坐乙宫（自化忌）→ 成立；换宫则不成立。"""
    yes = mini({**STEMS_ALL, "子": "乙"}, {"子": ["太阴"]}, {"忌": "天机"}, soul="卯")
    no = mini({**STEMS_ALL, "子": "乙"}, {"丑": ["太阴"]}, {"忌": "天机"}, soul="卯")
    sy, sn = Static(yes, SchoolConfig()), Static(no, SchoolConfig())
    ly = LayerFacts("流日", "乙", "巳", "巳")
    ey = sy.evaluate([ly])
    en = sn.evaluate([ly])
    assert any(r.id == "D02" for r in ey["rules"])
    assert not any(r.id == "D02" for r in en["rules"])


def test_reference_d06_yingqi_position():
    """09 §5：大限某宫飞忌落 P，P 恰成流年同类宫才应期。"""
    # 命在子：大限午；大限疾厄 = 午-5 = 丑；丑宫乙干→乙忌太阴；太阴置寅 → P=寅
    chart = mini({**STEMS_ALL, "丑": "乙"}, {"寅": ["太阴"]}, {"忌": "天机"}, soul="子")
    st = Static(chart, cfg_for({"忌": "天机"}))
    dm = LayerFacts("大限", "甲", "午", "午")
    # 疾厄序 5：流年命宫 = shift(P,5) = shift(寅,5)=未 → 成立
    good = st.evaluate([dm, LayerFacts("流年", "丙", "未", "未")])
    bad = st.evaluate([dm, LayerFacts("流年", "丙", "寅", "寅")])
    assert any(r.id == "D06" for r in good["rules"])
    assert not any(r.id == "D06" for r in bad["rules"])


def test_reference_level_l4_chong_birth_ji():
    """04 §1 + §17：L4 须**流年/大限忌层参与**；流日层单独触发**不判 L4**。

    第五轮修正：原实现仅凭"流日忌落生年忌对宫"即判 L4，违反层级锁死
    （流日层再叠也只能造当日事件）。现分两个用例：
    - 有流年层参与 → L4
    - 仅流日层 → L3 以下
    """
    # 戊年生盘：戊干忌为天机（生年忌唯一事实源）→ 天机置子；
    # 流日辛干文昌忌落午（子之对宫）→ 应判 L4（冲生年忌坐宫）
    chart = mini({**STEMS_ALL, "卯": "辛"},
                 {"子": ["天机", "贪狼", "太阴", "右弼"], "午": ["文昌"]},
                 {"忌": "天机"}, soul="巳")
    st = Static(chart, cfg_for({"忌": "天机"}))
    assert st.birth_hua["忌"] == "天机" and st.birth["忌"][1] == "子"
    # 反例：仅流日层 → 不判 L4
    ev_day = st.evaluate([LayerFacts("流日", "辛", "卯", "卯")])
    ji_day = [s for s in ev_day["signals"] if s.layer == "流日" and s.hua == "忌"]
    assert ji_day and all(s.level <= 3 for s in ji_day), [s.to_dict() for s in ji_day]
    # 正例：加流年层（其忌亦落午）→ 当日层信号判 L4（背景层自身仍记 0）
    ev = st.evaluate([LayerFacts("流年", "辛", "卯", "卯"),
                      LayerFacts("流日", "辛", "卯", "卯")])
    ji_day = [s for s in ev["signals"] if s.layer == "流日" and s.hua == "忌"
              and s.target == "午"]
    assert ji_day and all(s.level == 4 for s in ji_day), [s.to_dict() for s in ji_day]
    bg = [s for s in ev["signals"] if s.layer == "流年"]
    assert bg and all(s.level == 0 for s in bg), "背景层强度必须记 0"


def test_reference_vis_self_hua_not_self():
    """视同自化：本宫干化星在对宫，不是本宫自化（严格口径）。"""
    chart = mini({**STEMS_ALL, "巳": "乙"}, {"亥": ["太阴"]}, {"忌": "天机"}, soul="子")
    fg = FlyingGraph(chart)
    assert not fg.self_hua("巳")
    assert any(h.hua == "忌" for h in fg.vis_self_hua("巳"))
    st_wide = Static(chart, SchoolConfig(self_hua_mode="wide"))
    assert "忌" in st_wide.self_hua["巳"]


def test_reference_extras_ji_is_school_only():
    """令东来庚五化：天相亦化忌；通用派没有。"""
    chart = mini(STEMS_ALL, {"子": ["天同"], "卯": ["天相"]}, {"忌": "天机"}, soul="子")
    a = Static(chart, SchoolConfig(sihua="tongxing"))
    b = Static(chart, SchoolConfig(sihua="lingdonglai"))
    assert [x[0] for x in a.hua_entries("庚", "忌")] == ["天同"]
    assert [x[0] for x in b.hua_entries("庚", "忌")] == ["天同", "天相"]
