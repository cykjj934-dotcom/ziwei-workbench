"""兼容接口层（第五轮架构重构）。

**本文件不含任何命理计算。**

旧版 ``scan.py`` 是一套独立推演内核（自己算信号、自己算应期漏斗、自己拼事件链），
与 ``fullscan.py`` 构成两套口径——第五轮缺陷 1 要求的修复即：消除独立内核。

现在本模块只做两件事：
1. 把统一引擎（``pipeline.Pipeline`` / ``fullscan.FullScan``）的结果
   转换为旧版字段形状，供既有调用方与测试使用；
2. 保留旧函数签名（``scan(chart, start, end, ...) -> ScanResult``）。

任何新的推演需求都应走 ``fullscan.FullScan`` 或 ``pipeline.Pipeline``。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date as Date

from .chart import Chart
from .pipeline import Pipeline, PipelineConfig


@dataclass
class ScanResult:
    records: list[dict] = field(default_factory=list)
    summary: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"summary": self.summary, "records": self.records}

    def text(self, limit: int | None = None) -> str:
        from .interpret import render_day
        recs = self.records[:limit] if limit else self.records
        return "\n\n".join(render_day(r) for r in recs)


def _legacy_status(rec: dict) -> str:
    """旧三态：象义形成（月日同指）/ 仅流日单点 / 未形成明确象义。"""
    echo = rec.get("echo") or []
    day_hit = [s for s in rec.get("signals", []) if s.get("layer") == "流日"]
    if echo:
        return "象义形成（月日同指）"
    if day_hit:
        return "仅流日单点（月层无呼应）"
    return "未形成明确象义"


def _legacy_echoed(rec: dict) -> list[str]:
    out = []
    for s in rec.get("signals", []):
        if s.get("layer") == "流日" and s.get("hua") == "忌":
            out.append(s.get("target", ""))
    return sorted(set(out))


def _legacy_signals(sigs: list[dict]) -> list[dict]:
    """兼容形状。

    旧接口的 signal 有两个同名不同义的字段，第五轮统一如下：
    - ``level``  层名（大限/流年/流月/流日）——旧义
    - ``L``      强度分级 0–4 ——新义（Signal.to_dict）
    - ``levels`` 层名列表（同一化星落宫跨层合并后的全部层位）
    跨层合并按 (hua, star, target) 进行，保留各层 flags 与最高强度。
    """
    groups: dict[tuple, dict] = {}
    for s in sigs:
        k = (s.get("hua"), s.get("star"), s.get("target"))
        g = groups.get(k)
        if g is None:
            g = dict(s)
            g["levels"] = [s.get("layer", "")]
            g["flags"] = list(s.get("flags", []))
            groups[k] = g
        else:
            g["levels"].append(s.get("layer", ""))
            g["flags"] = sorted(set(g["flags"]) | set(s.get("flags", [])))
            g["L"] = max(g.get("L", 0), s.get("L", 0))
    out = []
    for g in groups.values():
        g["level"] = g["levels"][-1]
        g["layer"] = g["level"]
        g["source_name"] = g["level"]
        # conditions 语义 = **成立条件说明**（旧义），不是 flags；
        # flags 另行保留在 "flags" 字段。
        g["conditions"] = [f"{lv}干化{g.get('hua', '')}{g.get('star', '')}入{g.get('target_name', '')}"
                           for lv in g["levels"]]
        g["conditions"] += list(g.get("flags", []))
        out.append(g)
    return out


def _to_legacy(rec: dict) -> dict:
    """把统一引擎的记录转换为旧字段形状。"""
    layers = rec.get("layers", {})
    sigs = rec.get("signals", [])
    relations = rec.get("relations", [])
    echo = rec.get("echo", [])
    return {
        "date": rec["date"],
        "age": rec["age"],
        "decadal": {"ganzhi": layers.get("大限", {}).get("ganzhi", ""),
                    "soul_in_natal": layers.get("大限", {}).get("soul_in_natal", "")},
        "yearly": {"ganzhi": layers.get("流年", {}).get("ganzhi", ""),
                   "soul_in_natal": layers.get("流年", {}).get("soul_in_natal", "")},
        "monthly": {"ganzhi": layers.get("流月", {}).get("ganzhi", ""),
                    "soul_in_natal": layers.get("流月", {}).get("soul_in_natal", "")},
        "daily": {"ganzhi": layers.get("流日", {}).get("ganzhi", ""),
                  "soul_in_natal": layers.get("流日", {}).get("soul_in_natal", "")},
        "signals": _legacy_signals(sigs),
        "relations": relations,
        "significant_relations": rec.get("significant_relations", []),
        "patterns": rec.get("patterns", []),
        "rules_count": rec.get("rules_count", {"total": len(rec.get("rules", [])),
                                                "fired": len(rec.get("rules", []))}),
        "minor_limit": rec.get("minor_limit", {}),
        "chain": rec.get("chain", []),
        "status": _legacy_status(rec),
        "echoed": rec.get("echoed", _legacy_echoed(rec)),
        "combos": rec.get("combos", []),
        "proof": rec.get("proof", []),
    }


def scan(chart: Chart, start: Date, end: Date, *,
         liunian_divide: str = "lunar", liuri_method: str = "zhi",
         cfg: PipelineConfig | None = None) -> ScanResult:
    """**兼容入口**：调用统一引擎后转换为旧形状。不含独立命理计算。"""
    from .fullscan import FullScan
    if cfg is None:
        cfg = PipelineConfig.from_chart(chart, liunian_divide=liunian_divide,
                                        liuri_method=liuri_method)
    fs = FullScan(chart, start, end, cfg=cfg).build()
    records = [_to_legacy(fs.records[i].to_dict()) for i in range(len(fs.records))]
    res = ScanResult()
    res.records = records
    st = fs.stats()
    res.summary = {
        "days": st["days"],
        "hard_relation_days": sum(1 for r in records if r.get("significant_relations")),
        "formed": st["formed"],
        "single_layer": st["days"] - st["formed"],
        "not_formed": 0,
        "target_heat": _target_heat(records),
        "patterns_hit": sorted({p for r in records for p in (r.get("patterns") or [])}),
        "boundaries": _boundaries(records),
        "engine": "pipeline.Pipeline（统一执行链）",
    }
    return res


def _target_heat(records: list[dict]) -> dict:
    heat: dict[str, int] = {}
    for r in records:
        for s in r["signals"]:
            n = s.get("target_name") or s.get("target")
            if n:
                heat[n] = heat.get(n, 0) + 1
    return dict(sorted(heat.items(), key=lambda x: -x[1]))


def _boundaries(records: list[dict]) -> list[dict]:
    out = []
    if not records:
        return out
    keys = [("decadal", "ganzhi"), ("yearly", "ganzhi"), ("monthly", "ganzhi")]
    prev = {lv: records[0][lv][kk] for lv, kk in keys}
    for r in records[1:]:
        for lv, kk in keys:
            cur = r[lv][kk]
            if cur != prev[lv]:
                out.append({"date": r["date"], "layer": lv, "from": prev[lv], "to": cur})
                prev[lv] = cur
    return out
