"""高阶飞星运算内核：十二宫有向图 + 转化/追化 + 理则审计 + 忌星棋谱。

纪律（与 ziwei-feixing 技能包一致）：
- 每步飞化保留证据（来源宫/宫干/化星/落宫），同一关系不重复计数；
- 转化链逐式实现，不以单一递归糊弄（转忌不多算一忌；追禄须同星曜、追忌不须）；
- 环路/自化/星不在盘/达深度上限 为四类终止原因，全部显式返回。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import constants as C
from .chart import Chart
from .runtime_coverage import track


@dataclass
class Hop:
    source: str           # 起飞宫支
    stem: str
    hua: str
    star: str
    target: str | None
    is_self: bool = False       # 自化：落回本宫
    is_vis_self: bool = False   # 视同自化：落入对宫

    def to_dict(self) -> dict:
        return {"source": self.source, "stem": self.stem, "hua": self.hua,
                "star": self.star, "target": self.target,
                "self": self.is_self, "vis_self": self.is_vis_self}


@dataclass
class Trace:
    kind: str
    start: str
    steps: list[Hop] = field(default_factory=list)
    termination: str = ""
    note: str = ""
    alternatives: list[Trace] = field(default_factory=list)
    termination_code: str = ""
    truncated: bool = False
    requested_degree: int | None = None

    def to_dict(self) -> dict:
        return {"kind": self.kind, "start": self.start,
                "path": [s.source for s in self.steps] + ([self.steps[-1].target] if self.steps and self.steps[-1].target else []),
                "stars": [s.star for s in self.steps],
                "steps": [s.to_dict() for s in self.steps],
                "termination": self.termination, "note": self.note,
                "termination_code": self.termination_code, "truncated": self.truncated,
                "requested_degree": self.requested_degree,
                "degree_reached": self.requested_degree is not None and len(self.steps) - 1 == self.requested_degree and self.steps[-1].target is not None,
                **({"alternatives": [t.to_dict() for t in self.alternatives]} if self.alternatives else {})}


class FlyingGraph:
    def __init__(self, chart: Chart, school: str | None = None, overrides: dict | None = None):
        self.chart = chart
        self.school = school or chart.school
        self.overrides = chart.meta.get("sihua_overrides", {}) if overrides is None else overrides
        self.table = C.sihua_table(self.school, self.overrides)
        self.star_palace = {s.name: b for b, p in chart.palaces.items() for s in p.stars}

    # ---------------- 基础飞化 ----------------
    def _hop(self, branch, stem, hua, star):
        target = self.star_palace.get(star)
        return Hop(source=branch, stem=stem, hua=hua, star=star, target=target,
                   is_self=(target == branch),
                   is_vis_self=(target is not None and target == C.opposite(branch)))

    def flight(self, branch: str, hua: str) -> Hop:
        stem = self.chart.palaces[branch].stem
        return self._hop(branch, stem, hua, self.table[stem][C.HUA_INDEX[hua]])

    def flights(self, branch: str, hua: str) -> list[Hop]:
        first = self.flight(branch, hua)
        extras = C.EXTRA_JI.get(self.school, {}).get(first.stem, ()) if hua == "忌" else ()
        return [first] + [self._hop(branch, first.stem, hua, star) for star in extras if star != first.star]

    def all_flights(self) -> list[Hop]:
        from .runtime_coverage import track
        track("T017", fired=True, proof=True, scope="计算")
        return [hop for b in C.BRANCHES for h in C.HUA for hop in self.flights(b, h)]

    def flights_by_hua(self, hua: str) -> list[Hop]:
        from .runtime_coverage import track
        track("T025", fired=True, proof=True, scope="计算")
        return [hop for b in C.BRANCHES for hop in self.flights(b, hua)]

    def self_hua(self, branch: str) -> list[Hop]:
        from .runtime_coverage import track
        track("T019", fired=True, proof=True, scope="计算")
        return [h for h in (hop for x in C.HUA for hop in self.flights(branch, x)) if h.is_self]

    def vis_self_hua(self, branch: str) -> list[Hop]:
        from .runtime_coverage import track
        track("T020", fired=True, proof=True, scope="计算")
        return [h for h in (hop for x in C.HUA for hop in self.flights(branch, x)) if h.is_vis_self]

    def centripetal(self, branch: str) -> list[Hop]:
        from .runtime_coverage import track
        track("T021", fired=True, proof=True, scope="计算")
        """向心自化：对宫宫干化星落入本宫。"""
        opp = C.opposite(branch)
        return [h for h in (hop for x in C.HUA for hop in self.flights(opp, x)) if h.target == branch]

    def incoming(self) -> dict[str, list[Hop]]:
        out: dict[str, list[Hop]] = {b: [] for b in C.BRANCHES}
        for hop in self.all_flights():
            if hop.target:
                out[hop.target].append(hop)
        return out

    # ---------------- 转化 / 追化 ----------------
    def traces(self, start: str, first_hua: str, next_hua: str, *,
               max_depth: int | None = None, same_star: bool = False,
               anchor: str | None = None, degree: int | None = None,
               single_turn: bool = False) -> list[Trace]:
        """Explore the finite graph; degree requests a specific symbolic endpoint."""
        if max_depth is not None and not 0 <= max_depth <= len(C.BRANCHES):
            raise ValueError("续飞步数须在 0–12 之间")
        if degree not in (None, 2, 3):
            raise ValueError("多度转忌仅定义二度与三度")
        kind = f"追{next_hua}" if first_hua == next_hua else f"{first_hua}转{next_hua}"
        if degree is not None:
            kind = f"{degree}度转忌"
        output = []

        def finish(steps, code, reason):
            output.append(Trace(kind, start, steps, reason, termination_code=code,
                                truncated=code in ("caller_limit", "safety_limit"), requested_degree=degree))

        def advance(steps, visited, star):
            last = steps[-1]
            continuations = len(steps) - 1
            if last.target is None:
                finish(steps, "missing_target", "化星不在盘")
            elif last.is_self:
                finish(steps, "self", f"自化{last.hua}终止（{last.source}）")
            elif last.target in visited:
                finish(steps, "cycle", f"闭环（回到{last.target}）")
            elif single_turn and continuations == 1:
                finish(steps, "first_turn_end", "已到转忌落宫")
            elif continuations == degree:
                finish(steps, "requested_degree", f"已到第 {degree} 度")
            else:
                choices = [hop for hop in self.flights(last.target, next_hua)
                           if not same_star or hop.star == star]
                if not choices:
                    finish(steps, "no_matching_hop", "断链（无符合条件的续化）")
                elif max_depth is not None and continuations >= max_depth:
                    finish(steps, "caller_limit", f"续飞预算 {max_depth} 步已用完")
                elif continuations >= len(C.BRANCHES):
                    finish(steps, "safety_limit", "触及十二宫图的安全上限")
                else:
                    for hop in choices:
                        advance([*steps, hop], visited | {last.target}, star)

        for hop in self.flights(start, first_hua):
            if not anchor or hop.star == anchor:
                advance([hop], {start}, hop.star)
        from .runtime_coverage import track
        method = "T022" if first_hua != next_hua else {"忌": "T023", "禄": "T024"}.get(next_hua)
        if method:
            track(method, fired=bool(output), proof=bool(output), scope="飞化图遍历")
        return output

    def trace(self, start: str, first_hua: str, next_hua: str, *,
              max_depth: int | None = None, same_star: bool = False,
              degree: int | None = None, single_turn: bool = False) -> Trace:
        lead, *alternatives = self.traces(start, first_hua, next_hua, max_depth=max_depth,
                                         same_star=same_star, degree=degree, single_turn=single_turn)
        lead.alternatives = alternatives
        return lead

    def zhuan_ji(self, start: str, first_hua: str = "禄", max_depth: int | None = None) -> Trace:
        return self.trace(start, first_hua, "忌", max_depth=max_depth, single_turn=True)

    def zhui_ji(self, start: str, max_depth: int | None = None) -> Trace:
        return self.trace(start, "忌", "忌", max_depth=max_depth)

    def zhui_lu(self, start: str, max_depth: int | None = None, *, same_star: bool = True) -> Trace:
        return self.trace(start, "禄", "禄", max_depth=max_depth, same_star=same_star)

    def du_zhuan_ji(self, start: str, degree: int = 2) -> Trace:
        return self.trace(start, "忌", "忌", degree=degree)

    # ---------------- 交会 / 双象 ----------------
    def lu_ji_jiaohui(self) -> list[dict]:
        from .runtime_coverage import track
        track("T026", fired=True, proof=True, scope="计算")
        """禄忌交会：同星曜、不同来源、分别化禄与化忌，且落于同一宫。"""
        inc = self.incoming()
        out = []
        for b, hops in inc.items():
            lu = [h for h in hops if h.hua == "禄"]
            ji = [h for h in hops if h.hua == "忌"]
            for a in lu:
                for d in ji:
                    if a.source == d.source:
                        continue
                    if a.star == d.star:
                        out.append({"palace": b, "palace_name": self.chart.palaces[b].name,
                                    "star": a.star, "lu_from": a.source, "ji_from": d.source,
                                    "type": "同星禄忌交会"})
        return out

    def dual_palace_hua(self) -> list[dict]:
        from .runtime_coverage import track
        track("T027", fired=True, proof=True, scope="计算")
        """同宫双象：两个以上不同来源的化象落入同一宫（不要求同星）。"""
        inc = self.incoming()
        out = []
        for b, hops in inc.items():
            if len(hops) < 2:
                continue
            combos = []
            for i in range(len(hops)):
                for j in range(i + 1, len(hops)):
                    if hops[i].source != hops[j].source:
                        combos.append({
                            "hua_pair": [hops[i].hua, hops[j].hua],
                            "stars": [hops[i].star, hops[j].star],
                            "sources": [hops[i].source, hops[j].source],
                            "same_star": hops[i].star == hops[j].star,
                        })
            if combos:
                out.append({"palace": b, "palace_name": self.chart.palaces[b].name,
                            "combos": combos})
        return out

    # ---------------- 理则审计 ----------------
    def principle_checks(self, decadal_branch: str | None = None) -> list[dict]:
        from .runtime_coverage import track
        track("T030", fired=True, proof=True, scope="计算")
        """理则三/四/五/七/八 的可计算部分。"""
        res = []
        soul_b = self.chart.soul
        soul_opp = C.opposite(soul_b)
        # 理则三/五：十一宫忌冲本命命宫
        natal_ji = self.flights_by_hua("忌")
        eleven_hits = [h for h in natal_ji if h.source != soul_b and h.target == soul_opp]
        track("T031", fired=bool(eleven_hits), proof=bool(eleven_hits), scope="本命十一宫")
        for h in natal_ji:
            if h.target == soul_opp:
                res.append({"rule": "理则三/五", "level": "本命",
                            "desc": f"{self.chart.palaces[h.source].name}({h.source}·{h.stem})忌{h.star}入{soul_opp} → 冲本命命宫",
                            "source": h.source, "star": h.star, "target": h.target, "hua": h.hua})
        # 理则七：飞宫象落入有生年四化之宫（象象碰撞）
        birth_hua_at = {}
        for hua, star in self.chart.birth_transformations():
            b = self.chart.palace_of_star(star)
            if b:
                birth_hua_at.setdefault(b, []).append((hua, star))
        for h in self.all_flights():
            if h.target in birth_hua_at:
                for bh, bs in birth_hua_at[h.target]:
                    res.append({"rule": "理则七", "level": "本命",
                                "desc": f"{self.chart.palaces[h.source].name}飞{h.hua}{h.star}入{self.chart.palaces[h.target].name}"
                                        f"（该宫坐生年{bh}{bs}）→ 象象碰撞",
                                "source": h.source, "target": h.target, "star": h.star, "hua": h.hua,
                                "collision": f"飞{h.hua}+生年{bh}"})
        # 理则八：飞宫象落入自化之宫
        for h in self.all_flights():
            if h.target and self.self_hua(h.target):
                shs = "/".join(x.hua for x in self.self_hua(h.target))
                res.append({"rule": "理则八", "level": "本命",
                            "desc": f"{self.chart.palaces[h.source].name}飞{h.hua}{h.star}入{self.chart.palaces[h.target].name}"
                                    f"（该宫自化{shs}）→ 交易象逢自化象",
                            "source": h.source, "target": h.target, "star": h.star, "hua": h.hua})
        # 理则四：大限同类宫忌冲本命同名宫
        if decadal_branch:
            mapping = self.decadal_palace_names(decadal_branch)
            for job, b in mapping.items():
                # 本命同名宫
                soul_i = C.branch_idx(soul_b)
                job_i = C.PALACE_NAMES.index(job)
                natal_b = C.BRANCHES[(soul_i - job_i) % 12]
                for hop in self.flights(b, "忌"):
                    if hop.target == C.opposite(natal_b):
                        track("T032", fired=True, proof=True, scope="大限")
                        res.append({"rule": "理则四", "level": "大限",
                                    "desc": f"大{job}({b}·{hop.stem})忌{hop.star}入{hop.target} → 冲本命{job}",
                                    "job": job, "source": b, "star": hop.star,
                                    "target": hop.target, "natal_target": natal_b, "hua": "忌", "stem": hop.stem})
        return res

    def decadal_palace_names(self, decadal_branch: str) -> dict[str, str]:
        """大限十二宫职映射：大限命宫在 decadal_branch，逆布。"""
        return {C.PALACE_NAMES[i]: C.shift(decadal_branch, -i) for i in range(12)}

    # ---------------- 忌星棋谱 ----------------
    def patterns(self, decadal_branch: str | None = None) -> list[dict]:
        out = []
        soul = self.chart.soul
        inc = self.incoming()

        qipu_map = {"liuchu": "T037", "liushui": "T038", "xunhuan": "T039", "fangong": "T040",
                    "shifei": "T041", "jiuchan": "T042", "nishui": "T043", "shuixie": "T044",
                    "chaima": "T045", "ruku": "T046", "xieku": "T046", "jueming": "T047", "yiqi": "T048"}
        def add(pid, name, hit, conds, evidence, requires=None):
            from .runtime_coverage import track
            track(qipu_map.get(pid, "QIPU"), fired=bool(hit) if not requires else None,
                  not_applicable=bool(requires), scope="大限")
            out.append({"id": pid, "name": name,
                        "hit": hit,
                        "conditions": [{"desc": d, "ok": ok} for d, ok in conds],
                        "evidence": evidence,
                        "requires": requires or []})

        # 1 流出忌：本宫干化忌落对宫
        hits = [h for h in self.flights_by_hua("忌") if h.target == C.opposite(h.source)]
        add("liuchu", "流出忌", bool(hits),
            [("本宫宫干使对宫之星化忌", bool(hits))],
            [f"{self.chart.palaces[h.source].name}({h.source})忌{h.star}→对宫" for h in hits])

        # 2 流水忌：化忌落非对宫
        flow = [h for h in self.flights_by_hua("忌") if h.target and h.target != C.opposite(h.source)]
        add("liushui", "流水忌", bool(flow),
            [("化忌入非对宫，气如水流向该宫", bool(flow))],
            [f"{self.chart.palaces[h.source].name}忌{h.star}→{self.chart.palaces[h.target].name}" for h in flow[:6]])

        # 3 循环忌：A忌入B 且 B忌入A
        cyc = []
        for h in self.flights_by_hua("忌"):
            if not h.target or h.target == h.source:   # 自化忌不作循环忌
                continue
            cyc.extend((h, back) for back in self.flights(h.target, "忌") if back.target == h.source)
        add("xunhuan", "循环忌", bool(cyc),
            [("两宫互化忌入对方", bool(cyc))],
            [f"{self.chart.palaces[a.source].name}⇄{self.chart.palaces[a.target].name}" for a, _ in cyc])

        # 4 反弓忌：大限命/财/官 化忌冲本命命/官/财
        fan = []
        if decadal_branch:
            dm = self.decadal_palace_names(decadal_branch)
            targets = {"命宫": "命宫", "财帛": "财帛", "官禄": "官禄"}
            for job in targets:
                b = dm[job]
                natal_i = C.PALACE_NAMES.index(job)
                natal_b = C.BRANCHES[(C.branch_idx(soul) - natal_i) % 12]
                fan.extend((job, h) for h in self.flights(b, "忌") if h.target == C.opposite(natal_b))
        add("fangong", "反弓忌", bool(fan),
            [("大限命/财/官化忌冲本命命/官/财", bool(fan))],
            [f"大{job}({h.source}·{h.stem})忌{h.star}→冲本命{job}" for job, h in fan],
            requires=[] if decadal_branch else ["大限宫位"])

        # 5 是非忌：A禄入B，B忌回A（六亲宫）
        shifei = []
        for h in self.flights_by_hua("禄"):
            if not h.target:
                continue
            for back in self.flights(h.target, "忌"):
                if back.target == h.source:
                    pa, pb = self.chart.palaces[h.source].name, self.chart.palaces[h.target].name
                    both_outer = pa in C.SIX_OUTER and pb in C.SIX_OUTER
                    track("T051", evaluated=True, scope="六亲宫分类")
                    if both_outer:
                        shifei.append((h, back, pa, pb))
        add("shifei", "是非忌", bool(shifei),
            [("A化禄入B且B化忌回A", bool(shifei)), ("限六亲宫", bool(shifei))],
            [f"{pa}禄→{pb}，{pb}忌回{pa}" for _, _, pa, pb in shifei])

        # 6 纠缠忌：两忌落对宫互冲
        jis = [h for h in self.flights_by_hua("忌") if h.target]
        chan = []
        for i in range(len(jis)):
            for j in range(i + 1, len(jis)):
                a, b = jis[i], jis[j]
                if a.source != b.source and C.opposite(a.target) == b.target:
                    chan.append((a, b))
        add("jiuchan", "纠缠忌", bool(chan),
            [("两不同宫之忌在对宫互冲", bool(chan))],
            [f"{self.chart.palaces[a.source].name}忌→{a.target} × {self.chart.palaces[b.source].name}忌→{b.target}"
             for a, b in chan[:5]])

        # 7/8 逆水忌 / 水泄忌
        nishui, shuixie = [], []
        birth_ji = [(star, self.star_palace[star]) for hua, star in self.chart.birth_transformations()
                    if hua == "忌" and star in self.star_palace]
        birth_ji_branches = {branch for _, branch in birth_ji}
        for h in hits:  # 流出忌
            if h.source not in (self.chart.branch_by_name("命宫"), self.chart.branch_by_name("财帛"), self.chart.branch_by_name("官禄")):
                continue
            opp = C.opposite(h.source)
            if opp in birth_ji_branches:
                if not self.self_hua(opp):
                    nishui.append(h)
                else:
                    shuixie.append(h)
        add("nishui", "逆水忌", bool(nishui),
            [("命/财/官有流出忌", bool(hits)), ("对宫坐生年忌", bool(birth_ji_branches & {C.opposite(h.source) for h in hits})),
             ("对宫不自化", bool(nishui))],
            [f"{self.chart.palaces[h.source].name}流出忌被对宫生年忌挡回" for h in nishui])
        add("shuixie", "水泄忌", bool(shuixie),
            [("逆水忌型态但对宫有自化", bool(shuixie))],
            [f"{self.chart.palaces[h.source].name}流出忌逢对宫自化→破格" for h in shuixie])

        # Preserve distinct natal stars if the configured table yields two Ji.
        horse = [(star, b) for star, b in birth_ji if b in C.HORSES]
        horse_self = [b for _, b in horse if any(x.hua == "忌" for x in self.self_hua(b))]
        add("chaima", "拆马忌", bool(horse),
            [("生年忌落寅申巳亥四马地", bool(horse)), ("同宫有自化忌", bool(horse_self))],
            [f"生年忌{star}在{b}" for star, b in horse])
        tomb = [(star, b) for star, b in birth_ji if b in C.TOMBS]
        for leaks, name, pid in ((False, "入库忌", "ruku"), (True, "泄库忌", "xieku")):
            selected = [(star, b) for star, b in tomb
                        if bool(any(x.hua == "忌" for x in self.self_hua(b))) == leaks]
            add(pid, name, bool(selected), [("生年忌坐四墓库", bool(tomb)),
                ("有自化忌" if leaks else "无自化忌", bool(selected))],
                [f"生年忌{star}在{b}" for star, b in selected])

        # Older secondary cards supply candidate premises. The original
        # exception order and outcomes have not been established.
        def candidate(pid, name, matches):
            requires = ["棋谱原文条件、例外及适用次序"]
            if not decadal_branch:
                requires.insert(0, "大限宫位")
            conditions = [("旧规则卡的实体宫位结构", bool(matches) if decadal_branch else None)]
            if pid == "jueming":
                conditions.append(("救应前件与例外待原文校对", None))
            add(pid, name, bool(matches), conditions,
                [m["label"] for m in matches], requires=requires)
            out[-1].update(source_grade="secondary_candidate", proof=matches)

        jueming, yiqi = [], []
        if decadal_branch:
            dm = self.decadal_palace_names(decadal_branch)
            guan = self.chart.branch_by_name("官禄")
            checks = (
                (("官禄", "田宅"), soul, soul, True, "本命命宫坐生年忌，大限忌入命"),
                (("迁移", "田宅"), C.opposite(soul), soul, False, "本命命宫未坐生年忌，大限忌冲命"),
                (("迁移", "田宅"), guan, guan, True, "本命官禄坐生年忌，大限忌入官禄"),
            )
            for jobs, target, natal_palace, has_ji, label in checks:
                natal_stars = [star for star, b in birth_ji if b == natal_palace]
                if bool(natal_stars) != has_ji:
                    continue
                jueming.extend({"label": label, "decadal_branch": decadal_branch,
                                "decadal_role": job, "natal_ji_palace": natal_palace,
                                "natal_ji_stars": natal_stars, "flights": [hop.to_dict()]}
                               for job in jobs for hop in self.flights(dm[job], "忌")
                               if hop.target == target)

            natal_lu = self.flight(soul, "禄")
            for ji in self.flights(dm["仆役"], "忌"):
                if not ji.target:
                    continue
                if ji.target == natal_lu.target:
                    yiqi.append({"label": "命禄与大仆忌同落一宫", "decadal_branch": decadal_branch,
                                 "flights": [natal_lu.to_dict(), ji.to_dict()]})
                for self_hop in self.self_hua(ji.target):
                    yiqi.append({"label": "大仆忌入之宫又自化", "decadal_branch": decadal_branch,
                                 "native_friend_palace": ji.target == self.chart.branch_by_name("仆役"),
                                 "flights": [ji.to_dict(), self_hop.to_dict()]})

            all_ji = self.flights_by_hua("忌")
            for lu in self.flights_by_hua("禄"):
                if not lu.target:
                    continue
                for ji in all_ji:
                    if ji.target == C.opposite(lu.target) and ji.source != lu.source and decadal_branch in (lu.target, ji.target):
                        yiqi.append({"label": "禄忌分落对宫，大限行入此线", "decadal_branch": decadal_branch,
                                     "flights": [lu.to_dict(), ji.to_dict()]})
        candidate("jueming", "棋谱候选结构 · T047", jueming)
        candidate("yiqi", "棋谱候选结构 · T048", yiqi)
        return out

    def export_graph(self) -> dict:
        from .runtime_coverage import track
        track("T072", fired=True, proof=True, scope="计算")
        """飞化有向图：节点=十二宫，边=48 飞化（供前端可视化）。"""
        nodes = [{"id": b, "label": f"{self.chart.palaces[b].name}({self.chart.palaces[b].stem}{b})",
                  "palace": self.chart.palaces[b].name, "stem": self.chart.palaces[b].stem}
                 for b in C.BRANCHES]
        edges = [{"source": h.source, "target": h.target, "hua": h.hua, "star": h.star,
                  "self": h.is_self, "vis_self": h.is_vis_self}
                 for h in self.all_flights() if h.target]
        return {"nodes": nodes, "edges": edges,
                "self_hua": {b: [x.hua for x in self.self_hua(b)] for b in C.BRANCHES if self.self_hua(b)}}

    # ---------------- 汇总 ----------------
    def summary(self, decadal_branch: str | None = None) -> dict:
        return {
            "flights": [h.to_dict() for h in self.all_flights()],
            "self_hua": {b: [h.hua for h in self.self_hua(b)] for b in C.BRANCHES if self.self_hua(b)},
            "vis_self_hua": {b: [h.hua for h in self.vis_self_hua(b)] for b in C.BRANCHES if self.vis_self_hua(b)},
            "centripetal": {b: [h.hua for h in self.centripetal(b)] for b in C.BRANCHES if self.centripetal(b)},
            "lu_ji_jiaohui": self.lu_ji_jiaohui(),
            "dual_palace": self.dual_palace_hua(),
            "principles": self.principle_checks(decadal_branch),
            "patterns": self.patterns(decadal_branch),
        }
