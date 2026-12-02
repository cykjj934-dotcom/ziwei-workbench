"""统一规则执行引擎：把棋谱/双象/理则/太极/法象统一为 RuleResult。

规则对象字段（任务书第六阶段）：
  id / name / school / scope（本命|大限|流年|流月|流日）/ inputs / conditions / breaks /
  evidence / proof（证明路径）/ requires（缺什么数据）/ status（fired|not_met|blocked）

纪律：
- 只有 conditions 全 ok 才 fired；任一 hard 条件不满足即 not_met；
- requires 非空且无法取数 → blocked（不是 not_met，不能混）；
- proof 保留每一步来源（宫/干/化/星/落宫），供审计与前端展开。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import constants as C
from .chart import Chart
from .feixing import FlyingGraph
from . import xiang

# 规则 → 测试映射（可追溯性：每条规则至少一个测试文件/用例）
RULE_TESTS = {
    "QIPU": "tests/test_feixing.py::test_patterns_hit_shape",
    "DUAL": "tests/test_xiang.py::test_dual_pairs",
    "TRIPLE": "tests/test_xiang.py::test_triple",
    "FAXIANG": "tests/test_xiang.py::test_faxiang",
    "PRINCIPLE": "tests/test_feixing.py::test_principles",
    "TAIJI": "tests/test_xiang.py::test_taiji",
}


@dataclass
class Condition:
    desc: str
    ok: bool | None            # None = 数据不足

    def to_dict(self) -> dict:
        return {"desc": self.desc, "ok": self.ok}


@dataclass
class RuleResult:
    id: str
    name: str
    school: str
    scope: str
    status: str                       # fired / not_met / blocked
    conditions: list[Condition] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    proof: list[dict] = field(default_factory=list)
    requires: list[str] = field(default_factory=list)
    level: str = ""                   # 强度上限（本命/大限/流年/流月/流日）

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "school": self.school, "scope": self.scope,
                "status": self.status, "level": self.level,
                "conditions": [c.to_dict() for c in self.conditions],
                "evidence": self.evidence, "proof": self.proof,
                "requires": self.requires,
                "tests": RULE_TESTS.get(self.id.split("-")[0], "")}


def _from_pattern(p: dict, scope: str) -> RuleResult:
    conds = [Condition(c["desc"], c["ok"]) for c in p["conditions"]]
    requires = list(p.get("requires", []))
    if requires:
        status = "blocked"
    elif p["hit"]:
        status = "fired"
    else:
        status = "not_met"
    return RuleResult(id=f"QIPU-{p['id']}", name=p["name"], school="qipu", scope=scope,
                      status=status, conditions=conds, evidence=p["evidence"],
                      requires=requires, proof=p.get("proof", []), level="大限")


class RuleEngine:
    def __init__(self, chart: Chart, graph: FlyingGraph):
        self.chart = chart
        self.graph = graph

    def run(self, scope: str = "大限", decadal_branch: str | None = None,
            include_xiang: bool = True) -> list[RuleResult]:
        results: list[RuleResult] = []
        # 1. 棋谱十二式
        for p in self.graph.patterns(decadal_branch):
            results.append(_from_pattern(p, scope))
        # 2. 理则三/五/七/八（本命层）
        pr = self.graph.principle_checks(decadal_branch)
        by_rule: dict[str, list[dict]] = {}
        for r in pr:
            by_rule.setdefault(r["rule"], []).append(r)
        for rid, label in (("理则三/五", "忌冲本命命宫"), ("理则四", "大限同名宫冲本命"),
                           ("理则七", "交易象逢伏象"), ("理则八", "交易象逢自化象")):
            items = by_rule.get(rid, [])
            results.append(RuleResult(
                id=f"PRINCIPLE-{rid}", name=label, school="xu", scope="本命" if rid != "理则四" else "大限",
                status="fired" if items else "not_met",
                conditions=[Condition(f"{label}（{rid}）", bool(items))],
                evidence=[x["desc"] for x in items][:20],
                proof=[{"layer": x.get("level", "本命"), "hua": x.get("hua", "忌"),
                        "star": x.get("star", "—"), "to": x.get("target", ""),
                        "source": x.get("source", ""), "rule": rid,
                        "job": x.get("job", "")} for x in items][:20],
                level="本命" if rid != "理则四" else "大限"))
        if include_xiang:
            duals = xiang.dual_pairs(self.chart, self.graph)
            results.append(RuleResult(
                id="DUAL-双象六组", name="同宫双象成局", school="xu", scope="本命",
                status="fired" if duals else "not_met",
                conditions=[Condition("同宫≥2象且来源不同", bool(duals))],
                evidence=[f"{d['palace_name']}：" + "；".join(
                    f"{p['hua'][0]}{p['hua'][1]}({p['scenario']},{p['族属']})" for p in d["pairs"][:3])
                    for d in duals][:12],
                level="本命"))
            triples = xiang.triple_palaces(self.chart, self.graph)
            results.append(RuleResult(
                id="TRIPLE-三象缘起", name="三象以上汇入同宫", school="xu", scope="本命",
                status="fired" if triples else "not_met",
                conditions=[Condition("同宫≥3象", bool(triples))],
                evidence=[f"{t['palace_name']}：{''.join(t['huas'])}（{t['count']}象）" for t in triples][:12],
                level="本命"))
            fx = xiang.faxiang_guizong(self.chart, self.graph)
            results.append(RuleResult(
                id="FAXIANG-法象归宗", name="自化归还同类生年四化", school="cai", scope="本命",
                status="fired" if any(f["guizong"] for f in fx) else "not_met",
                conditions=[Condition("存在自化/视同自化且同类生年在盘", any(f["guizong"] for f in fx))],
                evidence=[f"{f['from_name']}{f['kind']}{f['hua']}{f['star']}→归{f['guizong_name']}"
                          for f in fx if f["guizong"]][:12],
                level="本命"))
        return results

    def summary(self, scope: str = "大限", decadal_branch: str | None = None) -> dict:
        from .runtime_coverage import track
        track("T076", fired=True, proof=True, scope=scope)
        rs = self.run(scope, decadal_branch)
        fired = [r for r in rs if r.status == "fired"]
        blocked = [r for r in rs if r.status == "blocked"]
        return {"scope": scope, "rules": [r.to_dict() for r in rs],
                "fired": [r.name for r in fired], "blocked": [r.name for r in blocked],
                "count": {"total": len(rs), "fired": len(fired), "blocked": len(blocked)}}

    # ---------- 太极 ----------
    def taiji(self, layer_soul: str) -> dict:
        return {"overlap": xiang.taiji_overlap(self.chart, layer_soul),
                "liuqin_example": xiang.liuqin_convert(self.chart, self.chart.branch_by_name("夫妻"),
                                                       self.chart.branch_by_name("官禄"))}

    def principle_one(self) -> list[dict]:
        return xiang.principle_one(self.graph)
