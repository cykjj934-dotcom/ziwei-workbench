"""主题推断引擎：本命不变量缓存 + 时序事实增量激活。

边界（与任务书一致）：
- 本命结构（透镜、多路径、符号核）在首次访问某主题时计算并缓存；时序槽位变化只做
  增量激活匹配，不重算本命图。
- 槽位信号落入主题宫位域记为 ``topic_activation``；生年体象在场记为
  ``persistent_condition``；结构重现／跨期继承／月日漏斗沿用既有 D06/D12 家族标注，
  不从巧合匹配推因果。
- 本引擎输出符号结构与候选象义，不是现实事件断言；健康寿元为传统符号层，不作医学诊断、不推定死亡年月。
"""
from __future__ import annotations

from . import temporal
from .advanced import liang_daily_month_projection, lu_linked_quan, natal_lu_in_life
from .runtime_coverage import track
from .daily import Static
from .references import chart_readings
from .kernel import KernelBuilder
from .topic_reason import TopicReasoner
from .topics import TOPIC_BY_ID, resolve_topic


class TopicEngine:
    """绑定一张命盘与配置；按主题缓存本命符号核。"""

    def __init__(self, chart, cfg):
        self.chart = chart = cfg.effective_chart(chart)
        self.cfg = cfg
        self.static = Static(chart, cfg)
        self._reasoner = TopicReasoner(self.static)
        self._builder = KernelBuilder(self.static)
        quan_by_carrier = {}
        if self.static.cfg.permits("liang"):
            for hop in self.static.fg.flights_by_hua("权"):
                if hop.target:
                    quan_by_carrier.setdefault((hop.target, hop.star), []).append(hop)
        self.static.quan_by_carrier = quan_by_carrier
        self._natal_lu_in_life = natal_lu_in_life(self.static)
        self._cache: dict[str, tuple] = {}
        self._source_readings = None

    # ---------- 本命不变量（缓存） ----------
    def natal(self, topic_id: str):
        if topic_id not in TOPIC_BY_ID:
            raise ValueError(f"未知主题：{topic_id!r}")
        if topic_id not in self._cache:
            lens = resolve_topic(self.chart, topic_id)
            reasoning = self._reasoner.reason(lens)
            kernel = self._builder.build(lens, reasoning)
            self._cache[topic_id] = (lens, reasoning, kernel)
        return self._cache[topic_id]

    def natal_summary(self, topic_id: str) -> dict:
        lens, _reasoning, kernel = self.natal(topic_id)
        if self._source_readings is None:
            self._source_readings = chart_readings(self.static)
        readings = list(self._source_readings.get(topic_id, ()))
        if topic_id in ("self", "friends", "elders", "marriage"):
            readings[:0] = self._natal_lu_in_life
        return {"topic_id": topic_id, "label": lens.label,
                "lens": lens.to_dict(), "kernel": kernel.to_dict(), "source_readings": readings}

    # ---------- 时序事实增量激活 ----------
    def activate(self, topic_id: str, result: dict, *, dependencies: list[dict] | None = None) -> dict:
        lens, reasoning, kernel = self.natal(topic_id)
        domain = {lens.primary_branch, *lens.use_branches, *lens.paired_branches,
                  *lens.secondary_taiji}
        active = [s for s in result.get("signals", ()) if s.get("target") in domain]
        current = {(s.get("hua"), s.get("star"), s.get("target")) for s in active
                   if s.get("layer") in ("流日", "流时")}
        nodes = {n.node_id: n.payload for n in kernel.nodes}
        matched_edge_ids = [
            edge.edge_id for edge in kernel.edges if edge.relation in ("use_to_body", "body_use_union", "corroborates", "combo")
            and any((atom.get("hua"), atom.get("star"), (atom.get("target") or atom.get("palace"))) in current
                    for key in edge.node_ids if (atom := nodes.get(key)))
        ]

        persistent = temporal.persistent_conditions(self.static, lens)

        # 既有时序家族沿用 D06/D12 标注；主题激活不升格为继承因果。
        inheritance, funnel, recurrence = [], [], []
        for dep in dependencies or []:
            family = dep.get("family", "")
            if family == temporal.PERIOD_INHERITANCE:
                inheritance.append(dep)
            elif family == temporal.MONTH_DAY_FUNNEL:
                funnel.append(dep)
            elif family == temporal.STRUCTURAL_RECURRENCE:
                recurrence.append(dep)

        family = temporal.TOPIC_ACTIVATION if active else "inactive"
        rec = {
            "topic_id": topic_id, "label": lens.label,
            "lens": lens.to_dict(),
            "activation": {
                "family": family,
                "signals": active,
                "matched_edge_ids": list(dict.fromkeys(matched_edge_ids)),
                "persistent_conditions": persistent,
            },
            "temporal": {"inheritance": inheritance, "funnel": funnel,
                         "structural_recurrence": recurrence},
            "natal_kernel": kernel.to_dict(),
            "source_readings": lu_linked_quan(self.static, result.get("rules", ()), domain),
            "day_in_month": liang_daily_month_projection(self.static, result.get("layers", {}), active, domain),
        }
        track("TOPIC_ENGINE", proof=bool(rec["activation"]["matched_edge_ids"]),
              query_only=True, scope=f"主题:{topic_id}")
        return rec

    def list_topics(self) -> list[dict]:
        from .topics import list_topics
        return list_topics()
