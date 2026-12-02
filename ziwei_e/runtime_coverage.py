"""运行时技法覆盖追踪（第五轮重写）。

第五轮要求区分十种状态，不能只有"调用/成立/不成立"三档：

===================== ==========================================================
字段                  含义
===================== ==========================================================
``calls``            该技法被**实际调用**的次数（含成立与不成立）
``evaluated``        条件被**判定**的次数（进入条件求值）
``fired``            条件**成立**的次数
``not_fired``        条件**不成立**的次数
``not_applicable``   **不适用**（层位/命盘结构上不适用该技法）的次数
``proof``            进入**证明路径**的次数
``composite``        进入**高阶组合**的次数（作为成员被引用）
``narrative``        进入**最终象义**（十段式叙述）的次数
``background``       仅作**长期背景**（不计当日证据）的次数
``query_only``       仅在**专项查询**时执行（不进批量）的次数
``batch``            进入 80 年**批量**推演的次数
``scopes``           实际作用的运限层集合
===================== ==========================================================

纪律：未被追踪到的技法**不会**被自动标为"已执行"；报告明确写"未在执行路径上"。
每个技法使用**自己独立稳定的追踪 ID**——第五轮修复了此前
T053 借用 T035、T058 借用 T036 的错误映射。
"""
from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass, field


@dataclass
class Counter:
    calls: int = 0
    evaluated: int = 0
    fired: int = 0
    not_fired: int = 0
    not_applicable: int = 0
    proof: int = 0
    composite: int = 0
    narrative: int = 0
    temporal: int = 0
    background: int = 0
    query_only: int = 0
    scopes: set = field(default_factory=set)
    batch: int = 0

    def to_dict(self) -> dict:
        return {"calls": self.calls, "evaluated": self.evaluated,
                "fired": self.fired, "not_fired": self.not_fired,
                "not_applicable": self.not_applicable,
                "proof": self.proof, "composite": self.composite,
                "temporal": self.temporal, "narrative": self.narrative, "background": self.background,
                "query_only": self.query_only,
                "scopes": sorted(self.scopes), "batch": self.batch}

    @property
    def executed(self) -> bool:
        return self.calls > 0


class RuntimeTracker:
    def __init__(self, batch: bool = False):
        self.batch = batch
        self.counts: dict[str, Counter] = {}

    def record(self, tech_id: str, *, fired: bool | None = None, proof: bool = False,
               narrative: bool = False, composite: bool = False, scope: str = "",
               evaluated: bool | None = None, not_applicable: bool = False,
               temporal: bool = False, background: bool = False, query_only: bool = False) -> None:
        c = self.counts.setdefault(tech_id, Counter())
        if proof or fired is not None or evaluated or not_applicable or query_only:
            c.calls += 1
        if evaluated or fired is not None:
            c.evaluated += 1
        if fired is True:
            c.fired += 1
        elif fired is False:
            c.not_fired += 1
        if not_applicable:
            c.not_applicable += 1
        if proof:
            c.proof += 1
        if composite:
            c.composite += 1
        if temporal:
            c.temporal += 1
        if narrative:
            c.narrative += 1
        if background:
            c.background += 1
        if query_only:
            c.query_only += 1
        if scope:
            c.scopes.add(scope)
        if self.batch and (proof or fired is not None or evaluated or not_applicable):
            c.batch += 1

    def report(self) -> dict[str, dict]:
        return {k: v.to_dict() for k, v in self.counts.items()}

    def summary(self) -> dict:
        r = self.report()
        return {"tracked": len(r),
                "executed": sum(1 for v in r.values() if v["calls"] > 0),
                "never": sum(1 for v in r.values() if v["calls"] == 0),
                "in_batch": sum(1 for v in r.values() if v["batch"] > 0)}


_CURRENT: ContextVar[RuntimeTracker | None] = ContextVar("ziwei_runtime_tracker", default=None)


def tracker() -> RuntimeTracker | None:
    return _CURRENT.get()


def track(tech_id: str, **kw) -> None:
    t = _CURRENT.get()
    if t:
        t.record(tech_id, **kw)


class use_tracker:
    """上下文管理器：在此范围内所有 track() 记入同一账本。"""

    def __init__(self, t: RuntimeTracker):
        self.t = t
        self.token = None

    def __enter__(self):
        self.token = _CURRENT.set(self.t)
        return self.t

    def __exit__(self, *exc):
        _CURRENT.reset(self.token)
