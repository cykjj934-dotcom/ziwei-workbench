"""运限层：虚拟年龄、大限、流年、流月（斗君）、流日、流时、流曜与跨层关系。

历法口径：
- 虚岁 = 年干支 60 甲子序号差 + 1（紫微通行用法）
- 流年换年：默认农历正月初一（liunian_divide='lunar'），可切立春
- 流月命宫：斗君法（流年支起正月逆数生月 → 起子时顺数生时；逐年顺推）
- 流日命宫：默认日支定位法；可切传统法（流月命宫起初一顺行，一日一宫）
- 流时命宫：流日命宫起子时顺数
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from . import constants as C
from .calendar import shichen_index, SHICHEN, day_ganzhi_of, month_index_for_palace, year_ganzhi_of
from .chart import Chart

LIUCHANGQU = {"甲": ("巳", "酉"), "乙": ("午", "申"), "丙": ("申", "午"), "丁": ("酉", "巳"),
              "戊": ("申", "午"), "己": ("酉", "巳"), "庚": ("亥", "卯"), "辛": ("子", "寅"),
              "壬": ("寅", "子"), "癸": ("卯", "亥")}

# 关系表
LIUHE = {("子", "丑"), ("寅", "亥"), ("卯", "戌"), ("辰", "酉"), ("巳", "申"), ("午", "未")}
LIUCHONG = {(C.BRANCHES[i], C.BRANCHES[(i + 6) % 12]) for i in range(6)}
LIUCHUAN = {("子", "未"), ("丑", "午"), ("寅", "巳"), ("卯", "辰"), ("申", "亥"), ("酉", "戌")}
LIUPO = {("子", "酉"), ("卯", "午"), ("辰", "丑"), ("未", "戌"), ("寅", "亥"), ("巳", "申")}
SANHE = {("申", "子", "辰"), ("巳", "酉", "丑"), ("寅", "午", "戌"), ("亥", "卯", "未")}
XING_GROUPS = [{"寅", "巳", "申"}, {"丑", "戌", "未"}]
XING_PAIRS = {("子", "卯")}


def _norm(pair):
    return tuple(sorted(pair))


_LIUHE = {_norm(p) for p in LIUHE}
_LIUCHONG = {_norm(p) for p in LIUCHONG}
_LIUCHUAN = {_norm(p) for p in LIUCHUAN}
_LIUPO = {_norm(p) for p in LIUPO}
_SANHE_SETS = [frozenset(s) for s in SANHE]


_XING_PAIR_KEYS = {_norm(p) for p in XING_PAIRS}


def relations(a: str, b: str) -> list[str]:
    """返回两支之间的全部关系名（可多重）。"""
    if a == b:
        return ["伏吟"]
    key = _norm((a, b))
    out = []
    if key in _LIUCHONG:
        out.append("冲")
    if key in _LIUHE:
        out.append("六合")
    if key in _LIUCHUAN:
        out.append("穿")
    if key in _LIUPO:
        out.append("破")
    if key in _XING_PAIR_KEYS:
        out.append("刑")
    for grp in XING_GROUPS:
        if a in grp and b in grp:
            out.append("刑")
            break
    for s in _SANHE_SETS:
        if a in s and b in s:
            out.append("三合拱")
            break
    return out


@dataclass
class Layer:
    level: str                      # 大限/流年/流月/流日/流时
    stem: str
    branch: str
    soul_branch: str
    palace_map: dict[str, str] = field(default_factory=dict)   # branch → 宫职
    mutagen: dict[str, str] = field(default_factory=dict)
    stars: dict[str, list[str]] = field(default_factory=dict)  # branch → 流曜
    extra: dict = field(default_factory=dict)

    @classmethod
    def make(cls, level: str, stem: str, branch: str, soul_branch: str, table: dict) -> "Layer":
        pmap = {C.shift(soul_branch, -i): C.PALACE_NAMES[i] for i in range(12)}
        lu, quan, ke, ji = table[stem]
        return cls(level=level, stem=stem, branch=branch, soul_branch=soul_branch,
                   palace_map=pmap, mutagen={"禄": lu, "权": quan, "科": ke, "忌": ji})

    @property
    def ganzhi(self) -> str:
        return self.stem + self.branch

    def name_at(self, branch: str) -> str:
        return self.palace_map.get(branch, "?")

    def branch_of(self, name: str) -> str:
        for b, n in self.palace_map.items():
            if n == name:
                return b
        raise KeyError(name)

    def to_dict(self) -> dict:
        d = {"level": self.level, "ganzhi": self.ganzhi, "soul_branch": self.soul_branch,
             "mutagen": self.mutagen,
             "palaces": dict(self.palace_map), "available": bool(self.soul_branch)}
        if self.stars:
            d["stars"] = {b: v for b, v in self.stars.items() if v}
        if self.extra:
            d["extra"] = self.extra
        return d


@dataclass
class Horoscope:
    date: datetime
    age: int
    decadal: Layer
    yearly: Layer
    monthly: Layer
    daily: Layer
    hourly: Layer

    def to_dict(self) -> dict:
        return {"date": self.date.strftime("%Y-%m-%d"), "age": self.age,
                "decadal": self.decadal.to_dict(), "yearly": self.yearly.to_dict(),
                "monthly": self.monthly.to_dict(), "daily": self.daily.to_dict(),
                "hourly": self.hourly.to_dict()}


def age_at(chart: Chart, date: datetime, divide: str = "lunar") -> int:
    return build_horoscope(chart, date, liunian_divide=divide).age


def build_horoscope(chart: Chart, date: datetime, *,
                    liunian_divide: str = "lunar",
                    liuri_method: str = "zhi",
                    liushi_method: str = "day_soul",
                    monthly_method: str = "doujun",
                    hour: int | None = None) -> Horoscope:
    """Project the authoritative facts into the historical Horoscope schema."""
    from .pipeline import Pipeline, PipelineConfig
    from .facts import palace_roles

    cfg = PipelineConfig.from_chart(chart, liunian_divide=liunian_divide,
                                   liuri_method=liuri_method, monthly_method=monthly_method)
    dt = date if hour is None else date.replace(hour=hour)
    d = dt.date() + timedelta(days=int(dt.hour == 23 and cfg.day_boundary == "zi23"))
    fact_rows = Pipeline(chart, cfg).layer_facts_with_hour(d, shichen_index(dt), instant=dt)
    rows = [Layer(f.level, f.stem, f.branch, f.soul, f.palace_map, f.mutagen,
                  f.stars, f.extra) for f in fact_rows]
    if liushi_method == "zhi":
        rows[-1].soul_branch = rows[-1].branch
        rows[-1].palace_map = palace_roles(rows[-1].branch)
    elif liushi_method != "day_soul":
        raise ValueError("未知流时定位法")
    return Horoscope(date, fact_rows[0].age, *rows)


def cross_relations(chart: Chart, horo: Horoscope) -> list[dict]:
    """层间关系矩阵：流年/流月/流日 支 × 原局四支 + 大限支 + 各层互涉。"""
    natal = {p.branch: f"原局{p.name}" for p in chart.palaces.values()}
    layers = [("流年", horo.yearly.branch), ("流月", horo.monthly.branch),
              ("流日", horo.daily.branch), ("大限", horo.decadal.branch)]
    layers = [(label, branch) for label, branch in layers if branch]
    out = []
    for lname, lb in layers:
        for nb, nlabel in natal.items():
            rels = relations(lb, nb)
            if rels:
                out.append({"layer": lname, "branch": lb, "target": nb,
                            "target_label": nlabel, "relations": rels})
    # 层与层
    for i in range(len(layers)):
        for j in range(i + 1, len(layers)):
            rels = relations(layers[i][1], layers[j][1])
            if rels:
                out.append({"layer": layers[i][0], "branch": layers[i][1],
                            "target": layers[j][1],
                            "target_label": layers[j][0], "relations": rels})
    return out


def minor_limit_context(chart: Chart, horo: Horoscope) -> dict:
    """小限与大限互涉：小限宫、本命宫职、大限宫职、与大限命宫的关系。"""
    fact = horo.daily.extra.get("minor_limit")
    if fact is None:
        raise KeyError(horo.age)
    return {**fact, "age": horo.age, "natal_name": fact["natal_role"],
            "decadal_name": fact["decadal_role"], "to_decadal_soul": fact["relations"],
            "same_as_decadal": fact["branch"] == horo.decadal.soul_branch}
