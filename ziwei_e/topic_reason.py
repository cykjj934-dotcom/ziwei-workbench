"""主题约束的多路径推理：在既定太极与体用范围内遍历四化图。

依据（详见 topics.py 与 docs/SOURCE_PROVENANCE.md）：
- 梁氏十二字訣 hot_195757：用歸於體（用宮化象入體宮）、體用合一（體用互化相扣）、
  用不離體（用宮之象须回到主题太极，脱离者列为反证，不计入主题结构）。
- 串连四型：同宮相迫、兩頭見忌、用宮沖體、用宮沖體逢體宮自化忌出；终止三条件：
  不能追（化星不在盘）／重复追（闭环）／逢自化忌出。
- 计数纪律：路径重叠同一关系不重复计；自化忌出不计一忌但仍论象；对宫忌出两头见忌、
  数量相加可续追；追忌不须同星，追禄须同星；追权（同星追权）未取得可核教材前提，
  本引擎只登记为不支持，不续追。
- 不产出概率、吉凶轻重分数；计数仅为「独立来源/路径」的结构性枚举。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import constants as C
from .runtime_coverage import track
from .topics import TopicLens, he_luo_partner


def _hop_key(hop) -> tuple:
    return (hop.source, hop.stem, hop.hua, hop.star, hop.target)


@dataclass(slots=True)
class ReasoningResult:
    lens: TopicLens
    relevant_hops: list[dict]
    origins: list[dict]
    paths: list[dict]
    backward: list[dict]
    linkage: dict[str, list[dict]]
    counterevidence: list[dict]
    unsupported: list[dict]
    counts: dict
    count_basis: str
    sources: list[str]

    def to_dict(self) -> dict:
        return {
            "lens": self.lens.to_dict(),
            "relevant_hops": self.relevant_hops,
            "origins": self.origins,
            "paths": self.paths,
            "backward": self.backward,
            "linkage": self.linkage,
            "counterevidence": self.counterevidence,
            "unsupported": self.unsupported,
            "counts": self.counts,
            "count_basis": self.count_basis,
            "sources": self.sources,
        }


class TopicReasoner:
    """在 Static 之上做主题约束遍历；不修改既有飞星图。"""

    def __init__(self, static):
        self.static = static
        self.chart = static.chart
        self.cfg = static.cfg
        self.fg = static.fg
        self.name_of = static.name_of

    # ---------- 宫位域 ----------
    def _relevant(self, lens: TopicLens) -> set[str]:
        rel = {lens.primary_branch, *lens.use_branches, *lens.paired_branches,
               *lens.secondary_taiji}
        return {b for b in rel if b}

    # ---------- 主遍历 ----------
    def reason(self, lens: TopicLens, *, max_depth: int | None = None) -> ReasoningResult:
        """遍历主题域四化图。

        默认不设静默步数预算：沿用既有 traces 的有限图环检测与教义终止策略
        （化星不在盘／自化／闭环／无合会来源／十二宫安全上限）。显式传入
        ``max_depth`` 才施加预算；被预算截断的路径带 ``truncated=True`` 与
        ``termination_code="caller_limit"``，不得当作完整链。
        """
        relevant = self._relevant(lens)
        primary = lens.primary_branch

        # 1) 主题域内的全部飞化（按独立来源去重）
        seen: set[tuple] = set()
        relevant_hops: list[dict] = []
        origins: dict[tuple, dict] = {}
        for b in C.BRANCHES:
            for hua in C.HUA:
                for hop in self.fg.flights(b, hua):
                    if hop.source not in relevant and hop.target not in relevant:
                        continue
                    key = _hop_key(hop)
                    if key in seen:
                        continue
                    seen.add(key)
                    row = hop.to_dict()
                    row["role"] = lens.body_use(hop.source)
                    row["source_job"] = self.name_of[hop.source]
                    row["target_job"] = self.name_of[hop.target] if hop.target else None
                    row["opposite"] = C.opposite(hop.target) if hop.target else None
                    relevant_hops.append(row)
                    origins.setdefault((hop.source, hop.hua), {"source": hop.source,
                        "source_job": self.name_of[hop.source], "hua": hop.hua,
                        "stars": [], "role": lens.body_use(hop.source)})
                    origins[(hop.source, hop.hua)]["stars"].append(hop.star)

        # 2) 体用连缀分类（梁氏十二字訣）
        linkage = {"use_to_body": [], "body_use_union": [], "opposite_mirror": []}
        detached: list[dict] = []
        body_to_use: set[tuple] = set()
        use_to_body: set[tuple] = set()
        for row in relevant_hops:
            src, tgt = row["source"], row["target"]
            if src in lens.use_branches and tgt == primary:
                linkage["use_to_body"].append(row)
                use_to_body.add((src, tgt))
            elif src == primary and tgt in lens.use_branches:
                body_to_use.add((src, tgt))
            if row["target"]:
                opp = C.opposite(row["target"])
                # 忌沖對宮；祿權科照對宮（各為陰陽，verified-supplements §二）
                mirror_kind = "忌沖" if row["hua"] == "忌" else "祿權科照"
                linkage["opposite_mirror"].append({"hop": row, "mirror": opp,
                                                   "mirror_job": self.name_of[opp],
                                                   "relation": mirror_kind})
            if src in lens.use_branches and tgt not in relevant:
                detached.append(row)

        for (b, u) in body_to_use:
            if (u, b) in use_to_body:
                linkage["body_use_union"].append({"body": b, "use": u,
                                                  "body_job": self.name_of[b],
                                                  "use_job": self.name_of[u]})

        # 3) 反向聚合：入體宮／入中太極的用宮来向（合法回溯）
        inc = self.fg.incoming()
        backward: list[dict] = []
        for target in dict.fromkeys((primary, *lens.secondary_taiji)):
            for hop in inc.get(target, []):
                if hop.source in relevant and hop.source != target:
                    row = hop.to_dict()
                    row["source_job"] = self.name_of[hop.source]
                    row["target_job"] = self.name_of[target]
                    row["backward_role"] = lens.body_use(hop.source)
                    backward.append(row)

        # 4) 主题约束路径：从体宫与用宫出发的转忌／追忌／追禄；域内方纳入主题结构
        paths: list[dict] = []
        for start in dict.fromkeys((primary, *lens.use_branches, *lens.paired_branches)):
            traces = [
                ("禄转忌", self.fg.traces(start, "禄", "忌", single_turn=True)),
                ("追忌(异星可)", self.fg.traces(start, "忌", "忌", max_depth=max_depth)),
                ("追禄(同星)", self.fg.traces(start, "禄", "禄", max_depth=max_depth, same_star=True)),
            ]
            for kind, trs in traces:
                for tr in trs:
                    touched = {step.source for step in tr.steps}
                    if tr.steps and tr.steps[-1].target:
                        touched.add(tr.steps[-1].target)
                    if not touched.intersection(relevant):
                        continue
                    link = self._classify_trace(tr, lens, relevant)
                    paths.append({"kind": kind, "start": start, "start_job": self.name_of[start],
                                  "linkage": link, **tr.to_dict()})

        # 5) 不支持的追化（未取得可核前提）
        unsupported = [{
            "feature": "同星追權",
            "status": "blocked",
            "reason": "未取得独立可核教材定义追权的同星/续转前提；现有仅登记化权落点，不做续追。",
        }]

        # 6) 独立来源计数（结构性枚举，非吉凶评分）
        count_origins = {}
        for (source, hua), agg in origins.items():
            count_origins.setdefault(hua, set()).add(source)
        counts = {hua: len(srcs) for hua, srcs in count_origins.items()}
        counts["distinct_paths"] = len(paths)
        counts["detached_use_links"] = len(detached)
        sources = list(dict.fromkeys(lens.supporting_doctrine + (
            "梁若瑜 hot_195757（串连四型/忌出/停止条件/路径重叠不重计）",
            "qintian verified-supplements §二（忌沖見凶、祿權科照見吉）",
        )))

        track("TOPIC_PATH", proof=bool(paths), query_only=True,
              scope=f"主题:{lens.topic_id}")
        return ReasoningResult(
            lens=lens, relevant_hops=relevant_hops,
            origins=[{"source": v["source"], "source_job": v["source_job"], "hua": v["hua"],
                      "stars": list(dict.fromkeys(v["stars"])), "role": v["role"]}
                     for v in origins.values()],
            paths=paths, backward=backward, linkage=linkage,
            counterevidence=detached, unsupported=unsupported, counts=counts,
            count_basis="仅统计主题域内独立起飞宫与路径条数；路径重叠同一关系不重复计；"
                        "不换算为概率或轻重等级。", sources=sources)

    def _classify_trace(self, tr, lens: TopicLens, relevant: set[str]) -> str:
        steps = tr.steps
        if not steps:
            return "empty"
        first, last = steps[0], steps[-1]
        if last.target == lens.primary_branch:
            return "use_to_body"
        if first.source == lens.primary_branch and last.target in lens.use_branches:
            return "body_to_use"
        if any(h.target in relevant for h in steps if h.target):
            return "within_taiji"
        return "out_of_scope"
