"""全量时间域推演（批量调度层）。

第五轮架构重构：
- 本文件**只做区间调度与查询**，不含任何命理计算；
- 所有推演经由 ``pipeline.Pipeline.execute()``（唯一正式执行链）；
- 旧版 ``day_layers``（自带历法与宫职映射）已删除——事实层归 ``pipeline``；
- ``iter_hours`` 现在输出**完整结构化结果**（规则、条件、证据、证明、象义），
  而不只是规则 ID 与部分信号（第五轮缺陷 9）；
- 时序关系由 ``temporal.compare`` 处理（第五轮缺陷 8：先判转换再删状态）。

``scan.py`` 现在是本模块的**兼容接口**（旧字段形状转换），不再有独立命理内核。
"""
from __future__ import annotations

import gzip
import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from . import constants as C
from .calendar import SHICHEN
from .chart import Chart
from .daily import SchoolConfig
from .pipeline import Pipeline, PipelineConfig


@dataclass(slots=True)
class DayRecord:
    date: str
    age: int
    layers: dict
    signals: list
    rules: list
    echo: list
    max_level: int
    chain: list = field(default_factory=list)
    explanation: dict | None = None
    combos: list | None = None
    proof: list | None = None
    hours: list | None = None
    temporal_events: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"date": self.date, "age": self.age, "layers": self.layers,
                "signals": [s.to_dict() for s in self.signals],
                "rules": [r.to_dict() for r in self.rules],
                "echo": self.echo, "max_level": self.max_level, "chain": self.chain,
                "explanation": self.explanation,
                "combos": [c.to_dict() for c in self.combos] if self.combos else [],
                "proof": self.proof or [],
                "hours": self.hours,
                "temporal_events": [event.to_dict() for event in self.temporal_events]}


class FullScan:
    """区间推演调度器（第五轮：唯一推演口径）。"""

    def __init__(self, chart: Chart, start: date, end: date, cfg: PipelineConfig | None = None):
        if end < start:
            raise ValueError("结束日期早于开始日期")
        self.cfg = cfg or PipelineConfig.from_chart(chart)
        self.start, self.end = start, end
        self.pipeline = Pipeline(chart, self.cfg, start=start, end=end)
        self.chart = self.pipeline.chart
        self.static = self.pipeline.static
        self.records: list[DayRecord] = []
        self._index: dict[str, int] = {}
        self._rule_index: dict[str, list[int]] = {}
        self._signal_index: dict[tuple, list[int]] = {}
        self.timings: dict[str, float] = {}

    # ---------- 流式构建（内存 O(1)，不驻留记录）----------
    def stream(self, *, with_explain: bool = True):
        d = self.start
        while d <= self.end:
            slot = self.pipeline.execute(d)
            yield DayRecord(slot.date, slot.age, {f.level: f.to_dict() for f in slot.layers},
                            slot.signals, slot.rules, slot.echo, slot.max_level, slot.chain,
                            slot.explanation if with_explain else None, slot.combos, slot.proof,
                            temporal_events=slot.temporal_events)
            d += timedelta(days=1)

    def stream_save(self, path: str | Path, *, with_explain: bool = True) -> dict:
        """流式落盘（gzip JSONL）：首行 _header（配置+统计），随后逐日记录。"""
        import gzip
        import time as _t
        t0 = _t.perf_counter()
        p = Path(path)
        target = p if str(p).endswith(".gz") else p.with_name(p.name + ".gz")
        n = 0
        with gzip.open(target, "wt", encoding="utf-8") as f:
            header = {"config": self.cfg.to_dict(), "cache_key": list(self.static.cache_key),
                      "start": self.start.isoformat(), "end": self.end.isoformat()}
            f.write(json.dumps({"_header": header}, ensure_ascii=False) + "\n")
            for rec in self.stream(with_explain=with_explain):
                f.write(json.dumps(rec.to_dict(), ensure_ascii=False) + "\n")
                n += 1
        return {"days": n, "bytes": target.stat().st_size,
                "seconds": round(_t.perf_counter() - t0, 2), "path": str(target)}

    # ---------- 构建 ----------
    def build(self, *, hourly: bool = False, with_explain: bool = True) -> "FullScan":
        from .runtime_coverage import RuntimeTracker, use_tracker, tracker, track
        from time import perf_counter

        started = perf_counter()
        self.rt = tracker() or RuntimeTracker(batch=True)
        self.records.clear()
        self._index.clear()
        self._rule_index.clear()
        self._signal_index.clear()
        with use_tracker(self.rt):
            track("T063", fired=True, scope="批量")
            for rec in self.stream(with_explain=with_explain):
                if hourly:
                    rec.hours = self._hour_rows(date.fromisoformat(rec.date))
                idx = len(self.records)
                self._index[rec.date] = idx
                for rule in (*rec.rules, *(rec.combos or ())):
                    self._rule_index.setdefault(rule.id, []).append(idx)
                for sig in rec.signals:
                    self._signal_index.setdefault((sig.layer, sig.hua, sig.star, sig.target), []).append(idx)
                self.records.append(rec)
        self.timings = {"total_seconds": round(perf_counter() - started, 3), "days": len(self.records)}
        return self

    def _hour_rows(self, d: date) -> list[dict]:
        rows = []
        for t in range(12):
            result = self.pipeline.execute(d, t)
            row = result.to_dict()
            row.update(t=result.slot, gz=result.layers[-1].ganzhi, L=result.max_level)
            rows.append(row)
        return rows

    # ---------- 流式逐时辰（内存 O(1)） ----------
    def iter_hours(self):
        """逐日逐时辰生成器：yield (date, [12 条完整时辰记录])，不驻留内存。"""
        d = self.start
        while d <= self.end:
            yield d.isoformat(), self._hour_rows(d)
            d += timedelta(days=1)

    def save_hours(self, path: str | Path) -> dict:
        """流式保存逐时辰完整结构化结果（gzip JSONL）。

        第五轮缺陷 9/7：不再只存规则 ID，每条含条件/证据/证明/组合/象义。
        """
        import time
        t0 = time.perf_counter()
        n = 0
        p = Path(path)
        target = p if str(p).endswith(".gz") else p.with_name(p.name + ".gz")
        with gzip.open(target, "wt", encoding="utf-8") as f:
            for d, rows in self.iter_hours():
                f.write(json.dumps({"d": d, "h": rows}, ensure_ascii=False) + "\n")
                n += len(rows)
        return {"hours": n, "seconds": round(time.perf_counter() - t0, 2),
                "bytes": Path(target).stat().st_size}

    # ---------- 查询 ----------
    def get(self, d: str) -> dict | None:
        i = self._index.get(d)
        return self.records[i].to_dict() if i is not None else None

    def context(self, d: str, window: int = 15) -> dict:
        """某日的前后关联（基于真实前后规则状态与应期条件）。"""
        i = self._index.get(d)
        if i is None:
            return {}
        from .temporal import context
        lo, hi = max(0, i - window), i + window + 1
        history = [r.to_dict() for r in self.records[lo:hi]]
        links = context(history, i - lo, window)
        rec = self.records[i]
        return {"links": links, "month": rec.layers.get("流月"), "year": rec.layers.get("流年"),
                "decadal": rec.layers.get("大限")}

    def find_rule(self, rule_id: str) -> list[str]:
        from .runtime_coverage import track
        track("T096", query_only=True, scope="内存规则索引")
        return [self.records[i].date for i in self._rule_index.get(rule_id, [])]

    def find_signal(self, layer: str, hua: str, star: str | None = None,
                    target_name: str | None = None) -> list[str]:
        out = []
        for (lv, h, st, tg), idxs in self._signal_index.items():
            if lv == layer and h == hua and (star is None or st == star) \
                    and (target_name is None or self.static.name_of[tg] == target_name):
                out.extend(self.records[i].date for i in idxs)
        return sorted(out)

    def stats(self) -> dict:
        n = len(self.records)
        formed = sum(1 for r in self.records if r.echo)
        lv = {k: 0 for k in (1, 2, 3, 4)}
        for r in self.records:
            for k in lv:
                if r.max_level >= k:
                    lv[k] += 1
        rule_counts = {k: len(v) for k, v in self._rule_index.items()}
        return {"days": n, "formed": formed, "single": n - formed,
                "level_days": lv, "rule_days": dict(sorted(rule_counts.items())),
                "timings": self.timings}

    # ---------- 持久化 ----------
    def save(self, path: str | Path, gzip_: bool = True) -> int:
        """流式落盘（gzip JSONL）。第五轮：不再一次性 dumps 全部记录。"""
        p = Path(path)
        if gzip_:
            target = p if str(p).endswith(".gz") else p.with_name(p.name + ".gz")
            with gzip.open(target, "wt", encoding="utf-8") as f:
                f.write(json.dumps({"_header": {"config": self.cfg.to_dict(),
                                                "cache_key": list(self.static.cache_key),
                                                "start": self.start.isoformat(),
                                                "end": self.end.isoformat()}},
                                   ensure_ascii=False) + "\n")
                for r in self.records:
                    f.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")
            return Path(target).stat().st_size
        p.write_text("\n".join(json.dumps(r.to_dict(), ensure_ascii=False)
                                for r in self.records), encoding="utf-8")
        return p.stat().st_size
