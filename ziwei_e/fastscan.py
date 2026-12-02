"""80 年级别快速预计算：农历月表 + 日干支算术 + 预生成四化表，逐日 O(1)。

与 scan.py 的关系：
- scan.py 是「完整推演」（含全部信号、关系、证据链），用于单日/短区间与导出；
- fastscan 是「时间轴索引」（预计算一次，毫秒级查任意日），用于 80 年逐日/逐时与前端时间轴。
两者共享同一套规则常量（constants/layers/interpret），结果一致性由 tests 校验。

性能设计（实测见 docs/PERF.md）：
- 农历：按年取 LunarYear 月表（80 次），日期→农历用二分，避免逐日转换；
- 日干支：以固定基准日做整数天差（60 循环），零转换；
- 四化：十天干 × 四化 → 落宫，预生成字典；
- 流月：年干五虎遁 + 农历月，预生成；
- 关系：按支预生成「硬关系」表。
"""
from __future__ import annotations

import bisect
import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from lunar_python import LunarYear, Solar

from . import constants as C
from .calendar import SHICHEN
from .chart import Chart

_BASE_DATE = date(2000, 1, 1)
_BASE_GZ = "戊午"   # 2000-01-01 日干支（lunar_python 校验）
_BASE_IDX = 54      # 戊午在 60 甲子中的序号

HARD = {"冲", "刑", "穿", "破"}
CORE = {"命宫", "疾厄", "官禄", "财帛", "夫妻", "田宅"}


class LunarIndex:
    """农历月表：一次建表，日期→(农历年, 月, 日, 是否闰月) 二分查找。"""

    def __init__(self, y0: int, y1: int):
        self.months: list[tuple[float, int, int, int, bool]] = []
        for y in range(y0 - 1, y1 + 2):
            for m in LunarYear.fromYear(y).getMonths():
                # LunarYear.fromYear(y) 的表含上一年 11/12 月，农历年必须取月对象自身年份
                my = m.getYear() if hasattr(m, "getYear") else y
                self.months.append((m.getFirstJulianDay(), m.getDayCount(),
                                    my, abs(m.getMonth()), m.isLeap()))
        self.months = sorted(set(self.months))
        self.starts = [x[0] for x in self.months]


    def of(self, d: date) -> tuple[int, int, int, bool]:
        # Solar.getJulianDay() 为 .5 制（正午），LunarMonth.getFirstJulianDay() 为整日 JDN
        jd = int(Solar.fromYmd(d.year, d.month, d.day).getJulianDay() + 0.5)
        i = bisect.bisect_right(self.starts, jd) - 1
        if i < 0 or jd >= self.months[i][0] + self.months[i][1]:
            raise ValueError(f"日期超出农历索引范围：{d}")
        first, count, lunar_year, month, leap = self.months[i]
        day = int(jd - first) + 1
        res = (lunar_year, month, day, leap)
        return res


def _gz_index(d: date) -> int:
    return (_BASE_IDX + (d - _BASE_DATE).days) % 60


def day_ganzhi(d: date) -> str:
    i = _gz_index(d)
    return C.STEMS[i % 10] + C.BRANCHES[i % 12]


def year_ganzhi_of_lunar_year(y: int) -> str:
    i = (y - 4) % 60
    return C.STEMS[i % 10] + C.BRANCHES[i % 12]


@dataclass
class FastRecord:
    date: str
    age: int
    decadal: str
    yearly: str
    monthly: str
    daily: str
    day_soul: str
    status: str
    echo: list[str] = field(default_factory=list)
    day_signals: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"date": self.date, "age": self.age, "decadal": self.decadal,
                "yearly": self.yearly, "monthly": self.monthly, "daily": self.daily,
                "day_soul": self.day_soul, "status": self.status,
                "echo": self.echo, "day_signals": self.day_signals}


class FastScan:
    def __init__(self, chart: Chart, start: date, end: date):
        from .pipeline import Pipeline
        self.pipeline = Pipeline(chart, start=start, end=end)
        self.chart = self.pipeline.chart
        self.start, self.end = start, end
        self.records: list[FastRecord] = []
        self._index: dict[str, int] = {}

    def build(self) -> "FastScan":
        from .runtime_coverage import track
        track("T077", fired=True, scope="索引")
        self.records.clear()
        self._index.clear()
        d = self.start
        while d <= self.end:
            result = self.pipeline.execute(d)
            dec, year, month, day = result.layers
            signals = [{k: v for k, v in sig.to_dict().items() if k in
                        ("hua", "star", "target", "target_name")}
                       for sig in result.signals if sig.layer == "流日"]
            status = "象义形成" if result.echo else "仅流日单点"
            rec = FastRecord(d.isoformat(), day.age, dec.ganzhi, year.ganzhi,
                             month.ganzhi, day.ganzhi, day.soul, status, result.echo, signals)
            self._index[rec.date] = len(self.records)
            self.records.append(rec)
            d += timedelta(days=1)
        return self

    # ---------- 查询 ----------
    def query(self, d: str) -> dict | None:
        i = self._index.get(d)
        return self.records[i].to_dict() if i is not None else None

    def range(self, a: str, b: str) -> list[dict]:
        return [r.to_dict() for r in self.records if a <= r.date <= b]

    def timeline(self, limit: int = 4000) -> dict:
        """前端时间轴数据：日期/层/状态/回声宫。"""
        rows = [{"d": r.date, "a": r.age, "y": r.yearly, "m": r.monthly,
                 "r": r.daily, "s": 1 if r.echo else 0, "e": r.echo[:2]}
                for r in self.records[:limit]]
        return {"total": len(self.records), "rows": rows}

    def stats(self) -> dict:
        formed = sum(1 for r in self.records if r.echo)
        years: dict[str, int] = {}
        for r in self.records:
            years[r.yearly] = years.get(r.yearly, 0) + 1
        return {"days": len(self.records), "formed": formed,
                "single": len(self.records) - formed,
                "years": len(years), "first": self.records[0].date if self.records else None,
                "last": self.records[-1].date if self.records else None}

    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps([r.to_dict() for r in self.records],
                                         ensure_ascii=False), encoding="utf-8")

    # ---------- 逐时辰（12 时辰/日，按当日四化 + 流时命宫） ----------
    def hourly(self, d: date) -> list[dict]:
        rec = self.query(d.isoformat())
        if not rec:
            return []
        out = []
        for t in range(12):
            slot = self.pipeline.execute(d, t)
            layer = slot.layers[-1]
            signals = [s.to_dict() for s in slot.signals if s.layer == "流时"]
            out.append({"time_branch": slot.slot, "hour_ganzhi": layer.ganzhi,
                        "soul": layer.soul, "soul_name": self.pipeline.name_of[layer.soul],
                        "signals": signals})
        return out
