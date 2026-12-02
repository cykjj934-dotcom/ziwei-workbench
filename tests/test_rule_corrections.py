"""一手原文修正：全书庚表、庙旺表、令东来五化。"""
from ziwei_e import constants as C
from ziwei_e.brightness_quanshu import BRIGHTNESS_QUANSHU, brightness_diff


def test_quanshu_geng_matches_original_song():
    assert C.sihua_table("quanshu")["庚"] == C.SIHUA_BASE["庚"] == ("太阳", "武曲", "太阴", "天同")
    assert C.SIHUA_BASE["壬"] == ("天梁", "紫微", "左辅", "武曲")
    assert C.sihua_table("quanshu")["壬"] == ("天梁", "紫微", "天府", "武曲")
    assert "庚日武阴同为首" in C.SIHUA_PRIMARY_SOURCE["quote"]


def test_brightness_table_full_12_and_zero_diff():
    assert set(BRIGHTNESS_QUANSHU) == set("子丑寅卯辰巳午未申酉戌亥")
    assert len(BRIGHTNESS_QUANSHU["子"]) >= 14
    assert brightness_diff(C.BRIGHTNESS) == []


def test_brightness_quanshu_differs_from_borrowed_source_only_in_overrides():
    # 庙旺两表一致；庚表二手来源不同但已被一手原文否决
    assert C.SIHUA_OVERRIDES["quanshu"].get("庚") is None
