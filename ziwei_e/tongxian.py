"""童限与梁派少小限对照引擎（古法《全书》/ 近代 x-iztro / 梁派少小限寄夫妻宫 分开实现，互不冒充）。"""
from __future__ import annotations

from dataclasses import dataclass

CLASSICAL_SIX: dict[int, str] = {
    1: "命宫", 2: "财帛", 3: "疾厄", 4: "夫妻", 5: "福德", 6: "官禄",
}

U_CODE = "NO_EXPLICIT_PALACE_MAPPING"
SOURCE_CLASSICAL = "《紫微斗数全书》卷二·安童限诀"
SOURCE_MODERN = "x-iztro 运限文档（五行局起运，童限仅用于起运前）"
SOURCE_LIANG = "梁若瑜《网路家族文集》P59/P115（少小限寄夫妻宫，至第二大限前一年）"

BUREAU_START = {2: 2, 3: 3, 4: 4, 5: 5, 6: 6}


@dataclass(frozen=True, slots=True)
class TongxianResult:
    age: int
    scheme: str
    palace: str | None
    status: str          # textual / textual_anchor / U / use_decadal / liang_minor_decadal
    reason: str
    source: str

    def to_dict(self) -> dict:
        return {
            "age": self.age,
            "scheme": self.scheme,
            "palace": self.palace,
            "status": self.status,
            "reason": self.reason,
            "source": self.source,
        }


def _check_age(age: int) -> None:
    if not isinstance(age, int) or isinstance(age, bool):
        raise TypeError("age 必须是整数虚岁")
    if age < 1:
        raise ValueError("虚岁从 1 起，age 必须 >= 1")


def classical_quanshu(age: int) -> TongxianResult:
    _check_age(age)
    if age in CLASSICAL_SIX:
        return TongxianResult(age, "classical_quanshu", CLASSICAL_SIX[age], "textual", "原文逐岁列明", SOURCE_CLASSICAL)
    if age == 15:
        return TongxianResult(age, "classical_quanshu", "命宫", "textual_anchor", "原文「十五命宫看端的」；仅为文本锚点", SOURCE_CLASSICAL)
    if 7 <= age <= 14:
        return TongxianResult(age, "classical_quanshu", None, "U", f"{U_CODE}：原文「余年一派顺流行」未逐岁指定宫位", SOURCE_CLASSICAL)
    return TongxianResult(age, "classical_quanshu", None, "U", f"{U_CODE}：超龄不适用", SOURCE_CLASSICAL)


def modern_pre_decadal(age: int, bureau: int) -> TongxianResult:
    _check_age(age)
    if bureau not in BUREAU_START:
        raise ValueError(f"五行局必须是 2–6，收到 {bureau!r}")
    start = BUREAU_START[bureau]
    if age < start:
        return TongxianResult(age, "modern_pre_decadal", CLASSICAL_SIX.get(age), "modern_childhood", f"{bureau}局 {start} 岁起运前走童限", SOURCE_MODERN)
    return TongxianResult(age, "modern_pre_decadal", None, "use_decadal", f"已达 {bureau}局起运岁 {start}，交回大限引擎", SOURCE_MODERN)


def liang_shaoxiaoxian(age: int, bureau: int) -> TongxianResult:
    _check_age(age)
    if bureau not in BUREAU_START:
        raise ValueError(f"五行局必须是 2–6，收到 {bureau!r}")
    exit_age = bureau + 10
    if age < exit_age:
        note = "未入第一大限，单看少小限寄夫妻宫" if age < bureau else "已入第一大限命宫，仍兼参少小限寄夫妻宫直至第二大限"
        return TongxianResult(age, "liang_shaoxiaoxian", "夫妻", "liang_minor_decadal", note, SOURCE_LIANG)
    return TongxianResult(age, "liang_shaoxiaoxian", None, "use_decadal", f"虚岁 {age} >= {exit_age}（已入第二大限），少小限退出", SOURCE_LIANG)


def resolve(age: int, scheme: str = "liang_shaoxiaoxian", bureau: int | None = None) -> TongxianResult:
    if scheme == "classical_quanshu":
        return classical_quanshu(age)
    if scheme == "modern_pre_decadal":
        if bureau is None:
            raise ValueError("modern_pre_decadal 需要五行局 bureau=2..6")
        return modern_pre_decadal(age, bureau)
    if scheme == "liang_shaoxiaoxian":
        if bureau is None:
            raise ValueError("liang_shaoxiaoxian 需要五行局 bureau=2..6")
        return liang_shaoxiaoxian(age, bureau)
    raise ValueError(f"未知童限/少小限口径 {scheme!r}")
