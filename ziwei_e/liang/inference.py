"""梁派飞星穷尽式确定性符号推理引擎（Section 5 & Section 7）。

包含：
1. 四化有向多重图、Tarjan 强连通分量（SCC）与基本环检测；
2. 穷尽式吉化链求解器（生年禄/命禄/自化禄/宫干禄必转忌、同星追禄、同星追权/禄权交拱、
   体用权逢外禄无效例外、交友插脚棋逢敌手、禄照、精确三停止条件）；
3. 穷尽式凶化不动点与连通管回溯求解器（一度/二度/三度再度转忌、异星追忌、同宫相迫、
   两头见忌、坐忌逢对宫忌出累加、单向直接忌出非两头例外、迁移/父母外显不终止、
   本宫自化忌出终止与冲力削减、用不离体三原则过滤、重叠路径去重与13忌上限）；
4. 混合四化与结构求解（禄忌合参、同星禄忌成双禄/双忌、异星同宫禄忌并存、同星/异星权忌、
   化科载体闸门与科忌纠缠、四组三方阴阳坐照冲与吉化入库/不入库、一六共宗、立太极转宫）；
5. 分层拓扑（Stratified）声明式规则 DSL 求值、显式冲突检测、内容寻址证据 ID 与后向证明校验。
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
from typing import Any, Iterable

from .. import constants as C
from ..chart import Chart
from ..feixing import FlyingGraph
from ..palace_graph import (
    EXPRESSION_PALACES,
    FOUR_TRINE_GROUPS,
    LIANG_GONGZONG_PAIRS,
    PalaceGraph,
    STORAGE_PALACES,
    TRINE_GROUP_META,
    YANG_TRINE_PALACES,
    YIN_TRINE_PALACES,
    canonical_palace_name,
    resolve_derived_target,
    trine_group_of,
)
from .calibration import (
    HORSE_STARS,
    LONGEVITY_STARS,
    WINDFALL_STARS,
    compute_structural_calibration,
    resolve_twin_borrowed_palace,
)
from .dsl import CONCLUSION_STATES, RuleSpec, load_rules
from .provenance import LIANG_HUA_QUALITIES, LIANG_PALACE_DOMAINS, lookup_624_symbol, source_by_id

PERSONALITY_PALACES = frozenset({"命宫", "疾厄", "福德"})
INNER_TRINE_PALACES = frozenset(FOUR_TRINE_GROUPS["命三方"] + FOUR_TRINE_GROUPS["田宅三方"])
OUTER_TRINE_PALACES = frozenset(FOUR_TRINE_GROUPS["福德三方"] + FOUR_TRINE_GROUPS["交友三方"])

AXIS_NAME_BY_PAIR: dict[frozenset[str], str] = {
    frozenset({"命宫", "迁移"}): "命迁线",
    frozenset({"兄弟", "仆役"}): "兄友线",
    frozenset({"夫妻", "官禄"}): "夫事线",
    frozenset({"子女", "田宅"}): "子田线",
    frozenset({"财帛", "福德"}): "福财线",
    frozenset({"疾厄", "父母"}): "父疾线",
}

# 《独门心法10》七大格局标准体、用、追禄搭桥宫位 + 主题扩展映射
LIANG_TOPIC_SPECS: dict[str, dict[str, Any]] = {
    "family": {
        "topic_id": "family",
        "name": "家庭与家道",
        "liang_title": "论家道格局",
        "bodies": ("田宅",),
        "uses": ("命宫", "福德", "迁移"),
        "bridges": ("疾厄", "夫妻", "兄弟", "父母"),
        "source_id": "SRC-2A-LIANG-11",
        "source_section": "独门心法10 · 一、论家道格局",
        "convention": False,
    },
    "wealth": {
        "topic_id": "wealth",
        "name": "财务与资产",
        "liang_title": "论后天努力的财产格局",
        "bodies": ("田宅",),
        "uses": ("命宫", "福德", "迁移"),
        "lu_extra_uses": ("财帛", "官禄", "仆役"),
        "bridges": ("疾厄", "夫妻", "兄弟", "父母", "财帛", "官禄", "仆役"),
        "source_id": "SRC-2A-LIANG-11",
        "source_section": "独门心法10 · 二、论后天努力的财产格局",
        "convention": False,
    },
    "career": {
        "topic_id": "career",
        "name": "事业与职场",
        "liang_title": "论事业成就格局",
        "bodies": ("兄弟",),
        "uses": ("命宫", "福德", "迁移"),
        "bridges": ("父母", "仆役", "子女", "田宅", "疾厄", "财帛", "官禄", "夫妻", "兄弟"),
        "source_id": "SRC-2A-LIANG-11",
        "source_section": "独门心法10 · 三、论事业成就格局",
        "convention": False,
    },
    "education": {
        "topic_id": "education",
        "name": "学业与功名",
        "liang_title": "论读书学历的格局",
        "bodies": ("父母",),
        "uses": ("命宫", "福德", "迁移"),
        "bridges": ("疾厄", "仆役", "官禄", "田宅"),
        "source_id": "SRC-2A-LIANG-11",
        "source_section": "独门心法10 · 五、论读书学历的格局",
        "convention": False,
    },
    "health": {
        "topic_id": "health",
        "name": "疾厄与健康",
        "liang_title": "论健康的格局",
        "bodies": ("疾厄",),
        "uses": ("命宫", "兄弟", "福德", "迁移", "子女"),
        "bridges": ("田宅", "父母"),
        "source_id": "SRC-2A-LIANG-11",
        "source_section": "独门心法10 · 四、论健康的格局",
        "convention": False,
    },
    "longevity": {
        "topic_id": "longevity",
        "name": "福德与寿元",
        "liang_title": "论寿元格局",
        "bodies": ("福德",),
        "uses": ("命宫", "迁移", "子女", "疾厄", "兄弟", "田宅"),
        "bridges": ("父母", "夫妻"),
        "source_id": "SRC-2A-LIANG-11",
        "source_section": "独门心法10 · 六、论寿元格局",
        "convention": False,
    },
    "talent": {
        "topic_id": "talent",
        "name": "根器与才华",
        "liang_title": "论根器才华之格局",
        "bodies": ("福德", "迁移", "子女"),
        "uses": ("命宫", "疾厄"),
        "bridges": ("官禄", "财帛", "父母"),
        "source_id": "SRC-2A-LIANG-11",
        "source_section": "独门心法10 · 七、论根器才华之格局",
        "convention": False,
    },
    "marriage": {
        "topic_id": "marriage",
        "name": "感情与婚姻",
        "liang_title": "婚姻对待与相处选宫（P66/独门心法09）",
        "bodies": ("夫妻",),
        "uses": ("命宫", "福德", "迁移", "田宅", "仆役"),
        "bridges": ("父母", "财帛", "疾厄", "官禄"),
        "source_id": "SRC-2A-H191051",
        "source_section": "文集P66 · 三、结婚/离婚/婚姻相处 & 独门心法09",
        "convention": False,
    },
    "interpersonal": {
        "topic_id": "interpersonal",
        "name": "人际与合作",
        "liang_title": "人际交往与际遇选宫（P67/斗数一得2）",
        "bodies": ("仆役", "迁移"),
        "uses": ("命宫", "福德", "兄弟", "子女"),
        "bridges": ("父母", "财帛", "官禄", "田宅"),
        "source_id": "SRC-2A-H191051",
        "source_section": "文集P67 · 七、机会与际遇 & 交友三方",
        "convention": False,
    },
    "environment": {
        "topic_id": "environment",
        "name": "居住与迁徙环境",
        "liang_title": "置产与离乡出外选宫（P66）",
        "bodies": ("田宅", "迁移"),
        "uses": ("命宫", "财帛", "兄弟", "疾厄", "福德"),
        "bridges": ("父母", "子女", "官禄"),
        "source_id": "SRC-2A-H191051",
        "source_section": "文集P66 · 一、置产 & 二、离乡别处",
        "convention": False,
    },
}

# 文集 P66/P67/P70/P93/P107 逐题必要相关宫位完备选宫指引（共 23 项）
QUESTION_SELECTION_GUIDES: dict[str, dict[str, Any]] = {
    "置产": {"palaces": ["田宅", "命宫", "财帛", "兄弟", "疾厄", "父母"], "option_groups": [["财帛", "兄弟"]], "source_id": "SRC-2A-H191051", "section": "P66 一、置产", "required_conjunction": False},
    "离乡别处": {"palaces": ["田宅", "迁移"], "option_groups": [], "source_id": "SRC-2A-H191051", "section": "P66 二、离乡别处", "required_conjunction": False},
    "在外奔波": {"palaces": ["疾厄", "迁移"], "option_groups": [], "source_id": "SRC-2A-H191051", "section": "P66 二、在外奔波", "required_conjunction": False},
    "结婚": {"palaces": ["命宫", "仆役", "夫妻", "田宅", "父母", "福德"], "option_groups": [], "source_id": "SRC-2A-H191051", "section": "P66 三、结婚", "required_conjunction": False},
    "离婚": {"palaces": ["命宫", "夫妻", "田宅", "福德", "财帛", "疾厄"], "option_groups": [], "source_id": "SRC-2A-H191051", "section": "P66 三、离婚（不含交友）", "required_conjunction": False},
    "婚姻相处": {"palaces": ["命宫", "夫妻", "田宅", "福德", "财帛", "仆役", "疾厄"], "option_groups": [], "source_id": "SRC-2A-H191051", "section": "P66 三、婚姻相处", "required_conjunction": False},
    "病痛体质": {"palaces": ["命宫", "疾厄", "福德", "迁移", "兄弟"], "option_groups": [], "source_id": "SRC-2A-H191051", "section": "P67 四甲、病痛", "required_conjunction": False},
    "灾劫厉报": {"palaces": ["命宫", "福德", "迁移", "子女"], "option_groups": [], "source_id": "SRC-2A-H191051", "section": "P67 四乙、灾劫厉报", "required_conjunction": False},
    "官非文书": {"palaces": ["命宫", "父母", "官禄", "迁移", "疾厄"], "option_groups": [], "source_id": "SRC-2A-H191051", "section": "P67 五、官非", "required_conjunction": False},
    "穷通格局": {"palaces": ["命宫", "田宅", "兄弟", "疾厄", "福德", "夫妻", "迁移"], "option_groups": [], "source_id": "SRC-2A-H191051", "section": "P67 六、穷通（命+田宅三方+福德三方）", "required_conjunction": False},
    "机会际遇": {"palaces": ["命宫", "官禄", "福德", "迁移"], "option_groups": [], "source_id": "SRC-2A-H191051", "section": "P67 七、机会与际遇", "required_conjunction": False},
    "福份厚薄": {"palaces": ["命宫", "田宅", "福德", "迁移", "子女"], "option_groups": [], "source_id": "SRC-2A-H191051", "section": "P67 八、福", "required_conjunction": False},
    "寿元长短": {"palaces": ["命宫", "福德", "迁移", "子女"], "option_groups": [], "source_id": "SRC-2A-H191051", "section": "P67 九、寿", "required_conjunction": False},
    "早夭险劫": {"palaces": ["命宫", "福德", "迁移", "夫妻"], "option_groups": [], "source_id": "SRC-2A-H191051", "section": "P67 十、夭（少小限寄夫妻）", "required_conjunction": False},
    "考试科甲": {"palaces": ["命宫", "父母", "仆役", "福德", "迁移", "官禄"], "option_groups": [], "source_id": "SRC-2A-H206818", "section": "P93 十一、考试", "required_conjunction": False},
    "竞选公职": {"palaces": ["命宫", "仆役", "迁移", "父母", "兄弟"], "option_groups": [], "source_id": "SRC-2A-H206818", "section": "P93 十二、竞选", "required_conjunction": False},
    "赌博投机": {"palaces": ["福德", "夫妻", "迁移", "命宫", "财帛", "官禄"], "primary": ["福德", "夫妻", "迁移"], "secondary": ["命宫", "财帛", "官禄"], "option_groups": [], "source_id": "SRC-2A-H206818", "section": "P93 十三、赌（福德三方为主、命三方为辅）", "required_conjunction": False},
    "家族宗亲": {"palaces": ["命宫", "田宅", "疾厄", "福德"], "option_groups": [], "source_id": "SRC-2A-H206818", "section": "P93 十四、论家族", "required_conjunction": False},
    "亲戚姻亲": {"palaces": ["命宫", "子女", "父母", "福德"], "option_groups": [], "source_id": "SRC-2A-H206818", "section": "P93 十五、论亲戚", "required_conjunction": False},
    "修行五术": {"palaces": ["命宫", "疾厄", "福德", "迁移"], "option_groups": [], "source_id": "SRC-2A-H206818", "section": "P93 十六、论修行", "required_conjunction": False},
    "社会地位": {"palaces": ["命宫", "财帛", "官禄", "兄弟", "迁移"], "option_groups": [], "source_id": "SRC-2A-H206818", "section": "P93 十七、论社会地位", "required_conjunction": False},
    "职场升迁": {"palaces": ["命宫", "兄弟", "迁移", "父母", "官禄"], "option_groups": [], "source_id": "SRC-2A-H206818", "section": "P93 十八、论升迁", "required_conjunction": False},
    "官运贵格": {"palaces": ["兄弟", "迁移", "父母"], "primary": ["兄弟", "迁移"], "secondary": ["父母"], "option_groups": [], "source_id": "SRC-2A-H203818", "section": "P70 答问：如何看贵", "required_conjunction": False},
    "现金周转": {"palaces": ["财帛", "兄弟", "田宅"], "option_groups": [], "source_id": "SRC-2A-LIANG-08", "section": "P107 金钱状况与过手财", "required_conjunction": False},
}


def canonical_evidence_id(kind: str, payload_key: str) -> str:
    digest = hashlib.sha256(f"{kind}:{payload_key}".encode("utf-8")).hexdigest()[:16]
    return f"ev:{digest}"


def canonical_conclusion_id(rule_id: str, scope_key: str) -> str:
    digest = hashlib.sha256(f"{rule_id}:{scope_key}".encode("utf-8")).hexdigest()[:16]
    return f"conc:{digest}"


@dataclass(frozen=True, slots=True)
class CanonicalEdge:
    edge_id: str
    evidence_id: str
    source_id: str
    origin_kind: str        # birth / palace
    layer: str              # natal / decadal / annual / monthly
    source_branch: str      # 'birth' 或地支
    source_palace: str
    stem: str
    hua: str
    star: str
    target_branch: str | None
    target_palace: str | None
    is_self: bool
    is_opposite_out: bool
    is_social_out: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "edge_id": self.edge_id,
            "evidence_id": self.evidence_id,
            "source_id": self.source_id,
            "origin_kind": self.origin_kind,
            "layer": self.layer,
            "source_branch": self.source_branch,
            "source_palace": self.source_palace,
            "stem": self.stem,
            "hua": self.hua,
            "star": self.star,
            "target_branch": self.target_branch,
            "target_palace": self.target_palace,
            "is_self": self.is_self,
            "is_opposite_out": self.is_opposite_out,
            "is_social_out": self.is_social_out,
        }


@dataclass(slots=True)
class Conclusion:
    conclusion_id: str
    rule_id: str
    rule_title: str
    school_id: str
    rule_version: str
    state: str                          # SUPPORTED / REFUTED / CONFLICT / UNKNOWN / NOT_APPLICABLE
    epistemic_tier: str                 # chart_fact / school_rule / conditional_or_disputed / empirical_status
    polarity: str                       # supporting / opposing / conditional / structural / unsupported
    topic_scope: str
    temporal_scope: str
    text: str
    evidence_ids: list[str]
    supporting_facts: list[dict[str, Any]]
    opposing_facts: list[dict[str, Any]] = field(default_factory=list)
    exceptions_triggered: list[str] = field(default_factory=list)
    rejected_branches: list[dict[str, Any]] = field(default_factory=list)
    source_id: str = ""
    source_location: str = ""

    def __post_init__(self):
        if self.state not in CONCLUSION_STATES:
            raise ValueError(f"非法结论状态: {self.state!r}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "conclusion_id": self.conclusion_id,
            "rule_id": self.rule_id,
            "rule_title": self.rule_title,
            "school_id": self.school_id,
            "rule_version": self.rule_version,
            "state": self.state,
            "epistemic_tier": self.epistemic_tier,
            "polarity": self.polarity,
            "topic_scope": self.topic_scope,
            "temporal_scope": self.temporal_scope,
            "text": self.text,
            "evidence_ids": self.evidence_ids,
            "supporting_facts": self.supporting_facts,
            "opposing_facts": self.opposing_facts,
            "exceptions_triggered": self.exceptions_triggered,
            "rejected_branches": self.rejected_branches,
            "source_id": self.source_id,
            "source_location": self.source_location,
        }


def tarjan_scc(adjacency: dict[str, list[str]]) -> list[list[str]]:
    """Tarjan 强连通分量算法（O(V+E)，用于飞化有向图环路与连通分量精确分析）。"""
    index = 0
    stack: list[str] = []
    on_stack: set[str] = set()
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    sccs: list[list[str]] = []

    def strongconnect(v: str) -> None:
        nonlocal index
        indices[v] = index
        lowlink[v] = index
        index += 1
        stack.append(v)
        on_stack.add(v)
        for w in adjacency.get(v, ()):
            if w not in indices:
                strongconnect(w)
                lowlink[v] = min(lowlink[v], lowlink[w])
            elif w in on_stack:
                lowlink[v] = min(lowlink[v], indices[w])
        if lowlink[v] == indices[v]:
            comp: list[str] = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                comp.append(w)
                if w == v:
                    break
            sccs.append(comp)

    for node in adjacency:
        if node not in indices:
            strongconnect(node)
    return sccs


class LiangInferenceEngine:
    """梁派飞星穷尽式确定性推理引擎（零大模型依赖、零任意数值权重）。"""

    def __init__(self, chart: Chart, *, step_budget: int | None = None):
        self.chart = chart
        self.step_budget = step_budget
        # 梁派正统十干表恒为 tongxing（甲廉破武阳…庚阳武阴同…壬梁紫左武）
        effective_school = "tongxing" if chart.school in ("tongxing", "liang") else chart.school
        self.fg = FlyingGraph(chart, school=effective_school)
        self.pgraph = PalaceGraph.from_chart(chart)
        self.name_of = self.pgraph.branch_to_palace
        self.branch_of = self.pgraph.palace_to_branch
        self.star_branch = {s.name: b for b, p in chart.palaces.items() for s in p.stars}

        # 构建规范化有向边索引与内容寻址证据池
        self.evidence_store: dict[str, dict[str, Any]] = {}
        self.birth_edges: dict[str, CanonicalEdge] = {}
        self.palace_edges: dict[tuple[str, str], CanonicalEdge] = {}
        self.all_edges: list[CanonicalEdge] = []
        self._build_canonical_edges()

    def _register_evidence(self, ev_id: str, payload: dict[str, Any]) -> str:
        self.evidence_store.setdefault(ev_id, {"evidence_id": ev_id, **payload})
        return ev_id

    def _chart_fingerprint(self) -> str:
        pal_sig = "|".join(
            f"{b}:{self.chart.palaces[b].stem}:{','.join(self.chart.palaces[b].major())}"
            for b in C.BRANCHES
        )
        return (
            f"{self.chart.year_ganzhi}:{self.chart.birth.gender}:{self.chart.soul}:"
            f"{self.chart.body}:{self.chart.school}:{self.chart.direction}:{pal_sig}"
        )

    def _build_canonical_edges(self) -> None:
        ystem = self.chart.birth.year_stem
        for hua in C.HUA:
            star = self.chart.sihua.get(hua, "")
            tgt = self.star_branch.get(star)
            tname = self.name_of.get(tgt) if tgt else None
            sid = f"BY-{hua}"
            ev_id = canonical_evidence_id("edge", f"natal:birth:{ystem}:{hua}:{star}:{tgt}")
            edge = CanonicalEdge(
                edge_id=f"flight/birth/{hua}",
                evidence_id=ev_id,
                source_id=sid,
                origin_kind="birth",
                layer="natal",
                source_branch="birth",
                source_palace="生年",
                stem=ystem,
                hua=hua,
                star=star,
                target_branch=tgt,
                target_palace=tname,
                is_self=False,
                is_opposite_out=False,
                is_social_out=(tname in EXPRESSION_PALACES) if tname else False,
            )
            self.birth_edges[hua] = edge
            self.all_edges.append(edge)
            self._register_evidence(ev_id, {"kind": "birth_transformation", **edge.to_dict()})

        for b in C.BRANCHES:
            pname = self.name_of[b]
            for hua in C.HUA:
                hop = self.fg.flight(b, hua)
                tname = self.name_of.get(hop.target) if hop.target else None
                sid = f"SELF-{b}-{hua}" if hop.is_self else f"G-{b}-{hua}"
                ev_id = canonical_evidence_id("edge", f"natal:{b}:{hop.stem}:{hua}:{hop.star}:{hop.target}")
                edge = CanonicalEdge(
                    edge_id=f"flight/{b}/{hua}",
                    evidence_id=ev_id,
                    source_id=sid,
                    origin_kind="palace",
                    layer="natal",
                    source_branch=b,
                    source_palace=pname,
                    stem=hop.stem,
                    hua=hua,
                    star=hop.star,
                    target_branch=hop.target,
                    target_palace=tname,
                    is_self=hop.is_self,
                    is_opposite_out=hop.is_vis_self,
                    is_social_out=(not hop.is_self and tname in EXPRESSION_PALACES) if tname else False,
                )
                self.palace_edges[(b, hua)] = edge
                self.all_edges.append(edge)
                self._register_evidence(ev_id, {"kind": "palace_transformation", **edge.to_dict()})

    # ------------------------------------------------------------------
    # 1. 图结构与强连通分量分析（SCC & Cycles）
    # ------------------------------------------------------------------
    def analyze_graph_topology(self) -> dict[str, Any]:
        ji_adj: dict[str, list[str]] = {b: [] for b in C.BRANCHES}
        for b in C.BRANCHES:
            e = self.palace_edges[(b, "忌")]
            if e.target_branch and not e.is_self:
                ji_adj[b].append(e.target_branch)
        sccs = tarjan_scc(ji_adj)
        nontrivial_cycles = [
            {
                "branches": comp,
                "palaces": [self.name_of[b] for b in comp],
                "size": len(comp),
            }
            for comp in sccs
            if len(comp) >= 2
        ]
        self_loops = [
            {"branch": b, "palace": self.name_of[b], "hua": h, "star": self.palace_edges[(b, h)].star}
            for b in C.BRANCHES
            for h in C.HUA
            if self.palace_edges[(b, h)].is_self
        ]
        return {
            "ji_sccs": sccs,
            "ji_cycles": nontrivial_cycles,
            "self_transformations": self_loops,
            "self_lu_ji_palace_count": len({
                b for b in C.BRANCHES
                if self.palace_edges[(b, "禄")].is_self or self.palace_edges[(b, "忌")].is_self
            }),
        }

    # ------------------------------------------------------------------
    # 2. 穷尽式吉化串连求解器（LR-011 .. LR-024）
    # ------------------------------------------------------------------
    def solve_lu_chain(
        self,
        origin: str = "birth",
        *,
        allowed_palaces: set[str] | None = None,
        ti_yong_palaces: set[str] | None = None,
    ) -> dict[str, Any]:
        """从任一起点（'birth' / 'ming' / 'palace:<宫名或支>'）穷尽推导梁派吉化禄权串连。"""
        if origin == "birth":
            e0 = self.birth_edges["禄"]
            start_rule = "LR-011"
        elif origin == "ming":
            e0 = self.palace_edges[(self.chart.soul, "禄")]
            start_rule = "LR-012"
        elif origin.startswith("palace:"):
            tok = origin.split(":", 1)[1]
            b = tok if tok in self.name_of else self.branch_of[canonical_palace_name(tok)]
            e0 = self.palace_edges[(b, "禄")]
            start_rule = "LR-013" if e0.is_self else "LR-014"
        else:
            raise ValueError(f"未知禄链起点: {origin!r}")

        steps: list[dict[str, Any]] = [{
            "step": 1,
            "role": "origin_lu",
            "rule_id": start_rule,
            "edge": e0.to_dict(),
        }]
        evidence_ids = [e0.evidence_id]
        lu_sources = {e0.source_id}
        quan_sources: set[str] = set()
        invalidated_quans: list[dict[str, Any]] = []
        rival_quans: list[dict[str, Any]] = []
        zhao_records: list[dict[str, Any]] = []
        social_outs: list[dict[str, Any]] = []

        if e0.target_branch is None:
            return {
                "chain_id": f"lu_chain/{origin}",
                "origin": origin,
                "steps": steps,
                "lu_count": 0,
                "quan_count": 0,
                "lu_sources": [],
                "quan_sources": [],
                "zhao_records": [],
                "invalidated_quans": [],
                "rival_quans": [],
                "social_outs": [],
                "termination": "MISSING_STAR_IN_CHART",
                "completeness": "COMPLETE",
                "evidence_ids": evidence_ids,
            }

        # 检查首落点是否已有同星追禄与同星权交拱（如 P116 三禄聚命宫、248001 贪狼禄权同入财帛）
        self._collect_same_star_lu(
            e0.target_branch, e0.star, lu_sources, steps, evidence_ids, allowed_palaces=allowed_palaces
        )
        self._collect_same_star_quan(
            e0.target_branch, e0.star, lu_sources, quan_sources,
            steps, evidence_ids, invalidated_quans, rival_quans,
            allowed_palaces=allowed_palaces, ti_yong_palaces=ti_yong_palaces,
        )

        cur = e0.target_branch
        visited = {cur}
        turns = 0
        completeness = "COMPLETE"
        resumable_cursor = None

        while True:
            if self.step_budget is not None and turns >= self.step_budget:
                termination = "STEP_BUDGET_REACHED"
                completeness = "INCOMPLETE"
                resumable_cursor = {"branch": cur, "visited": sorted(visited), "lu_sources": sorted(lu_sources)}
                break

            je = self.palace_edges[(cur, "忌")]
            turns += 1
            steps.append({
                "step": len(steps) + 1,
                "role": "zhuan_ji_transport",
                "rule_id": "LR-014",
                "edge": je.to_dict(),
                "note": "禄转忌：延伸禄力之运输工具，不计凶忌",
            })
            evidence_ids.append(je.evidence_id)

            if je.target_branch is None:
                termination = "MISSING_STAR_IN_CHART"
                break

            q = je.target_branch
            q_name = self.name_of[q]
            zhao_b = C.opposite(q)
            zhao_records.append({
                "from_turn_target": q_name,
                "zhao_branch": zhao_b,
                "zhao_palace": self.name_of[zhao_b],
                "star": je.star,
                "rule_id": "LR-019",
            })
            if q_name in EXPRESSION_PALACES and not je.is_self:
                social_outs.append({
                    "palace": q_name,
                    "star": je.star,
                    "rule_id": "LR-008",
                    "note": "禄转忌入表象宫（出而不藏，不终止串连）",
                })

            # 同星曜追禄检查（LR-015）：必须与刚落地的转忌星 je.star 同星曜！
            carrier_star = je.star
            chased_here = self._collect_same_star_lu(
                q, carrier_star, lu_sources, steps, evidence_ids, allowed_palaces=allowed_palaces
            )
            if chased_here:
                self._collect_same_star_quan(
                    q, carrier_star, lu_sources, quan_sources,
                    steps, evidence_ids, invalidated_quans, rival_quans,
                    allowed_palaces=allowed_palaces, ti_yong_palaces=ti_yong_palaces,
                )

            # 停止条件 c（LR-024）：逢本宫自化忌出时，若当宫已追禄成链，先收取同星追自化忌星之禄（P131 疾厄癸贪狼自化忌逢福德戊贪狼禄），随即停止续转
            self_ji_edge = self.palace_edges[(q, "忌")]
            if self_ji_edge.is_self:
                if chased_here and self_ji_edge.star != carrier_star:
                    extra_chased = self._collect_same_star_lu(
                        q, self_ji_edge.star, lu_sources, steps, evidence_ids, allowed_palaces=allowed_palaces
                    )
                    if extra_chased:
                        self._collect_same_star_quan(
                            q, self_ji_edge.star, lu_sources, quan_sources,
                            steps, evidence_ids, invalidated_quans, rival_quans,
                            allowed_palaces=allowed_palaces, ti_yong_palaces=ti_yong_palaces,
                        )
                steps.append({
                    "step": len(steps) + 1,
                    "role": "self_ji_out_stop",
                    "rule_id": "LR-024",
                    "edge": self_ji_edge.to_dict(),
                    "note": "逢本宫自化忌出：完成当宫追禄后必须停止",
                })
                evidence_ids.append(self_ji_edge.evidence_id)
                termination = "SELF_JI_OUT"
                break

            # 停止条件 a（LR-024）：不能追禄时必须停止
            if not chased_here:
                termination = "NO_SAME_STAR_LU"
                break

            # 停止条件 b（LR-024）：重复访问闭环停止
            if q in visited:
                termination = "CYCLE_REPEAT"
                break

            visited.add(q)
            cur = q

        lu_src_sorted = sorted(lu_sources)
        quan_src_sorted = sorted(quan_sources)
        origin_cn = self._origin_label_cn(origin)
        term_cn = self._termination_label_cn(termination)
        human_path = self._format_lu_steps_human(steps, termination)
        out = {
            "chain_id": f"lu_chain/{origin}",
            "origin": origin,
            "origin_cn": origin_cn,
            "steps": steps,
            "lu_count": len(lu_sources),
            "quan_count": len(quan_sources),
            "lu_sources": lu_src_sorted,
            "quan_sources": quan_src_sorted,
            "lu_sources_cn": [self._source_id_label_cn(s) for s in lu_src_sorted],
            "quan_sources_cn": [self._source_id_label_cn(s) for s in quan_src_sorted],
            "zhao_records": zhao_records,
            "invalidated_quans": invalidated_quans,
            "rival_quans": rival_quans,
            "social_outs": social_outs,
            "termination": termination,
            "termination_cn": term_cn,
            "human_path": human_path,
            "completeness": completeness,
            "evidence_ids": list(dict.fromkeys(evidence_ids)),
        }
        if resumable_cursor:
            out["resumable_cursor"] = resumable_cursor
        return out

    def _origin_label_cn(self, origin: str) -> str:
        if origin == "birth":
            return "生年化禄起点"
        if origin == "ming":
            return "命宫化禄起点"
        if origin.startswith("palace:"):
            p = origin.split(":", 1)[1].replace("仆役", "交友")
            return f"{p}化禄起点"
        return origin

    @staticmethod
    def _termination_label_cn(term: str) -> str:
        return {
            "SELF_JI_OUT": "逢本宫自化忌出截断终止",
            "NO_SAME_STAR_LU": "转忌落宫无同星追禄自然收束",
            "CYCLE_REPEAT": "遇已访宫位闭环收敛",
            "NO_QUALIFIED_SECOND_TURN": "无新忌汇入不再二度转忌",
            "MISSING_STAR_IN_CHART": "盘面缺星终止",
            "STEP_BUDGET_REACHED": "达步数上限",
        }.get(term, term)

    def _source_id_label_cn(self, sid: str) -> str:
        if sid.startswith("BY-"):
            h = sid.split("-", 1)[1]
            e = self.birth_edges[h]
            tp = (e.target_palace or "").replace("仆役", "交友")
            return f"生年{e.star}{h}(→{tp})"
        if sid.startswith("G-") or sid.startswith("SELF-"):
            parts = sid.split("-")
            b_tok, h = parts[1], parts[2]
            e = self.palace_edges[(b_tok, h)]
            sp = (self.name_of.get(b_tok, b_tok)).replace("仆役", "交友")
            tp = (e.target_palace or "").replace("仆役", "交友")
            return f"{sp}{e.stem}{e.star}{h}(→{tp})"
        return sid

    def _format_lu_steps_human(self, steps: list[dict[str, Any]], termination: str) -> str:
        nodes: list[str] = []
        cur_target = None
        cur_star = ""
        cur_lus: list[str] = []
        cur_quans: list[str] = []
        pending_turn = ""

        def flush_node() -> None:
            nonlocal cur_lus, cur_quans, pending_turn
            if cur_target and (cur_lus or cur_quans):
                p_lbl = f"{self.name_of.get(cur_target, cur_target).replace('仆役', '交友')}({self.chart.palaces[cur_target].stem}{cur_target})·{cur_star}"
                body = " + ".join(cur_lus)
                if cur_quans:
                    body += " ⊕ " + " + ".join(cur_quans)
                prefix = f" ──({pending_turn})──▶ " if (pending_turn and nodes) else ""
                nodes.append(f"{prefix}第{len(nodes) + 1}站【{p_lbl}】[{body}]")
                pending_turn = ""
            cur_lus = []
            cur_quans = []

        for st in steps:
            role = st.get("role", "")
            ed = st.get("edge", {})
            tb = ed.get("target_branch")
            sp = (ed.get("source_palace") or "生年").replace("仆役", "交友")
            lbl = f"生年{ed.get('star','')}{ed.get('hua','')}" if ed.get("origin_kind") == "birth" else f"{sp}({ed.get('stem','')}{ed.get('star','')}{ed.get('hua','')})"
            if role in ("origin_lu", "chase_lu_birth", "chase_lu_self", "chase_lu_palace"):
                if cur_target != tb:
                    flush_node()
                    cur_target = tb
                    cur_star = ed.get("star", "")
                cur_lus.append(lbl)
            elif role == "arch_quan":
                cur_quans.append(lbl)
            elif role == "zhuan_ji_transport":
                flush_node()
                if not ed.get("is_self"):
                    tp = (ed.get("target_palace") or "").replace("仆役", "交友")
                    pending_turn = f"{ed.get('stem','')}干{ed.get('star','')}转忌入{tp}"
        flush_node()
        tail = self._termination_label_cn(termination)
        if pending_turn and termination == "NO_SAME_STAR_LU":
            return "".join(nodes) + f" ──({pending_turn})──▶ {tail}"
        return ("".join(nodes) + f" ──▶ {tail}") if nodes else tail

    def _collect_same_star_lu(
        self,
        target_branch: str,
        star: str,
        lu_sources: set[str],
        steps: list[dict[str, Any]],
        evidence_ids: list[str],
        *,
        allowed_palaces: set[str] | None,
    ) -> list[CanonicalEdge]:
        found: list[CanonicalEdge] = []
        # 1. 生年同星禄
        be = self.birth_edges["禄"]
        if be.star == star and be.target_branch == target_branch and be.source_id not in lu_sources:
            lu_sources.add(be.source_id)
            found.append(be)
            steps.append({"step": len(steps) + 1, "role": "chase_lu_birth", "rule_id": "LR-015", "edge": be.to_dict()})
            evidence_ids.append(be.evidence_id)
        # 2. 命禄 / 本宫自化禄 / 论事相关宫与搭桥宫同星飞禄
        for b in C.BRANCHES:
            pname = self.name_of[b]
            pe = self.palace_edges[(b, "禄")]
            if pe.star != star or pe.target_branch != target_branch or pe.source_id in lu_sources:
                continue
            is_ming_or_self = (b == self.chart.soul) or pe.is_self
            if not is_ming_or_self and allowed_palaces is not None and pname not in allowed_palaces:
                continue
            lu_sources.add(pe.source_id)
            found.append(pe)
            steps.append({
                "step": len(steps) + 1,
                "role": "chase_lu_self" if pe.is_self else "chase_lu_palace",
                "rule_id": "LR-015",
                "edge": pe.to_dict(),
            })
            evidence_ids.append(pe.evidence_id)
        return found

    def _collect_same_star_quan(
        self,
        target_branch: str,
        star: str,
        lu_sources: set[str],
        quan_sources: set[str],
        steps: list[dict[str, Any]],
        evidence_ids: list[str],
        invalidated_quans: list[dict[str, Any]],
        rival_quans: list[dict[str, Any]],
        *,
        allowed_palaces: set[str] | None,
        ti_yong_palaces: set[str] | None,
    ) -> None:
        # 检查是否有体用宫内禄源支持（用于 LR-017 外禄无效判定）
        has_ti_yong_lu = True
        if ti_yong_palaces is not None:
            has_ti_yong_lu = ("BY-禄" in lu_sources) or any(
                (sid.startswith("G-") or sid.startswith("SELF-"))
                and self.name_of.get(sid.split("-")[1], "") in ti_yong_palaces
                for sid in lu_sources
            )

        candidates: list[CanonicalEdge] = []
        bq = self.birth_edges["权"]
        if bq.star == star and bq.target_branch == target_branch:
            candidates.append(bq)
        for b in C.BRANCHES:
            pq = self.palace_edges[(b, "权")]
            if pq.star == star and pq.target_branch == target_branch:
                candidates.append(pq)

        for qe in candidates:
            if qe.source_id in quan_sources:
                continue
            # 交友宫同星化权插脚我宫禄权交拱 -> 棋逢敌手（LR-018）
            if qe.source_palace == "仆役" and any(
                sid == "BY-禄" or (
                    (sid.startswith("G-") or sid.startswith("SELF-"))
                    and self.name_of.get(sid.split("-")[1], "") in INNER_TRINE_PALACES
                )
                for sid in lu_sources
            ):
                rival_quans.append({
                    "palace": self.name_of[target_branch],
                    "star": star,
                    "quan_edge": qe.to_dict(),
                    "rule_id": "LR-018",
                })
                evidence_ids.append(qe.evidence_id)
                if allowed_palaces is not None and "仆役" not in allowed_palaces:
                    continue

            if allowed_palaces is not None and qe.origin_kind == "palace" and qe.source_palace not in allowed_palaces:
                continue

            # LR-017：体用宫化权逢非体用宫同星禄来会（无体用禄源） -> 此化权无效
            if (
                ti_yong_palaces is not None
                and qe.origin_kind == "palace"
                and qe.source_palace in ti_yong_palaces
                and not has_ti_yong_lu
            ):
                invalidated_quans.append({
                    "quan_source": qe.source_palace,
                    "palace": self.name_of[target_branch],
                    "star": star,
                    "rule_id": "LR-017",
                    "reason": "体用宫化权仅逢非体用宫同星化禄，依用不离体判为无效",
                })
                continue

            quan_sources.add(qe.source_id)
            steps.append({"step": len(steps) + 1, "role": "arch_quan", "rule_id": "LR-016", "edge": qe.to_dict()})
            evidence_ids.append(qe.evidence_id)

    # ------------------------------------------------------------------
    # 3. 穷尽式凶化不动点与连通管回溯求解器（LR-025 .. LR-034, LR-045）
    # ------------------------------------------------------------------
    def solve_single_ji_chain(self, origin: str = "birth", *, context_palaces: set[str] | None = None) -> dict[str, Any]:
        """单起点忌链追踪（一度/二度/三度转忌、社会位外显不终止、自化忌出终止）。"""
        if origin == "birth":
            e0 = self.birth_edges["忌"]
        elif origin == "ming":
            e0 = self.palace_edges[(self.chart.soul, "忌")]
        elif origin.startswith("palace:"):
            tok = origin.split(":", 1)[1]
            b = tok if tok in self.name_of else self.branch_of[canonical_palace_name(tok)]
            e0 = self.palace_edges[(b, "忌")]
        else:
            raise ValueError(f"未知忌链起点: {origin!r}")

        steps: list[dict[str, Any]] = [{"step": 1, "role": "origin_ji", "rule_id": "LR-025", "edge": e0.to_dict()}]
        evidence_ids = [e0.evidence_id]
        if e0.is_self:
            return {
                "chain_id": f"ji_chain/{origin}",
                "origin": origin,
                "steps": steps,
                "independent_sources": [],
                "ji_count": 0,
                "transfer_degree": 0,
                "social_outs": [],
                "termination": "SELF_JI_OUT",
                "completeness": "COMPLETE",
                "evidence_ids": evidence_ids,
            }
        if e0.target_branch is None:
            return {
                "chain_id": f"ji_chain/{origin}",
                "origin": origin,
                "steps": steps,
                "independent_sources": [e0.source_id],
                "ji_count": 1,
                "transfer_degree": 0,
                "social_outs": [],
                "termination": "MISSING_STAR_IN_CHART",
                "completeness": "COMPLETE",
                "evidence_ids": evidence_ids,
            }

        sources = {e0.source_id}
        cur = e0.target_branch
        visited = {cur}
        degree = 0
        social_outs: list[dict[str, Any]] = []
        completeness = "COMPLETE"

        while True:
            if self.step_budget is not None and degree >= self.step_budget:
                termination = "STEP_BUDGET_REACHED"
                completeness = "INCOMPLETE"
                break

            cname = self.name_of[cur]
            # 先收录当宫坐生年忌/命忌与相关宫追忌（LR-026, LR-027, Q07）
            new_anchor = False
            bji = self.birth_edges["忌"]
            if bji.target_branch == cur and bji.source_id not in sources:
                sources.add(bji.source_id)
                new_anchor = True
                steps.append({"step": len(steps) + 1, "role": "sitting_birth_ji", "rule_id": "LR-026", "edge": bji.to_dict()})
                evidence_ids.append(bji.evidence_id)

            mji = self.palace_edges[(self.chart.soul, "忌")]
            if not mji.is_self and mji.target_branch == cur and mji.source_id not in sources:
                sources.add(mji.source_id)
                new_anchor = True
                steps.append({"step": len(steps) + 1, "role": "sitting_ming_ji", "rule_id": "LR-026", "edge": mji.to_dict()})
                evidence_ids.append(mji.evidence_id)

            if context_palaces is not None:
                for b in C.BRANCHES:
                    if b == cur or self.name_of[b] not in context_palaces:
                        continue
                    pe = self.palace_edges[(b, "忌")]
                    if not pe.is_self and pe.target_branch == cur and pe.source_id not in sources:
                        sources.add(pe.source_id)
                        new_anchor = True
                        steps.append({"step": len(steps) + 1, "role": "chase_ji", "rule_id": "LR-027", "edge": pe.to_dict()})
                        evidence_ids.append(pe.evidence_id)

            if cname in EXPRESSION_PALACES:
                social_outs.append({"palace": cname, "rule_id": "LR-008", "terminal": False})

            cur_ji = self.palace_edges[(cur, "忌")]
            if cur_ji.is_self:
                steps.append({
                    "step": len(steps) + 1,
                    "role": "self_ji_out_stop",
                    "rule_id": "LR-031",
                    "edge": cur_ji.to_dict(),
                    "note": "本宫自化忌出：+0忌，追忌后终止续转，削减冲对宫之力",
                })
                evidence_ids.append(cur_ji.evidence_id)
                termination = "SELF_JI_OUT"
                break

            # LR-029：坐忌宫再化忌入对宫 -> 两头见忌，数量+1并可续行
            if cur_ji.is_opposite_out and cur_ji.target_branch:
                q = cur_ji.target_branch
                sources.add(cur_ji.source_id)
                degree += 1
                steps.append({
                    "step": len(steps) + 1,
                    "role": "opposite_ji_out_two_ends",
                    "rule_id": "LR-029",
                    "edge": cur_ji.to_dict(),
                    "note": "已坐忌宫化忌入对宫：构成两头见忌，肇因忌+1",
                })
                evidence_ids.append(cur_ji.evidence_id)
                if q in visited:
                    termination = "CYCLE_REPEAT"
                    break
                visited.add(q)
                cur = q
                continue

            # R01 / LR-025 & LR-026：首段必转（degree == 0），二段以上须有新汇入锚点 new_anchor
            if degree > 0 and not new_anchor:
                termination = "NO_QUALIFIED_SECOND_TURN"
                break

            q = cur_ji.target_branch
            if q is None:
                termination = "MISSING_STAR_IN_CHART"
                break
            if q in visited:
                termination = "CYCLE_REPEAT"
                break

            degree += 1
            steps.append({
                "step": len(steps) + 1,
                "role": "initial_zhuan_ji" if degree == 1 else f"degree_{degree}_zhuan_ji",
                "rule_id": "LR-025" if degree == 1 else "LR-026",
                "edge": cur_ji.to_dict(),
                "note": "转忌运输工具，不多计一忌",
            })
            evidence_ids.append(cur_ji.evidence_id)
            visited.add(q)
            cur = q

        return {
            "chain_id": f"ji_chain/{origin}",
            "origin": origin,
            "origin_cn": self._origin_label_cn(origin).replace("化禄", "化忌"),
            "steps": steps,
            "independent_sources": sorted(sources),
            "ji_count": len(sources),
            "transfer_degree": degree,
            "social_outs": social_outs,
            "termination": termination,
            "termination_cn": self._termination_label_cn(termination),
            "completeness": completeness,
            "evidence_ids": list(dict.fromkeys(evidence_ids)),
        }

    def solve_topic_ji_fixed_point(self, bodies: Iterable[str], uses: Iterable[str]) -> dict[str, Any]:
        """半朴素不动点 + 单干单角色路径重叠消解 + 连通管回溯凶化结构求解器（精确复现《忌的串连》全部6式图例）。

        严格数学规则（hot_234680 技巧 #3, #6, #7, #8, #9, #10）：
        1. 全盘共 13 个天干（生年干 + 12 宫干），每一肇因天干最多贡献 1 忌（严禁同一宫干既作 +1 肇因根又作 +0 转忌桥重复计忌，即「路径重叠，不可多算 1 忌」）。
        2. 活跃源集合 A = {命宫} ∪ 体宫 ∪ 用宫（本宫自化忌出 +0，仅记出口）。
           对于 A 中非自化、非对宫忌出的宫位 P，其宫干飞忌边 e_P: P->Q 具互斥双角色（XOR）：
           - 角色 R（+1 肇因化忌）：在落宫 Q 注入独立肇因源 G-P-忌，P->Q 不兼作传递上游来忌的转忌桥；
           - 角色 T（+0 转忌运输，仅当 P 已承接其他直接根落点 direct_roots[P] != ∅ 时合法）：P->Q 作为上游来忌的必经转忌延长线（+0忌），不重复计入 G-P-忌。
        3. 宫位 P 若已承接非自身单向发出的忌流（streams[P] - {G-P-忌} != ∅）且 P 自身宫干化忌落对宫 opp(P)，
           则触发「坐忌逢化忌入对宫之两头见忌」（LR-029），G-P-忌 计为独立肇因源（+1忌）并耦合对宫线；
           若 P 未坐任何来忌而单向直接忌出对宫，依技巧 #8-9 不构成两头见忌。
        4. 对宫两端 P 与 opp(P) 均承接忌流且并集独立源 >= 2 时，构成「两头见忌」互冲耦合，共享并集忌流。
        5. 按技巧 #3「取串连结构中所产生忌的数量最大化」确定性选出最优单干单角色分配，并依「用不离体」三原则过滤。
        """
        import itertools

        body_names = tuple(dict.fromkeys(canonical_palace_name(x) for x in bodies))
        use_names = tuple(dict.fromkeys(canonical_palace_name(x) for x in uses if canonical_palace_name(x) not in body_names))
        body_branches = {self.branch_of[n] for n in body_names}
        use_branches = {self.branch_of[n] for n in use_names}
        ming_b = self.chart.soul

        active_palace_branches = sorted({ming_b} | body_branches | use_branches, key=C.branch_idx)
        detached_self_ji: list[dict[str, Any]] = []
        xor_candidates: list[str] = []
        for b in active_palace_branches:
            pe = self.palace_edges[(b, "忌")]
            if pe.is_self:
                detached_self_ji.append({"palace": self.name_of[b], "branch": b, "star": pe.star, "edge_id": pe.edge_id})
            elif pe.target_branch and not pe.is_opposite_out:
                xor_candidates.append(b)

        ti_source_ids = {f"G-{b}-忌" for b in body_branches}
        yong_source_ids = {"BY-忌", f"G-{ming_b}-忌"} | {f"G-{b}-忌" for b in use_branches}
        body_opposites = {C.opposite(b) for b in body_branches}

        def evaluate_assignment(role_t_set: set[str]) -> tuple[tuple[int, int, int, int, int], dict[str, Any]] | None:
            direct_roots: dict[str, set[str]] = {b: set() for b in C.BRANCHES}
            streams: dict[str, set[str]] = {b: set() for b in C.BRANCHES}
            root_origin_edges: dict[str, CanonicalEdge] = {}

            bji = self.birth_edges["忌"]
            if bji.target_branch:
                direct_roots[bji.target_branch].add(bji.source_id)
                streams[bji.target_branch].add(bji.source_id)
                root_origin_edges[bji.source_id] = bji

            for b in active_palace_branches:
                pe = self.palace_edges[(b, "忌")]
                if pe.is_self or not pe.target_branch or b in role_t_set:
                    continue
                direct_roots[pe.target_branch].add(pe.source_id)
                streams[pe.target_branch].add(pe.source_id)
                root_origin_edges[pe.source_id] = pe

            # 角色 T 合法性充要条件：该宫必须确实承接了至少一个直接肇因根
            for b in role_t_set:
                if not direct_roots[b]:
                    return None

            fired_transports: set[tuple[str, str, str]] = set()
            opposite_ji_out_sources: dict[str, CanonicalEdge] = {}
            active_axes: set[frozenset[str]] = set()

            iterations = 0
            changed = True
            while changed:
                changed = False
                iterations += 1

                for i in range(6):
                    b1, b2 = C.BRANCHES[i], C.BRANCHES[i + 6]
                    if streams[b1] and streams[b2]:
                        union = streams[b1] | streams[b2]
                        if len(union) >= 2:
                            active_axes.add(frozenset({b1, b2}))
                            if union != streams[b1] or union != streams[b2]:
                                streams[b1] = set(union)
                                streams[b2] = set(union)
                                changed = True

                for b in C.BRANCHES:
                    if not streams[b]:
                        continue
                    pe = self.palace_edges[(b, "忌")]
                    if pe.is_self or pe.target_branch is None:
                        continue
                    q = pe.target_branch
                    if pe.is_opposite_out:
                        if streams[b] - {pe.source_id}:
                            new_set = streams[q] | streams[b] | {pe.source_id}
                            opposite_ji_out_sources[pe.source_id] = pe
                            fired_transports.add((b, q, "opposite_ji_out"))
                            active_axes.add(frozenset({b, q}))
                            if new_set != streams[q] or (streams[b] | {pe.source_id}) != streams[b]:
                                streams[q] = new_set
                                streams[b] = streams[b] | {pe.source_id}
                                changed = True
                    elif (b not in active_palace_branches and direct_roots[b]) or (b in role_t_set and direct_roots[b]):
                        fired_transports.add((b, q, "zhuan_ji"))
                        new_set = streams[q] | streams[b]
                        if new_set != streams[q]:
                            streams[q] = new_set
                            changed = True

            landed_vertices = [b for b in C.BRANCHES if streams[b]]
            undirected: dict[str, set[str]] = {b: set() for b in landed_vertices}
            for u, v, _kind in fired_transports:
                if u in undirected and v in undirected:
                    undirected[u].add(v)
                    undirected[v].add(u)
            for pair in active_axes:
                u, v = tuple(pair)
                if u in undirected and v in undirected:
                    undirected[u].add(v)
                    undirected[v].add(u)

            visited_comp: set[str] = set()
            valid_structures: list[dict[str, Any]] = []
            rejected_components: list[dict[str, Any]] = []

            for start_v in landed_vertices:
                if start_v in visited_comp:
                    continue
                comp_branches: list[str] = []
                queue = [start_v]
                visited_comp.add(start_v)
                while queue:
                    curr = queue.pop(0)
                    comp_branches.append(curr)
                    for nxt in sorted(undirected[curr], key=C.branch_idx):
                        if nxt not in visited_comp:
                            visited_comp.add(nxt)
                            queue.append(nxt)

                comp_set = set(comp_branches)
                comp_sources: set[str] = set()
                for b in comp_branches:
                    comp_sources |= direct_roots[b]
                for u, _v, kind in fired_transports:
                    if kind == "opposite_ji_out" and u in comp_set:
                        comp_sources.add(self.palace_edges[(u, "忌")].source_id)

                comp_palaces = [self.name_of[b] for b in comp_branches]
                modes: list[str] = []
                if (comp_set & body_branches) and (comp_sources & yong_source_ids):
                    modes.append("凶化用归于体")
                if comp_set & body_opposites:
                    non_birth_yong = comp_sources & (yong_source_ids - {"BY-忌"})
                    if non_birth_yong:
                        modes.append("用冲破体")
                        for bb in body_branches:
                            if C.opposite(bb) in comp_set and self.palace_edges[(bb, "忌")].is_self:
                                modes.append("冲体逢体自化忌出")
                    elif "BY-忌" in comp_sources:
                        modes.append("生年忌冲体")
                if (comp_sources & ti_source_ids) and (comp_sources & yong_source_ids):
                    if "体用合一" not in modes:
                        modes.append("体用合一")

                comp_axes = [
                    AXIS_NAME_BY_PAIR[frozenset({self.name_of[a], self.name_of[b]})]
                    for pair in active_axes
                    for a, b in [tuple(pair)]
                    if a in comp_set and b in comp_set
                ]
                same_palace_hits = [
                    {
                        "palace": self.name_of[b],
                        "branch": b,
                        "direct_sources": sorted(direct_roots[b]),
                        "stream_count": len(streams[b]),
                    }
                    for b in comp_branches
                    if len(direct_roots[b]) >= 2 or (len(streams[b]) >= 2 and b in comp_set)
                ]
                self_ji_dampeners = [
                    {"palace": self.name_of[b], "star": self.palace_edges[(b, "忌")].star}
                    for b in comp_branches
                    if self.palace_edges[(b, "忌")].is_self
                ]
                all_ev_ids = []
                for sid in sorted(comp_sources):
                    edge = root_origin_edges.get(sid) or opposite_ji_out_sources.get(sid)
                    if edge:
                        all_ev_ids.append(edge.evidence_id)
                for u, v, _kind in sorted(fired_transports):
                    if u in comp_set and v in comp_set:
                        all_ev_ids.append(self.palace_edges[(u, "忌")].evidence_id)

                entry = {
                    "palaces": comp_palaces,
                    "branches": comp_branches,
                    "independent_sources": sorted(comp_sources),
                    "ji_count": len(comp_sources),
                    "yong_bu_li_ti_modes": modes,
                    "two_ends_axes": sorted(set(comp_axes)),
                    "same_palace_convergences": same_palace_hits,
                    "self_ji_out_dampeners": self_ji_dampeners,
                    "transports": [
                        {
                            "from": self.name_of[u],
                            "to": self.name_of[v],
                            "star": self.palace_edges[(u, "忌")].star,
                            "kind": kind,
                        }
                        for u, v, kind in sorted(fired_transports)
                        if u in comp_set and v in comp_set
                    ],
                    "evidence_ids": list(dict.fromkeys(all_ev_ids)),
                }
                if modes:
                    valid_structures.append(entry)
                else:
                    entry["rejection_reason"] = "用离体：未归入体宫、未冲体宫、亦未与体宫化忌交会，按【用不离体】排除不计"
                    rejected_components.append(entry)

            valid_structures.sort(key=lambda x: (-x["ji_count"], x["palaces"]))
            max_ji = max((s["ji_count"] for s in valid_structures), default=0)
            multi_sum = sum(s["ji_count"] for s in valid_structures if s["ji_count"] >= 2)
            singleton_cnt = sum(1 for s in valid_structures if s["ji_count"] == 1)
            rank = (max_ji, multi_sum, -len(rejected_components), -singleton_cnt, len(role_t_set))
            payload = {
                "bodies": list(body_names),
                "uses": list(use_names),
                "fixed_point_iterations": iterations,
                "overlapped_transport_palaces": [self.name_of[b] for b in sorted(role_t_set, key=C.branch_idx)],
                "max_ji_count": max_ji,
                "structures": valid_structures,
                "rejected_detached_components": rejected_components,
                "self_ji_only_origins": detached_self_ji,
                "completeness": "COMPLETE",
            }
            return rank, payload

        best_rank: tuple[int, int, int, int, int] | None = None
        best_payload: dict[str, Any] | None = None
        for r in range(len(xor_candidates) + 1):
            for comb in itertools.combinations(xor_candidates, r):
                res = evaluate_assignment(set(comb))
                if res is None:
                    continue
                rk, pl = res
                if best_rank is None or rk > best_rank:
                    best_rank = rk
                    best_payload = pl

        assert best_payload is not None
        assert best_payload["max_ji_count"] <= 13, "违反全盘13肇因忌上限不变量"
        return best_payload

    # ------------------------------------------------------------------
    # 4. 混合四化、四组三方、共宗六位与载体结构（LR-020..023, LR-035..052）
    # ------------------------------------------------------------------
    def analyze_mixed_and_trines(self) -> dict[str, Any]:
        # 按落宫归集生年四化与十二宫飞化
        by_target: dict[str, list[CanonicalEdge]] = {b: [] for b in C.BRANCHES}
        for e in self.all_edges:
            if e.target_branch:
                by_target[e.target_branch].append(e)

        same_star_lu_ji: list[dict[str, Any]] = []
        diff_star_lu_ji: list[dict[str, Any]] = []
        same_star_quan_ji: list[dict[str, Any]] = []
        diff_star_quan_ji: list[dict[str, Any]] = []
        lu_ke_pairs: list[dict[str, Any]] = []
        quan_ke_pairs: list[dict[str, Any]] = []
        ke_gates: list[dict[str, Any]] = []

        for b in C.BRANCHES:
            pname = self.name_of[b]
            incoming = by_target[b]
            lus = [e for e in incoming if e.hua == "禄"]
            quans = [e for e in incoming if e.hua == "权"]
            kes = [e for e in incoming if e.hua == "科"]
            jis = [e for e in incoming if e.hua == "忌"]

            # 禄忌交会（同星 vs 异星）
            for lu_e in lus:
                for ji_e in jis:
                    if lu_e.source_id == ji_e.source_id:
                        continue
                    if lu_e.star == ji_e.star:
                        lu_inner = lu_e.origin_kind == "birth" or (lu_e.source_palace in INNER_TRINE_PALACES)
                        ji_inner = ji_e.origin_kind != "birth" and (ji_e.source_palace in INNER_TRINE_PALACES)
                        if pname in PERSONALITY_PALACES and lu_e.source_palace in PERSONALITY_PALACES and ji_e.source_palace in PERSONALITY_PALACES and not lu_e.is_self:
                            verdict = "repetition_or_phase"
                            rule_id = "LR-038"
                        elif lu_e.origin_kind == "birth" and ji_e.source_branch == self.chart.soul:
                            verdict = "repetition_or_phase"
                            rule_id = "LR-038"
                        elif lu_e.is_self and pname in INNER_TRINE_PALACES:
                            verdict = "double_ji"
                            rule_id = "LR-037"
                        elif (not lu_inner or lu_e.origin_kind == "birth") and ji_inner and not ji_e.is_self:
                            verdict = "double_lu"
                            rule_id = "LR-036"
                        elif lu_inner and not ji_inner:
                            verdict = "double_ji"
                            rule_id = "LR-037"
                        else:
                            verdict = "double_lu" if ji_inner else "double_ji"
                            rule_id = "LR-036" if verdict == "double_lu" else "LR-037"
                        same_star_lu_ji.append({
                            "palace": pname,
                            "branch": b,
                            "star": lu_e.star,
                            "lu_source": lu_e.source_palace,
                            "ji_source": ji_e.source_palace,
                            "verdict": verdict,
                            "rule_id": rule_id,
                            "evidence_ids": [lu_e.evidence_id, ji_e.evidence_id],
                        })
                    else:
                        diff_star_lu_ji.append({
                            "palace": pname,
                            "branch": b,
                            "lu_star": lu_e.star,
                            "ji_star": ji_e.star,
                            "lu_source": lu_e.source_palace,
                            "ji_source": ji_e.source_palace,
                            "rule_id": "LR-039",
                            "evidence_ids": [lu_e.evidence_id, ji_e.evidence_id],
                        })

            # 权忌（同星 vs 异星）
            for q_e in quans:
                for ji_e in jis:
                    if q_e.source_id == ji_e.source_id:
                        continue
                    if q_e.star == ji_e.star:
                        same_star_quan_ji.append({
                            "palace": pname,
                            "star": q_e.star,
                            "quan_source": q_e.source_palace,
                            "ji_source": ji_e.source_palace,
                            "rule_id": "LR-040",
                            "evidence_ids": [q_e.evidence_id, ji_e.evidence_id],
                        })
                    else:
                        diff_star_quan_ji.append({
                            "palace": pname,
                            "quan_star": q_e.star,
                            "ji_star": ji_e.star,
                            "quan_source": q_e.source_palace,
                            "ji_source": ji_e.source_palace,
                            "rule_id": "LR-041",
                            "evidence_ids": [q_e.evidence_id, ji_e.evidence_id],
                        })

            if lus and kes:
                lu_ke_pairs.append({
                    "palace": pname,
                    "lu_stars": sorted({e.star for e in lus}),
                    "ke_stars": sorted({e.star for e in kes}),
                    "rule_id": "LR-020",
                    "evidence_ids": [lus[0].evidence_id, kes[0].evidence_id],
                })
            if quans and kes:
                quan_ke_pairs.append({
                    "palace": pname,
                    "quan_stars": sorted({e.star for e in quans}),
                    "ke_stars": sorted({e.star for e in kes}),
                    "rule_id": "LR-021",
                    "evidence_ids": [quans[0].evidence_id, kes[0].evidence_id],
                })
            for k_e in kes:
                carriers = [e for e in (*lus, *jis) if e.source_id != k_e.source_id]
                ke_gates.append({
                    "palace": pname,
                    "ke_star": k_e.star,
                    "ke_source": k_e.source_palace,
                    "carrier_count": len(carriers),
                    "has_ji_entanglement": bool(jis),
                    "status": "CARRIER_PRESENT_DOWNSTREAM_UNKNOWN" if carriers else "NO_CARRIER_CANNOT_TRANSFER",
                    "rule_id": "LR-042",
                    "evidence_ids": [k_e.evidence_id, *[c.evidence_id for c in carriers[:2]]],
                })

        # 四组三方坐照与入库/不入库（重点评估生年四化与命宫四化）
        core_edges = [*self.birth_edges.values(), *(self.palace_edges[(self.chart.soul, h)] for h in C.HUA)]
        four_trine_audit: dict[str, dict[str, Any]] = {}
        storage_records: list[dict[str, Any]] = []
        for grp, members in FOUR_TRINE_GROUPS.items():
            opp_grp = TRINE_GROUP_META[grp]["opposite_group"]
            opp_members = FOUR_TRINE_GROUPS[opp_grp]
            sitting_ausp = [e.to_dict() for e in core_edges if e.hua in ("禄", "权", "科") and e.target_palace in members]
            shining_ausp = [e.to_dict() for e in core_edges if e.hua in ("禄", "权", "科") and e.target_palace in opp_members]
            sitting_ji = [e.to_dict() for e in core_edges if e.hua == "忌" and e.target_palace in members and not e.is_self]
            opposing_ji = [e.to_dict() for e in core_edges if e.hua == "忌" and e.target_palace in opp_members and not e.is_self]
            four_trine_audit[grp] = {
                "group": grp,
                "palaces": list(members),
                "meta": TRINE_GROUP_META[grp],
                "sitting_auspicious": sitting_ausp,
                "shining_auspicious": shining_ausp,
                "sitting_ji": sitting_ji,
                "opposing_ji": opposing_ji,
            }

        for e in core_edges:
            if e.hua not in ("禄", "权") or not e.target_branch or not e.target_palace:
                continue
            if e.target_palace in STORAGE_PALACES:
                storage_records.append({
                    "classification": "吉化入库",
                    "edge": e.to_dict(),
                    "note": f"{e.source_palace}{e.hua}（{e.star}）坐收藏宫{e.target_palace}，得实利守成",
                    "evidence_id": e.evidence_id,
                })
            elif e.target_palace in FOUR_TRINE_GROUPS["交友三方"]:
                turn_e = self.palace_edges[(e.target_branch, "忌")]
                rescued_to_inner = bool(turn_e.target_palace and turn_e.target_palace in INNER_TRINE_PALACES)
                storage_records.append({
                    "classification": "交友三方转忌归我宫" if rescued_to_inner else "吉化不入库（过手虚花财）",
                    "edge": e.to_dict(),
                    "turn_ji_target": turn_e.target_palace,
                    "rescued_to_inner": rescued_to_inner,
                    "evidence_id": e.evidence_id,
                })

        return {
            "same_star_lu_ji": same_star_lu_ji,
            "diff_star_lu_ji": diff_star_lu_ji,
            "same_star_quan_ji": same_star_quan_ji,
            "diff_star_quan_ji": diff_star_quan_ji,
            "lu_ke_pairs": lu_ke_pairs,
            "quan_ke_pairs": quan_ke_pairs,
            "ke_gates": ke_gates,
            "four_trine_audit": four_trine_audit,
            "storage_records": storage_records,
        }

    # ------------------------------------------------------------------
    # 5. 主题体用完整推演（吉链 + 凶链不动点 + 禄忌合参 + 冲突报告）
    # ------------------------------------------------------------------
    def evaluate_topic(self, topic_id: str) -> dict[str, Any]:
        if topic_id not in LIANG_TOPIC_SPECS:
            raise ValueError(f"未知主题编号: {topic_id!r}，可选 {sorted(LIANG_TOPIC_SPECS)}")
        spec = LIANG_TOPIC_SPECS[topic_id]
        bodies = tuple(spec["bodies"])
        uses = tuple(spec["uses"])
        lu_uses = tuple(dict.fromkeys(uses + tuple(spec.get("lu_extra_uses", ()))))
        bridges = tuple(spec["bridges"])
        ti_yong_set = set(bodies) | set(lu_uses)
        allowed_lu = ti_yong_set | set(bridges)

        # 吉化链：同时计算【核心体用严格口径（不含外围搭桥宫）】与【含搭桥助力宽口径】（响应《斗数一得4》相关性区分）
        lu_origins = ["birth", *(f"palace:{p}" for p in dict.fromkeys((*bodies, *lu_uses)))]
        strict_lu_chains = [
            self.solve_lu_chain(orig, allowed_palaces=ti_yong_set, ti_yong_palaces=ti_yong_set)
            for orig in lu_origins
        ]
        lu_chains = [
            self.solve_lu_chain(orig, allowed_palaces=allowed_lu, ti_yong_palaces=ti_yong_set)
            for orig in lu_origins
        ]

        # 吉化用不离体判定（LR-044）
        body_branches = {self.branch_of[p] for p in bodies}
        auspicious_hits: list[dict[str, Any]] = []
        for p in lu_uses:
            ub = self.branch_of[p]
            for h in ("禄", "权"):
                pe = self.palace_edges[(ub, h)]
                if pe.target_branch in body_branches:
                    auspicious_hits.append({
                        "submode": "用归于体（直飞）",
                        "use_palace": p,
                        "hua": h,
                        "star": pe.star,
                        "body_palace": pe.target_palace,
                        "evidence_ids": [pe.evidence_id],
                    })
            lc = self.solve_lu_chain(f"palace:{p}", allowed_palaces=allowed_lu, ti_yong_palaces=ti_yong_set)
            for st in lc["steps"][1:]:
                if st["role"] == "zhuan_ji_transport" and st["edge"]["target_branch"] in body_branches:
                    auspicious_hits.append({
                        "submode": "用归于体（禄转忌入体）",
                        "use_palace": p,
                        "hua": "禄转忌",
                        "star": st["edge"]["star"],
                        "body_palace": st["edge"]["target_palace"],
                        "evidence_ids": lc["evidence_ids"],
                    })
                    break

        for bp in bodies:
            bb = self.branch_of[bp]
            for up in lu_uses:
                ub = self.branch_of[up]
                for h in ("禄", "权", "科"):
                    eb, eu = self.palace_edges[(bb, h)], self.palace_edges[(ub, h)]
                    if eb.target_branch and eb.target_branch == eu.target_branch and eb.target_branch not in body_branches:
                        auspicious_hits.append({
                            "submode": "体用合一（吉化同落）",
                            "body_palace": bp,
                            "use_palace": up,
                            "hua": h,
                            "meet_palace": eb.target_palace,
                            "evidence_ids": [eb.evidence_id, eu.evidence_id],
                        })
                for hb, hu in (("禄", "权"), ("权", "禄")):
                    eb, eu = self.palace_edges[(bb, hb)], self.palace_edges[(ub, hu)]
                    if (
                        eb.target_branch
                        and eb.target_branch == eu.target_branch
                        and eb.target_branch not in body_branches
                        and eb.star == eu.star
                    ):
                        auspicious_hits.append({
                            "submode": "体用合一（同星禄权交拱）",
                            "body_palace": bp,
                            "use_palace": up,
                            "hua": f"{hb}+{hu}",
                            "star": eb.star,
                            "meet_palace": eb.target_palace,
                            "evidence_ids": [eb.evidence_id, eu.evidence_id],
                        })

        # 吉凶异质或异星异化交会候选（hot_283148 分吉链/凶链单章定义体用合一，吉凶混杂不自动合链 -> UNKNOWN）
        mixed_candidates: list[dict[str, Any]] = []
        for bp in bodies:
            bb = self.branch_of[bp]
            for up in uses:
                ub = self.branch_of[up]
                for hb in C.HUA:
                    for hu in C.HUA:
                        if hb == hu:
                            continue
                        eb, eu = self.palace_edges[(bb, hb)], self.palace_edges[(ub, hu)]
                        if eb.target_branch and eb.target_branch == eu.target_branch and eb.target_branch not in body_branches:
                            if {hb, hu} == {"禄", "权"} and eb.star == eu.star:
                                continue
                            mixed_candidates.append({
                                "body_palace": bp,
                                "use_palace": up,
                                "body_hua": hb,
                                "use_hua": hu,
                                "meet_palace": eb.target_palace,
                                "status": "UNKNOWN",
                                "evidence_ids": [eb.evidence_id, eu.evidence_id],
                            })

        # 凶化不动点与连通管回溯（LR-045）
        ji_fp = self.solve_topic_ji_fixed_point(bodies, uses)
        max_lu = max((c["lu_count"] for c in lu_chains), default=0)
        strict_max_lu = max((c["lu_count"] for c in strict_lu_chains), default=0)
        max_ji = ji_fp["max_ji_count"]

        def _fmt_src(sid: str) -> str:
            if sid.startswith("BY-"):
                e_b = self.birth_edges[sid.split("-")[1]]
                return f"生年{e_b.star}{sid.split('-')[1]}(→{(e_b.target_palace or '').replace('仆役', '交友')})"
            if sid.startswith("G-"):
                b_tok = sid.split("-")[1]
                e = self.palace_edges[(b_tok, "忌")]
                sp = self.name_of[b_tok].replace("仆役", "交友")
                tp = (e.target_palace or "").replace("仆役", "交友")
                return f"{sp}({e.stem}{e.star}忌→{tp})"
            return sid

        valid_ji_detail = ""
        if ji_fp["structures"]:
            s0 = ji_fp["structures"][0]
            srcs_cn = " + ".join(_fmt_src(sid) for sid in s0["independent_sources"])
            modes_cn = "·".join(s0.get("yong_bu_li_ti_modes") or ())
            mode_tag = f"[{modes_cn}] " if modes_cn else ""
            damp_cn = (
                f"（逢{s0['self_ji_out_dampeners'][0]['palace']}{s0['self_ji_out_dampeners'][0]['star']}自化忌出消散缓冲）"
                if s0.get("self_ji_out_dampeners")
                else ""
            )
            pals_cn = "·".join(p.replace("仆役", "交友") for p in s0["palaces"])
            valid_ji_detail = f"〔{mode_tag}有效忌源：{srcs_cn} → 聚【{pals_cn}】{damp_cn}〕"

        # 统计虽飞入体宫但因发射源非本主题法定用宫而未纳入串联的外宫飞忌 + 因【用离体】剔除的独立支线，确保100%可核验溯源
        ti_yong_ji_scope = set(bodies) | set(uses)
        non_use_in_body: list[str] = []
        for bp in bodies:
            bb = self.branch_of[bp]
            for s_b in C.BRANCHES:
                sp = self.name_of[s_b]
                if sp in ti_yong_ji_scope or s_b == bb:
                    continue
                ej = self.palace_edges[(s_b, "忌")]
                if ej.target_branch == bb:
                    non_use_in_body.append(f"{sp.replace('仆役','交友')}({ej.stem}{ej.star}忌→{bp}：非本主题用宫不计)")
        detached_notes: list[str] = []
        for dc in ji_fp.get("rejected_detached_components", ()):
            d_srcs = "+".join(_fmt_src(sid) for sid in dc.get("independent_sources", ()))
            d_pals = "·".join(p.replace("仆役", "交友") for p in dc.get("palaces", ()))
            if d_srcs:
                detached_notes.append(f"{d_srcs}[落{d_pals}：用离体剔除]")
        rejected_ji_detail = "；".join(non_use_in_body + detached_notes)
        ji_fp["valid_ji_detail"] = valid_ji_detail
        ji_fp["rejected_ji_detail"] = rejected_ji_detail

        # 显式冲突判定与铁口直断合成（双口径禄数 + 明确体用有效忌源）
        has_pos = bool(auspicious_hits) or max_lu >= 2
        has_neg = max_ji >= 2 or bool(ji_fp["structures"])
        top_ji_pals = "、".join(p.replace("仆役", "交友") for p in ji_fp["structures"][0]["palaces"]) if ji_fp["structures"] else "无重忌汇聚"
        lu_dual_str = (
            f"核心体用有效 {strict_max_lu} 禄（含外缘搭桥宽口径 {max_lu} 禄）"
            if strict_max_lu != max_lu
            else f"核心体用有效串连 {strict_max_lu} 禄"
        )
        bridge_suffix = f"（借外缘搭桥可扩至{max_lu}禄）" if max_lu > strict_max_lu and max_lu >= 3 else ""

        # 格局品级直断：严格以【核心体用有效禄数 strict_max_lu】定主品级，杜绝外宫搭桥虚高冒充四禄上格！
        if max_ji >= 4 and strict_max_lu >= 4:
            grade = "大起大落·危中得救格（体用四禄厚福救应四忌）"
        elif max_ji >= 4 and strict_max_lu == 3:
            grade = f"大起大落·危中得救格（体用三禄抗四忌{bridge_suffix}）"
        elif strict_max_lu >= 4 and max_ji <= 2:
            grade = "上格·四禄昌盛成格"
        elif strict_max_lu >= 4 and max_ji == 3:
            grade = "上中格·禄厚忌磨格（体用四禄大旺而三忌耗散，重在守成锁库）"
        elif strict_max_lu == 3 and max_ji <= 2:
            grade = f"中上格·三禄阜盛格{bridge_suffix}"
        elif strict_max_lu == 3 and max_ji == 3:
            grade = f"上中偏稳·禄厚忌磨格（核心体用三禄抗三忌{bridge_suffix}，重在锁库守成）"
        elif max_ji >= 4:
            grade = f"四忌大败破格（核心体用{strict_max_lu}禄{bridge_suffix}，急需晚发或禄科救应）"
        elif max_ji == 3:
            grade = f"三忌为破损格（核心体用{strict_max_lu}禄{bridge_suffix}，须防波折损耗）"
        elif max_ji == 2 and strict_max_lu >= 2:
            grade = f"中平偏上·体用二禄逢二忌格{bridge_suffix}"
        elif max_ji == 2:
            grade = f"双忌为病（小有劳心阻滞{bridge_suffix}）"
        elif strict_max_lu >= 2:
            grade = f"中上稳健·体用双禄顺遂格{bridge_suffix}"
        else:
            grade = f"中和守成格（视大限流年引动定高下{bridge_suffix}）"

        if has_pos and has_neg:
            state = "CONFLICT"
            if strict_max_lu >= 3 and max_ji >= 3:
                verdict_tail = "来财/成事爆发力强，唯库位或对待轴见忌耗散，铁律「进账即锁库、遇冲勿硬顶」。"
            elif strict_max_lu > max_ji or (strict_max_lu == max_ji and max_lu >= 4):
                verdict_tail = "体用吉化与外缘助力足以化解局部劳心，虽有磨合终局稳健有成。"
            elif max_ji > strict_max_lu:
                verdict_tail = "忌星拉扯重于核心体用吉化，切忌盲目冒进加杠杆，宜晚发守成避锋芒。"
            else:
                verdict_tail = "吉凶力量相当，顺运大展拳脚、逆运紧守底线。"
            rej_note = f"；另已按体用边界剔除：{rejected_ji_detail}" if rejected_ji_detail else ""
            synthesis = (
                f"【直断】吉面：{lu_dual_str}（体用相合 {len(auspicious_hits)} 处）；"
                f"凶面：体用有效聚 {max_ji} 忌{valid_ji_detail}{rej_note}——{verdict_tail}"
            )
        elif has_pos:
            state = "SUPPORTED"
            synthesis = f"【直断】用宫吉化顺归体宫、{lu_dual_str}，无双忌以上破局，顺遂稳健。"
        elif has_neg:
            state = "REFUTED"
            synthesis = f"【直断】体用连通管聚 {max_ji} 忌冲击【{top_ji_pals}】{valid_ji_detail}，宜守成防耗。"
        else:
            state = "UNKNOWN"
            synthesis = "【直断】本命静盘体用平和，吉凶由大限流年动盘引动决定。"

        return {
            "topic_id": topic_id,
            "name": spec["name"],
            "liang_title": spec["liang_title"],
            "bodies": list(bodies),
            "uses": list(uses),
            "bridges": list(bridges),
            "source_id": spec["source_id"],
            "source_section": spec["source_section"],
            "state": state,
            "pattern_grade": grade,
            "synthesis": synthesis,
            "auspicious": {
                "max_lu_chain": max_lu,
                "strict_ti_yong_max_lu": strict_max_lu,
                "yong_bu_li_ti_hits": auspicious_hits,
                "chains": lu_chains,
                "strict_chains": strict_lu_chains,
            },
            "inauspicious": ji_fp,
            "mixed_candidates_unknown": mixed_candidates,
        }

    # ------------------------------------------------------------------
    # 6. 全量规则 DSL 拓扑求值 + 后向证明校验（LR-001 .. LR-064）
    # ------------------------------------------------------------------
    def run_all(
        self,
        *,
        active_temporal: dict[str, Any] | None = None,
        selected_topics: Iterable[str] | None = None,
    ) -> dict[str, Any]:
        """在有限论域上按拓扑分层穷尽求值全部 64 条规则，绝不静默截断。"""
        rules = load_rules()
        topology = self.analyze_graph_topology()
        mixed = self.analyze_mixed_and_trines()

        # 全盘 13 起点吉链与凶链
        origins = ["birth", *(f"palace:{C.PALACE_NAMES[i]}" for i in range(12))]
        all_lu_chains = {orig: self.solve_lu_chain(orig) for orig in origins}
        all_ji_chains = {orig: self.solve_single_ji_chain(orig, context_palaces=set(C.PALACE_NAMES)) for orig in origins}

        topic_ids = tuple(selected_topics) if selected_topics is not None else tuple(LIANG_TOPIC_SPECS.keys())
        topics_out = {tid: self.evaluate_topic(tid) for tid in topic_ids}

        # 先构建全盘专论公式、能量权重校准、六亲借盘、阳宅十二方位与古籍星格对照，供 LR-065..086 与前端即取即用
        special_formulas = self.evaluate_special_liang_formulas(topics_out, mixed, all_lu_chains)
        calibration = compute_structural_calibration(
            self.chart,
            all_edges=self.all_edges,
            lu_chains=all_lu_chains,
            ji_chains=all_ji_chains,
            topics_out=topics_out,
            mixed=mixed,
            name_of=self.name_of,
            branch_of=self.branch_of,
        )

        conclusions: list[Conclusion] = []
        rule_eval_receipts: dict[str, dict[str, Any]] = {}

        # 按拓扑层序排序求值
        sorted_rules = sorted(rules, key=lambda r: (len(r.dependencies), r.rule_id))
        for spec in sorted_rules:
            conc, receipt = self._evaluate_rule_spec(
                spec, topology=topology, mixed=mixed,
                lu_chains=all_lu_chains, ji_chains=all_ji_chains,
                topics_out=topics_out, active_temporal=active_temporal,
                special_formulas=special_formulas, calibration=calibration,
            )
            conclusions.append(conc)
            rule_eval_receipts[spec.rule_id] = receipt

        # 汇总冲突项
        conflicts = [
            {
                "conclusion_id": c.conclusion_id,
                "rule_id": c.rule_id,
                "topic_scope": c.topic_scope,
                "summary": c.text,
                "supporting_count": len(c.supporting_facts),
                "opposing_count": len(c.opposing_facts),
                "evidence_ids": c.evidence_ids,
            }
            for c in conclusions
            if c.state == "CONFLICT"
        ]
        chart_fp = self._chart_fingerprint()
        for tid, tout in topics_out.items():
            if tout["state"] == "CONFLICT":
                conflicts.append({
                    "conclusion_id": canonical_conclusion_id("TOPIC-CONFLICT", f"{tid}:{chart_fp}"),
                    "rule_id": "LR-035",
                    "topic_scope": tid,
                    "summary": tout["synthesis"],
                    "supporting_count": len(tout["auspicious"]["yong_bu_li_ti_hits"]) + 1,
                    "opposing_count": len(tout["inauspicious"]["structures"]),
                    "evidence_ids": (
                        tout["inauspicious"]["structures"][0]["evidence_ids"]
                        if tout["inauspicious"]["structures"] else []
                    ),
                })

        any_incomplete = (
            any(c["completeness"] != "COMPLETE" for c in all_lu_chains.values())
            or any(c["completeness"] != "COMPLETE" for c in all_ji_chains.values())
        )

        # 构建逐宫快速索引（供 UI 点击任意宫位 0 延迟读取，附带校准权重与空宫借星）
        palace_summaries = self._build_palace_summaries(mixed, all_lu_chains, all_ji_chains)
        for b_key, psum in palace_summaries.items():
            psum["calibrated_weight"] = calibration["palace_weights"][b_key]

        referenced_ev_ids = {
            eid
            for c in conclusions
            if c.state in ("SUPPORTED", "CONFLICT")
            for eid in c.evidence_ids
        }
        structural_axiom_count = sum(1 for c in conclusions if c.state == "SUPPORTED" and c.polarity == "structural")
        chart_pattern_hit_count = sum(1 for c in conclusions if c.state == "SUPPORTED" and c.polarity != "structural")

        return {
            "engine_version": C.ENGINE_VERSION,
            "ruleset_version": C.RULESET_VERSION,
            "school_authority": "liang_flying_star",
            "completeness": "INCOMPLETE" if any_incomplete else "COMPLETE",
            "evaluated_rule_count": len(rules),
            "unique_evidence_count": len(self.evidence_store),
            "total_graph_edges": len(self.evidence_store),
            "referenced_evidence_count": len(referenced_ev_ids),
            "structural_axiom_count": structural_axiom_count,
            "chart_pattern_hit_count": chart_pattern_hit_count,
            "palace_graph": self.pgraph.to_dict(),
            "topology": topology,
            "edges": [e.to_dict() for e in self.all_edges],
            "lu_chains": all_lu_chains,
            "ji_chains": all_ji_chains,
            "mixed_and_trines": mixed,
            "topics": topics_out,
            "special_formulas": special_formulas,
            "calibration": calibration,
            "palace_summaries": palace_summaries,
            "conclusions": [c.to_dict() for c in conclusions],
            "conflicts": conflicts,
            "rule_receipts": rule_eval_receipts,
            "evidence_store": self.evidence_store,
            "question_guides": QUESTION_SELECTION_GUIDES,
        }

    def evaluate_special_liang_formulas(
        self,
        topics_out: dict[str, dict[str, Any]],
        mixed: dict[str, Any],
        lu_chains: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        """精确执行梁若瑜《独门心法11/13/14》《斗数一得6/7》《星性定义》《命理小教室》全部专论直断公式。"""
        gender = self.chart.birth.gender
        bji = self.birth_edges["忌"]
        blu = self.birth_edges["禄"]
        bquan = self.birth_edges["权"]
        mji = self.palace_edges[(self.chart.soul, "忌")]
        mlu = self.palace_edges[(self.chart.soul, "禄")]
        mquan = self.palace_edges[(self.chart.soul, "权")]

        def _stars_in_ji_structures(ji_fp: dict[str, Any]) -> set[str]:
            stars: set[str] = set()
            for st in ji_fp.get("structures", ()):
                for sid in st["independent_sources"]:
                    if sid == "BY-忌":
                        stars.add(bji.star)
                    elif sid.startswith("G-"):
                        sb = sid.split("-")[1]
                        stars.add(self.palace_edges[(sb, "忌")].star)
                for tr in st["transports"]:
                    stars.add(tr["star"])
            return stars

        # 1. 家道兴衰、双姓祖先、男丁三大遗憾与含和于庭（hot_118650 / hot_120539 禄忌合参）
        fam_fp = topics_out["family"]["inauspicious"] if "family" in topics_out else self.solve_topic_ji_fixed_point(["田宅"], ["命宫", "福德", "迁移"])
        fam_strict_lu = (
            topics_out["family"]["auspicious"]["strict_ti_yong_max_lu"]
            if "family" in topics_out
            else max(self.solve_lu_chain("birth")["lu_count"], self.solve_lu_chain("palace:田宅")["lu_count"])
        )
        fam_ji = fam_fp["max_ji_count"]
        fam_stars = _stars_in_ji_structures(fam_fp)
        fam_s0 = fam_fp["structures"][0] if fam_fp["structures"] else None
        fd_sid = f"G-{self.branch_of['福德']}-忌"
        qy_sid = f"G-{self.branch_of['迁移']}-忌"
        has_guobao = bool(
            fam_s0
            and (
                ({fd_sid, qy_sid} & set(fam_s0["independent_sources"]))
                or ({"福德", "迁移"} & set(fam_s0["palaces"]))
            )
        )
        touches_zitian = bool(fam_s0 and ({"田宅", "子女"} & set(fam_s0["palaces"])))
        fam_unrescued = fam_strict_lu < fam_ji
        family_judgments: list[dict[str, Any]] = []
        if fam_ji >= 4 and (has_guobao or touches_zitian) and fam_unrescued:
            ancestral_flag = bool(fam_stars & {"太阴", "巨门", "文昌", "文曲", "廉贞", "贪狼"})
            msg = f"果报破田宅（家道串联 {fam_ji} 忌，体用仅 {fam_strict_lu} 禄未足救应）：严重家道中落、丁财凋零，与之串联之男丁必有重大挫折。"
            if ancestral_flag:
                anc_stars = "、".join(sorted(fam_stars & {"太阴", "巨门", "文昌", "文曲", "廉贞", "贪狼"}))
                msg += f" 串入【{anc_stars}】，主易有双姓祖先或祖先牌位文书问题。"
            family_judgments.append({"code": "PO_TIANZAI_4JI", "verdict": msg, "source": "hot_118650"})
        elif fam_ji == 3 and (has_guobao or touches_zitian) and fam_unrescued and not (fam_s0 and fam_s0.get("self_ji_out_dampeners") and fam_strict_lu >= 2):
            family_judgments.append({
                "code": "SHANG_TIANZAI_3JI",
                "verdict": f"果报伤田宅（家道串联 3 忌，体用 {fam_strict_lu} 禄）：家道中落不兴、损丁损财，财务必有空虚紧张之时。",
                "source": "hot_118650",
            })
        if family_judgments and fam_s0:
            fam_pals = set(fam_s0["palaces"])
            # 依《独门心法11》(hot_118650) 原文：串联男丁之宫位为「父母、兄弟、子女、夫妻（女命指老公）」
            male_pals = ["父母", "兄弟", "子女", *(["夫妻"] if gender == "女" else [])]
            for mp in male_pals:
                mp_b = self.branch_of[mp]
                mp_ji_e = self.palace_edges[(mp_b, "忌")]
                connected_to_fam = (mp in fam_pals) or (mp_ji_e.target_palace in fam_pals)
                if not connected_to_fam:
                    continue
                mp_fp = self.solve_topic_ji_fixed_point([mp], ["命宫", "福德", "迁移"])
                mp_lu = self.solve_lu_chain(f"palace:{mp}")["lu_count"]
                if mp_fp["max_ji_count"] >= 4 and mp_lu < 3:
                    mp_label = "夫妻（女命指丈夫男丁，见hot_118650）" if mp == "夫妻" else mp
                    family_judgments.append({
                        "code": f"MALE_HEIR_REGRET_{mp}",
                        "verdict": f"男丁宫【{mp_label}】与家道凶链相连且自身串联 {mp_fp['max_ji_count']} 忌大破：此男丁必有遗憾（有出息者防早夭/突重病卧床/远方缘薄；无出息者防平庸受累/染烟酒赌毒恶习/久病卧床，或不出丁）。",
                        "source": "hot_118650",
                    })
        tz_lu = self.palace_edges[(self.branch_of["田宅"], "禄")]
        if tz_lu.target_palace in EXPRESSION_PALACES and not tz_lu.is_self:
            family_judgments.append({
                "code": "HAN_HE_YU_TING",
                "verdict": f"含和于庭：田宅化{tz_lu.star}禄入{tz_lu.target_palace}（形于表），家人常相聚首，家庭和乐展现于社会。",
                "source": "hot_118650",
            })

        # 2. 疾病轻重四级、十八星癌症/器官重症、不孕、素食与专论（hot_118520 / 18星性 / P121 / 495022）
        hlth_fp = topics_out["health"]["inauspicious"] if "health" in topics_out else self.solve_topic_ji_fixed_point(["疾厄"], ["命宫", "兄弟", "福德", "迁移", "子女"])
        long_lu = topics_out["longevity"]["auspicious"]["max_lu_chain"] if "longevity" in topics_out else self.solve_lu_chain("birth")["lu_count"]
        hlth_ji = hlth_fp["max_ji_count"]
        hlth_stars = _stars_in_ji_structures(hlth_fp)
        health_judgments: list[dict[str, Any]] = []
        if hlth_ji >= 4:
            rescue = f"（兼参寿元/生年吉链达 {long_lu} 禄，具重大手术逢凶化吉救应之机）" if long_lu >= 4 else "（寿元禄链未达4禄对等护持，凶险度极高）"
            health_judgments.append({
                "code": "DISEASE_LEVEL_4_ICU",
                "verdict": f"健康格局串联 {hlth_ji} 忌【四忌以上为败】：主重症危急、大型开刀或进加护病房（ICU）命悬一线之劫{rescue}。",
                "source": "hot_118520",
            })
        elif hlth_ji == 3:
            health_judgments.append({
                "code": "DISEASE_LEVEL_3_HOSPITAL",
                "verdict": "健康格局串联 3 忌【三忌为破】：病症确实显现并影响作息，主须住院治疗或手术处理。",
                "source": "hot_118520",
            })
        elif hlth_ji == 2:
            health_judgments.append({
                "code": "DISEASE_LEVEL_2_CLINIC",
                "verdict": "健康格局串联 2 忌【二忌为病】：阴阳失调、疲劳酸痛或局部病灶，门诊调理与恢复作息即可。",
                "source": "hot_118520",
            })

        # 星曜病灶精确组合直断
        if {"廉贞", "巨门"} <= hlth_stars and hlth_ji >= 4:
            organ_hint = []
            if "武曲" in hlth_stars:
                organ_hint.append("肺癌/骨癌/乳癌（武曲金）")
            if "天同" in hlth_stars:
                organ_hint.append("大肠癌/淋巴癌（天同水）")
            if "贪狼" in hlth_stars:
                organ_hint.append("肝癌/糖尿病恶化（贪狼木）")
            if "太阴" in hlth_stars:
                organ_hint.append("妇科子宫肌瘤/肾膀胱病变（太阴水）")
            sub = "、".join(organ_hint) if organ_hint else "恶性肿瘤/癌症病变"
            health_judgments.append({
                "code": "CANCER_TUMOR_LIAN_JU",
                "verdict": f"廉贞（毒素发炎）会巨门（暗曜肿块）达 {hlth_ji} 忌：高度指向【{sub}】。",
                "source": "hot_140435 & hot_143137",
            })
        if {"贪狼", "廉贞", "文曲"} <= hlth_stars and hlth_ji >= 3:
            health_judgments.append({
                "code": "UREMIA_DIALYSIS",
                "verdict": f"贪狼+廉贞+文曲串联 {hlth_ji} 忌：指向肾脏泌尿衰竭、尿毒洗肾或严重妇科水厄。",
                "source": "hot_142489 & hot_148814",
            })
        if "天机" in hlth_stars and (hlth_stars & {"文昌", "文曲"}) and hlth_ji >= 3:
            extra_ju = "，兼会巨门更防重度晕眩、灰色极端自残/轻生念头" if "巨门" in hlth_stars else ""
            health_judgments.append({
                "code": "NEURO_DEPRESSION_PARKINSON",
                "verdict": f"天机（肝筋脑神经）会昌曲达 {hlth_ji} 忌：主严重失眠、忧郁症、脑神经衰弱或帕金森颤抖症{extra_ju}。",
                "source": "hot_137521 & hot_148813",
            })
        # 迁移/子女车祸象
        acc_fp = self.solve_topic_ji_fixed_point(["迁移", "子女"], ["命宫", "疾厄", "福德"])
        acc_stars = _stars_in_ji_structures(acc_fp)
        if acc_fp["max_ji_count"] >= 3 and "天机" in acc_stars and (acc_stars & {"巨门", "太阴", "廉贞"}):
            acc_extra = "、".join(sorted(acc_stars & {"巨门", "太阴", "廉贞"}))
            health_judgments.append({
                "code": "TRAFFIC_ACCIDENT_RISK",
                "verdict": f"迁移/子女意外线串联 {acc_fp['max_ji_count']} 忌且涉天机+【{acc_extra}】：防车祸外伤、交通机械故障血光。",
                "source": "hot_137521 & hot_143137",
            })
        # P121 男命子位太阳忌 / 女命子位太阴忌 不孕直断
        zi_incoming_ji_stars = {e.star for e in self.all_edges if e.hua == "忌" and e.target_branch == "子" and not e.is_self}
        if gender == "男" and "太阳" in zi_incoming_ji_stars:
            health_judgments.append({
                "code": "MALE_ZI_TAIYANG_INFERTILITY",
                "verdict": "男命「子」位坐或飞入太阳化忌：主阳气精虫不足、难孕不育之象（P121 梁师实证铁律）。",
                "source": "hot_233372 (P121) & hot_138301",
            })
        if gender == "女" and "太阴" in zi_incoming_ji_stars:
            health_judgments.append({
                "code": "FEMALE_ZI_TAIYIN_INFERTILITY",
                "verdict": "女命「子」位坐或飞入太阴化忌：主子宫寒弱、妇科受孕艰难或不孕之象（P121 梁师实证铁律）。",
                "source": "hot_233372 (P121) & hot_141788",
            })
        # 性格宫壬武曲忌主吃素；武曲忌出主门牙断裂不整
        for pp in PERSONALITY_PALACES:
            pe_ji = self.palace_edges[(self.branch_of[pp], "忌")]
            if pe_ji.stem == "壬" and pe_ji.star == "武曲":
                health_judgments.append({
                    "code": f"VEGETARIAN_REN_WUQU_{pp}",
                    "verdict": f"{pp}壬干化武曲忌：具清淡饮食或吃素修行之先天体质因缘。",
                    "source": "hot_139680",
                })
        for e in self.all_edges:
            if e.hua == "忌" and e.star == "武曲" and (e.is_self or e.is_opposite_out or e.is_social_out) and e.source_palace in ("命宫", "疾厄", "父母", "迁移"):
                health_judgments.append({
                    "code": "FRONT_TEETH_WUQU_JI_OUT",
                    "verdict": f"{e.source_palace}武曲化忌呈忌出之象：易见门牙断裂、缺损或齿列不整（P77/星性武曲）。",
                    "source": "hot_139680",
                })
                break
        # 梦游症（495022）与购物狂（117965）与口吃大舌头（118076）
        mf_fp = self.solve_topic_ji_fixed_point(["命宫", "福德"], ["迁移", "疾厄"])
        mf_stars = _stars_in_ji_structures(mf_fp)
        has_mf_ji_out = any(
            self.palace_edges[(self.branch_of[p], "忌")].is_self
            or self.palace_edges[(self.branch_of[p], "忌")].is_opposite_out
            or self.palace_edges[(self.branch_of[p], "忌")].is_social_out
            for p in ("命宫", "福德")
        )
        if mf_fp["max_ji_count"] >= 2 and has_mf_ji_out and (mf_stars & {"天机", "文昌", "文曲"}) and (mf_stars & {"太阴", "巨门"}):
            health_judgments.append({
                "code": "SLEEPWALKING_PARASOMNIA",
                "verdict": "命宫/福德化忌忌出且串联【机/昌/曲】+【阴/巨】：具睡眠障碍、异睡梦游或阴邪扰神之象。",
                "source": "hot_495022",
            })
        jie_ji = self.palace_edges[(self.branch_of["疾厄"], "忌")]
        if jie_ji.target_palace == "财帛" and not jie_ji.is_self:
            cai_ji = self.palace_edges[(self.branch_of["财帛"], "忌")]
            if cai_ji.target_palace == "仆役":
                health_judgments.append({
                    "code": "COMPULSIVE_SHOPPING",
                    "verdict": "疾厄化忌入财帛转忌入交友：失控消费/冲动购物狂之象。",
                    "source": "hot_117965",
                })
        if hlth_ji >= 3 and {"巨门", "文昌"} <= hlth_stars:
            health_judgments.append({
                "code": "SPEECH_LISP_STUTTER",
                "verdict": f"健康表象线串联巨门（说话星）+文昌（声带）达 {hlth_ji} 忌：易有口吃、大舌头或声带破相（见巨门禄可解）。",
                "source": "hot_118076",
            })

        # 3. 婚姻离婚格、独对夕阳无夫妻格、真桃花五式、外遇、劈腿、不伦恋、一屋多妻、暗恋（hot_119162 / 120673 / 120674）
        div_fp = self.solve_topic_ji_fixed_point(["夫妻"], ["命宫", "田宅", "父母", "福德", "迁移"])
        marriage_judgments: list[dict[str, Any]] = []
        fq_src_id = f"G-{self.branch_of['夫妻']}-忌"
        tz_src_id = f"G-{self.branch_of['田宅']}-忌"
        fm_src_id = f"G-{self.branch_of['父母']}-忌"
        karma_ids = {f"G-{self.branch_of['福德']}-忌", f"G-{self.branch_of['迁移']}-忌"}
        true_div_struct = next(
            (
                s for s in div_fp["structures"]
                if s["ji_count"] >= 4
                and not s.get("self_ji_out_dampeners")
                and ("夫妻" in s["palaces"] or fq_src_id in s["independent_sources"])
                and (("田宅" in s["palaces"] or tz_src_id in s["independent_sources"]) and ("父母" in s["palaces"] or fm_src_id in s["independent_sources"]))
            ),
            None,
        )
        has_divorce_4ji = true_div_struct is not None
        if true_div_struct is not None:
            div_ji = true_div_struct["ji_count"]
            if set(true_div_struct["independent_sources"]) & karma_ids:
                marriage_judgments.append({
                    "code": "SOLITARY_SUNSET_NO_SPOUSE",
                    "verdict": f"夫妻连通田宅、父母名分位并逢福德/迁移果报宫共汇 {div_ji} 忌大破：属【独对夕阳格】，铁律严禁早婚，须晚婚或聚少离多化解（斗数一得6）。",
                    "source": "hot_120673",
                })
            else:
                marriage_judgments.append({
                    "code": "DIVORCE_4JI_PATTERN",
                    "verdict": f"夫妻串连田宅、父母名分位达 {div_ji} 忌之破（>=4忌）：构成标准婚变危机，务求晚婚慎选良配。",
                    "source": "hot_120673",
                })
        elif div_fp["max_ji_count"] >= 4:
            marriage_judgments.append({
                "code": "EARLY_LOVE_FRICTION_LATE_MARRIAGE",
                "verdict": f"感情对待与家宅线见 {div_fp['max_ji_count']} 忌磨合（未破父母名分位或得自化忌消散）：早年恋爱易聚散拉扯，铁律 27 岁后晚婚方得偕老。",
                "source": "hot_120673",
            })

        peach_stars = {"廉贞", "贪狼"}
        pers_lus = [self.palace_edges[(self.branch_of[p], "禄")] for p in PERSONALITY_PALACES]
        pers_jis = [self.palace_edges[(self.branch_of[p], "忌")] for p in PERSONALITY_PALACES]
        if any(e.star in peach_stars or e.target_palace == "夫妻" for e in pers_lus):
            marriage_judgments.append({"code": "PEACH_AFFECTIONATE", "verdict": "命/疾/福化廉贪桃花禄或化禄入夫妻：天性多情浪漫、具异性情缘。", "source": "hot_119162"})
        if any(e.star in peach_stars or e.target_palace == "夫妻" for e in pers_jis):
            marriage_judgments.append({"code": "PEACH_DEVOTED", "verdict": "命/疾/福化廉贪桃花忌或化忌入夫妻：对感情执著深重、不易放下。", "source": "hot_119162"})

        # 耿直厚道不劈腿先决检验（命忌入迁/父串联 >=3 忌）
        upright_no_cheat = (
            mji.target_palace in EXPRESSION_PALACES
            and self.solve_single_ji_chain("ming", context_palaces=set(C.PALACE_NAMES))["ji_count"] >= 3
        )
        for p1 in PERSONALITY_PALACES:
            for p2 in PERSONALITY_PALACES:
                if p1 == p2:
                    continue
                el = self.palace_edges[(self.branch_of[p1], "禄")]
                ej = self.palace_edges[(self.branch_of[p2], "忌")]
                if el.star in peach_stars and el.star == ej.star and el.target_branch == ej.target_branch:
                    if not upright_no_cheat:
                        marriage_judgments.append({
                            "code": "TWO_TIMING_PEACH_DOUBLE",
                            "verdict": f"{p1}化{el.star}禄会{p2}同星{ej.star}忌于{el.target_palace}：性格两宫同星桃花禄忌成双，具脚踏两条船（劈腿）或纵欲重复之象。",
                            "source": "hot_119162 & hot_120674",
                        })
                    break

        # 表象宫散发费洛蒙 / 招手成婚 / 宅男宅女相亲格
        for e in pers_lus:
            if e.star in peach_stars and e.target_palace in ("迁移", "父母", "财帛"):
                marriage_judgments.append({
                    "code": "PHEROMONE_OUTWARD_PEACH",
                    "verdict": f"{e.source_palace}化{e.star}桃花禄入表象宫{e.target_palace}：桃花魅力外显、散发费洛蒙。",
                    "source": "hot_120674",
                })
                break
        for ep in EXPRESSION_PALACES:
            el = self.palace_edges[(self.branch_of[ep], "禄")]
            ej = self.palace_edges[(self.branch_of[ep], "忌")]
            if el.star in peach_stars and el.target_palace in PERSONALITY_PALACES:
                marriage_judgments.append({
                    "code": "BECKON_MARRIAGE_PEACH",
                    "verdict": f"表象宫{ep}化{el.star}桃花禄入{el.target_palace}：易招异性青睐，招手可成婚。",
                    "source": "hot_120674",
                })
            if (bji.target_palace == ep and bji.star in peach_stars) or (ej.star in peach_stars and ej.target_palace in (*PERSONALITY_PALACES, "夫妻", "子女", "仆役", "官禄")):
                marriage_judgments.append({
                    "code": "AWKWARD_COURTSHIP_MATCHMAKING",
                    "verdict": f"表象宫{ep}坐或化{ej.star if ej.star in peach_stars else bji.star}桃花忌：拙于异性感情表达（宅男/宅女特质），双忌以上宜靠相亲介绍或异国姻缘成婚。",
                    "source": "hot_120674",
                })

        # 婚外情/外遇（子女宫、官禄宫起禄链串廉贞/贪狼）
        for origin_p, label in (("子女", "婚姻之后的外遇桃花"), ("官禄", "婚姻之外的职场外遇桃花")):
            lc_aff = lu_chains[f"palace:{origin_p}"]
            aff_stars = {st["edge"]["star"] for st in lc_aff["steps"]}
            if lc_aff["lu_count"] >= 2 and (aff_stars & peach_stars):
                aff_cn = "、".join(sorted(aff_stars & peach_stars))
                marriage_judgments.append({
                    "code": f"EXTRAMARITAL_AFFAIR_{origin_p}",
                    "verdict": f"{origin_p}宫化禄串联桃花星【{aff_cn}】达 {lc_aff['lu_count']} 禄：具【{label}】因缘（已离婚者子女宫转作再婚正缘论）。",
                    "source": "hot_119162 & hot_120674",
                })

        # 不伦恋/同性恋/悬殊恋（命疾福化忌串 廉贪 + 阴巨 >=3忌且忌出）与暗恋
        pers_fp = self.solve_topic_ji_fixed_point(["命宫", "疾厄", "福德"], ["迁移", "父母", "夫妻"])
        pers_ji_stars = _stars_in_ji_structures(pers_fp)
        if pers_fp["max_ji_count"] >= 3 and (pers_ji_stars & peach_stars) and (pers_ji_stars & {"太阴", "巨门"}):
            any_out = any(
                e.is_self or e.is_opposite_out or e.is_social_out
                for p in PERSONALITY_PALACES
                for e in [self.palace_edges[(self.branch_of[p], "忌")]]
            )
            if any_out:
                pers_cn = "、".join(sorted(pers_ji_stars & {"廉贞", "贪狼", "太阴", "巨门"}))
                marriage_judgments.append({
                    "code": "UNORTHODOX_OR_SAME_SEX_ROMANCE",
                    "verdict": f"命疾福化忌串联桃花星与暗曜【{pers_cn}】达 {pers_fp['max_ji_count']} 忌且见忌出：易涉不伦恋、同性恋、有妇之夫/有夫之妇或大龄差特殊恋情。",
                    "source": "hot_119162",
                })
            else:
                marriage_judgments.append({
                    "code": "SECRET_BITTER_CRUSH",
                    "verdict": f"命疾福化忌串联桃花星与暗曜达 {pers_fp['max_ji_count']} 忌敛藏于内（无忌出）：主刻骨暗恋、天不从人愿之苦恋。",
                    "source": "hot_119162",
                })
        if mji.target_palace == "夫妻" and not mji.is_self:
            fq_ji = self.palace_edges[(self.branch_of["夫妻"], "忌")]
            if fq_ji.target_palace in EXPRESSION_PALACES:
                marriage_judgments.append({
                    "code": "UNSPOKEN_LOVE",
                    "verdict": f"命宫化忌入夫妻转忌入{fq_ji.target_palace}：典型「爱在心里口难开」之象。",
                    "source": "hot_119162",
                })

        # 一屋多妻/多夫格
        fq_lu = self.palace_edges[(self.branch_of["夫妻"], "禄")]
        if not has_divorce_4ji and fq_lu.target_palace == "田宅" and lu_chains["palace:夫妻"]["lu_count"] >= 3:
            marriage_judgments.append({
                "code": "MULTI_SPOUSE_HOUSEHOLD",
                "verdict": f"无离婚破格，且夫妻化禄入田宅交会 {lu_chains['palace:夫妻']['lu_count']} 禄：古论一屋多妻/齐人之福（现代主配偶旺家带财或多重深厚伴侣福荫）。",
                "source": "hot_119162",
            })

        # 4. 职业升迁八式、创业成败八式与顶级名师格（hot_120543 & hot_511473）
        car_fp = topics_out["career"]["inauspicious"] if "career" in topics_out else self.solve_topic_ji_fixed_point(["兄弟"], ["命宫", "福德", "迁移"])
        car_ji = car_fp["max_ji_count"]
        car_lu = topics_out["career"]["auspicious"]["max_lu_chain"] if "career" in topics_out else lu_chains["palace:兄弟"]["lu_count"]
        car_strict_lu = topics_out["career"]["auspicious"]["strict_ti_yong_max_lu"] if "career" in topics_out else car_lu
        qian_b = self.branch_of["迁移"]
        qian_sits_ji = (bji.target_branch == qian_b) or (mji.target_branch == qian_b and not mji.is_self)
        qian_sits_lu_quan = (
            blu.target_branch == qian_b or bquan.target_branch == qian_b
            or mlu.target_branch == qian_b or mquan.target_branch == qian_b
        )
        lc_qian = lu_chains["palace:迁移"]
        qian_lu_stars = {st["edge"]["star"] for st in lc_qian["steps"]}
        has_talent_wealth_star = bool(qian_lu_stars & {"廉贞", "贪狼", "破军"})

        career_judgments: list[dict[str, Any]] = []
        if qian_sits_ji:
            career_judgments.append({
                "code": "QIANYI_SITS_JI_LATE_BLOOM",
                "verdict": "迁移宫坐生年忌或命忌：【迁移坐忌不发少年人】，本性耿直厚道不善钻营迎合，早年社会际遇较辛苦，须待大限过忌方显真章。",
                "source": "hot_120543",
            })

        if car_ji >= 3:
            is_4 = car_ji >= 4
            if qian_sits_lu_quan and lc_qian["lu_count"] >= 2 and has_talent_wealth_star:
                if qian_sits_ji and not is_4:
                    promo, entre = "式5：可达中级主管", "式5：可为好商人，但防吃亏，禁冒高风险"
                elif not qian_sits_ji and not is_4:
                    promo, entre = "式6：高阶副手格或地方级主管", "式6：适合创业，可达中型以上企业，须严控风险"
                elif qian_sits_ji and is_4:
                    promo, entre = "式7：待业力运减轻后可任基层主管或幕僚", "式7：待凶限过后一步一脚印由小做大，禁冒任何风险"
                else:
                    promo, entre = "式8：高阶幕僚格", "式8：待凶限过后稳健由小做大，禁冒任何风险"
            else:
                if qian_sits_ji and not is_4:
                    promo, entre = "式1：仅宜基层小主管", "式1：仅宜微企业、小商家或摊商（校长兼撞钟，常追三点半）"
                elif not qian_sits_ji and not is_4:
                    promo, entre = "式2：副手格局（依禄链高低定层级）", "式2：小企业规模，须待业力运过方渐入佳境"
                elif qian_sits_ji and is_4:
                    promo, entre = "式3：无主管与幕僚格，宜专技基层独善己身", "式3：切忌创业（必败），宜上班安定或专技谋生"
                else:
                    promo, entre = "式4：无主管格，仅宜幕僚格", "式4：切忌盲目创业（无冒险本钱，唯禄远大于忌且具专技者待运过施展）"
            career_judgments.append({
                "code": "CAREER_8_TIER_CLASSIFICATION",
                "verdict": f"事业兄弟体宫受 {car_ji} 忌冲击 —— 职场升迁定格：【{promo}】；创业风险定格：【{entre}】。",
                "source": "hot_120543",
            })
        elif car_strict_lu >= 4:
            career_judgments.append({
                "code": "CAREER_HIGH_PATTERN",
                "verdict": f"事业核心体用串联 {car_strict_lu} 禄且无三忌以上破兄（仅 {car_ji} 忌）：格局清奇宏阔，兼具主管统御与稳健创业实力。",
                "source": "hot_120543",
            })
        elif car_lu >= 4:
            career_judgments.append({
                "code": "CAREER_BRIDGE_ASSISTED_PATTERN",
                "verdict": f"事业核心体用 {car_strict_lu} 禄（借外缘搭桥达 {car_lu} 禄）且无三忌以上破兄（仅 {car_ji} 忌）：外缘平台助力丰沛，宜借团队合作稳步进阶（《斗数一得4》区分核心体用与外缘搭桥）。",
                "source": "hot_120543 & hot_117576",
            })

        # 富豪御用名师格（511473）
        if lu_chains["palace:仆役"]["lu_count"] >= 3 and lu_chains["palace:官禄"]["lu_count"] >= 3:
            talent_stars = {
                st["edge"]["star"]
                for p in ("福德", "子女", "迁移")
                for st in lu_chains[f"palace:{p}"]["steps"]
            }
            if talent_stars & peach_stars:
                career_judgments.append({
                    "code": "ELITE_PATRON_MASTER",
                    "verdict": "交友宫与事业宫双双强力串联多禄，且福子迁根器宫串连廉贪才华曜：具【高端名流/富豪御用顶尖专才格】（Marvin Lin 同构格）。",
                    "source": "hot_511473",
                })

        # --- 新增梁氏官网 237 篇全语料深挖专论（P6/P15/P16/P19/P41/P51/P78/P132/hot_117573/118520/121001/121665/121775/137525/225798） ---
        # A. 大富由天（P15/P70：田宅三方交会福德三方偏财星禄权 >= 3）
        tz_trine_set = set(FOUR_TRINE_GROUPS["田宅三方"])
        fd_trine_set = set(FOUR_TRINE_GROUPS["福德三方"])
        windfall_hits = [
            e for e in self.all_edges
            if e.hua in ("禄", "权") and e.star in WINDFALL_STARS and not e.is_self
            and (
                (e.source_palace in fd_trine_set and e.target_palace in tz_trine_set)
                or (e.source_palace in tz_trine_set and e.target_palace in fd_trine_set)
                or (e.origin_kind == "birth" and e.target_palace in (tz_trine_set | fd_trine_set))
            )
        ]
        if len(windfall_hits) >= 3:
            career_judgments.append({
                "code": "GREAT_WEALTH_FROM_HEAVEN_P15",
                "verdict": f"【大富由天】田宅三方与福德三方交会偏财星（破军/贪狼/廉贞）禄权达 {len(windfall_hits)} 重：具累世福报汇聚之大富潜质（P15/P70）。",
                "source": "hot_155393 & hot_203818",
            })

        # B. 财库顺聚 vs 逆散（P16）与 节俭 vs 福德武曲忌吝啬浪费（P19）
        cai_ji_e = self.palace_edges[(self.branch_of["财帛"], "忌")]
        bro_ji_e = self.palace_edges[(self.branch_of["兄弟"], "忌")]
        tz_ji_e = self.palace_edges[(self.branch_of["田宅"], "忌")]
        if (cai_ji_e.target_palace in ("兄弟", "田宅") and not cai_ji_e.is_self) or (bro_ji_e.target_palace == "田宅" and not bro_ji_e.is_self):
            career_judgments.append({
                "code": "WEALTH_ACCUMULATION_FORWARD_P16",
                "verdict": "财帛/兄弟化忌顺归田宅财库位：主勤俭聚蓄、一步一脚印财富递增（P16）。",
                "source": "hot_157097",
            })
        if (tz_ji_e.target_palace in ("兄弟", "财帛") and not tz_ji_e.is_self) or (bro_ji_e.target_palace == "财帛" and not bro_ji_e.is_self):
            career_judgments.append({
                "code": "WEALTH_LEAKAGE_REVERSE_P16",
                "verdict": "田宅/兄弟库位化忌逆出财帛：主现金周转耗散、财来不易守库，忌高风险担保拆借（P16）。",
                "source": "hot_157097",
            })

        fd_b = self.branch_of["福德"]
        fd_ji_e = self.palace_edges[(fd_b, "忌")]
        fd_sits_wuqu_ji = (bji.target_branch == fd_b and bji.star == "武曲") or (mji.target_branch == fd_b and mji.star == "武曲")
        if fd_sits_wuqu_ji or (fd_ji_e.star == "武曲"):
            if fd_ji_e.target_palace in EXPRESSION_PALACES:
                career_judgments.append({
                    "code": "STINGY_YET_WASTEFUL_WUQU_P19",
                    "verdict": f"福德以武曲飞忌入表象宫{fd_ji_e.target_palace}：小处计较而大处不惜福耗散，兼具急躁脾气（P19）。",
                    "source": "hot_158942",
                })
            else:
                career_judgments.append({
                    "code": "STINGY_WUQU_FUDE_P19",
                    "verdict": "福德坐或飞武曲正财忌入内：金钱观极为精算计较、守财紧缩（P19）。",
                    "source": "hot_158942",
                })

        # C. 命忌甘愿痴情 vs 福德忌偏执烈性（P6 / P141）及大炮性格（hot_121775）
        if fd_ji_e.target_palace == "夫妻" and not fd_ji_e.is_self:
            marriage_judgments.append({
                "code": "OBSESSIVE_LOVE_FUDE_JI_P6",
                "verdict": "福德化忌入夫妻：属偏执少包容之爱，爱恨强烈易钻牛角尖（异于命忌入夫妻之甘愿付出，P6）。",
                "source": "hot_152165",
            })
        fd_quan_e = self.palace_edges[(fd_b, "权")]
        if fd_ji_e.target_palace in EXPRESSION_PALACES and not fd_ji_e.is_self:
            has_q = fd_quan_e.target_palace in EXPRESSION_PALACES or any(
                self.palace_edges[(self.branch_of[p], "权")].target_branch == fd_ji_e.target_branch
                for p in PERSONALITY_PALACES
            )
            if has_q:
                friend_lu = self.palace_edges[(self.branch_of["仆役"], "禄")]
                applause = "，兼得交友化禄相呼应而获众人喝彩（不平则鸣大炮格）" if friend_lu.target_branch == fd_ji_e.target_branch else "，防刚烈好胜冲突树敌"
                career_judgments.append({
                    "code": "OUTSPOKEN_FIERCE_FUDE_P6_121775",
                    "verdict": f"福德忌入{fd_ji_e.target_palace}（宣泄于外）复会化权：性烈敢言、嫉恶如仇{applause}。",
                    "source": "hot_152165 & hot_121775",
                })

        # D. 夫妻聚少离多（P41）与 双妻 vs 分段离婚再婚辨（P51）
        p41_fp = self.solve_topic_ji_fixed_point(["仆役", "迁移"], ["田宅", "疾厄", "夫妻"])
        if p41_fp["max_ji_count"] >= 3:
            marriage_judgments.append({
                "code": "SPOUSE_LONG_DISTANCE_SEPARATION_P41",
                "verdict": f"田宅/疾厄与配偶疾厄（交友）及迁移冲破达 {p41_fp['max_ji_count']} 忌：主夫妻聚少离多、远洋差旅或分居两地反利缓冲（P41）。",
                "source": "hot_165380",
            })
        fq_b = self.branch_of["夫妻"]
        fq_self_ji = self.palace_edges[(fq_b, "忌")].is_self
        fq_has_lian_lu = (blu.target_branch == fq_b and blu.star == "廉贞") or (mlu.target_branch == fq_b and mlu.star == "廉贞")
        if fq_has_lian_lu and (fq_self_ji or has_divorce_4ji):
            marriage_judgments.append({
                "code": "SEGMENTED_REMARRIAGE_NOT_DUAL_WIFE_P51",
                "verdict": "夫妻见廉贞禄而复逢自化忌出或离婚破格：绝非齐人双福，实为分段离异后再婚之象（强求双享必起家庭风暴，P51）。",
                "source": "hot_170712",
            })

        # E. 多忌坐疾厄久卧 vs 父母多忌冲疾厄急症/摘器官（hot_117573：严守单干互斥，且排除夫妻化忌入疾厄之配偶体贴粘人象）
        jie_b = self.branch_of["疾厄"]
        fumu_b = self.branch_of["父母"]
        jie_sit_stems = {
            ("BIRTH" if e.origin_kind == "birth" else e.stem)
            for e in self.all_edges
            if e.target_branch == jie_b and e.hua == "忌" and not e.is_self and e.source_palace != "夫妻"
        }
        fumu_sit_stems = {
            ("BIRTH" if e.origin_kind == "birth" else e.stem)
            for e in self.all_edges
            if e.target_branch == fumu_b and e.hua == "忌" and not e.is_self
        }
        jie_sit_n = len(jie_sit_stems)
        fumu_sit_n = len(fumu_sit_stems)
        jie_self_ji = self.palace_edges[(jie_b, "忌")].is_self
        if jie_sit_n >= 3 and not jie_self_ji:
            health_judgments.append({
                "code": "CHRONIC_BEDRIDDEN_JIE_SIT_117573",
                "verdict": f"疾厄本宫直接坐聚 {jie_sit_n} 忌（非对冲）：主慢性宿疾缠绵、病程拖磨久卧病榻（斗数一得1）。",
                "source": "hot_117573",
            })
        if fumu_sit_n >= 3:
            fortune_lus = sum(
                1 for p in ("福德", "迁移", "子女")
                if lu_chains[f"palace:{p}"]["lu_count"] >= 2
            )
            if fortune_lus >= 2 or long_lu >= 3:
                health_judgments.append({
                    "code": "FUMU_CLASH_JIE_ORGAN_RESCUE_117573",
                    "verdict": f"父母宫聚 {fumu_sit_n} 忌猛冲疾厄，幸得福德/迁移/子女吉禄护持：主大型急症开刀摘除局部病变器官而保全性命（斗数一得1）。",
                    "source": "hot_117573",
                })
            else:
                health_judgments.append({
                    "code": "FUMU_CLASH_JIE_ACUTE_CRISIS_117573",
                    "verdict": f"父母宫聚 {fumu_sit_n} 忌猛冲疾厄且福份禄护不足：防突发性急重症或凶险血光（斗数一得1）。",
                    "source": "hot_117573",
                })
        if jie_self_ji and (jie_sit_n >= 2 or hlth_ji >= 3):
            health_judgments.append({
                "code": "JIE_SELF_JI_ORGAN_EXCISION_P132",
                "verdict": "疾厄汇多忌且本宫自化忌出：逢手术易摘除局部组织或器官（女命涉子疾太阳、巨门、廉贞忌尤应妇科子宫长瘤摘除，见P132正文及注），寿终亦主速走少久卧拖磨（P132）。",
                "source": "hot_243370",
            })

        # F. 轻生自残三要件与三禄救应（P78）、眼疾反覆（121001）、重听语迟（118520）、失智与孝道（137525）、贪狼收藏癖（225798）
        knot_in_ming = (bji.target_palace == "命宫") or (fd_ji_e.target_palace == "命宫" and not fd_ji_e.is_self)
        grey_stars = {"巨门", "天机", "太阴", "天同", "文昌", "文曲"}
        if hlth_ji >= 4 and knot_in_ming and len(hlth_stars & grey_stars) >= 2:
            pers_lu_sum = sum(1 for e in self.all_edges if e.hua == "禄" and not e.is_self and e.target_palace in PERSONALITY_PALACES)
            rescue_note = f"（命疾福得 {pers_lu_sum} 禄护持，每遇险关可获救回生）" if pers_lu_sum >= 3 else "（命疾福禄护薄弱，须严防极端灰暗失控）"
            grey_cn = "、".join(sorted(hlth_stars & grey_stars))
            health_judgments.append({
                "code": "SELF_HARM_THREE_CONDITIONS_P78",
                "verdict": f"格局四忌以上见破 + 命坐忌/福忌入命脑筋打结 + 串【{grey_cn}】灰暗思虑忌：具P78轻生自残高危三要件{rescue_note}。",
                "source": "hot_205411",
            })

        for x in mixed["same_star_lu_ji"]:
            if x["star"] in ("太阳", "太阴") and x["palace"] in ("命宫", "疾厄", "福德", "父母", "迁移", "兄弟") and hlth_ji >= 2:
                health_judgments.append({
                    "code": "RECURRENT_EYE_DISEASE_121001",
                    "verdict": f"{x['palace']}见【{x['star']}】同星禄忌交会配健康忌象：主眼疾反覆发作、视力弱视或眼压反复困扰。",
                    "source": "hot_121001",
                })
                break
            if x["star"] == "贪狼" and x["palace"] in PERSONALITY_PALACES:
                career_judgments.append({
                    "code": "TANLANG_COLLECTOR_HOBBY_225798",
                    "verdict": f"{x['palace']}见【贪狼】同星禄忌相会：具古董、字画、藏书、茗茶或雅玩收藏成癖之嗜好。",
                    "source": "hot_225798",
                })

        jie_tiantong_ji = any(e.hua == "忌" and e.star == "天同" and e.target_branch == jie_b for e in self.all_edges)
        has_tiantong_lu = any(e.hua == "禄" and e.star == "天同" and e.target_branch == jie_b for e in self.all_edges)
        if jie_tiantong_ji and hlth_ji >= 3 and (jie_self_ji or self.palace_edges[(jie_b, "忌")].target_palace in EXPRESSION_PALACES) and not has_tiantong_lu:
            health_judgments.append({
                "code": "HEARING_LOSS_TIANTONG_JI_118520",
                "verdict": "疾厄天同化忌会多忌且见忌出、无天同禄解救：防重听、耳鸣或听力受损。",
                "source": "hot_118520",
            })

        if hlth_ji >= 3 and "天机" in hlth_stars and (hlth_stars & {"文昌", "文曲"}) and (jie_self_ji or has_mf_ji_out):
            health_judgments.append({
                "code": "SENILE_DEMENTIA_RISK_137525",
                "verdict": "健康线串联天机+昌曲达三忌以上且逢忌出：晚年须防记忆退化或老年失智症。",
                "source": "hot_137525",
            })

        if mji.target_palace == "父母" and not mji.is_self:
            fumu_out = self.palace_edges[(fumu_b, "忌")].is_self or self.palace_edges[(fumu_b, "忌")].is_opposite_out
            if fumu_sit_n >= 3:
                family_judgments.append({
                    "code": "FILIAL_HELPLESS_CAREGIVER_137525",
                    "verdict": "命忌入父母逢多忌交迫：属久病床前心力交瘁之【无奈孝子】。",
                    "source": "hot_137525",
                })
            elif fumu_out:
                family_judgments.append({
                    "code": "FILIAL_UNCRITICAL_137525",
                    "verdict": "命忌入父母复见父母忌出：顺从长辈不计是非，属【愚孝】之象。",
                    "source": "hot_137525",
                })
            else:
                family_judgments.append({
                    "code": "FILIAL_GENUINE_137525",
                    "verdict": "命忌单入父母而无破：真心体恤奉养双亲，属【真孝顺】之格。",
                    "source": "hot_137525",
                })

        return {
            "family_lineage": family_judgments,
            "health_and_disease": health_judgments,
            "marriage_and_peach_blossom": marriage_judgments,
            "career_and_entrepreneurship": career_judgments,
        }

    def _build_palace_summaries(
        self,
        mixed: dict[str, Any],
        lu_chains: dict[str, dict[str, Any]],
        ji_chains: dict[str, dict[str, Any]],
    ) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        for b in C.BRANCHES:
            pname = self.name_of[b]
            pal = self.chart.palaces[b]
            outgoing = [self.palace_edges[(b, h)].to_dict() for h in C.HUA]
            incoming = [e.to_dict() for e in self.all_edges if e.target_branch == b]
            symbols_624 = []
            for e in self.all_edges:
                if e.origin_kind == "birth" and e.target_branch == b:
                    symbols_624.append(lookup_624_symbol("birth", "", pname, e.hua))
                elif e.origin_kind == "palace" and e.source_branch == b and e.target_palace:
                    kind = "self" if e.is_self else "flight"
                    symbols_624.append(lookup_624_symbol(kind, pname, e.target_palace, e.hua))

            # 单忌/多忌传统分级（LR-032, LR-033）
            non_self_ji = [e for e in incoming if e["hua"] == "忌" and not e["is_self"]]
            ji_cnt = len({e["source_id"] for e in non_self_ji})
            grp = trine_group_of(pname)
            if ji_cnt >= 2:
                ji_band = f"{ji_cnt}忌汇聚（双忌为病、三忌以上为破，宜防损耗困扰）"
            elif ji_cnt == 1:
                if grp in ("命三方", "田宅三方"):
                    ji_band = f"单忌坐{grp}（尽责守成、凝敛专注，不作失论）"
                else:
                    ji_band = f"单忌坐{grp}（为外缘付出或执著牵挂，约可言耗）"
            else:
                ji_band = "本宫无坐忌（清爽无直接忌压）"

            out[b] = {
                "id": f"palace/{b}",
                "branch": b,
                "palace_name": pname,
                "stem": pal.stem,
                "ganzhi": pal.stem + b,
                "domain": LIANG_PALACE_DOMAINS[pname],
                "trine_group": grp,
                "stars": [s.to_dict() for s in pal.stars],
                "is_empty_major": not bool(pal.major()),
                "outgoing_edges": outgoing,
                "incoming_edges": incoming,
                "lu_chain": lu_chains[f"palace:{pname}"],
                "ji_chain": ji_chains[f"palace:{pname}"],
                "ji_band_summary": ji_band,
                "symbols_624": symbols_624,
                "same_star_lu_ji": [x for x in mixed["same_star_lu_ji"] if x["branch"] == b],
                "diff_star_lu_ji": [x for x in mixed["diff_star_lu_ji"] if x["branch"] == b],
            }
        return out

    def _evaluate_rule_spec(
        self,
        spec: RuleSpec,
        *,
        topology: dict[str, Any],
        mixed: dict[str, Any],
        lu_chains: dict[str, dict[str, Any]],
        ji_chains: dict[str, dict[str, Any]],
        topics_out: dict[str, dict[str, Any]],
        active_temporal: dict[str, Any] | None,
        special_formulas: dict[str, Any] | None = None,
        calibration: dict[str, Any] | None = None,
    ) -> tuple[Conclusion, dict[str, Any]]:
        rid = spec.rule_id
        conc_id = canonical_conclusion_id(rid, self._chart_fingerprint())
        polarity = spec.conclusions[0].get("polarity", "structural") if spec.conclusions else "structural"

        if spec.implementation_status == "UNSUPPORTED":
            # 若未处于对应时间层（如非闰月），标 NOT_APPLICABLE 或 UNKNOWN 披露
            is_leap_active = bool((active_temporal or {}).get("calendar", {}).get("is_leap_month"))
            if rid == "LR-061" and active_temporal is not None and not is_leap_active:
                st = "NOT_APPLICABLE"
            else:
                st = "UNKNOWN"
            c = Conclusion(
                conclusion_id=conc_id, rule_id=rid, rule_title=spec.title,
                school_id=spec.school_id, rule_version=spec.rule_version,
                state=st, epistemic_tier="conditional_or_disputed", polarity="unsupported",
                topic_scope=",".join(spec.subject_scope), temporal_scope=",".join(spec.temporal_scope),
                text=spec.interpretation_template, evidence_ids=[],
                supporting_facts=[], source_id=spec.source_id, source_location=spec.source_location,
            )
            return c, {"evaluated": True, "state": st, "matched_count": 0}

        if spec.implementation_status == "DISPUTED":
            c = Conclusion(
                conclusion_id=conc_id, rule_id=rid, rule_title=spec.title,
                school_id=spec.school_id, rule_version=spec.rule_version,
                state="UNKNOWN", epistemic_tier="conditional_or_disputed", polarity="conditional",
                topic_scope=",".join(spec.subject_scope), temporal_scope=",".join(spec.temporal_scope),
                text=spec.interpretation_template, evidence_ids=[],
                supporting_facts=[{"year_divide": self.chart.birth.year_divide}],
                source_id=spec.source_id, source_location=spec.source_location,
            )
            return c, {"evaluated": True, "state": "UNKNOWN", "matched_count": 1}

        # 具体可执行谓词分派（完全确定性，绑定真实证据 ID）
        facts: list[dict[str, Any]] = []
        opposing: list[dict[str, Any]] = []
        exceptions: list[str] = []
        ev_ids: list[str] = []
        text = spec.interpretation_template
        state = "NOT_APPLICABLE"

        pred = spec.predicates[0]
        op = pred["op"]

        if rid in ("LR-001", "LR-002", "LR-003", "LR-004", "LR-009", "LR-059"):
            state = "SUPPORTED"
            ev_ids = [self.birth_edges["禄"].evidence_id, self.palace_edges[(self.chart.soul, "禄")].evidence_id]
            facts = [{"verified_invariant": rid, "soul_branch": self.chart.soul}]
        elif rid == "LR-005":
            selves = topology["self_transformations"]
            if selves:
                state = "SUPPORTED"
                s0 = selves[0]
                ev_ids = [self.palace_edges[(s0["branch"], s0["hua"])].evidence_id for s0 in selves]
                facts = selves
                text = f"本盘共有 {len(selves)} 处本宫自化出（" + "、".join(f"{x['palace']}自化{x['hua']}〔{x['star']}〕" for x in selves) + "），主不经意流露、变动快而少执性。"
        elif rid == "LR-006":
            cnt = topology["self_lu_ji_palace_count"]
            if cnt >= 5:
                state = "SUPPORTED"
                facts = [{"self_lu_ji_palaces": cnt}]
                text = spec.interpretation_template.format(count=cnt)
            else:
                state = "REFUTED"
                text = f"全盘自化禄/忌宫位数为 {cnt}（未达5宫破格门槛）。"
        elif rid == "LR-007":
            opp_outs = [e.to_dict() for e in self.all_edges if e.is_opposite_out]
            if opp_outs:
                state = "SUPPORTED"
                ev_ids = [x["evidence_id"] for x in opp_outs]
                facts = opp_outs
                o0 = opp_outs[0]
                text = f"本盘见 {len(opp_outs)} 处化入对宫之直接出（如{o0['source_palace']}化{o0['hua']}{o0['star']}直入对宫{o0['target_palace']}），具执性率直宣泄。"
        elif rid == "LR-008":
            soc = [e.to_dict() for e in self.all_edges if e.is_social_out]
            if soc:
                state = "SUPPORTED"
                ev_ids = [x["evidence_id"] for x in soc[:6]]
                facts = soc
                text = f"本盘见 {len(soc)} 条四化飞入迁移或父母表象宫，显露于外在社会舞台，且在吉凶串连中照常转忌不终止。"
        elif rid in ("LR-011", "LR-012"):
            key = "birth" if rid == "LR-011" else "ming"
            lc = self.solve_lu_chain(key)
            if len(lc["steps"]) >= 2:
                state = "SUPPORTED"
                ev_ids = lc["evidence_ids"]
                facts = lc["steps"]
                s0, s1 = lc["steps"][0]["edge"], lc["steps"][1]["edge"]
                text = spec.interpretation_template.format(
                    star=s0["star"], landing=s0["target_palace"],
                    turn_star=s1["star"], turn_target=s1["target_palace"],
                )
        elif rid == "LR-013":
            self_lus = [b for b in C.BRANCHES if self.palace_edges[(b, "禄")].is_self]
            if self_lus:
                b0 = self_lus[0]
                lc = lu_chains[f"palace:{self.name_of[b0]}"]
                state = "SUPPORTED"
                ev_ids = lc["evidence_ids"]
                facts = lc["steps"]
                s0, s1 = lc["steps"][0]["edge"], lc["steps"][1]["edge"]
                text = spec.interpretation_template.format(
                    palace=self.name_of[b0], star=s0["star"],
                    turn_star=s1["star"], turn_target=s1["target_palace"],
                )
        elif rid == "LR-014":
            c0 = lu_chains["palace:财帛"]
            state = "SUPPORTED"
            ev_ids = c0["evidence_ids"]
            facts = [{"chains_evaluated": 12}]
            s0, s1 = c0["steps"][0]["edge"], c0["steps"][1]["edge"]
            text = spec.interpretation_template.format(
                origin=s0["source_palace"], star=s0["star"],
                landing=s0["target_palace"], turn_star=s1["star"], turn_target=s1["target_palace"],
            )
        elif rid == "LR-015":
            chased = [c for c in lu_chains.values() if c["lu_count"] >= 2]
            if chased:
                best = max(chased, key=lambda x: x["lu_count"])
                state = "SUPPORTED"
                ev_ids = best["evidence_ids"]
                facts = chased
                text = spec.interpretation_template.format(lu_count=best["lu_count"])
        elif rid == "LR-016":
            arches = [c for c in lu_chains.values() if c["quan_count"] >= 1]
            if arches:
                best = max(arches, key=lambda x: (x["quan_count"], x["lu_count"]))
                state = "SUPPORTED"
                ev_ids = best["evidence_ids"]
                facts = arches
                arch_steps = [s["edge"] for s in best["steps"] if s["role"] == "arch_quan"]
                p0 = arch_steps[0]["target_palace"] if arch_steps else "相关宫"
                st0 = arch_steps[0]["star"] if arch_steps else ""
                text = spec.interpretation_template.format(
                    palace=p0, star=st0,
                    lu_sources=",".join(best["lu_sources"]),
                    quan_sources=",".join(best["quan_sources"]),
                )
        elif rid == "LR-017":
            inv = [iq for t in topics_out.values() for c in t["auspicious"]["chains"] for iq in c["invalidated_quans"]]
            if inv:
                state = "SUPPORTED"
                facts = inv
                i0 = inv[0]
                text = spec.interpretation_template.format(
                    quan_source=i0["quan_source"], star=i0["star"],
                    palace=i0["palace"], lu_source="外围非体用宫",
                )
        elif rid == "LR-018":
            riv = [rq for c in lu_chains.values() for rq in c["rival_quans"]]
            if riv:
                state = "SUPPORTED"
                r0 = riv[0]
                ev_ids = [r0["quan_edge"]["evidence_id"]]
                facts = riv
                text = spec.interpretation_template.format(palace=r0["palace"], star=r0["star"])
        elif rid == "LR-019":
            z0 = lu_chains["birth"]["zhao_records"]
            if z0:
                state = "SUPPORTED"
                ev_ids = lu_chains["birth"]["evidence_ids"]
                facts = z0
                text = spec.interpretation_template.format(
                    turn_target=z0[0]["from_turn_target"], zhao_palace=z0[0]["zhao_palace"]
                )
        elif rid == "LR-020":
            if mixed["lu_ke_pairs"]:
                state = "SUPPORTED"
                p0 = mixed["lu_ke_pairs"][0]
                ev_ids = p0["evidence_ids"]
                facts = mixed["lu_ke_pairs"]
                text = spec.interpretation_template.format(palace=p0["palace"])
        elif rid == "LR-021":
            if mixed["quan_ke_pairs"]:
                state = "SUPPORTED"
                p0 = mixed["quan_ke_pairs"][0]
                ev_ids = p0["evidence_ids"]
                facts = mixed["quan_ke_pairs"]
                text = spec.interpretation_template.format(palace=p0["palace"])
        elif rid == "LR-022":
            multi = [c for c in lu_chains.values() if c["lu_count"] >= 2]
            if multi:
                best = max(multi, key=lambda x: x["lu_count"])
                state = "SUPPORTED"
                ev_ids = best["evidence_ids"]
                facts = multi
                p0 = best["steps"][0]["edge"]["target_palace"] or "汇聚宫"
                if p0 in PERSONALITY_PALACES and not best["quan_count"]:
                    exceptions.append("性格三宫多禄无权拱，留意流于安逸")
                text = spec.interpretation_template.format(
                    palace=p0, lu_count=best["lu_count"], sources="、".join(best["lu_sources"])
                )
        elif rid == "LR-023":
            if mixed["storage_records"]:
                state = "SUPPORTED"
                ev_ids = [r["evidence_id"] for r in mixed["storage_records"]]
                facts = mixed["storage_records"]
                if any(r.get("rescued_to_inner") for r in mixed["storage_records"]):
                    exceptions.append("交友三方之禄转忌归入我宫，不作虚花论")
        elif rid == "LR-024":
            state = "SUPPORTED"
            ev_ids = lu_chains["birth"]["evidence_ids"]
            facts = [{"origin": k, "termination": v["termination"]} for k, v in lu_chains.items()]
            text = spec.interpretation_template.format(termination=lu_chains["birth"]["termination"])
        elif rid == "LR-025":
            jc = ji_chains["birth"]
            if jc["transfer_degree"] >= 1:
                state = "SUPPORTED"
                ev_ids = jc["evidence_ids"]
                facts = jc["steps"]
                s0 = jc["steps"][0]["edge"]
                t1 = next((s["edge"] for s in jc["steps"] if "zhuan_ji" in s["role"] or "two_ends" in s["role"]), s0)
                text = spec.interpretation_template.format(
                    origin="生年", star=s0["star"], landing=s0["target_palace"],
                    turn_star=t1["star"], turn_target=t1["target_palace"],
                )
        elif rid == "LR-026":
            deep = [c for c in ji_chains.values() if c["transfer_degree"] >= 2]
            if deep:
                best = max(deep, key=lambda x: x["transfer_degree"])
                state = "SUPPORTED"
                ev_ids = best["evidence_ids"]
                facts = deep
                text = spec.interpretation_template.format(degree=best["transfer_degree"])
        elif rid in ("LR-027", "LR-028"):
            convs = [
                sp for t in topics_out.values()
                for st in t["inauspicious"]["structures"]
                for sp in st["same_palace_convergences"]
                if sp["stream_count"] >= 2
            ]
            if convs:
                state = "SUPPORTED"
                c0 = convs[0]
                facts = convs
                text = spec.interpretation_template.format(
                    palace=c0["palace"], ji_count=c0["stream_count"],
                    sources=",".join(c0["direct_sources"]) or "转忌汇入",
                )
        elif rid == "LR-029":
            axes = [
                (ax, st) for t in topics_out.values()
                for st in t["inauspicious"]["structures"]
                for ax in st["two_ends_axes"]
            ]
            if axes:
                ax_name, st0 = axes[0]
                state = "SUPPORTED"
                ev_ids = st0["evidence_ids"]
                facts = [{"axis": ax, "ji_count": st["ji_count"]} for ax, st in axes]
                text = spec.interpretation_template.format(axis_name=ax_name, ji_count=st0["ji_count"])
        elif rid in ("LR-030", "LR-033"):
            structs = [st for t in topics_out.values() for st in t["inauspicious"]["structures"] if st["ji_count"] >= 2]
            if structs:
                best = max(structs, key=lambda x: x["ji_count"])
                state = "SUPPORTED"
                ev_ids = best["evidence_ids"]
                facts = structs[:5]
                text = spec.interpretation_template.format(ji_count=best["ji_count"])
        elif rid == "LR-031":
            stops = [c for c in ji_chains.values() if c["termination"] == "SELF_JI_OUT" and c["ji_count"] >= 1]
            if stops:
                s0 = stops[0]
                state = "SUPPORTED"
                ev_ids = s0["evidence_ids"]
                facts = stops
                last_p = s0["steps"][-1]["edge"]["source_palace"]
                text = spec.interpretation_template.format(palace=last_p, ji_count=s0["ji_count"])
        elif rid == "LR-032":
            bji_pal = self.birth_edges["忌"].target_palace
            if bji_pal:
                state = "SUPPORTED"
                ev_ids = [self.birth_edges["忌"].evidence_id]
                facts = [{"palace": bji_pal, "group": trine_group_of(bji_pal)}]
                text = spec.interpretation_template.format(palace=bji_pal)
        elif rid == "LR-034":
            state = "SUPPORTED"
            ev_ids = [self.birth_edges["忌"].evidence_id]
            facts = [{"birth_ji_sitting": self.birth_edges["忌"].target_palace}]
        elif rid == "LR-035":
            conf_topics = [t for t in topics_out.values() if t["state"] == "CONFLICT"]
            state = "CONFLICT" if conf_topics else "SUPPORTED"
            facts = [{"topic": t["topic_id"], "synthesis": t["synthesis"]} for t in topics_out.values()]
            opposing = [{"topic": t["topic_id"], "max_ji": t["inauspicious"]["max_ji_count"]} for t in conf_topics]
            ev_ids = [self.birth_edges["禄"].evidence_id, self.birth_edges["忌"].evidence_id]
        elif rid == "LR-036":
            hits = [x for x in mixed["same_star_lu_ji"] if x["verdict"] == "double_lu"]
            if hits:
                state = "SUPPORTED"
                h0 = hits[0]
                ev_ids = h0["evidence_ids"]
                facts = hits
                text = spec.interpretation_template.format(palace=h0["palace"], star=h0["star"], ji_source=h0["ji_source"])
        elif rid == "LR-037":
            hits = [x for x in mixed["same_star_lu_ji"] if x["verdict"] == "double_ji"]
            if hits:
                state = "SUPPORTED"
                h0 = hits[0]
                ev_ids = h0["evidence_ids"]
                facts = hits
                text = spec.interpretation_template.format(palace=h0["palace"], star=h0["star"], ji_source=h0["ji_source"])
        elif rid == "LR-038":
            hits = [x for x in mixed["same_star_lu_ji"] if x["verdict"] == "repetition_or_phase"]
            if hits:
                state = "SUPPORTED"
                h0 = hits[0]
                ev_ids = h0["evidence_ids"]
                facts = hits
                text = spec.interpretation_template.format(palace=h0["palace"], star=h0["star"])
        elif rid == "LR-039":
            if mixed["diff_star_lu_ji"]:
                state = "SUPPORTED"
                h0 = mixed["diff_star_lu_ji"][0]
                ev_ids = h0["evidence_ids"]
                facts = mixed["diff_star_lu_ji"]
                text = spec.interpretation_template.format(palace=h0["palace"], lu_star=h0["lu_star"], ji_star=h0["ji_star"])
        elif rid == "LR-040":
            if mixed["same_star_quan_ji"]:
                state = "SUPPORTED"
                h0 = mixed["same_star_quan_ji"][0]
                ev_ids = h0["evidence_ids"]
                facts = mixed["same_star_quan_ji"]
                text = spec.interpretation_template.format(palace=h0["palace"], star=h0["star"])
        elif rid == "LR-041":
            if mixed["diff_star_quan_ji"]:
                state = "SUPPORTED"
                h0 = mixed["diff_star_quan_ji"][0]
                ev_ids = h0["evidence_ids"]
                facts = mixed["diff_star_quan_ji"]
                text = spec.interpretation_template.format(palace=h0["palace"], quan_star=h0["quan_star"], ji_star=h0["ji_star"])
        elif rid == "LR-042":
            if mixed["ke_gates"]:
                g0 = mixed["ke_gates"][0]
                state = "UNKNOWN" if g0["carrier_count"] > 0 else "SUPPORTED"
                ev_ids = g0["evidence_ids"]
                facts = mixed["ke_gates"]
                text = spec.interpretation_template.format(palace=g0["palace"], star=g0["ke_star"])
        elif rid == "LR-044":
            hits = [(t["name"], h) for t in topics_out.values() for h in t["auspicious"]["yong_bu_li_ti_hits"]]
            if hits:
                tname, h0 = hits[0]
                state = "SUPPORTED"
                ev_ids = h0["evidence_ids"]
                facts = [h for _, h in hits[:8]]
                text = spec.interpretation_template.format(topic=tname, submode=h0["submode"])
        elif rid == "LR-045":
            hits = [(t["name"], s) for t in topics_out.values() for s in t["inauspicious"]["structures"]]
            if hits:
                tname, s0 = hits[0]
                state = "SUPPORTED"
                ev_ids = s0["evidence_ids"]
                facts = [s for _, s in hits[:6]]
                text = spec.interpretation_template.format(
                    topic=tname, submode="、".join(s0["yong_bu_li_ti_modes"]), ji_count=s0["ji_count"]
                )
        elif rid == "LR-046":
            cands = [m for t in topics_out.values() for m in t["mixed_candidates_unknown"]]
            state = "UNKNOWN" if cands else "NOT_APPLICABLE"
            if cands:
                ev_ids = cands[0]["evidence_ids"]
                facts = cands[:6]
        elif rid in ("LR-047", "LR-048", "LR-049", "LR-050", "LR-051"):
            state = "SUPPORTED"
            ev_ids = [self.birth_edges["禄"].evidence_id]
            facts = [{"verified_structure": rid}]
        elif rid == "LR-052":
            empties = [self.name_of[b] for b in C.BRANCHES if not self.chart.palaces[b].major()]
            state = "SUPPORTED" if empties else "NOT_APPLICABLE"
            facts = [{"empty_major_palaces": empties}]
        elif rid in ("LR-043", "LR-053", "LR-054", "LR-055", "LR-056", "LR-057", "LR-058"):
            if active_temporal is None:
                if rid in ("LR-053", "LR-054"):
                    state = "SUPPORTED"
                    facts = [{"ju": self.chart.ju, "exit_age_minus_1": self.chart.ju + 9}]
                    if rid == "LR-054":
                        text = spec.interpretation_template.format(exit_age_minus_1=self.chart.ju + 9)
                else:
                    state = "NOT_APPLICABLE"
            else:
                layer_key = pred["layer"]
                positions = active_temporal.get("positions", {})
                pos = positions.get("decadal" if layer_key == "minor_decadal" else layer_key)
                if layer_key == "minor_decadal":
                    is_minor = bool(pos and pos.get("layer") == "minor")
                    state = "SUPPORTED" if is_minor else "NOT_APPLICABLE"
                    if is_minor:
                        text = spec.interpretation_template.format(exit_age_minus_1=self.chart.ju + 9)
                        facts = [pos]
                elif pos is not None and pos.get("available", True):
                    state = "SUPPORTED"
                    facts = [pos]
                    sb = pos.get("soul_branch")
                    ov = pos.get("overlaps_natal_palace")
                    st_use = pos.get("active_stem") or (self.chart.palaces[sb].stem if sb in self.chart.palaces else "")
                    if sb and sb in self.chart.palaces:
                        ev_ids = [self.palace_edges[(sb, "禄")].evidence_id, self.palace_edges[(sb, "忌")].evidence_id]
                        fl = pos.get("flights_to_natal") or {}
                        lu_info = fl.get("禄", {})
                        ji_info = fl.get("忌", {})
                        fl_desc = ""
                        if lu_info and ji_info:
                            fl_desc = f"，飞{st_use}{lu_info.get('star','')}禄→{lu_info.get('target_natal_palace','')}、{st_use}{ji_info.get('star','')}忌→{ji_info.get('target_natal_palace','')}"
                        text = f"{spec.interpretation_template}〔当期定位：{sb}宫·叠本命{ov}({st_use}干){fl_desc}〕"
                else:
                    state = "UNKNOWN" if active_temporal.get("calendar", {}).get("is_leap_month") else "NOT_APPLICABLE"
        elif rid == "LR-065":
            sm = (calibration or {}).get("sun_moon_brightness", {})
            items = sm.get("items", [])
            if items:
                state = "SUPPORTED"
                ev_ids = [self.birth_edges["禄"].evidence_id, self.birth_edges["忌"].evidence_id]
                facts = items
                detail = sm.get("overall", "") + "（" + "；".join(r["summary"] for r in items) + "）"
                text = spec.interpretation_template.format(detail=detail)
        elif rid in ("LR-066", "LR-067", "LR-068", "LR-069", "LR-070", "LR-071", "LR-073", "LR-074", "LR-075", "LR-076", "LR-077", "LR-078", "LR-079", "LR-080", "LR-081"):
            sf_all = [x for grp in (special_formulas or {}).values() for x in grp]
            code_prefixes = {
                "LR-066": ("OBSESSIVE_LOVE_FUDE_JI_P6", "OUTSPOKEN_FIERCE_FUDE_P6_121775", "PEACH_DEVOTED"),
                "LR-067": ("GREAT_WEALTH_FROM_HEAVEN_P15",),
                "LR-068": ("WEALTH_ACCUMULATION_FORWARD_P16", "WEALTH_LEAKAGE_REVERSE_P16"),
                "LR-069": ("STINGY_YET_WASTEFUL_WUQU_P19", "STINGY_WUQU_FUDE_P19"),
                "LR-070": ("SPOUSE_LONG_DISTANCE_SEPARATION_P41",),
                "LR-071": ("SEGMENTED_REMARRIAGE_NOT_DUAL_WIFE_P51", "MULTI_SPOUSE_HOUSEHOLD"),
                "LR-073": ("CHRONIC_BEDRIDDEN_JIE_SIT_117573", "FUMU_CLASH_JIE_ORGAN_RESCUE_117573", "FUMU_CLASH_JIE_ACUTE_CRISIS_117573"),
                "LR-074": ("JIE_SELF_JI_ORGAN_EXCISION_P132",),
                "LR-075": ("SELF_HARM_THREE_CONDITIONS_P78",),
                "LR-076": ("RECURRENT_EYE_DISEASE_121001",),
                "LR-077": ("HEARING_LOSS_TIANTONG_JI_118520", "SPEECH_LISP_STUTTER"),
                "LR-078": ("SENILE_DEMENTIA_RISK_137525", "FILIAL_HELPLESS_CAREGIVER_137525", "FILIAL_UNCRITICAL_137525", "FILIAL_GENUINE_137525"),
                "LR-079": ("UNORTHODOX_OR_SAME_SEX_ROMANCE", "TWO_TIMING_PEACH_DOUBLE"),
                "LR-080": ("OUTSPOKEN_FIERCE_FUDE_P6_121775",),
                "LR-081": ("TANLANG_COLLECTOR_HOBBY_225798",),
            }[rid]
            hits = [x for x in sf_all if x["code"] in code_prefixes]
            if hits:
                state = "SUPPORTED"
                ev_ids = [self.birth_edges["忌"].evidence_id, self.palace_edges[(self.chart.soul, "忌")].evidence_id]
                facts = hits
                detail = "；".join(h["verdict"] for h in hits)
                if rid == "LR-067":
                    text = spec.interpretation_template.format(count=max(3, len(hits) + 2), detail=detail)
                else:
                    text = spec.interpretation_template.format(detail=detail)
            elif rid == "LR-079":
                # 无桃花暗曜冲动破象时，判为清敛守正
                pers_peach_ji = [
                    self.palace_edges[(self.branch_of[p], "忌")]
                    for p in PERSONALITY_PALACES
                    if self.palace_edges[(self.branch_of[p], "忌")].star in {"廉贞", "贪狼"}
                ]
                if not pers_peach_ji:
                    state = "SUPPORTED"
                    ev_ids = [self.palace_edges[(self.chart.soul, "忌")].evidence_id]
                    facts = [{"pattern": "LIUXIAHUI_CLEAN_SELF_RESTRAINT"}]
                    text = "命疾福三宫不化廉贪桃花忌，性格清敛自持，坐怀不乱（hot_124445）。"
        elif rid == "LR-072":
            alerts = ((calibration or {}).get("borrowed_relatives") or {}).get("core_kin_double_ji_alerts", [])
            if alerts:
                state = "SUPPORTED"
                ev_ids = [self.birth_edges["忌"].evidence_id]
                facts = alerts
                detail = "、".join(f"{a['relative_name']}({a['borrowed_ming_palace']})" for a in alerts[:5])
                text = spec.interpretation_template.format(count=len(alerts), detail=detail)
        elif rid == "LR-082":
            soul_stars = {s.name for s in self.chart.palaces[self.chart.soul].stars}
            long_hits = sorted(soul_stars & LONGEVITY_STARS)
            horse_hits = sorted(soul_stars & HORSE_STARS)
            if long_hits or horse_hits:
                state = "SUPPORTED"
                ev_ids = [self.palace_edges[(self.chart.soul, "禄")].evidence_id]
                parts = []
                if long_hits:
                    parts.append(f"命坐寿星【{'、'.join(long_hits)}】主福寿绵长而早年慢热大器晚成")
                if horse_hits:
                    parts.append(f"命坐驿马动星【{'、'.join(horse_hits)}】主思虑奔忙、作息易日夜颠倒")
                facts = [{"longevity_stars": long_hits, "horse_stars": horse_hits}]
                text = spec.interpretation_template.format(detail="；".join(parts))
        elif rid == "LR-083":
            rels = ((calibration or {}).get("borrowed_relatives") or {}).get("items", [])
            if rels:
                state = "SUPPORTED"
                ev_ids = [self.birth_edges["禄"].evidence_id, self.birth_edges["忌"].evidence_id]
                facts = [{"relative_count": len(rels)}]
                text = spec.interpretation_template.format(count=len(rels))
        elif rid == "LR-084":
            twin_mode = self.chart.meta.get("twin_mode")
            has_older = bool(self.chart.meta.get("has_older_same_sex_sibling", False))
            twin_kind = str(self.chart.meta.get("twin_kind", "same_sex"))
            disp = resolve_twin_borrowed_palace(
                self.chart.birth.gender,
                has_older_same_sex_sibling=has_older,
                twin_kind=twin_kind,
            )
            target_pal = disp["borrowed_palace"]
            target_b = self.branch_of[target_pal]
            candidates = {
                "male_no_older_brother": f"兄弟({self.chart.palaces[self.branch_of['兄弟']].stem}{self.branch_of['兄弟']})",
                "male_has_older_brother": f"夫妻({self.chart.palaces[self.branch_of['夫妻']].stem}{self.branch_of['夫妻']})",
                "female_no_older_sister": f"父母({self.chart.palaces[self.branch_of['父母']].stem}{self.branch_of['父母']})",
                "female_has_older_sister": f"福德({self.chart.palaces[self.branch_of['福德']].stem}{self.branch_of['福德']})",
            }
            if twin_mode:
                state = "SUPPORTED"
                ev_ids = [self.palace_edges[(self.chart.soul, "禄")].evidence_id, self.palace_edges[(target_b, "禄")].evidence_id]
                facts = [{"twin_mode": twin_mode, "first_twin": self.chart.soul, "second_twin_palace": target_pal, "second_twin_branch": target_b, "rule_basis": disp["rule_basis"], "four_way_candidates": candidates}]
                text = (
                    f"双胞胎推命已启用（{disp['rule_basis']}）：本盘归属者看原命宫【{self.chart.palaces[self.chart.soul].stem}{self.chart.soul}】，"
                    f"另一双胞胎借【{target_pal}({self.chart.palaces[target_b].stem}{target_b})】立太极重布十二宫，飞化归回原盘合参。"
                )
            else:
                state = "NOT_APPLICABLE"
                facts = [{"twin_mode": None, "default_for_gender": target_pal, "four_way_candidates": candidates}]
                text = (
                    f"本盘未标记双胞胎输入（NOT_APPLICABLE）。若遇双胞胎依《双胞胎》(hot_495045) 四路分派："
                    f"双胞兄弟无兄借{candidates['male_no_older_brother']}、有兄借{candidates['male_has_older_brother']}；"
                    f"双胞姊妹无姐借{candidates['female_no_older_sister']}、有姐借{candidates['female_has_older_sister']}；龙凤胎先验盘定主。"
                )
        elif rid == "LR-085":
            yz = (calibration or {}).get("yangzhai_layout") or {}
            if yz:
                state = "SUPPORTED"
                ev_ids = [self.birth_edges["禄"].evidence_id, self.birth_edges["忌"].evidence_id]
                facts = [{
                    "yang": yz.get("yang_facing_recommendations", []),
                    "yin": yz.get("yin_sitting_recommendations", []),
                    "taboo": yz.get("taboo_facing_warnings", []),
                }]
                text = spec.interpretation_template.format(
                    yang_dirs="、".join(yz.get("yang_facing_recommendations", [])[:3]) or "依命禄宫",
                    yin_dirs="、".join(yz.get("yin_sitting_recommendations", [])[:3]) or "依田宅宫",
                    taboo_dirs="、".join(yz.get("taboo_facing_warnings", [])[:3]) or "生年忌冲位",
                )
        elif rid == "LR-086":
            state = "SUPPORTED"
            ev_ids = [self.birth_edges["禄"].evidence_id]
            facts = [{"guide_count": len(QUESTION_SELECTION_GUIDES)}]
            text = spec.interpretation_template.format(count=len(QUESTION_SELECTION_GUIDES))

        if state == "NOT_APPLICABLE" and "{" in text and "}" in text:
            text = f"本盘未触发「{spec.title}」判定条件（NOT_APPLICABLE）。"

        tier = (
            "conditional_or_disputed"
            if spec.implementation_status != "VERIFIED" or state in ("UNKNOWN", "CONFLICT")
            else "school_rule"
        )
        conc = Conclusion(
            conclusion_id=conc_id,
            rule_id=rid,
            rule_title=spec.title,
            school_id=spec.school_id,
            rule_version=spec.rule_version,
            state=state,
            epistemic_tier=tier,
            polarity=polarity,
            topic_scope=",".join(spec.subject_scope),
            temporal_scope=",".join(spec.temporal_scope),
            text=text,
            evidence_ids=list(dict.fromkeys(ev_ids)),
            supporting_facts=facts,
            opposing_facts=opposing,
            exceptions_triggered=exceptions,
            source_id=spec.source_id,
            source_location=spec.source_location,
        )
        return conc, {"evaluated": True, "state": state, "matched_count": len(facts)}

    def verify_conclusion_backward(self, conclusion: dict[str, Any]) -> dict[str, Any]:
        """后向证明检验器（Backward Goal Verifier）：从原始盘面事实独立复核结论的每条证据边与来源。"""
        errors: list[str] = []
        sources = source_by_id()
        if conclusion["source_id"] not in sources:
            errors.append(f"未知文献来源编号: {conclusion['source_id']}")
        if conclusion["state"] not in CONCLUSION_STATES:
            errors.append(f"非法结论状态: {conclusion['state']}")

        # 逐条核对 evidence_ids 是否在独立重建的边池中真实存在且天干/化星/落宫完全吻合
        for eid in conclusion.get("evidence_ids", ()):
            rec = self.evidence_store.get(eid)
            if rec is None:
                errors.append(f"悬空证据编号: {eid}")
                continue
            if rec["origin_kind"] == "birth":
                expected_star = self.chart.sihua.get(rec["hua"])
                if expected_star != rec["star"]:
                    errors.append(f"生年四化星不符: {rec}")
            elif rec["origin_kind"] == "palace":
                b = rec["source_branch"]
                hop = self.fg.flight(b, rec["hua"])
                if (hop.stem, hop.star, hop.target) != (rec["stem"], rec["star"], rec["target_branch"]):
                    errors.append(f"宫干飞化边复算不一致: {rec}")
        return {
            "ok": not errors,
            "conclusion_id": conclusion["conclusion_id"],
            "rule_id": conclusion["rule_id"],
            "checked_evidence_count": len(conclusion.get("evidence_ids", ())),
            "errors": errors,
        }
