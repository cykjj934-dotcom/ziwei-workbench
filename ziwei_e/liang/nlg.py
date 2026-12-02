"""梁派飞星紫微斗数纯正命理直断与全量报告生成引擎（离线确定性符号生成，零大模型依赖）。

完全忠实记录并输出梁若瑜《独门心法》《宫位组合化象（精修班624象）》《十八星性定义》
《逻辑心法——忌的串连》《斗数一得》《执业15年的心得分享》《命理小教室》与《网路家族文集》原典断法：
- 无任何现代免责套话、无删改阉割、无模糊和稀泥；
- 完整直断家道伤破（3忌伤田宅、4忌破田宅丁财凋零、双姓祖先、男丁三大遗憾、含和于庭）；
- 完整直断疾厄寿元（1忌为劳、2忌为病门诊、3忌为破住院、4忌为败进ICU命悬一线、廉巨肿瘤癌症部位、贪廉曲洗肾、机昌曲忧郁帕金森、子位阴阳不孕、梦游、口吃）；
- 完整直断婚姻桃花（离婚4忌铁律、独对夕阳无夫妻格、真桃花五式、婚外情外遇、脚踏两条船劈腿、不伦恋同性恋、一屋多妻、暗恋）；
- 完整直断事业财运（兄弟体宫升迁八式、创业风险八式、迁移坐忌不发少年人、三偏财禄致富、吉化入库与过手虚花财、顶级富豪御用名师格）；
- 完整覆盖全部 18 个核心报告模块与即点即出单宫深度直断。
"""
from __future__ import annotations

from datetime import date as Date
from typing import Any

from .. import constants as C
from ..chart import Chart
from .inference import LiangInferenceEngine
from .provenance import (
    LIANG_HUA_QUALITIES,
    LIANG_PALACE_DOMAINS,
    lookup_624_symbol,
    source_by_id,
    special_course_doctrines,
    star_definitions_map,
)
from .temporal import LiangTemporalEngine


class LiangNLGEngine:
    """梁派飞星纯命理确定性直断与十八模块全书级报告生成器。"""

    REQUIRED_18_MODULES = (
        "chart_overview",               # 1. 命盘总论与格局定品
        "palace_details",               # 2. 十二宫位飞化与624象精解
        "star_interpretations",         # 3. 十八星性、封神原型与病灶精解
        "sihua_explanations",           # 4. 生年四化与十二宫干飞化直断
        "chain_explanations",           # 5. 吉凶飞化串连与连通管回溯直断
        "pattern_combinations",         # 6. 四组三方、入库/虚花与专论格局直断
        "education_theme",              # 7. 读书学历与科甲功名直断
        "career_theme",                 # 8. 事业官运、升迁八式与创业八式直断
        "wealth_theme",                 # 9. 财帛田宅、偏财致富与破耗直断
        "interpersonal_theme",          # 10. 交友合作、贵人小人与棋逢敌手直断
        "relationship_theme",           # 11. 婚姻偕老、离婚四忌、桃花外遇与不伦恋直断
        "family_theme",                 # 12. 家道兴衰、六亲男丁与宗脉寿元直断
        "environment_theme",            # 13. 置产风水、离乡迁徙与疾厄灾病直断
        "temporal_pattern_summaries",   # 14. 天地人六层运限应期直断
        "supporting_evidence",          # 15. 成格吉化与救应铁证汇编
        "opposing_evidence",            # 16. 破格凶化与冲破铁证汇编
        "conditional_interpretations",  # 17. 禄忌合参、同星翻转与流派异同精解
        "unresolved_rule_notices",      # 18. 原典留白与双盘校对边界考辨
    )

    def __init__(
        self,
        chart: Chart,
        inference_result: dict[str, Any] | None = None,
        temporal_snapshot: dict[str, Any] | None = None,
    ):
        self.chart = chart
        self.inf_engine = LiangInferenceEngine(chart)
        self.inf = inference_result or self.inf_engine.run_all(active_temporal=temporal_snapshot)
        self.temp_engine = LiangTemporalEngine(chart, self.inf_engine)
        self.temporal = temporal_snapshot or self.temp_engine.analyze_date(Date.today())
        self.sources = source_by_id()
        self.star_defs = star_definitions_map()
        self.doctrines = special_course_doctrines()

    # ------------------------------------------------------------------
    # 即时单宫点击深度命理直断（Windada / 文墨式即点即断，0 延迟）
    # ------------------------------------------------------------------
    def explain_palace(self, branch_or_name: str) -> dict[str, Any]:
        psums = self.inf["palace_summaries"]
        b = branch_or_name if branch_or_name in psums else self.inf_engine.branch_of[branch_or_name]
        ps = psums[b]
        pname = ps["palace_name"]
        opp_b = C.opposite(b)
        opp_name = self.inf_engine.name_of[opp_b]
        tr1_b, tr2_b = C.shift(b, 4), C.shift(b, 8)

        majors = [
            s["name"]
            + (f"({s['brightness']})" if s.get("brightness") else "")
            + (f"·生年{s['mutagen']}" if s.get("mutagen") else "")
            for s in ps["stars"] if s["kind"] == "major"
        ]
        minors = [
            s["name"] + (f"·生年{s['mutagen']}" if s.get("mutagen") else "")
            for s in ps["stars"] if s["kind"] == "minor"
        ]
        yearlies = [s["name"] for s in ps["stars"] if s["kind"] not in ("major", "minor")]

        fact_summary = (
            f"【盘面定数】{pname}坐【{ps['ganzhi']}】（属{ps['trine_group']}），"
            f"主星：{'、'.join(majors) if majors else '无主星（空宫，以本宫宫干飞化为主，兼参对宫' + opp_name + '照入）'}；"
            f"辅佐煞曜：{'、'.join(minors) if minors else '无'}；"
            f"杂曜：{'、'.join(yearlies) if yearlies else '无'}；"
            f"大限区间：{self.chart.palaces[b].decadal or '—'}；"
            f"三方会【{self.inf_engine.name_of[tr1_b]}({tr1_b})、{self.inf_engine.name_of[tr2_b]}({tr2_b})】，"
            f"对宫冲照【{opp_name}({opp_b})】。"
        )

        # 精确提取本宫坐星之梁氏星性与病灶法则
        star_notes = []
        for s in ps["stars"]:
            sdef = self.star_defs.get(s["name"])
            if sdef:
                line = f"{s['name']}（{sdef.get('element', '')}·{sdef.get('archetype', '')}）：司{sdef.get('domains', '')}"
                if sdef.get("health_rules"):
                    line += f"；疾厄法则：{sdef['health_rules']}"
                star_notes.append(line)

        out_lines = []
        for e in ps["outgoing_edges"]:
            mode_tag = (
                "本宫自化出（不知不觉流露，出而不藏）"
                if e["is_self"]
                else (f"直入对宫{e['target_palace']}（直接出，具率直执性）" if e["is_opposite_out"] else f"飞入{e['target_palace']}({e['target_branch']})")
            )
            out_lines.append(f"{e['stem']}干化{e['hua']}〔{e['star']}〕→ {mode_tag}")

        in_lines = [
            f"{e['source_palace']}({e['stem']})化{e['hua']}〔{e['star']}〕飞入"
            for e in ps["incoming_edges"]
            if not e["is_self"]
        ]

        lc = ps["lu_chain"]
        jc = ps["ji_chain"]
        lc_term_cn = lc.get("termination_cn") or lc["termination"]
        jc_term_cn = jc.get("termination_cn") or jc["termination"]
        lc_path_cn = f"〔路径：{lc['human_path']}〕" if lc.get("human_path") else f"（止于{lc_term_cn}）"
        rule_summary = (
            f"【梁派直断】宫职本义：{ps['domain']}。{ps['ji_band_summary']}。"
            f"本宫四化飞出：{'；'.join(out_lines)}。"
            f"生年与他宫飞入：{'；'.join(in_lines) if in_lines else '无外宫四化直入'}。"
            f"由本宫起吉化链串联 {lc['lu_count']} 禄 {lc['quan_count']} 权{lc_path_cn}；"
            f"由本宫起单线凶化链涉 {jc['ji_count']} 忌、转忌 {jc['transfer_degree']} 度（{jc_term_cn}）。"
        )

        synthesis_items = []
        for x in ps["same_star_lu_ji"]:
            v_cn = {
                "double_lu": "同星禄忌转呈【双禄】（他宫/生年之禄得我宫化忌敛入，加倍进益）",
                "double_ji": "同星禄忌转呈【双忌】（我宫之禄/自化禄遭他宫化忌夺走，露白加倍耗损）",
                "repetition_or_phase": "性格三宫同星禄忌【重复其事或早热晚敛阶段演变】",
            }[x["verdict"]]
            synthesis_items.append(f"【禄忌同星】{x['lu_source']}禄与{x['ji_source']}忌同聚【{x['star']}】星 → {v_cn}（{x['rule_id']}）。")
        for x in ps["diff_star_lu_ji"]:
            synthesis_items.append(
                f"【异星禄忌并存】本宫同见{x['lu_source']}之{x['lu_star']}禄与{x['ji_source']}之{x['ji_star']}忌："
                "异星绝不抵消合并，严格按「禄归禄、忌归忌、禄忌合参」两面直断（LR-039）。"
            )

        ev_ids = list(dict.fromkeys([
            *(e["evidence_id"] for e in ps["outgoing_edges"]),
            *(e["evidence_id"] for e in ps["incoming_edges"]),
            *lc["evidence_ids"],
            *jc["evidence_ids"],
        ]))
        citations = [
            {"source_id": "SRC-2A-LIANG-03", "title": self.sources["SRC-2A-LIANG-03"]["name"], "url": self.sources["SRC-2A-LIANG-03"]["url"]},
            {"source_id": "SRC-2A-LIANG-09", "title": self.sources["SRC-2A-LIANG-09"]["name"], "url": self.sources["SRC-2A-LIANG-09"]["url"]},
        ]

        return {
            "palace_id": ps["id"],
            "branch": b,
            "palace_name": pname,
            "ganzhi": ps["ganzhi"],
            "decadal": self.chart.palaces[b].decadal,
            "completeness": self.inf["completeness"],
            "layers": {
                "chart_facts": fact_summary,
                "liang_direct_judgment": rule_summary,
                "star_doctrines": star_notes,
                "lu_ji_synthesis": synthesis_items or ["本宫无同星禄忌翻转，直接按宫干四化与串连吉凶直断。"],
            },
            "supporting_chains": lc,
            "opposing_chains": jc,
            "symbols_624": ps["symbols_624"],
            "evidence_ids": ev_ids,
            "citations": citations,
        }

    # ------------------------------------------------------------------
    # 全量 18 模块纯正梁派飞星直断总报告
    # ------------------------------------------------------------------
    def generate_full_report(self) -> dict[str, Any]:
        bd = self.chart.birth.to_dict()
        gender = self.chart.birth.gender
        if self.chart.meta.get("is_partial_grid_fixture"):
            birth_header = f"{bd['lunar']}（{gender}命 · 命坐{self.chart.soul} · {self.chart.ju_name}）"
        else:
            birth_header = (
                f"公历 {bd['effective_solar']} / 农历 {bd['lunar']} "
                f"（{self.chart.year_ganzhi}年 · {gender}命 · 命坐{self.chart.soul} · 身坐{self.chart.body} · {self.chart.ju_name} · 大限{self.chart.direction}行）"
            )

        conclusions = self.inf["conclusions"]
        conc_by_state: dict[str, list[dict[str, Any]]] = {}
        for c in conclusions:
            conc_by_state.setdefault(c["state"], []).append(c)

        sf = self.inf["special_formulas"]
        soul_ps = self.inf["palace_summaries"][self.chart.soul]
        birth_lu = self.inf["lu_chains"]["birth"]
        ming_lu = self.inf["lu_chains"]["palace:命宫"]
        birth_ji = self.inf["ji_chains"]["birth"]

        # 1. 命盘总论
        m1_overview = {
            "module_id": "chart_overview",
            "title": "一、命盘总论与格局高低定品",
            "chart_facts": (
                f"【盘面定数】{birth_header}。命宫【{soul_ps['ganzhi']}】，命主{self.chart.soul_star}，身主{self.chart.body_star}，"
                f"来因宫【{'、'.join(self.inf_engine.name_of[x] + '(' + x + ')' for x in self.chart.laiyin) or '子丑宫位'}】；"
                f"生年四化（{self.chart.year_ganzhi[0]}干）："
                + "、".join(
                    f"{st}化{h}（坐{self.inf_engine.name_of.get(self.chart.palace_of_star(st), '?')}）"
                    for h, st in self.chart.birth_transformations()
                )
                + "。"
            ),
            "liang_direct_judgment": (
                f"【梁派总断】生年禄起串连 {birth_lu['lu_count']} 禄 {birth_lu['quan_count']} 权；"
                f"命宫禄起串连 {ming_lu['lu_count']} 禄 {ming_lu['quan_count']} 权；"
                f"生年忌坐【{birth_ji['steps'][0]['edge']['target_palace']}】（单线涉 {birth_ji['ji_count']} 忌、转忌 {birth_ji['transfer_degree']} 度）。"
                f"家道定品：{self.inf['topics']['family']['pattern_grade']}；"
                f"事业定品：{self.inf['topics']['career']['pattern_grade']}；"
                f"财运定品：{self.inf['topics']['wealth']['pattern_grade']}；"
                f"寿元定品：{self.inf['topics']['longevity']['pattern_grade']}。"
            ),
            "key_special_verdicts": [
                x["verdict"]
                for grp in sf.values()
                for x in grp
            ],
        }

        # 2. 十二宫位详解
        m2_palaces = {
            "module_id": "palace_details",
            "title": "二、十二宫位飞化与精修624象直断",
            "palaces": [self.explain_palace(C.shift(self.chart.soul, -i)) for i in range(12)],
        }

        # 3. 十八星性精解
        star_items = []
        for b in C.BRANCHES:
            pname = self.inf_engine.name_of[b]
            for s in self.chart.palaces[b].stars:
                if s.name in self.star_defs:
                    sdef = self.star_defs[s.name]
                    mut_str = f" · 生年化{s.mutagen}" if s.mutagen else ""
                    br_str = f"({s.brightness})" if s.brightness else ""
                    hlth_str = f" ｜ 疾厄关注：{sdef['health_rules']}" if sdef.get("health_rules") else ""
                    star_items.append({
                        "star": s.name,
                        "palace": pname,
                        "branch": b,
                        "brightness": s.brightness,
                        "natal_mutagen": s.mutagen,
                        "element": sdef.get("element", ""),
                        "archetype": sdef.get("archetype", ""),
                        "domains": sdef.get("domains", ""),
                        "health_rules": sdef.get("health_rules", ""),
                        "note": sdef.get("note", ""),
                        "summary": f"【{s.name}{br_str}{mut_str}】坐{pname}({b}) · {sdef.get('element','')}（{sdef.get('archetype','')}）—— 主司：{sdef.get('domains','')}{hlth_str}",
                    })
        m3_stars = {
            "module_id": "star_interpretations",
            "title": "三、梁派十八飞化星性、封神原型与疾厄病灶直断",
            "principle": "梁派以宫职体用与四化串连定吉凶成败格局，以十八星曜定人事物象义与疾厄器官病灶（同果必同象、同象非必同果）。三大偏财星依次为：破军（第一大偏财）、贪狼（第二偏财/五术主桃花）、廉贞（第三偏财/囚星次桃花）。",
            "stars": star_items,
        }

        # 4. 四化解释（含精修班 624 象生年四化完整落点释义）
        birth_edge_items = []
        for e in self.inf["edges"]:
            if e["origin_kind"] == "birth":
                sym = lookup_624_symbol("birth", "", e["target_palace"], e["hua"]) if e["target_palace"] else {}
                birth_edge_items.append({
                    "hua": e["hua"],
                    "star": e["star"],
                    "target_palace": e["target_palace"],
                    "target_branch": e["target_branch"],
                    "course_624_meaning": sym.get("meaning", ""),
                    "source_url": sym.get("source_url", ""),
                    "evidence_id": e["evidence_id"],
                })
        m4_sihua = {
            "module_id": "sihua_explanations",
            "title": "四、生年四化与十二宫干飞化624象精解",
            "qualities": LIANG_HUA_QUALITIES,
            "birth_edges": birth_edge_items,
            "self_transformations": self.inf["topology"]["self_transformations"],
            "total_directed_edges": len(self.inf["edges"]),
        }

        # 5. 飞化串连解释（确保生年禄链与命宫禄链必在列，且逐站完整展示禄源、权源、转忌路径与终止原因）
        ranked_lu = sorted(self.inf["lu_chains"].values(), key=lambda c: (c["lu_count"], c["quan_count"]), reverse=True)
        top_lu: list[dict[str, Any]] = []
        seen_cids: set[str] = set()
        for must_key in ("birth", "palace:命宫"):
            if must_key in self.inf["lu_chains"]:
                mc = self.inf["lu_chains"][must_key]
                top_lu.append(mc)
                seen_cids.add(mc["chain_id"])
        for rc in ranked_lu:
            if rc["chain_id"] not in seen_cids and len(top_lu) < 7:
                top_lu.append(rc)
                seen_cids.add(rc["chain_id"])
        m5_chains = {
            "module_id": "chain_explanations",
            "title": "五、吉凶飞化串连、两头见忌与连通管回溯直断",
            "top_auspicious_chains": [
                {
                    "origin": c["origin"],
                    "origin_cn": c.get("origin_cn", c["origin"]),
                    "lu_count": c["lu_count"],
                    "quan_count": c["quan_count"],
                    "lu_sources": c["lu_sources"],
                    "quan_sources": c["quan_sources"],
                    "lu_sources_cn": c.get("lu_sources_cn", c["lu_sources"]),
                    "quan_sources_cn": c.get("quan_sources_cn", c["quan_sources"]),
                    "rival_quans": c["rival_quans"],
                    "termination": c["termination"],
                    "termination_cn": c.get("termination_cn", c["termination"]),
                    "human_path": c.get("human_path", ""),
                    "summary": (
                        f"【{c.get('origin_cn', c['origin'])}】共 {c['lu_count']} 禄 {c['quan_count']} 权"
                        f"{'（见交友插脚【棋逢敌手】）' if c['rival_quans'] else ''}："
                        f"{c.get('human_path') or ('禄源：' + '、'.join(c.get('lu_sources_cn', c['lu_sources'])))}。"
                    ),
                    "evidence_ids": c["evidence_ids"],
                }
                for c in top_lu
            ],
            "family_ji_tube": self.inf["topics"]["family"]["inauspicious"],
            "career_ji_tube": self.inf["topics"]["career"]["inauspicious"],
            "health_ji_tube": self.inf["topics"]["health"]["inauspicious"],
            "marriage_ji_tube": self.inf["topics"]["marriage"]["inauspicious"],
        }

        # 6. 格局组合解释（含校准权重、《全书》星格对照）
        mixed = self.inf["mixed_and_trines"]
        calib = self.inf.get("calibration", {})
        m6_patterns = {
            "module_id": "pattern_combinations",
            "title": "六、四组三方阴阳坐照、入库虚花、能量轻重校准与《紫微斗数全书》星格对照",
            "four_trine_audit": mixed["four_trine_audit"],
            "storage_classifications": mixed["storage_records"],
            "same_star_lu_ji": mixed["same_star_lu_ji"],
            "diff_star_lu_ji": mixed["diff_star_lu_ji"],
            "same_star_quan_ji": mixed["same_star_quan_ji"],
            "self_lu_ji_palace_count": self.inf["topology"]["self_lu_ji_palace_count"],
            "sun_moon_brightness": calib.get("sun_moon_brightness", {}),
            "most_vulnerable_palaces": calib.get("most_vulnerable_palaces", []),
            "most_prosperous_palaces": calib.get("most_prosperous_palaces", []),
            "classical_patterns": calib.get("classical_patterns", {}),
            "special_formulas": sf,
        }

        # 7..13: 人生核心专题直断（整合独门心法10全部七格 + 婚姻 + 人际 + 六亲全序借盘 + 斗数阳宅堪舆）
        def build_theme(mod_id: str, title: str, topic_key: str, extra_verdicts: list[dict[str, Any]] | None = None, sub_topic_key: str | None = None) -> dict[str, Any]:
            t = self.inf["topics"][topic_key]
            t_cal = (calib.get("topic_calibration") or {}).get(topic_key, {})
            out = {
                "module_id": mod_id,
                "title": title,
                "topic_id": topic_key,
                "liang_title": t["liang_title"],
                "bodies": t["bodies"],
                "uses": t["uses"],
                "bridges": t["bridges"],
                "state": t["state"],
                "pattern_grade": t["pattern_grade"],
                "calibrated_regime": t_cal.get("calibrated_regime", ""),
                "auspicious_power": t_cal.get("auspicious_power", 0.0),
                "inauspicious_power": t_cal.get("inauspicious_power", 0.0),
                "synthesis": t["synthesis"],
                "auspicious_hits": t["auspicious"]["yong_bu_li_ti_hits"],
                "inauspicious_structures": t["inauspicious"]["structures"],
                "special_verdicts": extra_verdicts or [],
                "source_id": t["source_id"],
                "source_section": t["source_section"],
            }
            if sub_topic_key and sub_topic_key in self.inf["topics"]:
                st = self.inf["topics"][sub_topic_key]
                out["paired_topic"] = {
                    "topic_id": sub_topic_key,
                    "liang_title": st["liang_title"],
                    "pattern_grade": st["pattern_grade"],
                    "synthesis": st["synthesis"],
                    "inauspicious_structures": st["inauspicious"]["structures"],
                }
            return out

        m7_edu = build_theme("education_theme", "七、读书学历、考运与根器才华直断", "education", sub_topic_key="talent")
        m8_car = build_theme("career_theme", "八、事业官运、职场升迁八式与创业八式直断", "career", sf["career_and_entrepreneurship"])

        from .chronicle import LiangLifeChronicleEngine
        ref_yr = int(str(self.temporal.get("effective_date") or "2026")[:4])
        chron_eng = LiangLifeChronicleEngine(self.chart, self.inf)
        full_chron = chron_eng.build_full_chronicle(focus_year=ref_yr)
        self.full_chronicle = full_chron

        m9_wea = build_theme("wealth_theme", "九、一生财富全传、具体生财赛道与大限流年流月致富直断", "wealth")
        m9_wea["wealth_chronicle"] = full_chron["wealth_chronicle"]

        m10_int = build_theme("interpersonal_theme", "十、交友合作、际遇贵人与棋逢敌手直断", "interpersonal")

        m11_rel = build_theme("relationship_theme", "十一、一生感情全传、正缘配偶全息画像与双向桃花应期直断", "marriage", sf["marriage_and_peach_blossom"])
        m11_rel["love_chronicle"] = full_chron["love_chronicle"]
        m12_fam = build_theme("family_theme", "十二、家道兴衰、六亲借盘全序与福德寿元直断", "family", sf["family_lineage"], sub_topic_key="longevity")
        m12_fam["borrowed_relatives"] = calib.get("borrowed_relatives", {})
        m13_env = build_theme("environment_theme", "十三、斗数阳宅十二方位、置产迁徙与疾厄重症病灶直断", "environment", sf["health_and_disease"], sub_topic_key="health")
        m13_env["yangzhai_layout"] = calib.get("yangzhai_layout", {})

        # 14. 六层时间格局直断
        pb = self.temporal["pattern_breakdown"]
        m14_temp = {
            "module_id": "temporal_pattern_summaries",
            "title": "十四、天地人六层运限（大限/少小限/流年/流月/流日/流时）应期直断",
            "reference_datetime": self.temporal["datetime"],
            "virtual_age": self.temporal["virtual_age"],
            "calendar": self.temporal["calendar"],
            "positions": self.temporal["positions"],
            "stable_configurations": pb["stable_configurations"],
            "transient_configurations": pb["transient_configurations"],
            "opposing_conditions": pb["opposing_conditions"],
            "timing_principle": pb["timing_principle"],
        }

        # 15. 成格吉化与救应铁证
        sup_concs = [c for c in conc_by_state.get("SUPPORTED", []) if c["polarity"] in ("supporting", "structural")]
        m15_sup = {
            "module_id": "supporting_evidence",
            "title": "十五、成格吉化与逢凶化吉救应铁证",
            "count": len(sup_concs),
            "items": [
                {
                    "conclusion_id": c["conclusion_id"],
                    "rule_id": c["rule_id"],
                    "title": c["rule_title"],
                    "text": c["text"],
                    "evidence_ids": c["evidence_ids"],
                    "source_id": c["source_id"],
                }
                for c in sup_concs
            ],
        }

        # 16. 破格凶化与冲破铁证
        opp_concs = [
            c for c in conclusions
            if (c["state"] == "SUPPORTED" and c["polarity"] == "opposing") or c["state"] in ("CONFLICT", "REFUTED")
        ]
        m16_opp = {
            "module_id": "opposing_evidence",
            "title": "十六、破格凶化、两头见忌与冲破铁证",
            "conflict_count": len(self.inf["conflicts"]),
            "conflicts": self.inf["conflicts"],
            "items": [
                {
                    "conclusion_id": c["conclusion_id"],
                    "rule_id": c["rule_id"],
                    "state": c["state"],
                    "title": c["rule_title"],
                    "text": c["text"],
                    "evidence_ids": c["evidence_ids"],
                    "source_id": c["source_id"],
                }
                for c in opp_concs
            ],
        }

        # 17. 禄忌合参与条件式精解
        cond_concs = [
            c for c in conclusions
            if c["epistemic_tier"] == "conditional_or_disputed" and c["polarity"] != "unsupported"
        ]
        m17_cond = {
            "module_id": "conditional_interpretations",
            "title": "十七、禄忌合参、同星翻转与历法口径考辨",
            "items": [
                {
                    "conclusion_id": c["conclusion_id"],
                    "rule_id": c["rule_id"],
                    "state": c["state"],
                    "text": c["text"],
                    "exceptions": c["exceptions_triggered"],
                    "source_id": c["source_id"],
                }
                for c in cond_concs
            ],
        }

        # 18. 原典留白与校盘法则
        unsup_concs = [c for c in conclusions if c["polarity"] == "unsupported"]
        m18_unresolved = {
            "module_id": "unresolved_rule_notices",
            "title": "十八、原典留白边界、闰月双盘与双胞胎借盘校对法则",
            "calibration_rules": self.doctrines.get("leap_month_and_twins_calibration", {}),
            "count": len(unsup_concs),
            "items": [
                {
                    "rule_id": c["rule_id"],
                    "title": c["rule_title"],
                    "state": c["state"],
                    "notice": c["text"],
                    "source_id": c["source_id"],
                    "source_location": c["source_location"],
                }
                for c in unsup_concs
            ],
        }

        modules = {
            "chart_overview": m1_overview,
            "palace_details": m2_palaces,
            "star_interpretations": m3_stars,
            "sihua_explanations": m4_sihua,
            "chain_explanations": m5_chains,
            "pattern_combinations": m6_patterns,
            "education_theme": m7_edu,
            "career_theme": m8_car,
            "wealth_theme": m9_wea,
            "interpersonal_theme": m10_int,
            "relationship_theme": m11_rel,
            "family_theme": m12_fam,
            "environment_theme": m13_env,
            "temporal_pattern_summaries": m14_temp,
            "supporting_evidence": m15_sup,
            "opposing_evidence": m16_opp,
            "conditional_interpretations": m17_cond,
            "unresolved_rule_notices": m18_unresolved,
        }

        markdown = self._render_markdown(birth_header, modules)
        return {
            "engine_version": C.ENGINE_VERSION,
            "ruleset_version": C.RULESET_VERSION,
            "completeness": self.inf["completeness"],
            "module_order": list(self.REQUIRED_18_MODULES),
            "modules": modules,
            "markdown": markdown,
        }

    def _render_markdown(self, header: str, modules: dict[str, dict[str, Any]]) -> str:
        lines = [
            "# 梁派飞星紫微斗数命理直断全书报告",
            "",
            f"- **命造信息**：{header}",
            f"- **引擎与规则集**：`ziwei-workbench v{C.ENGINE_VERSION}` / `梁派原典规则集 {C.RULESET_VERSION}`",
            f"- **穷尽推理完备度**：{'穷尽完备' if self.inf['completeness'] == 'COMPLETE' else '步数截断'}（已评估 {self.inf['evaluated_rule_count']} 条规则，全盘基础飞化边 {self.inf.get('total_graph_edges', self.inf['unique_evidence_count'])} 条 · 本盘引证 {self.inf.get('referenced_evidence_count', self.inf['unique_evidence_count'])} 条）",
            "",
            f"## {modules['chart_overview']['title']}",
            modules["chart_overview"]["chart_facts"],
            "",
            modules["chart_overview"]["liang_direct_judgment"],
            "",
        ]
        if modules["chart_overview"]["key_special_verdicts"]:
            lines.append("### 核心专论铁口提要")
            for sv in modules["chart_overview"]["key_special_verdicts"]:
                lines.append(f"- {sv}")
            lines.append("")

        lines.append(f"## {modules['sihua_explanations']['title']}")
        for be in modules["sihua_explanations"]["birth_edges"]:
            lines.append(f"- **生年{be['hua']}（{be['star']} → {be['target_palace']}·{be['target_branch']}）**：{be['course_624_meaning']}")
        lines.append("")

        lines.append(f"## {modules['palace_details']['title']}")
        for p in modules["palace_details"]["palaces"]:
            ly = p["layers"]
            lines.append(f"### {p['palace_name']}（{p['ganzhi']} · 大限 {p.get('decadal') or '—'}）")
            lines.append(f"- {ly['chart_facts']}")
            lines.append(f"- {ly['liang_direct_judgment']}")
            for sd in ly["star_doctrines"]:
                lines.append(f"- 【星性】{sd}")
            for lj in ly["lu_ji_synthesis"]:
                lines.append(f"- {lj}")
            for sym in p["symbols_624"][:4]:
                if sym.get("meaning"):
                    lines.append(f"- 【精修624象·{sym['symbol_key']}】{sym['meaning']}")
            lines.append("")

        lines.append(f"## {modules['chain_explanations']['title']}")
        for c in modules["chain_explanations"]["top_auspicious_chains"]:
            lines.append(f"- {c['summary']}")
        lines.append("")

        m6 = modules["pattern_combinations"]
        lines.append(f"## {m6['title']}")
        sm_info = m6.get("sun_moon_brightness") or {}
        if sm_info.get("overall"):
            lines.append(f"- **日月明暗校准（P150）**：{sm_info['overall']}")
        if m6.get("most_prosperous_palaces"):
            pros_str = "、".join(f"{x['palace']}({x['branch']}·兴旺指数{x['prosperity_index']})" for x in m6["most_prosperous_palaces"])
            lines.append(f"- **全盘最强吉化凝聚宫位**：{pros_str}")
        if m6.get("most_vulnerable_palaces"):
            vuln_str = "、".join(f"{x['palace']}({x['branch']}·脆弱指数{x['vulnerability_index']}·{x['band']})" for x in m6["most_vulnerable_palaces"])
            lines.append(f"- **全盘核心受破脆弱宫位**：{vuln_str}")
        cp_list = (m6.get("classical_patterns") or {}).get("patterns", [])
        if cp_list:
            for cp in cp_list:
                lines.append(f"- **【{cp['school_badge']}·{cp['name']}】**（{cp['source']}）：{cp['description']}")
        lines.append("")

        for key in (
            "education_theme", "career_theme", "wealth_theme",
            "interpersonal_theme", "relationship_theme", "family_theme", "environment_theme",
        ):
            tm = modules[key]
            lines.append(f"## {tm['title']}（{tm['liang_title']} · 品级：{tm['pattern_grade']}）")
            lines.append(f"- **体宫**：{'、'.join(tm['bodies'])} ｜ **用宫**：{'、'.join(tm['uses'])}")
            if tm.get("calibrated_regime"):
                lines.append(f"- **轻重能量校准**：{tm['calibrated_regime']}（吉力 {tm['auspicious_power']} vs 凶压 {tm['inauspicious_power']}）")
            lines.append(f"- **格局总断**：{tm['synthesis']}")
            for sv in tm.get("special_verdicts", ()):
                lines.append(f"- **原典专断（{sv['source']}）**：{sv['verdict']}")
            if key == "wealth_theme" and tm.get("wealth_chronicle"):
                wc = tm["wealth_chronicle"]
                wb = wc["wealth_blueprint"]
                lines.append(f"### 一生财富天花板与具体生财说明书")
                lines.append(f"- **财富量级定品**：{wb['wealth_ceiling_grade']}")
                lines.append(f"- **核心财官星系**：{wb['core_wealth_stars']}")
                lines.append(f"- **最佳搞钱路径**：{wb['money_making_mode']}")
                lines.append(f"- **高契合具体行业**：{'、'.join(wb['best_industries'])}")
                lines.append(f"- **合伙与分润铁律**：{wb['partnership_verdict']}")
                lines.append(f"- **一生漏财黑洞预警**：{'；'.join(wb['wealth_leak_traps'])}")
                lines.append(f"- **置产锁库与阳宅催财**：{wb['asset_storage_strategy']}")
                lines.append(f"### 一生八大限（80年）财富与事业阶梯")
                for dw in wc["decadal_wealth_chapters"]:
                    lines.append(f"- **第{dw['decade_index']}大限（{dw['age_range']} · {dw['year_range']}）[{dw['stage_label']}]**：{dw['narrative']}")
                lines.append(f"### 未来十二年财运路线图（{wc['focus_year']}起）")
                for aw in wc["annual_wealth_roadmap"]:
                    lines.append(f"- **{aw['year']}年（{aw['ganzhi']}·{aw['virtual_age']}岁）{aw['wealth_grade']}**：{aw['concrete_action']}")
            if key == "relationship_theme" and tm.get("love_chronicle"):
                lc = tm["love_chronicle"]
                sp = lc["spouse_portrait"]
                lines.append(f"### 正缘{lc['spouse_term']}六维全息画像")
                lines.append(f"- **夫妻宫星曜底盘**：{sp['palace_header']}")
                lines.append(f"- **外貌身材与穿搭气质**：{sp['appearance_and_figure']}")
                lines.append(f"- **性格脾性与内在底色**：{sp['personality_and_temperament']}")
                lines.append(f"- **家世背景与契合职业**：{sp['family_and_career']}")
                lines.append(f"- **年龄差与相识渠道**：{sp['age_gap_and_origin']}")
                lines.append(f"- **夫妻对待与相处细节**：{sp['interaction_dynamics']}")
                lines.append(f"- **成家早晚铁律**：{sp['marriage_timing_rule']}")
                lines.append(f"### 先天桃花基因剖析")
                for pn in lc["peach_blossom_dna"]:
                    lines.append(f"- {pn}")
                lines.append(f"### 一生八大限感情经历全剧本")
                for dl in lc["decadal_love_chapters"]:
                    lines.append(f"- **第{dl['decade_index']}大限（{dl['age_range']} · {dl['year_range']}）[{dl['stage_label']}]**：{dl['narrative']}")
                lines.append(f"### 未来十五年【双向奔赴 vs 单向磨合 vs 正缘成家】精准雷达")
                for ar in lc["annual_love_radar"]:
                    lines.append(f"- **{ar['year']}年（{ar['ganzhi']}·{ar['virtual_age']}岁）**：{ar['concrete_verdict']} ｜ {ar['partner_traits_this_year']} ｜ 最佳流月：{'；'.join(ar['best_lunar_months'])}")
            if key == "family_theme" and tm.get("borrowed_relatives", {}).get("items"):
                lines.append("- **六亲借盘全序要览（P82/P100/双胞胎）**：")
                for rel in tm["borrowed_relatives"]["items"][:10]:
                    lines.append(f"  - {rel['relative_name']}：{rel['verdict']}")
            if key == "environment_theme" and tm.get("yangzhai_layout", {}).get("sectors"):
                yz = tm["yangzhai_layout"]
                lines.append(f"- **斗数阳宅动阳立向吉方（P48/P118）**：{'、'.join(yz.get('yang_facing_recommendations', []))}")
                lines.append(f"- **斗数阳宅静阴坐山主卧吉方**：{'、'.join(yz.get('yin_sitting_recommendations', []))}")
                lines.append(f"- **斗数阳宅忌冲禁向方位（P121）**：{'、'.join(yz.get('taboo_facing_warnings', [])) or '无特重冲忌位'}")
            if "paired_topic" in tm:
                pt = tm["paired_topic"]
                lines.append(f"- **兼参【{pt['liang_title']}】（{pt['pattern_grade']}）**：{pt['synthesis']}")
            lines.append("")

        tm14 = modules["temporal_pattern_summaries"]
        lines.append(f"## {tm14['title']}（推算时刻：{tm14['reference_datetime']} · 虚岁 {tm14['virtual_age']}）")
        lines.append(f"- {tm14['timing_principle']}")
        for s in tm14["stable_configurations"]:
            lines.append(f"- 【大限/流年主轴】{s['summary']}")
        for t in tm14["transient_configurations"]:
            lines.append(f"- 【流月/日/时应期】{t['summary']}")
        for o in tm14["opposing_conditions"]:
            lines.append(f"- 【凶化冲破应期】{o['summary']}")
        lines.append("")

        m18 = modules["unresolved_rule_notices"]
        lines.append(f"## {m18['title']}")
        cal = m18.get("calibration_rules", {})
        if cal.get("leap_month_rule"):
            lines.append(f"- **闰月定盘法则**：{cal['leap_month_rule']}")
        if cal.get("twins_rule"):
            lines.append(f"- **双胞胎借盘法则**：{cal['twins_rule']}")
        for u in m18["items"]:
            st_cn = {"UNKNOWN": "原典留白", "SUPPORTED": "成立", "REFUTED": "否决", "CONFLICT": "吉凶交战"}.get(u["state"], u["state"])
            lines.append(f"- **{u['rule_id']} {u['title']}**（{st_cn}）：{u['notice']}")
        lines.append("")
        return "\n".join(lines)
