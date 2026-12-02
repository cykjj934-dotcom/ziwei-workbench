"""符号核引擎：在既定主题与太极下，从完整四化图构造结构化证据核。

与既有规则命中的区别：
- 不把各自独立命中的规则任意拼接；每个多前提结构（超边）只连接类型化、已核验的证据节点。
- 证据关系类型化：supports（支持）／corroborates（独立来源会同）／combo（兼容组合）／
  excludes（排除）／alternative（未决替代）。
- 例外、反证、未决替代与缺失前提单列；正反证明均可执行复算，不是手写说明文字。
- 流派隔离：家族未放行的证据不进入核；每个节点/边/证明/前提/组合都按所属教义与配置门控。
- 悬空结构（绑不到实际证据节点）一律拒绝，记入未决/反证，不生成空前提超边。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import constants as C
from .config import FAMILY_KIND, FAMILY_LABELS
from .runtime_coverage import track
from .topics import TopicLens
from .topic_reason import ReasoningResult


@dataclass(slots=True)
class EvidenceNode:
    node_id: str
    kind: str
    label: str
    payload: dict
    school: str
    source: str

    def to_dict(self) -> dict:
        return {"node_id": self.node_id, "kind": self.kind, "label": self.label,
                "payload": self.payload, "school": self.school, "source": self.source}


@dataclass(slots=True)
class HyperEdge:
    edge_id: str
    relation: str
    node_ids: list[str]
    premise_summary: str
    school: str
    sources: list[str]
    origin_ids: list[str] = field(default_factory=list)   # 独立来源节点/宫位身份
    path_deps: list[str] = field(default_factory=list)    # 路径依赖（链上节点）
    exceptions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"edge_id": self.edge_id, "relation": self.relation,
                "node_ids": self.node_ids, "origin_ids": self.origin_ids,
                "path_deps": self.path_deps, "premise_summary": self.premise_summary,
                "school": self.school, "sources": self.sources, "exceptions": self.exceptions}


@dataclass(slots=True)
class Proof:
    structure_id: str
    title: str
    why_applies: str
    premises: list[dict]
    relevant_paths: list[dict]
    excluded_paths: list[str]
    exceptions: list[str]
    missing_conditions: list[str]
    sources: list[str]
    why_not: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"structure_id": self.structure_id, "title": self.title,
                "why_applies": self.why_applies, "premises": self.premises,
                "relevant_paths": self.relevant_paths, "excluded_paths": self.excluded_paths,
                "exceptions": self.exceptions, "missing_conditions": self.missing_conditions,
                "why_not": self.why_not, "sources": self.sources}


@dataclass(slots=True)
class TopicKernel:
    lens: TopicLens
    nodes: list[EvidenceNode]
    edges: list[HyperEdge]
    positive: list[Proof]
    negative: list[Proof]
    counterevidence: list[dict]
    unresolved: list[dict]
    school_audit: list[dict]
    sources: list[str]

    def to_dict(self) -> dict:
        return {"lens": self.lens.to_dict(),
                "nodes": [n.to_dict() for n in self.nodes],
                "edges": [e.to_dict() for e in self.edges],
                "positive_proofs": [p.to_dict() for p in self.positive],
                "negative_proofs": [p.to_dict() for p in self.negative],
                "counterevidence": self.counterevidence,
                "unresolved": self.unresolved,
                "school_audit": self.school_audit,
                "sources": self.sources}


def _condition(name: str, satisfied: bool, detail: str) -> dict:
    return {"condition": name, "satisfied": satisfied, "detail": detail}


class KernelBuilder:
    def __init__(self, static):
        self.static = static
        self.chart = static.chart
        self.cfg = static.cfg
        self.name_of = static.name_of

    # ---------- 事实节点 ----------
    def _natal_facts(self, relevant: set[str]) -> list[EvidenceNode]:
        nodes: list[EvidenceNode] = []
        for i, (hua, star, target) in enumerate(self.static.birth_rows):
            if not target or target not in relevant:
                continue
            nodes.append(EvidenceNode(
                f"natal-{i}", "natal", f"生年{hua}{star}坐{self.name_of[target]}",
                {"hua": hua, "star": star, "palace": target, "job": self.name_of[target]},
                "engine", "生年四化（体，先天定数）"))
        return nodes

    def _flight_nodes(self, reasoning: ReasoningResult) -> list[EvidenceNode]:
        nodes: list[EvidenceNode] = []
        for i, hop in enumerate(reasoning.relevant_hops):
            nodes.append(EvidenceNode(
                f"flight-{i}", "flight",
                f"{hop['source_job']}{hop['hua']}{hop['star']}→{hop['target_job'] or '缺星'}",
                hop, "engine", "飞宫/自化（用，后天变数；释义家族见所属超边）"))
        return nodes

    @staticmethod
    def _hop_key(row: dict) -> tuple:
        return (row["source"], row["stem"], row["hua"], row["star"], row["target"])

    # ---------- 主构建 ----------
    def build(self, lens: TopicLens, reasoning: ReasoningResult) -> TopicKernel:
        relevant = {lens.primary_branch, *lens.use_branches, *lens.paired_branches,
                    *lens.secondary_taiji}
        nodes = self._natal_facts(relevant) + self._flight_nodes(reasoning)
        node_by_key: dict[tuple, str] = {}
        node_by_identity: dict[tuple, str] = {}
        for n in nodes:
            if n.kind == "flight":
                node_by_key[self._hop_key(n.payload)] = n.node_id
                p = n.payload
                node_by_identity[(p["source"], p["hua"], p["star"], p["target"])] = n.node_id

        def bind(row: dict) -> str | None:
            return node_by_key.get(self._hop_key(row))

        edges: list[HyperEdge] = []
        positive: list[Proof] = []
        negative: list[Proof] = []
        unresolved: list[dict] = []

        # 流派隔离：梁氏體用链与会同结构仅在 cfg 放行 liang 时进入正向核。
        liang_ok = self.cfg.permits("liang")
        school_check = _condition("liang_family_permitted", liang_ok,
                                  "配置放行 liang 家族" if liang_ok else "当前配置未放行 liang 家族")

        if not liang_ok:
            excluded_rows = reasoning.linkage["use_to_body"] + reasoning.linkage["body_use_union"]
            negative.append(Proof(
                "N-school-body_use", "梁氏體用链（流派未放行）",
                "梁氏體用前提在当前配置下未放行，相关结构不进入正向核。",
                [{"excluded": "use_to_body/body_use_union", "rows": excluded_rows}],
                [], [], [],
                ["切换到放行 liang 的配置（compiled + documented）后重新评估。"],
                ["梁若瑜 hot_195757"], why_not=[school_check]))

        # E1 用歸於體：用宮飞化入體宮（梁氏）
        use_to_body = reasoning.linkage["use_to_body"] if liang_ok else []
        for i, row in enumerate(use_to_body):
            nid = bind(row)
            if nid is None:
                unresolved.append({"structure": f"E1-{i}", "reason": "dangling",
                                   "detail": "用歸於體边绑不到对应飞化节点，拒绝生成"})
                continue
            edge = HyperEdge(
                f"E1-{i}", "use_to_body", [nid],
                f"用宮{row['source_job']}化{row['hua']}{row['star']}入體宮{self.name_of[row['target']]}",
                "liang", ["梁若瑜 hot_195757（用歸於體）"],
                origin_ids=[row["source"]])
            edges.append(edge)
            positive.append(Proof(
                edge.edge_id, "用歸於體",
                "用宮之象回到主太極體宮，符合「用歸於體」的梁氏前提。",
                [{"node_id": nid, "hop": row, "role": "use→body"}],
                [p for p in reasoning.paths if p["linkage"] == "use_to_body"],
                [f"{p['kind']}@{p['start_job']}（主题域外，排除）"
                 for p in reasoning.paths if p["linkage"] == "out_of_scope"],
                [], ["追权续转未取得可核前提，本结构不含追权链。"], edge.sources,
                why_not=[school_check,
                         _condition("hop_node_bound", True, "用宮飞化节点已绑定")]))

        # E2 體用合一：體用互化相扣（梁氏；双向边都必须绑定到实际节点）
        hop_index = {(h["source"], h["target"]): h for h in reasoning.relevant_hops}
        for i, pair in enumerate(reasoning.linkage["body_use_union"] if liang_ok else []):
            b, u = pair["body"], pair["use"]
            body_hop = hop_index.get((b, u))
            use_hop = hop_index.get((u, b))
            body_nid = bind(body_hop) if body_hop else None
            use_nid = bind(use_hop) if use_hop else None
            if body_nid is None or use_nid is None:
                unresolved.append({"structure": f"E2-{i}", "reason": "dangling",
                                   "detail": f"體用合一缺双向节点：body→use={body_nid}, use→body={use_nid}"})
                continue
            edge = HyperEdge(
                f"E2-{i}", "body_use_union", [body_nid, use_nid],
                f"體宮{pair['body_job']}與用宮{pair['use_job']}互化相扣",
                "liang", ["梁若瑜 hot_195757（體用合一）"],
                origin_ids=[b, u], path_deps=[body_nid, use_nid])
            edges.append(edge)
            positive.append(Proof(
                f"E2-{i}", "體用合一",
                "體宮與用宮雙向飞化皆在主題域內，符合「體用合一」。",
                [{"node_id": body_nid, "hop": body_hop, "role": "body→use"},
                 {"node_id": use_nid, "hop": use_hop, "role": "use→body"}],
                [p for p in reasoning.paths if p["linkage"] in ("use_to_body", "body_to_use")],
                [], [], ["單向飞化不構成體用合一；反向用宮未回體者列入反證。"],
                ["梁若瑜 hot_195757（體用合一）"],
                why_not=[school_check,
                         _condition("bidirectional_bound", True, "双向飞化节点均已绑定")]))

        # E3 獨立來源會同（梁氏）：祿按同星子群；忌/權/科不要求同星
        if liang_ok:
            by_landing: dict[str, list[dict]] = {}
            for row in reasoning.relevant_hops:
                if row["target"]:
                    by_landing.setdefault(row["target"], []).append(row)
            e3 = 0
            for landing, rows in by_landing.items():
                subgroups: dict[tuple, list[dict]] = {}
                for r in rows:
                    key = (r["hua"], r["star"]) if r["hua"] == "祿" else (r["hua"],)
                    subgroups.setdefault(key, []).append(r)
                for (hua, *star), group in subgroups.items():
                    sources = {r["source"] for r in group}
                    if len(sources) < 2:
                        unresolved.append({"structure": f"E3-{landing}-{hua}{star[0] if star else ''}",
                                           "reason": "single_origin",
                                           "detail": "独立来源不足两个，不构成会同"})
                        continue
                    bound = [(r, bind(r)) for r in group]
                    node_ids = [nid for _, nid in bound if nid]
                    if len(node_ids) < 2:
                        unresolved.append({"structure": f"E3-{landing}-{hua}",
                                           "reason": "dangling", "detail": "会同节点绑定不足"})
                        continue
                    star_label = star[0] if star else "异星可"
                    edges.append(HyperEdge(
                        f"E3-{e3}", "corroborates", node_ids,
                        f"{self.name_of[landing]}有 {len(sources)} 个独立来源化{hua}（{star_label}）",
                        "liang", ["梁若瑜 hot_195757（独立来源；追禄同星）"],
                        origin_ids=sorted(sources)))
                    e3 += 1

        # E4 兼容组合：既有双象/禄忌交会结构落在主题域内（家族放行才纳入）
        combos = self._domain_combos(relevant)
        for i, combo in enumerate(combos):
            lu_node = node_by_identity.get((combo["lu_from"], "禄", combo["star"], combo["palace"]))
            ji_node = node_by_identity.get((combo["ji_from"], "忌", combo["star"], combo["palace"]))
            if lu_node is None or ji_node is None:
                unresolved.append({"structure": f"E4-{i}", "reason": "dangling",
                                   "detail": "祿忌交会两端节点未全部绑定"})
                continue
            edges.append(HyperEdge(
                f"E4-{i}", "combo", [lu_node, ji_node], combo["summary"], combo["school"],
                combo["sources"], origin_ids=[combo["lu_from"], combo["ji_from"]],
                path_deps=[lu_node, ji_node], exceptions=combo.get("exceptions", [])))

        # 反证：用宮脱离主題太極
        for row in reasoning.counterevidence:
            negative.append(Proof(
                f"N-detach-{row['source']}-{row['hua']}", "用離體（反证）",
                "用宮飞化未回到主題太極，按「用不離體」不计入主題正向结构。",
                [{"hop": row}], [], [], [],
                ["若该用宫在其他主题下成为体宫，需在该主题透镜下重新评估。"],
                ["梁若瑜 hot_195757（用不離體）"],
                why_not=[_condition("returns_to_body", False, "用宮落点不在主题太極域内")]))

        # 未决替代：路径 alternatives / 终止于缺前提
        for path in reasoning.paths:
            for alt in path.get("alternatives", []):
                unresolved.append({"path": path["kind"], "alternative": alt,
                                   "reason": "并列续化分支，未在当前主题前提内选定端点"})
            if path["termination_code"] in ("missing_target", "no_matching_hop"):
                unresolved.append({"path": path["kind"], "code": path["termination_code"],
                                   "reason": "化星不在盘或无符合条件续化，链条终止"})
            if path.get("truncated"):
                unresolved.append({"path": path["kind"], "code": path["termination_code"],
                                   "reason": "显式预算截断；该路径不视为完整链"})

        # 流派审计：登记算子的诚实呈现
        school_audit = []
        audit_notes = {
            "cai": "部分结构算子已实现（T049–T053）；高阶秘仪 T061 正文未取得，保持 blocked。",
            "he_luo": "待证子集（T059/T060 partial）；理数应用缺可核原典，不展开断法。",
        }
        for family, kind in FAMILY_KIND.items():
            school_audit.append({
                "family": family, "kind": kind, "label": FAMILY_LABELS[family],
                "permitted": self.cfg.permits(family),
                "note": audit_notes.get(family, "")})

        sources = list(dict.fromkeys(reasoning.sources + [
            "qintian glossary/03/05（生年為體、飛宮自化為用）",
            "qintian 09-dual-symbol（雙象組合；單象不湊雙象）"]))

        track("KERNEL", proof=bool(edges), query_only=True,
              scope=f"主题:{lens.topic_id}")
        return TopicKernel(lens=lens, nodes=nodes, edges=edges, positive=positive,
                           negative=negative, counterevidence=reasoning.counterevidence,
                           unresolved=unresolved, school_audit=school_audit, sources=sources)

    def _domain_combos(self, relevant: set[str]) -> list[dict]:
        out: list[dict] = []
        if not self.cfg.permits("liang"):
            return out
        for row in self.static.jiaohui:
            if row["palace"] not in relevant:
                continue
            out.append({"summary": f"同星{row['star']}祿忌會聚於{row['palace_name']}",
                        "school": "liang", "sources": ["既有 lu_ji_jiaohui 结构"],
                        "lu_from": row["lu_from"], "ji_from": row["ji_from"],
                        "palace": row["palace"], "star": row["star"],
                        "exceptions": ["不同星曜的祿忌不構成本會聚"]})
        return out
