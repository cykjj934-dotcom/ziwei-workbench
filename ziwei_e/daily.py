"""每日规则内核：任一时间槽的「全部适用规则」执行、强度定级、证明路径与结构化解释。

这是快引擎（fullscan）与慢引擎（scan）的**唯一规则实现**：
- 同一函数既被 80 年逐日/逐时辰调用，也被单日完整推演调用，避免"快路径漏规则"；
- 每条规则声明：id / 名称 / 传承 / 适用层 / 成立条件 / 证据 / 证明路径 / 来源；
- 强度按 04 §1 分级（L0–L4），层级上限锁死：流日层再叠也只能造"当日事件"。

规则来源（均为已入库的传统条目，见 docs/COVERAGE.md）：
D01 引动生年四化｜D02 同位忌｜D03 多层同星共振｜D04 忌入交会忌宫/最弱宫｜
D05 忌冲生年忌坐宫｜D06 飞化位应期｜D07 流羊陀会忌｜D08 理则八(日层)｜
D09 理则七(日层)｜D10 理则五(各层忌冲本命命宫)｜D11 理则四(大限同名宫)｜
D12 应期漏斗(以忌为锚)｜D13 日命硬冲核心宫
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import constants as C
from .chart import Chart
from .feixing import FlyingGraph
from .rule_engine import RuleEngine
from .runtime_coverage import track, tracker
from .facts import LayerFacts
from .config import PipelineConfig, SchoolConfig
from . import xiang

LAYER_BASE = {"流日": 1, "流月": 2, "流年": 2, "大限": 2, "流时": 1}
CORE = {"命宫", "疾厄", "官禄", "财帛", "夫妻", "田宅"}
HARD = {"冲", "刑", "穿", "破"}
SHORT_LAYERS = ("流日", "流时")
STRUCTURAL_LAYERS = ("流年", "流月", "流日", "流时")
RULE_FAMILIES = {**dict.fromkeys(("D01", "D02", "D04", "D05", "D06", "D07", "D08",
                                  "D09", "D10", "D11", "D15", "D18", "D19", "D21"), "xu"),
                 **dict.fromkeys(("D03", "D14", "D16", "D17", "D20"), "liang"),
                 **dict.fromkeys(("D12", "D13"), "engine")}
TRANSFER_SOURCE = "https://www.transtar-csft-liang.url.tw/hot_118673.html"
JI_TRANSFER_SOURCE = "https://www.transtar-csft-liang.url.tw/hot_cg14919.html"
SECOND_TRANSFER_SOURCE = "https://www.transtar-csft-liang.url.tw/hot_118554.html"

# Explicit activation scopes used by the audit and exposed on slot responses.
ACTIVATION = {"D05": STRUCTURAL_LAYERS, "D08": SHORT_LAYERS, "D09": SHORT_LAYERS,
              "D10": ("流年", "流月", "流日"), "D14": SHORT_LAYERS,
              "D15": ("流月", *SHORT_LAYERS), "D16": SHORT_LAYERS,
              "D17": SHORT_LAYERS, "D18": SHORT_LAYERS, "D19": ("流日",)}


@dataclass(slots=True)
class Signal:
    layer: str
    hua: str
    star: str
    target: str
    target_name: str
    level: int = 0
    flags: list[str] = field(default_factory=list)

    def to_dict(self):
        return {"layer": self.layer, "hua": self.hua, "star": self.star,
                "target": self.target, "target_name": self.target_name,
                "L": self.level, "flags": self.flags}


@dataclass(slots=True)
class RuleHit:
    id: str
    name: str
    school: str
    scope: str
    conditions: list[str]
    evidence: list[str]
    proof: list[dict]
    source: str

    def to_dict(self):
        return {"id": self.id, "name": self.name, "school": self.school, "scope": self.scope,
                "conditions": self.conditions, "evidence": self.evidence,
                "proof": self.proof, "source": self.source}


class Static:
    """按 (命盘, 流派配置) 预计算的静态事实与缓存；键含规则版本、流派、历法配置。"""

    def __init__(self, chart: Chart, cfg: SchoolConfig | None = None):
        self.cfg = cfg or SchoolConfig.from_chart(chart)
        self.chart = chart
        self.fg = FlyingGraph(chart, school=self.cfg.sihua, overrides=self.cfg.overrides)
        self.table = C.sihua_table(self.cfg.sihua, self.cfg.overrides)
        self.star_branch = {s.name: b for b, p in chart.palaces.items() for s in p.stars}
        self.name_of = {b: p.name for b, p in chart.palaces.items()}
        self.stem_of = {b: p.stem for b, p in chart.palaces.items()}
        self.hua_target = {st: {h: (self.table[st][C.HUA_INDEX[h]],
                                    self.star_branch.get(self.table[st][C.HUA_INDEX[h]]))
                                for h in C.HUA} for st in C.STEMS}
        # 生年四化（第五轮缺陷 3 修复）：
        # 此前直接读 chart.sihua（建盘时的流派），当 cfg.sihua 与 chart.school 不同则被污染。
        # 现在：生年四化星由 **cfg 四化表** 按生年干推出，落宫仍在本命盘。
        ystem = chart.birth.year_stem
        if self.cfg.birth_sihua_override:
            ov = dict(self.cfg.birth_sihua_override)
            self.birth_hua = {h: ov.get(h, st) for h, st in zip(C.HUA, self.table[ystem])}
        else:
            self.birth_hua = {h: st for h, st in zip(C.HUA, self.table[ystem])}
        self.birth = {h: (st, self.star_branch.get(st)) for h, st in self.birth_hua.items()}
        self.natal_landing = chart.sihua_landing()
        self.birth_star = {st: h for h, st in self.birth_hua.items()}
        self.birth_rows = [(h, star, target) for h, (star, target) in self.birth.items()]
        self.birth_rows.extend(("忌", star, target) for star, target in self.hua_entries(ystem, "忌")
                               if star not in (self.birth_hua["忌"], self.table[ystem][3]))
        self.birth_ji = {target: star for hua, star, target in self.birth_rows if hua == "忌" and target}
        self.birth_keys = {(h, star, target) for h, star, target in self.birth_rows}
        self.birth_star.update({star: h for h, star, _ in self.birth_rows})
        self.palace_ji_stars = {b: {star for star, _ in self.hua_entries(stem, "忌")}
                                for b, stem in self.stem_of.items()}
        from .advanced import recognition_premises
        self.recognition = list(recognition_premises(chart, self.birth_rows))
        self.birth_at: dict[str, list[tuple[str, str]]] = {}
        for h, s, b in self.birth_rows:
            if b:
                self.birth_at.setdefault(b, []).append((h, s))
        # 宫干飞忌汇入数（交会忌）
        self.incoming_ji = {b: 0 for b in C.BRANCHES}
        for h in self.fg.flights_by_hua("忌"):
            if h.target and not h.is_self:
                self.incoming_ji[h.target] += 1
        mx = max(self.incoming_ji.values())
        # 第五轮审计：若只有 1 宫汇入最多，"最弱宫"会退化为"任意宫"（恒真）。
        # 加阈值：汇入数 ≥ 2 才算交会忌宫（本盘最弱宫汇入 3，符合）。
        self.weakest = {b for b, n in self.incoming_ji.items() if n == mx and mx >= 2}
        # 自化
        self.self_hua = {b: [x.hua for x in self.fg.self_hua(b)] for b in C.BRANCHES}
        self.vis_self = {b: [x.hua for x in self.fg.vis_self_hua(b)] for b in C.BRANCHES}
        if self.cfg.self_hua_mode == "wide":
            for b in C.BRANCHES:
                self.self_hua[b] = sorted(set(self.self_hua[b]) | set(self.vis_self[b]))
        # 本命层算子进入批量路径（同时写入证明链）
        from . import xiang as _xiang
        self.p1 = _xiang.principle_one(self.fg)
        self._turns = {}
        if self.cfg.permits("liang"):
            self._build_transfer_cache()
        self.jiaohui = self.fg.lu_ji_jiaohui()
        self._centripetal = {b: [hop.to_dict() for hop in self.fg.centripetal(b)] for b in C.BRANCHES}
        self._dual_by_palace = {row["palace"]: (len(row["combos"]), row["combos"][0])
                                for row in self.fg.dual_palace_hua()}
        # 硬关系表
        from .layers import relations
        self.hard_rel = {}
        for b in C.BRANCHES:
            rows = []
            for tgt, p in chart.palaces.items():
                if p.name in CORE:
                    r = [x for x in relations(b, tgt) if x in HARD]
                    if r:
                        rows.append((tgt, p.name, "/".join(r)))
            self.hard_rel[b] = rows
        # --- 盘级静态前置：十干忌星可达宫集合（第五轮规则审计）---
        # D05「忌冲生年忌坐宫」在本盘能否成立，取决于生年忌宫的对宫
        # 是否坐有任一十干的忌星。若不可达，该式在本盘**结构上不存在**，
        # 应显式标注而非静默 0 命中（审计：随机 30 盘 53.3% 可达）。
        self.ji_reach = {branch for stem in C.STEMS for _, branch in self.hua_entries(stem, "忌") if branch}
        bji0 = self.birth.get("忌", ("", None))[1]
        self.d05_reachable = any(C.opposite(branch) in self.ji_reach or branch in self.ji_reach
                                 for branch in self.birth_ji)
        self.d05_reach_detail = {
            "birth_ji_palace": bji0, "birth_ji_palaces": sorted(self.birth_ji),
            "opposite": C.opposite(bji0) if bji0 else None,
            "opposite_reachable": bool(bji0) and C.opposite(bji0) in self.ji_reach,
            "same_reachable": bool(bji0) and bji0 in self.ji_reach,
            "ji_reachable_palaces": sorted(self.ji_reach),
        }
        # --- 化分组（09 §3：禄忌族 / 权科族）---
        self.hua_group = {"禄": "禄忌", "忌": "禄忌", "权": "权科", "科": "权科"}
        # --- 大限飞化位应期表：大限宫 J 干化忌 → 落宫 P
        self._dec_cache: dict[str, dict] = {}
        self.engine = RuleEngine(chart, self.fg)
        self.natal_advanced = [r for r in self.engine.summary("本命")["rules"]
                               if self._can_report_advanced(r)]
        # 解释层缓存（按层命宫组合缓存，避免逐日重建）
        self._cai_map = xiang.sanpan(chart, "cai")["palaces"]
        self._naming_cache: dict[tuple, dict] = {}
        self._huigui_cache: dict[tuple, list[str]] = {}
        self.overrides_applied = bool(self.cfg.sihua_overrides) and (
            self.table != C.sihua_table(self.cfg.sihua))
        self.cache_key = (C.RULESET_VERSION, chart.school, self.cfg.key(), chart.birth.year_ganzhi,
                          chart.birth.lunar_month, chart.birth.lunar_day, chart.birth.time_index)

    def _can_report_advanced(self, rule):
        return (rule["status"] == "fired" and self.cfg.permits(rule["school"])
                and (rule["proof"] or rule["school"] == "qipu"))

    def _build_transfer_cache(self):
        """Cache the transfer paths with a new independent premise at every extension."""
        ming = self.chart.soul
        ji_hops = {b: self.fg.flights(b, "忌") for b in C.BRANCHES}

        def corroboration(hop, origin_hua):
            landing = hop.target
            same_star = origin_hua == "禄"
            matches = [{"kind": "生年", "hua": hua, "star": star, "to": target}
                       for hua, star, target in self.birth_rows
                       if target == landing and hua == origin_hua and (not same_star or star == hop.star)]
            origins = (ming, landing) if same_star else (ming,)
            for source in dict.fromkeys(origins):
                if source == hop.source:
                    continue
                for match in self.fg.flights(source, origin_hua):
                    if match.target == landing and (not same_star or match.star == hop.star):
                        matches.append({"kind": "自化" if match.is_self else "命宫直飞", **match.to_dict()})
            return matches

        def continue_path(paths, origin_hua, chain, visited, premises):
            hop = chain[-1]
            anchors = []
            if hop.target is None:
                code = "missing_target"
            elif hop.is_self:
                code = "self"
            elif hop.target in visited:
                code = "cycle"
            else:
                anchors = corroboration(hop, origin_hua)
                if not anchors:
                    code = {1: "first_turn_end", 2: "second_turn_end"}.get(len(chain), "no_matching_anchor")
                elif len(chain) >= len(C.BRANCHES):
                    code = "safety_limit"
                else:
                    for next_hop in ji_hops[hop.target]:
                        continue_path(paths, origin_hua, [*chain, next_hop], visited | {hop.target},
                                      [*premises, anchors])
                    return
            record = {"chain": [step.to_dict() for step in chain], "termination_code": code,
                      "truncated": code == "safety_limit"}
            if premises:
                record.update(second_turn_premises=premises[0], second_turn_source=SECOND_TRANSFER_SOURCE)
                if len(premises) > 1:
                    record["later_turn_premises"] = premises[1:]
            paths.append(record)

        for hua in ("禄", "忌"):
            for origin, hops in ji_hops.items():
                paths = []
                for first in hops:
                    if first.target is not None:
                        continue_path(paths, hua, [first], {origin}, [])
                self._turns[hua, origin] = paths

    def _add_transfer_rules(self, signals, add):
        evidence = {"D14": [], "D16": [], "D17": []}
        seen_lu = set()
        for signal in signals:
            if signal.layer not in SHORT_LAYERS or signal.hua not in ("禄", "忌"):
                continue
            for path in self._turns.get((signal.hua, signal.target), ()):
                proof = {"layer": signal.layer, "hua": signal.hua, "star": signal.star,
                         "to": signal.target, **path}
                evidence["D14" if signal.hua == "忌" else "D16"].append(proof)
                first = path["chain"][0]
                key = (signal.layer, signal.star, first["source"], first["star"], first["target"])
                if signal.hua == "禄" and path.get("second_turn_premises") and key not in seen_lu:
                    seen_lu.add(key)
                    evidence["D17"].append({
                        "layer": signal.layer, "hua": signal.hua, "star": signal.star, "to": signal.target,
                        "chain": [first], "co_arrivals": path["second_turn_premises"], "truncated": False,
                        "termination_code": "same_star_co_arrival",
                    })
        specs = (
            ("D14", "限时追忌", "流日或流时忌落宫续飞一忌，忌可异星"),
            ("D16", "限时禄转忌", "流日或流时禄落宫，以该宫干转忌"),
            ("D17", "限时同星追禄", "禄转忌落点有独立来源的同星禄会合"),
        )
        for rule_id, name, condition in specs:
            proofs = evidence[rule_id]
            if rule_id == "D16" and proofs and tracker() is not None:
                second = any(len(p["chain"]) >= 2 and p["chain"][1]["target"] for p in proofs)
                track("T062", fired=second, proof=second, scope="有条件二度转忌")
            if proofs:
                add(rule_id, name, "liang", "日时", [condition],
                    [p["layer"] + p["hua"] + p["star"] + "→" + p["to"] + "→" +
                     "→".join(hop["star"] + (hop["target"] or "缺星") for hop in p["chain"])
                     for p in proofs], proofs, JI_TRANSFER_SOURCE if rule_id == "D14" else TRANSFER_SOURCE)

    # ---------- 四化落点（含流派变体） ----------
    def hua_entries(self, stem: str, hua: str):
        """一层干的四化落点（含令东来庚干「天相亦化忌」的五化变体）。"""
        star, tgt = self.hua_target[stem][hua]
        yield star, tgt
        if hua == "忌":
            for extra in C.EXTRA_JI.get(self.cfg.sihua, {}).get(stem, ()):
                if extra != star:
                    yield extra, self.star_branch.get(extra)

    # ---------- 大限级缓存 ----------
    def decadal(self, branch: str) -> dict:
        d = self._dec_cache.get(branch)
        if d is None:
            summary = self.engine.summary("大限", branch)
            firing = {r["name"]: r for r in summary["rules"] if r["status"] == "fired"}
            # 飞化位应期：大限各宫干化忌落宫
            yingqi = []
            for i, job in enumerate(C.PALACE_NAMES):
                jb = C.shift(branch, -i)
                for hop in self.fg.flights(jb, "忌"):
                    if hop.target:
                        yingqi.append({"job": job, "branch": jb, "star": hop.star, "target": hop.target,
                                       "target_name": self.name_of[hop.target]})
            d = {"fired": firing, "yingqi": yingqi, "advanced":
                 [r for r in summary["rules"] if self._can_report_advanced(r)]}
            self._dec_cache[branch] = d
        return d

    def signal_keys(self, layers) -> frozenset:
        return frozenset((lf.level, hua, star, target) for lf in layers if lf.level in ("流日", "流时") for hua in C.HUA
                         for star, target in self.hua_entries(lf.stem, hua) if target)

    # ---------- 核心：一个时间槽的全部规则 ----------
    def evaluate(self, layers: list[LayerFacts]) -> dict:
        by = {x.level: x for x in layers if x.available}
        dec, yr, mo, day = by.get("大限"), by.get("流年"), by.get("流月"), by.get("流日")
        hr = by.get("流时")
        signals: list[Signal] = []
        rules: list[RuleHit] = []

        def add(rule_id, name, school, scope, conds, ev, proof, source):
            if not self.cfg.permits(school):
                return
            rules.append(RuleHit(rule_id, name, school, scope, conds, ev, proof, source))
            track(rule_id, fired=True, proof=True, scope=scope)

        # ---- 阶段一：收集全部信号（不计算强度）----
        # 第五轮缺陷 10 修复：此前在逐层循环内即调用 _level()，
        # 此时 ji_targets/star_hua_count 尚未收集完整，强度结论不可靠。
        # 现改为两阶段：阶段一只收集，阶段二统一分级。
        today_layers = [x for x in (dec, yr, mo, day, hr) if x]
        ji_targets: dict[str, list[str]] = {}
        star_hua_count: dict[tuple, list[str]] = {}
        pending: list[tuple] = []          # (layer, hua, star, tgt, flags)
        for lf in today_layers:
            for h in C.HUA:
                for star, tgt in self.hua_entries(lf.stem, h):
                    if not tgt:
                        continue
                    flags = []
                    if star in self.birth_star:
                        flags.append(f"引动生年{self.birth_star[star]}")
                    if tgt in self.birth_at:
                        flags.append("入生年四化宫(" + "/".join(h2 for h2, _ in self.birth_at[tgt]) + ")")
                    star_hua_count.setdefault((star, h), []).append(lf.level)
                    if h == "忌":
                        ji_targets.setdefault(tgt, []).append(lf.level)
                        if self.stem_of.get(tgt) and star in self.palace_ji_stars[tgt]:
                            flags.append("同位忌")
                        elif "忌" in self.self_hua[tgt]:
                            flags.append("同位忌(宫自化忌)")
                        if tgt in self.weakest:
                            flags.append("交会忌宫")
                    pending.append((lf.level, h, star, tgt, flags))

        # ---- 阶段二：统一计算强度（叠忌表此时已完整）----
        signals: list[Signal] = []
        for layer, h, star, tgt, flags in pending:
            lvl = self._level(layer, h, tgt, flags, ji_targets, star_hua_count, (star, h))
            signals.append(Signal(layer, h, star, tgt, self.name_of[tgt], lvl, flags))

        # ---- D01 引动生年四化（第五轮修正）----
        # 原条件只比星名（不比对「化」与落宫），且把背景层算进日规则，命中 98.75%。
        # 修正为：同化 + 落宫 == 生年该化所在宫 + 该层干 != 生年干 + 宫位引动型。
        ystem = self.chart.birth.year_stem
        hits = []
        for s in signals:
            if (s.hua, s.star, s.target) not in self.birth_keys:
                continue
            lf = by.get(s.layer)
            if lf is None or lf.stem == ystem:
                continue                      # 同干复制：零新信息
            hits.append(s)
        # 宫位引动型：限运层命宫走到生年四化宫（走到必有现象，09:95）
        reached = []
        for lf in (yr, mo, day, hr):
            if lf is None:
                continue
            for h2, _st, tgt2 in self.birth_rows:
                if not tgt2:
                    continue
                if lf.soul == tgt2:
                    reached.append((lf.level, h2, tgt2, "命宫走到"))
                else:
                    job_i = C.PALACE_NAMES.index(self.name_of[tgt2])
                    if lf.soul == C.shift(tgt2, job_i):
                        reached.append((lf.level, h2, tgt2, "走到同类宫位"))
        if hits or reached:
            add("D01", "引动生年四化", "xu", "日",
                ["同化同星且落生年该化之宫；该层干≠生年干；或限运层命宫走到生年四化宫"],
                [f"{s.layer}化{s.hua}{s.star}→{s.target_name}（引动生年{s.hua}）" for s in hits]
                + [f"{lv}命宫{h2}→{self.name_of[tg]}（{why}）" for lv, h2, tg, why in reached],
                [{"layer": s.layer, "hua": s.hua, "star": s.star, "to": s.target} for s in hits]
                + [{"layer": lv, "hua": h2, "to": tg, "mode": why} for lv, h2, tg, why in reached],
                "生年为体、飞宫自化为用；09:95 走到必有现象")

        # ---- D02 同位忌（第五轮修正：限流日/流时层，拆两类）----
        # 原条件把背景层也算进「日」规则，且把「宫自化忌」（宫内结构）
        # 与「同位忌」（层忌×宫干忌叠加）混为一谈。修正后分列两类证据。
        same = [s for s in signals if s.layer in ("流日", "流时")
                and ("同位忌" in s.flags or "同位忌(宫自化忌)" in s.flags)]
        if same:
            kind1 = [s for s in same if "同位忌" in s.flags]
            kind2 = [s for s in same if "同位忌(宫自化忌)" in s.flags]
            add("D02", "同位忌", "xu", "日",
                ["流日/流时层忌落宫＝该宫宫干忌星（真同位忌），或该宫自化忌（宫内结构）"],
                [f"{s.layer}忌{s.star}落{s.target_name}"
                 f"（{'真同位忌' if '同位忌' in s.flags else '宫自化忌'}，L{s.level}）" for s in same],
                [{"layer": s.layer, "hua": "忌", "star": s.star, "to": s.target,
                  "kind": "真同位忌" if "同位忌" in s.flags else "宫自化忌"} for s in same],
                "04 §1 放大器：流日忌叠宫干飞忌")

        # ---- D03 多层同星共振（第五轮修正：含生年层、全化种、排除同干复制）----
        # 原条件：① today_layers 不含生年层 → 结构上无法实现「生年+大限+流年」；
        #        ② 只统计「忌」，把五档里最强的「双禄」整档漏掉。
        ystem0 = self.chart.birth.year_stem
        # 生年层纳入统计（生年四化本体）
        cnt2 = {k: list(v) for k, v in star_hua_count.items()}
        for h2, st2, branch in self.birth_rows:
            if branch:
                cnt2.setdefault((st2, h2), []).append("生年")
        res = []
        for k, v in cnt2.items():
            v2 = sorted(set(v))
            # 同干复制排除：该层干 == 生年干 ⇒ 同一四化的重复，零新信息
            v3 = []
            for lv in v2:
                if lv == "生年":
                    v3.append(lv); continue
                lf = by.get(lv)
                if "生年" in v2 and lf is not None and lf.stem == ystem0:
                    continue
                v3.append(lv)
            if len(v3) >= 2:
                res.append((k, v3))
        if res:
            add("D03", "多层同星共振", "liang", "日",
                ["同一星在≥2层（含生年层）得同一化；同干复制不计"],
                [f"{k[0]}{k[1]} 同受 {'+'.join(v)}" for k, v in res],
                [{"star": k[0], "hua": k[1], "layers": v, "to": self.star_branch[k[0]]} for k, v in res],
                "01 §4 三层同星共振：三忌极险/三禄极旺；双层以上即登记")

        # ---- D04 忌入交会忌宫/最弱宫 ----
        weak = [s for s in signals if s.hua == "忌" and "交会忌宫" in s.flags and s.layer in ("流日", "流月", "流时")]
        if weak:
            add("D04", "忌入交会忌宫", "xu", "日", ["流日/流月忌落汇入忌最多之宫"],
                [f"{s.layer}忌{s.star}→{s.target_name}（汇入忌{self.incoming_ji[s.target]}）" for s in weak],
                [{"layer": s.layer, "hua": s.hua, "star": s.star, "to": s.target,
                  "incoming_ji": self.incoming_ji[s.target]} for s in weak],
                "04 §1 放大器")

        # Compare all landed natal Ji, including the second Geng transformation.
        hit = [(sig, birth_target, birth_star) for sig in signals
               if sig.hua == "忌" and sig.layer in ACTIVATION["D05"]
               for hua, birth_star, birth_target in self.birth_rows
               if hua == "忌" and birth_target and sig.target == C.opposite(birth_target)]
        if hit:
            add("D05", "忌冲生年忌坐宫", "xu", "层", ["流层忌落生年忌宫之对宫"],
                [f"{sig.layer}忌{sig.star}→{sig.target_name}，冲生年{star}忌所在{self.name_of[target]}"
                 for sig, target, star in hit],
                [{"layer": sig.layer, "hua": sig.hua, "star": sig.star, "to": sig.target,
                  "chong": target, "natal_star": star} for sig, target, star in hit],
                "04 §1 对宫关系")

        # ---- D06 飞化位应期 ----
        if dec and yr:
            yq = self.decadal(dec.branch)["yingqi"]
            hits6 = []
            for e in yq:
                target, job = e["target"], e["job"]
                if yr.name_at(target) == job:
                    stages = ["流年"]
                    if mo and mo.name_at(target) == job:
                        stages.append("流月")
                        if day and day.name_at(target) == job:
                            stages.append("流日")
                            if hr and hr.name_at(target) == job:
                                stages.append("流时")
                    hits6.append((e, stages))
            if hits6:
                labels = {"流年": "应期年", "流月": "应期月", "流日": "应期日", "流时": "应期时"}
                add("D06", "飞化位应期", "xu", "年",
                    ["大限宫干化忌落点成流年同类宫，较短层逐级验证相同宫职"],
                    [f"大{e['job']}({e['branch']})忌{e['star']}→{e['target_name']}：" +
                     "→".join(labels[stage] for stage in stages) for e, stages in hits6],
                    [{"layer": "大限", "hua": "忌", "star": e["star"], "to": e["target"],
                      "dec_job": e["job"], "from": e["branch"], "stages": stages} for e, stages in hits6],
                    "09 §5 第 5 条应期判据")

        # ---- D07 流羊流陀会流日忌 ----
        if day and yr:
            lu_b = C.LU_BRANCH[yr.stem]
            yang, tuo = C.shift(lu_b, 1), C.shift(lu_b, -1)
            hit = [s for s in signals if s.layer == "流日" and s.hua == "忌" and s.target in (yang, tuo)]
            if hit:
                which = "流羊" if hit[0].target == yang else "流陀"
                add("D07", "流羊陀会流日忌", "xu", "日", ["流年羊/陀与流日忌同宫"],
                    [f"{which}与流日忌{hit[0].star}同落{hit[0].target_name}"],
                    [{"star": "流羊/流陀", "layer": "流日", "to": hit[0].target}],
                    "流羊陀+流忌同宫引动忌星凶性")

        # ---- D08/D09 日层交易象逢自化象/伏象 ----
        h8 = [s for s in signals if s.layer in ACTIVATION["D08"] and s.target in self.self_hua and self.self_hua[s.target]]
        if self.cfg.permits("xu"):
            track("T036", fired=bool(h8), proof=bool(h8), scope="日时")
        if h8:
            add("D08", "交易象逢自化象", "xu", "日时", ["流日或流时化象落入自化之宫"],
                [f"{s.layer}{s.hua}{s.star}入{s.target_name}（自化{'/'.join(self.self_hua[s.target])}）" for s in h8],
                [{"layer": s.layer, "hua": s.hua, "star": s.star, "to": s.target,
                  "self_hua": self.self_hua[s.target]} for s in h8], "理则八")
        h9 = [s for s in signals if s.layer in ACTIVATION["D09"] and s.target in self.birth_at]
        if self.cfg.permits("xu"):
            track("T035", fired=bool(h9), proof=bool(h9), scope="日时")
        if h9:
            add("D09", "交易象逢伏象", "xu", "日时", ["流日或流时化象落入坐生年四化之宫"],
                [f"{s.layer}{s.hua}{s.star}入{s.target_name}（坐生年{'/'.join(h2 for h2, _ in self.birth_at[s.target])}）" for s in h9],
                [{"layer": s.layer, "hua": s.hua, "star": s.star, "to": s.target,
                  "birth_at": [h2 for h2, _ in self.birth_at[s.target]]} for s in h9], "理则七")

        # ---- D10 理则五：各层忌冲本命命宫 ----
        soul_opp = C.opposite(self.chart.soul)
        h10 = []
        for lf in (yr, mo, day):
            if lf:
                h10.extend((lf.level, star, tgt) for star, tgt in self.hua_entries(lf.stem, "忌")
                           if tgt == soul_opp)
        if self.cfg.permits("xu") and any((yr, mo, day)):
            track("T033", fired=bool(h10), proof=bool(h10), scope="动态元太极")
        if h10:
            add("D10", "忌冲本命命宫", "xu", "层", ["某层干化忌落命宫对宫"],
                [f"{lv}忌{st}→{self.name_of[tg]} 冲本命命宫" + ("（命盘意义的犯太岁）" if lv == "流年" else "") for lv, st, tg in h10],
                [{"layer": lv, "hua": "忌", "star": st, "to": tg} for lv, st, tg in h10], "理则五")

        # ---- D11 理则四：大限同名宫忌冲本命同名宫（大限级，常驻）----
        if dec:
            firing = self.decadal(dec.branch)["fired"]
            if "大限同名宫冲本命" in firing:
                r11 = firing["大限同名宫冲本命"]
                p11 = []
                for pp in (r11.get("proof") or []):
                    tgt = pp.get("target") or pp.get("to")
                    if isinstance(tgt, str) and len(tgt) == 1:
                        p11.append({"layer": "大限", "hua": pp.get("hua", "忌"),
                                    "star": pp.get("star", "—"), "to": tgt,
                                    "source": pp.get("source", ""),
                                    "job": pp.get("job", "")})
                add("D11", "大限同名宫冲本命", "xu", "大限", ["大运某宫忌冲本命同名宫"],
                    list(r11["evidence"]), p11, "理则四")

        # ---- D12 应期漏斗（以忌为锚）----
        echo = []
        if day and mo:
            mji = {b for _, b in self.hua_entries(mo.stem, "忌") if b}
            for s in signals:
                if s.layer == "流日" and s.hua == "忌" and (s.target in mji or s.target == mo.soul):
                    echo.append(f"流日忌{s.star}落{('流月忌宫' if s.target in mji else '流月命宫')}{s.target_name}")
            if day.soul in mji:
                echo.append(f"流日命宫=流月忌宫{self.name_of[day.soul]}")
        if echo:
            anchors = []
            for s2 in signals:
                if s2.layer == "流日" and s2.hua == "忌" and (s2.target in mji or s2.target == mo.soul):
                    anchors.append({"layer": "流日", "hua": s2.hua, "star": s2.star,
                                    "to": s2.target, "anchor": "流月忌宫" if s2.target in mji else "流月命宫"})
            if day.soul in mji:
                anchors.append({"layer": "流日", "hua": "命宫", "star": "—",
                                "to": day.soul, "anchor": "日命=月忌"})
            add("D12", "应期漏斗·月日同指", "engine", "日", ["流日忌落流月忌宫/流月命宫 或 日命=月忌"],
                echo, anchors, "应期收窄漏斗：年定有无→月定月份→日定动作")

        # ---- D13 日命硬冲核心宫 ----
        h13 = []
        if day:
            for tgt, nm, rel in self.hard_rel[day.soul]:
                if "冲" in rel.split("/"):
                    h13.append(f"流日命宫{day.soul}冲{nm}")
        if h13:
            h13p = []
            for tgt, nm, rel in self.hard_rel[day.soul]:
                if "冲" in rel.split("/"):
                    h13p.append({"layer": "流日", "hua": "冲", "star": "—", "to": tgt,
                                 "relation": rel, "job": nm})
            add("D13", "日命冲核心宫", "engine", "日", ["流日命宫支与六核心宫支成六冲"],
                h13, h13p, "层间关系（关系不单独成象，仅作条件）")

        if self._turns:
            self._add_transfer_rules(signals, add)

        touched = {s.target for s in signals if s.layer in ACTIVATION["D15"]}
        meetings = [m for m in self.jiaohui if m["palace"] in touched]
        if meetings:
            add("D15", "禄忌交会（同星同宫）", "xu", "月日时",
                ["同星禄忌由不同来源落同宫，流月、流日或流时化象触及该宫"],
                [f"{m['star']}@{m['palace_name']}：禄自{m['lu_from']}、忌自{m['ji_from']}" for m in meetings],
                [{"layer": sig.layer, "hua": sig.hua, "star": m["star"], "to": m["palace"],
                  "activation_star": sig.star, "lu_from": m["lu_from"], "ji_from": m["ji_from"]}
                 for m in meetings for sig in signals
                 if sig.layer in ACTIVATION["D15"] and sig.target == m["palace"]],
                "09 §3 禄忌同组")

        centric = [s for s in signals if s.layer in ACTIVATION["D18"] and self._centripetal[s.target]]
        if centric:
            add("D18", "向心自化落宫参照", "xu", "日时",
                ["流日或流时化象落在本命向心自化宫"],
                [f"{sig.layer}{sig.hua}{sig.star}触及{sig.target_name}的向心自化" for sig in centric],
                [{"layer": sig.layer, "hua": sig.hua, "star": sig.star, "to": sig.target,
                  "centripetal": self._centripetal[sig.target]}
                 for sig in centric],
                "01 自化体系")

        paired = [s for s in signals if s.layer in ACTIVATION["D19"] and s.target in self._dual_by_palace]
        if paired:
            add("D19", "同宫双象结构（流日层）", "xu", "日",
                ["流日化象触及本命同宫的两条不同来源飞化"],
                [f"流日{sig.hua}{sig.star}触及{sig.target_name}的双象结构" for sig in paired],
                [{"layer": sig.layer, "hua": sig.hua, "star": sig.star, "to": sig.target,
                  "pair_count": self._dual_by_palace[sig.target][0],
                  "representative_pair": self._dual_by_palace[sig.target][1]} for sig in paired],
                "09 §3 双象；同宫不同来源为结构前提")

        from .advanced import add_verified
        add_verified(self, signals, add)
        # 未成立规则也计入覆盖（否则"calls"只统计命中，无法审计条件过宽/过窄）
        if tracker() is not None:
            fired_ids = {r.id for r in rules}
            for rid, family in RULE_FAMILIES.items():
                if rid in fired_ids or rid in ("D20", "D21"):
                    continue
                applicable = self.cfg.permits(family) and (rid not in ("D06", "D11") or bool(dec))
                track(rid, fired=False if applicable else None, not_applicable=not applicable, scope="日时")
        max_l = max([s.level for s in signals] + [0])
        return {"signals": signals, "rules": rules, "echo": echo, "max_level": max_l,
                "formed": bool(echo)}

    def _level(self, layer, hua, tgt, flags, ji_targets, star_hua_count, key) -> int:
        """强度分级（04 §1，**工程整理分级，非原著明文体系**）。

        - 背景层（大限/流年/流月）记 0：它们是前置条件，不是当日事件；
        - 当日层（流日/流时）：
            L1 干净宫
            L2 落入生年四化宫
            L3 同位忌 / 交会忌宫 / 与一层背景忌同宫叠
            L4 与≥两层背景忌同宫叠，或冲生年忌坐宫
        """
        if layer in ("大限", "流年", "流月"):
            return 0
        if hua != "忌":
            return 1
        stack = len({lv for lv in ji_targets.get(tgt, ()) if lv != layer})      # 同宫忌的其他层数
        # L4 条件（04 §1）：须「流年/大限忌层参与叠忌」或「忌冲生年忌坐宫」，
        # 且按 §17「层级锁死」，**流日层单独触发不判 L4**（流日只能造当日事件）。
        bg_layers = [lv for lv in ji_targets.get(tgt, []) if lv in ("流年", "大限", "流月")]
        chong_birth_ji = C.opposite(tgt) in self.birth_ji and bool(bg_layers)
        if stack >= 2 or chong_birth_ji:
            return 4
        if stack == 1 or "同位忌" in flags or "同位忌(宫自化忌)" in flags or "交会忌宫" in flags:
            return 3
        if any(f.startswith("入生年四化宫") for f in flags):
            return 2
        return 1


# ---------------- 结构化解释（纯算法，无大模型） ----------------
def explain(static: Static, layers: list[LayerFacts], ev: dict, links: dict | None = None) -> dict:
    """回答：为何成象/谁引动/经过哪些飞化/哪些技法成立/限制条件/与前后运限联系。"""
    by = {x.level: x for x in layers if x.available}
    day = by.get("流日")
    act = [s for s in ev["signals"] if s.layer in ("流日", "流时")]
    bg = [s for s in ev["signals"] if s.layer in ("大限", "流年")]
    mo = [s for s in ev["signals"] if s.layer == "流月"]
    why = []
    for r in ev["rules"]:
        if r.id == "D06":
            narrowed = [line for line, proof in zip(r.evidence, r.proof) if "流月" in proof["stages"]]
            if narrowed:
                why.append(f"{r.name}：" + "；".join(narrowed[:2]))
            continue
        if r.id in ("D01", "D02", "D03", "D04", "D05", "D07", "D12"):
            why.append(f"{r.name}：" + "；".join(r.evidence[:3]))
    limits = []
    if "大限" not in by:
        limits.append("当前年龄无已列大限。需要大限的条件不适用。")
    if not ev["echo"]:
        limits.append("仅流日单点：流日忌未落流月忌宫/流月命宫，月层无呼应（按应期漏斗不构成应期日）")
    if not any("同位忌" in f for s in act for f in s.flags):
        limits.append("无同位忌：流日忌未与宫干忌叠加")
    if static.birth_ji and not any(s.hua == "忌" and C.opposite(s.target) in static.birth_ji for s in act):
        limits.append("不冲生年忌坐宫：未触发 L4")
    bg_same = [s for s in bg if any(a.target == s.target for a in act)]
    pre = [f"{s.layer}{'化'+s.hua+s.star}在{s.target_name}" for s in bg_same]
    # 回归太极：各层命宫为太极时，其关键宫飞忌落点必须按本命宫职释义（梁若瑜）
    huigui = []
    for lf_name in (("大限", "流年", "流月") if static.cfg.permits("liang") else ()):
        lf = by.get(lf_name)
        if not lf:
            continue
        ck = (lf_name, lf.soul)
        got = static._huigui_cache.get(ck)
        if got is None:
            got = []
            for job in ("夫妻", "财帛", "官禄", "疾厄"):
                jb = C.shift(lf.soul, -C.PALACE_NAMES.index(job))
                for r in xiang.huigui_rows(static.chart, static.fg, jb, "忌"):
                    if r.get("landing") is not None:
                        got.append(f"{lf_name}{job}忌{r['star']}→按本命{r['landing_natal']}解")
            static._huigui_cache[ck] = got
        huigui.extend(got)
    day_lf = by.get("流日")
    # 理则六（宫职由小归大）：主名恒取本命宫职；各层名按**该层宫职映射**解析。
    # 第五轮缺陷 5 修复：此前用 (db_ - soul) 取模，与 layers.Layer.make 的
    # 「命宫起逆布」方向相反。现在统一走 LayerFacts.palace_map（唯一映射事实源）。
    db_ = day_lf.soul if day_lf else static.chart.soul
    day_name_row = {"primary_name": static.name_of[db_],
                    "all": [{"layer": "本命", "name": static.name_of[db_]}] + [
                        {"layer": x.level, "name": (x.name_at(db_) if hasattr(x, "name_at")
                                                    else C.PALACE_NAMES[(C.branch_idx(x.soul) - C.branch_idx(db_)) % 12])}
                        for x in layers if x.level in ("大限", "流年", "流月", "流日")]}
    return {
        "formed": ev["formed"],
        "huigui_taiji": huigui,
        "naming": {"primary": day_name_row["primary_name"], "by_layer": day_name_row["all"],
                   "rule": "理则六：重叠宫以时间区间大者命名（本命优先）"},
        "sanpan_cai": static._cai_map.get(day_lf.soul if day_lf else "", ""),
        "max_level": ev["max_level"],
        "level_note": "旧版结构标签，仅供兼容。",
        "trigger": {"day_soul": day.soul if day else None,
                    "day_ganzhi": day.ganzhi if day else None,
                    "day_soul_in_natal": static.name_of.get(day.soul) if day else None},
        "why": why,
        "techniques": [f"{r.id} {r.name}" for r in ev["rules"]],
        "active": [s.to_dict() for s in act],
        "month_context": [s.to_dict() for s in mo],
        "preconditions": pre,          # 前置条件：大限/流年层已在同宫有象
        "limits": limits,              # 不成立/限制原因
        "background": [f"{s.layer}{s.hua}{s.star}→{s.target_name}" for s in bg],
        "links": links or {},
        "disclaimer": "以上为传统斗数规则推演出的象义候选与条件，不是现实事件断言。",
    }
