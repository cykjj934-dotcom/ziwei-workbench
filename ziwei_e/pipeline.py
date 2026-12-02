"""统一执行链（唯一正式执行入口）。

第五轮架构重构的核心。本模块把原先分散在 scan.py / fullscan.py / fastscan.py /
daily.py 里的四套独立推演口径，收敛为一条链：

    统一配置 → 本命事实 → 六层运限事实 → 原子规则 → 高阶组合 → 时序关系
             → 证明图 → 结构化象义 → 持久化 → 软件查询

分层职责（每个模块只有一个职责，禁止互相复制命理计算）：
- ``config``      唯一配置事实源（``PipelineConfig``），所有口径参数集中于此。
- ``facts``       本命事实 + 六层运限事实（``LayerFacts`` 单一结构，含宫职映射）。
- ``atoms``       原子规则（D01–D15），逐条声明条件/证据/证明/来源。
- ``composites``  高阶组合（``compose.py``），类型化连接条件，禁止字符串包含判定。
- ``temporal``    时序关系（前后状态转换、跨层跨时间关联）。
- ``pipeline``    本文件：把上述串成一次 ``execute()``，产出 ``SlotResult``。

兼容性说明：
- ``scan.py``  降级为本模块的**兼容接口**（只做数据形状转换，不含命理计算）。
- ``fastscan.py`` 只负责底层索引与预计算（不含规则判定）。
- ``fullscan.py`` 负责批量区间调度，调用本模块。
- ``api.py``/``cli.py``/``web`` 全部只经由本模块，不再有第二种推演口径。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from collections import OrderedDict

from . import constants as C
from .calendar import SHICHEN, ganzhi_of_year, lichun_at, lichun_year, shichen_index
from .chart import Chart
from .facts import LayerFacts, palace_roles
from .config import PipelineConfig, SchoolConfig
from . import xiang


# ============================================================================
# 一、统一配置（唯一事实源）
# ============================================================================
@dataclass(slots=True)
class SlotResult:
    """一个时间槽（某日某时辰）的完整推演结果。"""

    date: str
    slot: str                      # "日" 或 "子"/"丑"…（时辰）
    age: int
    layers: list[LayerFacts]
    signals: list = field(default_factory=list)
    rules: list = field(default_factory=list)
    combos: list = field(default_factory=list)
    echo: list = field(default_factory=list)
    max_level: int = 0
    chain: list = field(default_factory=list)
    explanation: dict | None = None
    proof: list = field(default_factory=list)
    temporal_events: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"date": self.date, "slot": self.slot, "age": self.age,
                "layers": {f.level: f.to_dict() for f in self.layers},
                "signals": [s.to_dict() for s in self.signals],
                "rules": [r.to_dict() for r in self.rules],
                "combos": [c.to_dict() for c in self.combos], "echo": self.echo,
                "max_level": self.max_level, "chain": self.chain,
                "explanation": self.explanation, "proof": self.proof,
                "temporal_events": [event.to_dict() for event in self.temporal_events]}

    @property
    def formed(self) -> bool:
        return bool(self.echo)


# ============================================================================
# 三、引擎：统一执行
# ============================================================================
class Pipeline:
    """唯一正式执行引擎。

    一次 ``execute()`` 完成：本命事实 → 六层运限事实 → 原子规则 → 高阶组合
    → 时序关系 → 证明图 → 结构化象义。API / CLI / Web / 批量全部经由此处。
    """

    def __init__(self, chart: Chart, cfg: PipelineConfig | None = None,
                 start: date | None = None, end: date | None = None):
        self.cfg = cfg or PipelineConfig.from_chart(chart)
        self.chart = chart = self.cfg.effective_chart(chart)
        self.start = start
        self.end = end
        self.table = C.sihua_table(self.cfg.sihua, self.cfg.overrides)
        self.name_of = {b: p.name for b, p in chart.palaces.items()}
        self.stem_of = {b: p.stem for b, p in chart.palaces.items()}
        self.star_branch = {s.name: b for b, p in chart.palaces.items() for s in p.stars}
        self._layer_cache = OrderedDict()
        self._age_cache = {}
        self._roles = {b: palace_roles(b) for b in C.BRANCHES}
        self._star_cache = {}
        self._overlaps = {}
        self._previous_keys = {}
        self._dec_cache: dict[str, dict] = {}
        from .daily import Static
        self.static = Static(chart, self.cfg)
        self.fg = self.static.fg


    # ---------------- 配置有效性自检 ----------------
    def assert_effective(self) -> list[str]:
        """确认每个配置字段都真正进入计算（第五轮缺陷 13）。

        返回未生效字段列表（应为空）。
        """
        problems = []
        if self.cfg.sihua != self.chart.school:
            # 流派必须生效：核对四化表来源
            if self.fg.table != C.sihua_table(self.cfg.sihua, self.cfg.overrides):
                problems.append("sihua 未进入计算")
        if self.cfg.sihua_overrides and not self.static.overrides_applied:
            problems.append("sihua_overrides 未进入计算")
        if self.cfg.liunian_divide not in ("lunar", "lichun"):
            problems.append("liunian_divide 非法")
        if self.cfg.monthly_method not in ("doujun", "zhixing", "liang"):
            problems.append("monthly_method 非法")
        if self.cfg.liuri_method not in ("zhi", "tradition", "liang_from_month", "iztro_from_month"):
            problems.append("liuri_method 非法")
        if self.cfg.day_boundary not in ("zi23", "zi00"):
            problems.append("day_boundary 非法")
        if self.cfg.self_hua_mode not in ("strict", "wide"):
            problems.append("self_hua_mode 非法")
        return problems

    # ---------------- 运限事实 ----------------
    def _lunar(self, d: date):
        from .fastscan import LunarIndex
        if not hasattr(self, "_li") or d.year not in self._lunar_years:
            lo = min(d.year, self.start.year if self.start else d.year) - 1
            hi = max(d.year, self.end.year if self.end else d.year) + 1
            self._lunar_years = range(lo, hi + 1)
            self._li = LunarIndex(lo, hi)
        return self._li.of(d)

    def layer_facts(self, d: date, *, annual_year: int | None = None) -> list[LayerFacts]:
        """Daily facts, using noon for the Li Chun boundary."""
        key = (d, annual_year)
        hit = self._layer_cache.get(key)
        if hit is not None:
            return hit
        ly, lm, ld, leap = self._lunar(d)
        m = lm + int(leap and self.chart.birth.fix_leap and ld > 15)
        birth = self.chart.birth
        if self.cfg.liunian_divide == "lichun":
            year = annual_year if annual_year is not None else lichun_year(datetime.combine(d, time(12)))
            age = year - lichun_year(birth.effective_dt) + 1
        else:
            year, age = ly, ly - birth.lunar_year + 1
        ys = ganzhi_of_year(year)
        ys_stem, ys_branch = ys
        # --- 大限 ---
        if age not in self._age_cache:
            dec = self.chart.decadal_at_age(age)
            self._age_cache[age] = dec
        dec = self._age_cache[age]

        pmap = self._roles.__getitem__

        natal = self.chart.palaces
        if dec:
            db, ds = dec["branch"], dec["stem"]
            dec_lf = LayerFacts("大限", ds, db, db, ds + db, pmap(db), self.mutagen(ds),
                                self._decadal_stars(ds, db), age, 1, {"age_range": dec["range"]})
        else:
            reason = "尚未起大限" if age < self.chart.ju else "超出已列大限"
            dec_lf = LayerFacts("大限", "", "", "", age=age, index=1, extra={"reason": reason})
        y_lf = LayerFacts(
            level="流年", stem=ys_stem, branch=ys_branch, soul=ys_branch,
            ganzhi=ys, palace_map=pmap(ys_branch), index=2, age=age,
            mutagen=self.mutagen(ys_stem),
            stars=self._year_stars(ys_stem, ys_branch), extra={"year": year})
        # --- 流月 ---
        tiger = C.WUHU[ys_stem]
        mstem = C.STEMS[(C.STEMS.index(tiger) + m - 1) % 10]
        mbranch = C.shift("寅", m - 1)
        doujun = C.shift(self.chart.doujun_birth, C.branch_idx(ys_branch) - C.branch_idx(birth.year_branch))
        from .runtime_coverage import track
        track("T012", fired=True, proof=False, scope="流月")
        track("T080", fired=True, scope=f"流月定位/{self.cfg.monthly_method}")
        track("T013", fired=True, proof=False, scope="流层四化")
        month_basis = {}
        if self.cfg.monthly_method == "doujun":
            msoul = C.shift(doujun, m - 1)
        elif self.cfg.monthly_method == "zhixing":
            msoul = C.shift(ys_branch, m - 1)
        else:  # 梁氏：取本命寅宫之宫职，转到当年同宫职为正月。
            job_at_yin = natal["寅"].name
            first_month = C.shift(ys_branch, -C.PALACE_NAMES.index(job_at_yin))
            msoul = C.shift(first_month, m - 1)
            month_basis = {"natal_yin_job": job_at_yin, "annual_first_month": first_month}
        mo_lf = LayerFacts(
            level="流月", stem=mstem, branch=mbranch, soul=msoul,
            ganzhi=mstem + mbranch, palace_map=pmap(msoul), index=3, age=age,
            mutagen=self.mutagen(mstem),
            stars=self._short_stars(mstem, mbranch, "流月"),
            extra={"doujun": doujun, "lunar_month": m, "method": self.cfg.monthly_method,
                   "civil_lunar_year": ly, "civil_lunar_month": lm, "is_leap": leap, **month_basis})
        # --- 流日 ---
        from .fastscan import day_ganzhi
        dgz = day_ganzhi(d)
        if self.cfg.liuri_method == "zhi":
            dsoul = dgz[1]
        elif self.cfg.liuri_method == "iztro_from_month":
            dsoul = C.shift(msoul, ld - 1)
        else:
            dsoul = C.shift(msoul, ld)
        track("T014", fired=True, proof=False, scope="流日")
        day_lf = LayerFacts(
            level="流日", stem=dgz[0], branch=dgz[1], soul=dsoul,
            ganzhi=dgz, palace_map=pmap(dsoul), index=4, age=age,
            mutagen=self.mutagen(dgz[0]),
            stars=self._short_stars(dgz[0], dgz[1], "流日"),
            extra={"method": self.cfg.liuri_method, "lunar_day": ld, "is_leap": leap,
                   "minor_limit": self._minor_limit(age, dec_lf),
                   **({"calendar_reference": "outside_hko_reference"} if not 1901 <= d.year <= 2100 else {})})
        facts = [dec_lf, y_lf, mo_lf, day_lf]
        self._layer_cache[key] = facts
        if len(self._layer_cache) > 64:
            self._layer_cache.popitem(last=False)
        return facts

    def mutagen(self, stem):
        values = dict(zip(C.HUA, self.table[stem]))
        extras = [star for star, _ in self.static.hua_entries(stem, "忌") if star != values["忌"]]
        if extras:
            values["忌"] = [values["忌"], *extras]
        return values

    def _minor_limit(self, age: int, dec: LayerFacts) -> dict | None:
        from .layers import relations
        try:
            branch = self.chart.age_palace(age)
        except KeyError:
            return None
        from .runtime_coverage import track
        track("T075", fired=True, scope="小限")
        stem = self.stem_of[branch]
        return {"branch": branch, "stem": stem, "natal_role": self.name_of[branch],
                "decadal_role": dec.name_at(branch), "relations": relations(branch, dec.soul) if dec.available else [],
                "mutagen": self.mutagen(stem)}

    def layer_facts_with_hour(self, d: date, t_idx: int, *, instant: datetime | None = None) -> list[LayerFacts]:
        if not 0 <= t_idx < 12:
            raise ValueError("时辰索引须为 0 到 11")
        starts = datetime.combine(d, time(2 * t_idx - 1 if t_idx else 0))
        if t_idx == 0 and self.cfg.day_boundary == "zi23":
            starts -= timedelta(hours=1)
        year = lichun_year(instant or starts) if self.cfg.liunian_divide == "lichun" else None
        ends = starts + timedelta(hours=1 if t_idx == 0 and self.cfg.day_boundary == "zi00" else 2)
        if instant is not None and instant.hour == 23 and self.cfg.day_boundary == "zi00":
            starts = datetime.combine(d, time(23))
            ends = starts + timedelta(hours=1)
        extra = {"starts": starts.isoformat(timespec="minutes"),
                 "ends": ends.isoformat(timespec="minutes"), "day_boundary": self.cfg.day_boundary}
        if year is not None:
            boundary = lichun_at(starts.year)
            if starts < boundary < ends:
                extra["lichun_boundary"] = boundary.isoformat()
        if instant is not None:
            extra["sampled_at"] = instant.isoformat()
        facts = list(self.layer_facts(d, annual_year=year))
        day = facts[-1]
        hs = C.STEMS[(C.STEMS.index(day.stem) * 2 + t_idx) % 10]
        hb = SHICHEN[t_idx]
        soul = C.shift(day.soul, t_idx)
        facts.append(LayerFacts(
            level="流时", stem=hs, branch=hb, soul=soul,
            ganzhi=hs + hb, palace_map=self._roles[soul], index=5, age=day.age,
            mutagen=self.mutagen(hs),
            stars=self._short_stars(hs, hb, "流时"),
            extra=extra))
        return facts

    # ---------------- 流曜 ----------------
    def _short_stars(self, stem: str, branch: str, prefix: str = "流") -> dict[str, list[str]]:
        key = (prefix, stem, branch)
        if key in self._star_cache:
            return self._star_cache[key]
        from .layers import LIUCHANGQU
        from .runtime_coverage import track
        track("T015" if prefix == "流" else "T081", fired=True, scope="流曜")
        stars: dict[str, list[str]] = {}

        def put(b, name):
            stars.setdefault(b, []).append(name)

        lu_b = C.LU_BRANCH[stem]
        put(lu_b, prefix + "禄")
        put(C.shift(lu_b, 1), prefix + "羊")
        put(C.shift(lu_b, -1), prefix + "陀")
        put(C.TIANMA[branch], prefix + "马")
        kui, yue = C.KUIMAP[stem]
        put(kui, prefix + "魁"); put(yue, prefix + "钺")
        ch, qu = LIUCHANGQU[stem]
        put(ch, prefix + "昌"); put(qu, prefix + "曲")
        self._star_cache[key] = stars
        return stars

    def _year_stars(self, stem: str, branch: str) -> dict[str, list[str]]:
        key = ("year", stem, branch)
        if key in self._star_cache:
            return self._star_cache[key]
        stars = {b: names.copy() for b, names in self._short_stars(stem, branch, "流").items()}
        put = lambda b, n: stars.setdefault(b, []).append(n)  # noqa: E731
        put(C.shift("卯", -C.branch_idx(branch)), "流鸾")
        put(C.shift(C.shift("卯", -C.branch_idx(branch)), 6), "流喜")
        for i, name in enumerate(C.SUIQIAN12):
            put(C.shift(branch, i), name)      # 岁前十二神
        jx = C.JIANGXING_START[branch]
        for i, name in enumerate(C.JIANGQIAN12):
            put(C.shift(jx, i), name)          # 将前十二神
        from .runtime_coverage import track
        track("T016", fired=True, proof=False, scope="流曜")
        self._star_cache[key] = stars
        return stars

    def _decadal_stars(self, stem: str, branch: str) -> dict[str, list[str]]:
        key = ("decadal", stem, branch)
        if key in self._star_cache:
            return self._star_cache[key]
        from .layers import LIUCHANGQU
        stars: dict[str, list[str]] = {}

        def put(b, name):
            stars.setdefault(b, []).append(name)

        lu_b = C.LU_BRANCH[stem]
        put(lu_b, "大限禄")
        put(C.shift(lu_b, 1), "大限羊")
        put(C.shift(lu_b, -1), "大限陀")
        put(C.TIANMA[branch], "大限马")
        kui, yue = C.KUIMAP[stem]
        put(kui, "大限魁"); put(yue, "大限钺")
        ch, qu = LIUCHANGQU[stem]
        put(ch, "大限昌"); put(qu, "大限曲")
        yang = C.branch_idx(self.chart.birth.year_branch) % 2 == 0
        male = self.chart.birth.gender == "男"
        forward = (yang and male) or ((not yang) and (not male))
        for i, name in enumerate(C.BOSHI12):
            put(C.shift(lu_b, i if forward else -i), name)
        from .runtime_coverage import track
        track("T074", fired=True, proof=False, scope="大限流曜")
        self._star_cache[key] = stars
        return stars

    # ---------------- 单槽执行 ----------------
    def execute_at(self, instant: datetime) -> SlotResult:
        if instant.tzinfo is not None:
            raise ValueError("请使用 UTC+08:00 本地墙钟时间")
        d = instant.date() + timedelta(days=int(instant.hour == 23 and self.cfg.day_boundary == "zi23"))
        return self.execute(d, shichen_index(instant), instant=instant)

    def execute(self, d: date, t_idx: int | None = None, *, instant: datetime | None = None,
                serialized: bool = False) -> SlotResult | dict:
        """执行一个时间槽的完整推演链。"""
        facts = self.layer_facts(d) if t_idx is None else self.layer_facts_with_hour(d, t_idx, instant=instant)
        ev = self.static.evaluate(facts)
        from . import compose as compose_mod
        combos = compose_mod.evaluate(self.chart, self.static, ev, facts)
        # 理则六（宫职由小归大）与宫位重叠：真实计算并进入证明
        naming = xiang.principle_six(self.chart, [("本命", self.chart.soul)] + [
            (f.level, f.soul) for f in facts if f.available])
        dec_soul = facts[0].soul
        if dec_soul and dec_soul not in self._overlaps:
            self._overlaps[dec_soul] = xiang.taiji_overlap(self.chart, dec_soul)
        overlap = self._overlaps.get(dec_soul, [])
        from .temporal import compare
        slot = "日" if t_idx is None else SHICHEN[t_idx]
        key = (d, t_idx)
        prev_date = d - timedelta(days=1) if not t_idx else d
        prev_idx = None if t_idx is None else (t_idx - 1) % 12
        prev_key = (prev_date, prev_idx)
        if instant is not None and instant.hour == 23 and self.cfg.day_boundary == "zi00":
            prev_date, prev_idx = d, 11
            prev_key = (d, 11)
        prev = self._previous_keys.get(prev_key)
        if prev is None:
            prev_facts = self.layer_facts(prev_date) if prev_idx is None else self.layer_facts_with_hour(prev_date, prev_idx)
            prev = self.static.signal_keys(prev_facts)
        current = frozenset((s.layer, s.hua, s.star, s.target) for s in ev["signals"]
                            if s.layer in ("流日", "流时"))
        if instant is None:
            self._previous_keys[key] = current
        if len(self._previous_keys) > 32:
            del self._previous_keys[next(iter(self._previous_keys))]
        events = compare(prev, current)
        chain = [event.label(self.name_of) for event in events]
        from .narrative import build as build_narrative
        rec = {
            "date": d.isoformat(), "age": facts[0].age,
            "layers": {f.level: f.to_dict() for f in facts},
            "signals": [s.to_dict() for s in ev["signals"]],
            "rules": [r.to_dict() for r in ev["rules"]],
            "echo": ev["echo"], "max_level": ev["max_level"],
            "combos": [c.to_dict() for c in combos],
            "chain": chain,
        }
        # 结构化解释（daily.explain：为何成象/限制/前置/回归太极/三盘/命名）
        from .daily import explain as explain_struct
        expl = explain_struct(self.static, facts, ev)
        expl["taiji_overlap"] = overlap
        expl["principle_six"] = naming
        expl["sanpan_liang"] = (xiang.sanpan(self.chart, "liang", dec_soul or None, facts[1].soul)
                                if self.cfg.permits("liang") else {})
        expl["advanced"] = self.static.decadal(dec_soul)["advanced"] if dec_soul else self.static.natal_advanced
        expl["combos"] = [c.to_dict() for c in combos]
        expl["combo_summary"] = compose_mod.narrative_ready(combos)
        # 十段式纯算法叙述
        rec["explanation"] = expl
        narr = build_narrative(self.chart, rec, self.static, facts)
        expl["narrative"] = narr
        rec["explanation"] = expl
        proof = self._proof_graph(ev, combos, facts)
        if serialized:
            return {"slot": slot, **rec, "proof": proof,
                    "temporal_events": [event.to_dict() for event in events]}
        return SlotResult(date=d.isoformat(), slot=slot, age=facts[0].age,
                          layers=facts, signals=ev["signals"], rules=ev["rules"],
                          combos=combos, echo=ev["echo"], max_level=ev["max_level"],
                          chain=chain, explanation=expl, proof=proof, temporal_events=events)

    def _proof_graph(self, ev: dict, combos: list, facts: list) -> list[dict]:
        """证明图：把每条规则/组合的证明节点结构化为可回溯的图。"""
        nodes = [{"id": f"palace:{b}", "type": "palace", "branch": b, "role": role}
                 for b, role in self.name_of.items()]
        nodes.extend({"id": f"layer:{f.level}", "type": "layer", "level": f.level,
                      "ganzhi": f.ganzhi, "soul": f.soul,
                      "soul_in_natal": self.name_of.get(f.soul), "available": f.available} for f in facts)
        nodes.append({"id": "layer:生年", "type": "layer", "level": "生年",
                      "ganzhi": self.chart.year_ganzhi, "soul": self.chart.soul})
        ids = {node["id"] for node in nodes}
        edges = []

        def link(src, dest, kind):
            if dest in ids:
                edges.append({"from": src, "to": dest, "kind": kind})

        for signal in ev["signals"]:
            ident = f"sig:{signal.layer}:{signal.hua}:{signal.star}:{signal.target}"
            if ident not in ids:
                nodes.append({"id": ident, "type": "signal", **signal.to_dict()})
                ids.add(ident)
                link(ident, f"layer:{signal.layer}", "at-layer")
                link(ident, f"palace:{signal.target}", "lands")
        for rule in ev["rules"]:
            ident = f"rule:{rule.id}"
            ids.add(ident)
            nodes.append({"id": ident, "type": "rule", "rule": rule.id,
                          "name": rule.name, "scope": rule.scope, "source": rule.source})
            for i, premise in enumerate(rule.proof):
                step = f"{ident}:{i}"
                ids.add(step)
                nodes.append({"id": step, "type": "premise", "fact": premise})
                link(ident, step, "requires")
                layer = premise.get("layer")
                target = premise.get("to", premise.get("target"))
                link(step, f"layer:{layer}", "at-layer")
                link(step, f"palace:{target}", "lands")
                link(step, f"sig:{layer}:{premise.get('hua')}:{premise.get('star')}:{target}", "uses")
        for combo in combos:
            ident = f"combo:{combo.id}"
            ids.add(ident)
            nodes.append({"id": ident, "type": "composite", "combo": combo.id,
                          "name": combo.name, "shared_keys": [key.to_list() for key in combo.keys], "source": combo.source})
            for member in combo.members:
                target = f"combo:{member}" if member.startswith("C") else f"rule:{member}"
                link(ident, target, "requires")
        return nodes + edges
