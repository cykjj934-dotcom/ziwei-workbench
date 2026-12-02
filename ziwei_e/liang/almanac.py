"""全尺度本地命理直断罗盘与智能 AI 协同升级闸门引擎（每日 / 每月 / 每年 / 十年大限 / 八大断大事裁决台）。

设计哲学（最优人机分工架构）：
1. 本地引擎包揽 98% 全尺度推演（0 Token、零排盘幻觉、毫秒级响应）：
   - 【每日直断】：P130 梁派君臣流日 + 当日十二时辰红黑榜 + 财运/事业文书/感情人际/健康出行五维直断 + 行事宜忌。
   - 【每月直断】：流月寅方归回原盘 + 上中下旬三段气机 + 全月五大吉庆推进日与五大防险避忌日。
   - 【每年直断】：天地人三盘共振 + 年度八大领域直断 + 全年十二农历月强弱排行（黄金发力月 vs 高危布防月）。
   - 【十年大限与八大断大事裁决台】：创业开店、跳槽升迁、买房置产、结婚成家、婚姻止损、大额投资合伙、重大手术求医、官非诉讼一站式铁口定级。
2. 仅在 2% 真正疑难或超高复杂度现实抉择时触发【智能 AI 升级闸门（AI Escalation Gate）】：
   - 自动检测四大升级条件：①同领域禄忌双强剧烈交战（>=3禄且>=3忌）；②交界时辰/夏令时/闰月双盘定盘；③L4级跨层多忌叠冲重大人生十字路口；④多人合盘或复杂现实多方案博弈。
   - 自动生成【零幻觉断大事 AI 求测事实包】（锁死排盘与梁派链条事实，严禁 AI 重排或混入外派伪诀，仅令 AI 在铁定命理框架内推演现实落地方案）。
"""
from __future__ import annotations

import calendar as pycal
from datetime import date as Date, datetime, timedelta
from typing import Any

from .. import constants as C
from ..chart import Chart
from .inference import LiangInferenceEngine
from .provenance import lookup_624_symbol
from .temporal import LiangTemporalEngine, TemporalConfig

STAR_ACTION_HINTS: dict[str, dict[str, str]] = {
    "太阳": {"lu": "利公开路演、远方拓展、面见男性长辈上司、宣传推广", "ji": "防心浮气躁、眼部疲劳、血压波动、与男性长辈上司顶撞"},
    "太阴": {"lu": "利不动产洽谈、财务收纳、居家置备、夜间静思企划、女性贵人", "ji": "严防熬夜失眠或睡过头误点缺勤、防情绪内耗、妇科水厄与暗亏"},
    "廉贞": {"lu": "利创意才艺变现、公关宴请、偏财机缘、情感升温", "ji": "严防行政文书罚单、电器电脑故障、上火发炎血光、冲动口角"},
    "巨门": {"lu": "利谈判演讲、教学咨询、口才成交、美食品鉴", "ji": "严防口舌是非、小人暗算猜忌、沟通误解、肠胃不适"},
    "贪狼": {"lu": "利社交应酬、新业务探索、才艺展示、偏财合作", "ji": "防酒色应酬过劳、欲望分心、合作夺爱或无谓开销"},
    "武曲": {"lu": "利现金回款、金融结算、果断执行、实业签约", "ji": "防资金周转紧绷、金属器械磕碰、呼吸支气管不适、刚愎争执"},
    "天同": {"lu": "利休闲聚会、协调斡旋、餐饮医养、福气顺遂", "ji": "防懒散拖延误事、耳鸣泌尿肠胃失调、情绪消沉"},
    "天机": {"lu": "利方案企划、算法研发、短途奔走、灵机应变", "ji": "严防行车交通机械闪失、思虑打结失眠、四肢筋骨扭伤、临时变卦"},
    "破军": {"lu": "利大刀阔斧革新、开辟新市场、清仓周转、大笔偏财", "ji": "忌盲目梭哈破耗"},
    "天梁": {"lu": "利长辈庇荫、医药调理、法务合规、稳健长线", "ji": "防固执说教"},
    "紫微": {"lu": "利高位统筹、拜会核心决策层", "ji": "忌孤高自诩"},
    "文昌": {"lu": "利正统考证、合同签署、公文写作", "ji": "严防契约文书笔误漏章、支票票据差错、忘带证件"},
    "文曲": {"lu": "利口才表达、文艺创作、人际润滑", "ji": "防口头承诺失信、情绪纠缠唠叨、文书反复"},
    "左辅": {"lu": "得平辈幕僚协同助力", "ji": "防协作脱节"},
    "右弼": {"lu": "得机智中介贵人转圜", "ji": "防多头分心"},
}

MAJOR_EVENT_SPECS: dict[str, dict[str, Any]] = {
    "entrepreneurship": {
        "event_id": "entrepreneurship",
        "title": "创业开店 · 独立单干",
        "topic_id": "career",
        "guide_key": "机会际遇",
        "core_palaces": ("兄弟", "官禄", "财帛", "田宅", "迁移"),
        "description": "综合梁派《创业风险八式》、兄弟成就实力位、田宅财库与当前大限流年财官共振裁定。",
    },
    "career_move": {
        "event_id": "career_move",
        "title": "跳槽转行 · 升迁竞聘",
        "topic_id": "career",
        "guide_key": "职场升迁",
        "core_palaces": ("官禄", "兄弟", "父母", "迁移", "命宫"),
        "description": "综合梁派《职场升迁八式》、父母上司文书位、迁移社会舞台与流年官禄宫感应裁定。",
    },
    "real_estate": {
        "event_id": "real_estate",
        "title": "买房置产 · 搬迁阳宅",
        "topic_id": "wealth",
        "guide_key": "置产",
        "core_palaces": ("田宅", "兄弟", "财帛", "父母", "命宫"),
        "description": "综合梁派 P66 置产六宫、田宅入库链与 P48/P118/P121 斗数阳宅十二方位立向坐山裁定。",
    },
    "marriage_decision": {
        "event_id": "marriage_decision",
        "title": "结婚成家 · 正缘定夺",
        "topic_id": "marriage",
        "guide_key": "结婚",
        "core_palaces": ("夫妻", "福德", "田宅", "父母", "仆役"),
        "description": "综合梁派 P66 结婚六宫、婚姻对待位（财帛）与流年夫妻/红鸾成家机缘裁定。",
    },
    "divorce_crisis": {
        "event_id": "divorce_crisis",
        "title": "婚姻危机 · 离合止损",
        "topic_id": "marriage",
        "guide_key": "离婚",
        "core_palaces": ("夫妻", "田宅", "父母", "福德", "疾厄"),
        "description": "综合梁派离婚四忌铁律、独对夕阳格、分段再婚辨（P51）与流年夫妻/流年疾厄底限裁定。",
    },
    "major_investment": {
        "event_id": "major_investment",
        "title": "大额投资 · 股东合伙",
        "topic_id": "wealth",
        "guide_key": "赌博投机",
        "core_palaces": ("财帛", "田宅", "福德", "子女", "仆役"),
        "description": "综合偏财三星（破贪廉）、财库顺聚逆散（P16）、子女交友合伙位与流年破财风险裁定。",
    },
    "health_surgery": {
        "event_id": "health_surgery",
        "title": "重大疾厄 · 手术求医",
        "topic_id": "health",
        "guide_key": "病痛体质",
        "core_palaces": ("疾厄", "父母", "福德", "迁移", "子女"),
        "description": "综合疾病轻重四级、十八星脏腑病灶、疾厄自化忌出/父母冲疾法则与福寿禄链救应裁定。",
    },
    "lawsuit_dispute": {
        "event_id": "lawsuit_dispute",
        "title": "官非诉讼 · 契约维权",
        "topic_id": "interpersonal",
        "guide_key": "官非文书",
        "core_palaces": ("父母", "官禄", "迁移", "疾厄", "仆役"),
        "description": "综合 P67 官非五宫、父母文书位、廉贞囚星/巨门暗曜/文昌契约星与流年冲破裁定。",
    },
}

SHICHEN_META: tuple[tuple[int, str, str, str], ...] = (
    (0, "子", "00:00–01:00", "00:30"),
    (1, "丑", "01:00–03:00", "01:30"),
    (2, "寅", "03:00–05:00", "03:30"),
    (3, "卯", "05:00–07:00", "05:30"),
    (4, "辰", "07:00–09:00", "07:30"),
    (5, "巳", "09:00–11:00", "09:30"),
    (6, "午", "11:00–13:00", "11:30"),
    (7, "未", "13:00–15:00", "13:30"),
    (8, "申", "15:00–17:00", "15:30"),
    (9, "酉", "17:00–19:00", "17:30"),
    (10, "戌", "19:00–21:00", "19:30"),
    (11, "亥", "21:00–23:00", "21:30"),
)


def _parse_iso_date(s: str | Date | None) -> Date:
    if isinstance(s, Date):
        return s
    if not s:
        return Date.today()
    raw = str(s).strip()[:10]
    return Date.fromisoformat(raw)


def _lunar_label(cal: dict[str, Any]) -> str:
    if "lunar_text" in cal:
        return str(cal["lunar_text"])
    ly = cal.get("lunar_year", "")
    lm = int(cal.get("lunar_month", 1))
    ld = int(cal.get("lunar_day", 1))
    leap = "闰" if cal.get("is_leap_month") else ""
    return f"{ly}-{leap}{lm:02d}-{ld:02d}"


def _year_gz(cal: dict[str, Any]) -> str:
    return str(cal.get("year_ganzhi") or cal.get("lunar_year_ganzhi") or "")


class LiangAlmanacEngine:
    """每日 / 每月 / 每年 / 十年大限与重大事项本地全自动直断 + 智能 AI 升级闸门引擎。"""

    def __init__(
        self,
        chart: Chart,
        inference_result: dict[str, Any] | None = None,
        temporal_cfg: TemporalConfig | None = None,
    ):
        self.chart = chart
        self.inf_eng = LiangInferenceEngine(chart)
        self.inf = inference_result or self.inf_eng.run_all()
        self.tcfg = temporal_cfg or TemporalConfig()
        self.temp_eng = LiangTemporalEngine(chart, self.inf_eng, self.tcfg)
        self.pw = self.inf["calibration"]["palace_weights"]

    # ------------------------------------------------------------------
    # 内部单日量化与象义评分器（严格锚定梁派四化归回体盘与本命弱点图谱）
    # ------------------------------------------------------------------
    def _score_day_snapshot(self, snap: dict[str, Any]) -> dict[str, Any]:
        pos = snap["positions"]
        ann = pos["annual"]
        mon = pos["monthly"]
        day = pos["daily"]
        dec = pos["decadal"]

        db = day.get("soul_branch")
        if not db or not day.get("available", True):
            return {
                "net_score": 0.0,
                "ausp_score": 0.0,
                "risk_score": 0.0,
                "intensity_level": "L0",
                "grade_label": "原典闰月留白（流日待双盘参看）",
                "lu_star": "",
                "ji_star": "",
                "lu_parent_palace": "",
                "ji_parent_palace": "",
            }

        p_weight = self.pw[db]
        opp_weight = self.pw[C.opposite(db)]
        fl_n = day.get("flights_to_natal") or {}
        mon_pmap = mon.get("palace_map") or {}
        lu_n = fl_n.get("禄") or {}
        qu_n = fl_n.get("权") or {}
        ji_n = fl_n.get("忌") or {}
        lu_parent_pal = mon_pmap.get(lu_n.get("target_branch")) or lu_n.get("target_natal_palace") or ""
        qu_parent_pal = mon_pmap.get(qu_n.get("target_branch")) or qu_n.get("target_natal_palace") or ""
        ji_parent_pal = mon_pmap.get(ji_n.get("target_branch")) or ji_n.get("target_natal_palace") or ""

        ausp = p_weight["prosperity_index"] * 0.35 + (1.4 if p_weight["lu_chain_count"] >= 3 else 0.0)
        risk = p_weight["vulnerability_index"] * 0.38 + opp_weight["vulnerability_index"] * 0.22

        if lu_parent_pal in ("命宫", "财帛", "官禄", "田宅", "福德", "兄弟"):
            ausp += 1.8
        if qu_parent_pal in ("命宫", "官禄", "财帛", "迁移"):
            ausp += 0.9
        if ji_parent_pal in ("命宫", "疾厄", "财帛", "田宅", "夫妻", "迁移"):
            risk += 1.9
        if ji_n.get("target_branch") and self.pw[ji_n["target_branch"]]["vulnerability_index"] >= 3.5:
            risk += 1.8  # 流日忌打入原盘重度脆弱宫（本命弱点图谱激活！）
        if lu_n.get("target_branch") and self.pw[lu_n["target_branch"]]["prosperity_index"] >= 3.5:
            ausp += 1.4

        # 层级锁死上限（流日正常上限 L3；唯流年/流月同步踏破局且流日引爆时标 L4 共振日）
        ann_broken = bool(ann.get("triggers_natal_broken_structures") or ann.get("triggers_natal_chong_structures"))
        mon_broken = bool(mon.get("available") and (mon.get("triggers_natal_broken_structures") or mon.get("triggers_natal_chong_structures")))
        if risk >= 5.2 and (ann_broken or mon_broken):
            level = "L4"
        elif risk >= 3.8 or ausp >= 4.5:
            level = "L3"
        elif risk >= 2.2 or ausp >= 2.8:
            level = "L2"
        elif risk >= 1.0 or ausp >= 1.2:
            level = "L1"
        else:
            level = "L0"

        net = round(ausp - risk, 2)
        if net >= 2.2 and risk < 2.5:
            grade = "大吉推进日"
        elif net >= 0.8:
            grade = "顺遂吉日"
        elif net <= -2.2 or level == "L4":
            grade = "重点防险日"
        elif net <= -0.8:
            grade = "谨慎守成日"
        else:
            grade = "平稳常规日"

        return {
            "net_score": net,
            "ausp_score": round(ausp, 2),
            "risk_score": round(risk, 2),
            "intensity_level": level,
            "grade_label": grade,
            "lu_star": lu_n.get("star") or "",
            "ji_star": ji_n.get("star") or "",
            "lu_parent_palace": lu_parent_pal,
            "ji_parent_palace": ji_parent_pal,
            "decadal_branch": dec.get("soul_branch"),
        }

    # ------------------------------------------------------------------
    # 1. 每日全息运势与十二时辰行事直断（0 AI）
    # ------------------------------------------------------------------
    def daily_briefing(self, target_date: str | Date | None = None) -> dict[str, Any]:
        d = _parse_iso_date(target_date)
        d_str = d.isoformat()
        snap = self.temp_eng.analyze_date(d_str)
        sc = self._score_day_snapshot(snap)
        pos = snap["positions"]
        day = pos["daily"]
        mon = pos["monthly"]
        ann = pos["annual"]

        if not day.get("available", True) or not day.get("soul_branch"):
            return {
                "date": d_str,
                "lunar": _lunar_label(snap["calendar"]),
                "available": False,
                "grade_label": sc["grade_label"],
                "intensity_level": "L0",
                "headline": "当前处于农历闰月，严格梁派模式下流月动盘留白（可在流月页切换『前15日当月/后15日下月』参看）。",
                "domains": {},
                "dos": ["复盘整理既有事务", "双盘比对上下两月气机"],
                "donts": ["忌在闰月未知窗口盲目豪赌签约"],
                "hourly_ranking": [],
                "best_hours": [],
                "caution_hours": [],
                "ai_escalation": self.evaluate_ai_escalation(context="daily", target_date=d_str),
            }

        db = day["soul_branch"]
        natal_over = day["overlaps_natal_palace"]
        lu_star, ji_star = sc["lu_star"], sc["ji_star"]
        lu_pp, ji_pp = sc["lu_parent_palace"], sc["ji_parent_palace"]
        lu_hint = STAR_ACTION_HINTS.get(lu_star, {}).get("lu", "顺势推进当日核心业务")
        ji_hint = STAR_ACTION_HINTS.get(ji_star, {}).get("ji", "保持节奏稳健、留足时间余量")

        sym_lu = lookup_624_symbol("flight", "命宫", lu_pp, "禄")["meaning"] if lu_pp and lu_pp != "命宫" else f"流日{lu_star}化禄自发喜悦顺畅"
        sym_ji = lookup_624_symbol("flight", "命宫", ji_pp, "忌")["meaning"] if ji_pp and ji_pp != "命宫" else f"流日{ji_star}化忌收敛专注自省"

        domains = {
            "overall": (
                f"流日命宫踏【{db}】（叠本命{natal_over}），引动强度【{sc['intensity_level']} · {sc['grade_label']}】。"
                f"流日{day.get('active_stem', '')}干飞【{lu_star}禄】入流月{lu_pp}，飞【{ji_star}忌】入流月{ji_pp}。"
            ),
            "wealth": (
                f"求财与收支：{'今日财气活络，宜回款洽谈或推进变现' if lu_pp in ('财帛', '田宅', '兄弟', '官禄') else '正财平稳按计划执行'}；"
                f"{'流日化忌触及流月' + ji_pp + '，严控冲动消费、借贷担保与高风险短线交易' if ji_pp in ('财帛', '田宅', '兄弟', '仆役') else '无直接破库冲财信号，量入为出即可'}。"
            ),
            "career_study": (
                f"事业与文书：{lu_hint}（{sym_lu[:42]}）；"
                f"{'今日文书契约与细节务必双人复核（' + ji_hint + '）' if ji_star in ('文昌', '文曲', '廉贞', '巨门') or ji_pp in ('父母', '官禄') else '公务推进宜抓重点、少分心'}。"
            ),
            "relationship": (
                f"感情与人际：{'人缘柔和易得助力，适合约谈聚首' if lu_pp in ('夫妻', '仆役', '迁移', '命宫') else '人际往来平实守礼'}；"
                f"{'流日忌入' + ji_pp + '，与伴侣或合作方忌逞口舌争强，宜换位冷处理' if ji_pp in ('夫妻', '仆役', '迁移') or ji_star == '巨门' else '对待平稳无大摩擦'}。"
            ),
            "health_travel": (
                f"健康与出行：{ji_hint}（{sym_ji[:42]}）。"
                f"{'流日踏入原盘较高压宫位，外出驾车与作息须留余量、勿赶夜路熬夜' if sc['risk_score'] >= 2.8 else '身心节律总体可控，适度舒展即可'}。"
            ),
        }

        dos = [lu_hint, f"优先围绕【{lu_pp} / 本命{natal_over}】相关事项发力"]
        donts = [ji_hint]
        if sc["risk_score"] >= 3.0:
            donts.append(f"避开在流月【{ji_pp}】事务上硬碰硬或仓促拍板")

        # 计算当日十二时辰红黑榜（流日命宫 db 起子时顺行一时辰一宫，飞化归流日体盘）
        hourly_rows: list[dict[str, Any]] = []
        db_idx = C.branch_idx(db)
        for s_idx, s_branch, window_txt, _ in SHICHEN_META:
            hb_idx = (db_idx + s_idx) % 12
            hb = C.BRANCHES[hb_idx]
            h_stem = self.chart.palaces[hb].stem
            sihua_h = C.sihua_of(h_stem, "tongxing")
            h_lu_b = self.chart.palace_of_star(sihua_h["禄"])
            h_ji_b = self.chart.palace_of_star(sihua_h["忌"])
            # 归回流日十二宫宫职
            lu_day_pal = C.PALACE_NAMES[(db_idx - C.branch_idx(h_lu_b)) % 12] if h_lu_b else ""
            ji_day_pal = C.PALACE_NAMES[(db_idx - C.branch_idx(h_ji_b)) % 12] if h_ji_b else ""

            h_score = self.pw[hb]["prosperity_index"] * 0.25 - self.pw[hb]["vulnerability_index"] * 0.28
            if lu_day_pal in ("命宫", "财帛", "官禄", "田宅", "迁移"):
                h_score += 1.5
            if ji_day_pal in ("命宫", "疾厄", "财帛", "迁移", "夫妻"):
                h_score -= 1.6
            h_score = round(h_score, 2)
            tag = "黄金吉时" if h_score >= 1.0 else ("避忌凶时" if h_score <= -1.0 else "平")
            hourly_rows.append({
                "shichen": f"{s_branch}时",
                "clock_window": window_txt,
                "hourly_soul_branch": hb,
                "overlaps_natal": self.inf_eng.name_of[hb],
                "stem": h_stem,
                "lu_to_daily": f"{sihua_h['禄']}禄→流日{lu_day_pal}",
                "ji_to_daily": f"{sihua_h['忌']}忌→流日{ji_day_pal}",
                "score": h_score,
                "verdict": tag,
            })

        best_hours = [r for r in sorted(hourly_rows, key=lambda x: x["score"], reverse=True)[:3]]
        caution_hours = [r for r in sorted(hourly_rows, key=lambda x: x["score"])[:2] if r["score"] < 0]

        return {
            "date": d_str,
            "lunar": _lunar_label(snap["calendar"]),
            "year_ganzhi": _year_gz(snap["calendar"]),
            "day_ganzhi": snap["calendar"]["day_ganzhi"],
            "virtual_age": snap["virtual_age"],
            "available": True,
            "daily_soul_branch": db,
            "overlaps_natal_palace": natal_over,
            "monthly_soul_branch": mon.get("soul_branch"),
            "annual_soul_branch": ann.get("soul_branch"),
            "intensity_level": sc["intensity_level"],
            "grade_label": sc["grade_label"],
            "net_score": sc["net_score"],
            "ausp_score": sc["ausp_score"],
            "risk_score": sc["risk_score"],
            "headline": domains["overall"],
            "domains": domains,
            "dos": dos,
            "donts": donts,
            "hourly_ranking": hourly_rows,
            "best_hours": best_hours,
            "caution_hours": caution_hours,
            "ai_escalation": self.evaluate_ai_escalation(context="daily", target_date=d_str, daily_score=sc),
        }

    # ------------------------------------------------------------------
    # 2. 每月全景直断与全月红黑日历（0 AI）
    # ------------------------------------------------------------------
    def monthly_panorama(self, year: int, month: int) -> dict[str, Any]:
        _, last_day = pycal.monthrange(year, month)
        day_cards: list[dict[str, Any]] = []
        for day_num in range(1, last_day + 1):
            d_obj = Date(year, month, day_num)
            snap = self.temp_eng.analyze_date(d_obj)
            sc = self._score_day_snapshot(snap)
            dp = snap["positions"]["daily"]
            mp = snap["positions"]["monthly"]
            day_cards.append({
                "date": d_obj.isoformat(),
                "lunar": _lunar_label(snap["calendar"]),
                "monthly_branch": mp.get("soul_branch"),
                "monthly_overlaps_natal": mp.get("overlaps_natal_palace"),
                "daily_branch": dp.get("soul_branch"),
                "daily_overlaps_natal": dp.get("overlaps_natal_palace"),
                "grade_label": sc["grade_label"],
                "intensity_level": sc["intensity_level"],
                "net_score": sc["net_score"],
                "lu_focus": f"{sc['lu_star']}禄→{sc['lu_parent_palace']}" if sc["lu_star"] else "—",
                "ji_focus": f"{sc['ji_star']}忌→{sc['ji_parent_palace']}" if sc["ji_star"] else "—",
            })

        mid_snap = self.temp_eng.analyze_date(Date(year, month, 15))
        mp = mid_snap["positions"]["monthly"]
        ann = mid_snap["positions"]["annual"]
        mb = mp.get("soul_branch")
        if mb and mp.get("available"):
            fl_n = mp.get("flights_to_natal") or {}
            ann_pmap = ann.get("palace_map") or {}
            m_lu_n = fl_n.get("禄") or {}
            m_ji_n = fl_n.get("忌") or {}
            m_lu_parent = ann_pmap.get(m_lu_n.get("target_branch")) or m_lu_n.get("target_natal_palace") or ""
            m_ji_parent = ann_pmap.get(m_ji_n.get("target_branch")) or m_ji_n.get("target_natal_palace") or ""
            month_summary = (
                f"{year}年{month:02d}月主段流月命宫坐【{mb}】（叠本命{mp.get('overlaps_natal_palace')}），"
                f"以原盘{mp.get('active_stem')}干飞【{m_lu_n.get('star')}禄】入流年{m_lu_parent}（本命{m_lu_n.get('target_natal_palace')}），"
                f"飞【{m_ji_n.get('star')}忌】入流年{m_ji_parent}（本命{m_ji_n.get('target_natal_palace')}）。"
            )
            month_domains = {
                "wealth_career": f"本月机缘重心在流年【{m_lu_parent}】，宜顺着{m_lu_n.get('star')}星属性推进业务回款与布局。",
                "risk_focus": f"本月压力与消耗集中于流年【{m_ji_parent}】（{STAR_ACTION_HINTS.get(m_ji_n.get('star', ''), {}).get('ji', '谨防贪多冒进')}）。",
            }
        else:
            month_summary = f"{year}年{month:02d}月涉及农历闰月窗口，严格梁派模式下保留双月候选边界。"
            month_domains = {"wealth_career": "宜稳守复盘既有项目", "risk_focus": "闰月交替期忌大额盲目扩张"}

        def _ten_day_avg(sub: list[dict[str, Any]]) -> str:
            if not sub:
                return "平稳"
            avg = sum(x["net_score"] for x in sub) / len(sub)
            return f"均分 {avg:+.2f}（{'气机偏旺宜进取' if avg >= 0.4 else ('压力偏重宜守成' if avg <= -0.4 else '吉凶参半稳步走')}）"

        top_auspicious_days = sorted(day_cards, key=lambda x: x["net_score"], reverse=True)[:5]
        top_caution_days = sorted(day_cards, key=lambda x: x["net_score"])[:5]

        return {
            "year": year,
            "month": month,
            "annual_soul_branch": ann.get("soul_branch"),
            "primary_monthly_branch": mb,
            "month_summary": month_summary,
            "month_domains": month_domains,
            "ten_day_rhythm": {
                "early_1_10": _ten_day_avg(day_cards[:10]),
                "mid_11_20": _ten_day_avg(day_cards[10:20]),
                "late_21_end": _ten_day_avg(day_cards[20:]),
            },
            "top_auspicious_days": top_auspicious_days,
            "top_caution_days": top_caution_days,
            "days": day_cards,
        }

    # ------------------------------------------------------------------
    # 3. 每年流年天地人全景与十二流月强弱排行（0 AI）
    # ------------------------------------------------------------------
    def annual_panorama(self, year: int) -> dict[str, Any]:
        mid_snap = self.temp_eng.analyze_date(Date(year, 6, 15))
        pos = mid_snap["positions"]
        ann = pos["annual"]
        dec = pos["decadal"]
        ab = ann["soul_branch"]
        db = dec["soul_branch"]
        ab_w = self.pw[ab]

        ann_fl = ann["flights_to_natal"]
        lu_natal = ann_fl["禄"]["target_natal_palace"]
        qu_natal = ann_fl["权"]["target_natal_palace"]
        ji_natal = ann_fl["忌"]["target_natal_palace"]
        lu_star = ann_fl["禄"]["star"]
        ji_star = ann_fl["忌"]["star"]

        # 流年十二宫落原盘位置（流夫、流财、流官、流疾、流田、流父）
        role_branches = {
            rp: C.shift(ab, -C.PALACE_NAMES.index(rp))
            for rp in ("命宫", "财帛", "官禄", "夫妻", "疾厄", "田宅", "父母", "迁移", "子女")
        }

        ann_broken_list = list(ann.get("triggers_natal_broken_structures") or ()) + list(ann.get("triggers_natal_chong_structures") or ())
        net_year = round(
            ab_w["prosperity_index"] * 0.55 - ab_w["vulnerability_index"] * 0.55
            + (2.0 if ann.get("triggers_natal_lu_chain_count", 0) >= 3 else 0.0)
            - (2.5 if ann_broken_list else 0.0),
            2,
        )
        if net_year >= 2.0:
            year_grade = "【流年大吉·乘势开拓年】"
        elif net_year >= 0.4:
            year_grade = "【流年顺遂·稳中有进年】"
        elif net_year <= -2.2:
            year_grade = "【流年重压·防险守成年】"
        else:
            year_grade = "【流年平实·耕耘蓄势年】"

        domain_verdicts = {
            "overall": (
                f"{year}年（{_year_gz(mid_snap['calendar'])} · 虚岁{mid_snap['virtual_age']}岁）{year_grade}："
                f"大限行【{db}(本命{dec['overlaps_natal_palace']})】，流年太岁踏【{ab}(本命{ann['overlaps_natal_palace']})】，"
                f"流年{ann['active_stem']}干飞{lu_star}禄入本命{lu_natal}、{ann_fl['权']['star']}权入本命{qu_natal}、{ji_star}忌入本命{ji_natal}。"
            ),
            "wealth_estate": (
                f"财运与置产：流财踏【{role_branches['财帛']}】（兴旺{self.pw[role_branches['财帛']]['prosperity_index']} / 脆弱{self.pw[role_branches['财帛']]['vulnerability_index']}），"
                f"流田踏【{role_branches['田宅']}】。"
                f"{'流年禄权照入财库线，利资产配置与增收' if lu_natal in ('财帛', '田宅', '兄弟', '命宫') else '正财凭实业累积'}；"
                f"{'流年化忌入本命' + ji_natal + '，严防破财担保与大额投机损耗' if ji_natal in ('财帛', '田宅', '兄弟', '仆役') else '财库无直接流忌冲破'}。"
            ),
            "career_promotion": (
                f"事业与升迁：流官踏【{role_branches['官禄']}】（本命{self.inf_eng.name_of[role_branches['官禄']]}）。"
                f"{'流年引动' + str(ann.get('triggers_natal_lu_chain_count', 0)) + '禄吉链，职场贵人机遇显著' if ann.get('triggers_natal_lu_chain_count', 0) >= 3 else '宜深耕核心专业壁垒'}；"
                f"{'流忌入' + ji_natal + '，职场变动压力较大，忌裸辞盲动' if ji_natal in ('官禄', '兄弟', '父母') else '事业盘面稳健'}。"
            ),
            "marriage_romance": (
                f"感情与婚姻：流夫踏【{role_branches['夫妻']}】（脆弱度{self.pw[role_branches['夫妻']]['vulnerability_index']}）。"
                f"{'流年禄入' + lu_natal + '，单身利结缘成家、已婚利添喜互动' if lu_natal in ('夫妻', '田宅', '福德', '仆役') else '感情重在日常体谅'}；"
                f"{'流夫踏原盘高压位或流忌触及夫妻对待线，须严防冷战口角与信任摩擦' if self.pw[role_branches['夫妻']]['vulnerability_index'] >= 3.2 or ji_natal in ('夫妻', '福德', '财帛') else '婚姻宫位平稳'}。"
            ),
            "health_safety": (
                f"疾厄与出行：流疾踏【{role_branches['疾厄']}】（脆弱度{self.pw[role_branches['疾厄']]['vulnerability_index']}），流迁踏【{role_branches['迁移']}】。"
                f"{STAR_ACTION_HINTS.get(ji_star, {}).get('ji', '注意劳逸平衡')}。"
                f"{'本年流命/流疾引动原盘受破结构（' + '、'.join(ann_broken_list) + '），务作年度全面体检并严守交通安全' if (ann_broken_list or self.pw[role_branches['疾厄']]['vulnerability_index'] >= 3.5) else '身体大盘无重破险象'}。"
            ),
        }

        # 扫描公历年覆盖之全部农历流月并给出逐月强弱排行
        scan = self.temp_eng.scan_year_daily(year)
        month_buckets: dict[str, list[dict[str, Any]]] = {}
        for row in scan["days"]:
            lp = str(row.get("lunar", "")).split("-")
            mkey = f"{lp[0]}-{lp[1]}" if len(lp) >= 2 else row["date"][:7]
            month_buckets.setdefault(mkey, []).append(row)

        monthly_curve: list[dict[str, Any]] = []
        for mkey, m_days in month_buckets.items():
            mb = m_days[0].get("monthly_branch")
            if mb:
                mw = self.pw[mb]
                m_fl_lu = self.inf_eng.palace_edges[(mb, "禄")]
                m_fl_ji = self.inf_eng.palace_edges[(mb, "忌")]
                m_score = round(mw["prosperity_index"] * 0.45 - mw["vulnerability_index"] * 0.48 + (1.2 if mw["lu_chain_count"] >= 3 else 0.0), 2)
                m_verdict = "黄金发力月" if m_score >= 1.2 else ("高危布防月" if m_score <= -1.2 else "平稳耕耘月")
                focus = f"叠本命{self.inf_eng.name_of[mb]} · {m_fl_lu.star}禄→本{m_fl_lu.target_palace} / {m_fl_ji.star}忌→本{m_fl_ji.target_palace}"
            else:
                m_score = 0.0
                m_verdict = "闰月留白窗口"
                focus = "原典闰月双盘参看"
            monthly_curve.append({
                "lunar_month": mkey,
                "solar_range": f"{m_days[0]['date']} ~ {m_days[-1]['date']}",
                "monthly_branch": mb or "UNKNOWN",
                "score": m_score,
                "verdict": m_verdict,
                "focus": focus,
            })

        best_months = sorted([m for m in monthly_curve if m["monthly_branch"] != "UNKNOWN"], key=lambda x: x["score"], reverse=True)[:3]
        caution_months = sorted([m for m in monthly_curve if m["monthly_branch"] != "UNKNOWN"], key=lambda x: x["score"])[:3]

        return {
            "year": year,
            "year_ganzhi": _year_gz(mid_snap["calendar"]),
            "virtual_age": mid_snap["virtual_age"],
            "decadal_branch": db,
            "annual_branch": ab,
            "net_year_score": net_year,
            "year_grade": year_grade,
            "domain_verdicts": domain_verdicts,
            "monthly_curve": monthly_curve,
            "best_months": best_months,
            "caution_months": caution_months,
            "ai_escalation": self.evaluate_ai_escalation(context="annual", target_date=f"{year}-06-15"),
        }

    # ------------------------------------------------------------------
    # 4. 八大人生重大事项确定性裁决台（断大事本地主裁 + AI 升级闸门）
    # ------------------------------------------------------------------
    def adjudicate_major_event(self, event_type: str = "entrepreneurship", target_date: str | Date | None = None) -> dict[str, Any]:
        spec = MAJOR_EVENT_SPECS.get(event_type, MAJOR_EVENT_SPECS["entrepreneurship"])
        d = _parse_iso_date(target_date)
        snap = self.temp_eng.analyze_date(d)
        pos = snap["positions"]
        dec = pos["decadal"]
        ann = pos["annual"]

        tid = spec["topic_id"]
        tdata = self.inf["topics"][tid]
        tcal = self.inf["calibration"]["topic_calibration"][tid]

        core_bs = [self.inf_eng.branch_of[p] for p in spec["core_palaces"] if p in self.inf_eng.branch_of]
        core_pros = sum(self.pw[b]["prosperity_index"] for b in core_bs) / max(1, len(core_bs))
        core_vuln = sum(self.pw[b]["vulnerability_index"] for b in core_bs) / max(1, len(core_bs))

        # 运限契合度：大限与流年飞禄/权是否入核心宫 vs 飞忌是否冲破核心宫
        core_set = set(spec["core_palaces"])
        core_opp_bs = {C.opposite(b) for b in core_bs}
        dec_lu_hit = dec["flights_to_natal"]["禄"]["target_natal_palace"] in core_set
        ann_lu_hit = ann["flights_to_natal"]["禄"]["target_natal_palace"] in core_set
        dec_ji_hit = dec["flights_to_natal"]["忌"]["target_natal_palace"] in core_set or dec["flights_to_natal"]["忌"]["target_branch"] in core_opp_bs
        ann_ji_hit = ann["flights_to_natal"]["忌"]["target_natal_palace"] in core_set or ann["flights_to_natal"]["忌"]["target_branch"] in core_opp_bs

        natal_score = round(tcal["net_balance"] * 0.55 + (core_pros - core_vuln) * 0.45, 2)
        timing_score = round(
            (2.2 if dec_lu_hit else 0.0) + (2.0 if ann_lu_hit else 0.0)
            - (2.4 if dec_ji_hit else 0.0) - (2.2 if ann_ji_hit else 0.0)
            + (self.pw[ann["soul_branch"]]["prosperity_index"] - self.pw[ann["soul_branch"]]["vulnerability_index"]) * 0.30,
            2,
        )
        total_score = round(natal_score + timing_score, 2)

        if total_score >= 3.0 and not (dec_ji_hit and ann_ji_hit):
            verdict_tier = "【大吉可行 · 顺势强推】"
            action_directive = "先天格局底盘与当前大限流年吉化同频共振，宜把握窗口果断落地执行。"
        elif total_score >= 0.5:
            verdict_tier = "【稳健可行 · 量力分步推进】"
            action_directive = "先天或运限具备支撑条件，但局部见忌星牵制，宜严控杠杆、分阶段稳扎稳打。"
        elif total_score >= -2.5:
            verdict_tier = "【阻力偏重 · 宜守成缓行】"
            action_directive = "当前核心宫位忌压大于禄助，贸然强推易事倍功半，宜先蓄力整改或择下佳流月再议。"
        else:
            verdict_tier = "【高危禁动 · 严防重破止损】"
            action_directive = "先天弱点宫位遭大限流年忌星正面叠冲，切忌孤注一掷、盲目投资或硬碰抗争，当以保全元气与现金流为第一铁律。"

        # 提取与本事项直接关联的梁氏专论铁口
        sf_all = [x for grp in self.inf["special_formulas"].values() for x in grp]
        yz = self.inf["calibration"]["yangzhai_layout"]
        tactical_steps = [
            f"参看核心宫位群：{'、'.join(spec['core_palaces'])}（平均兴旺度 {core_pros:.2f} / 平均脆弱度 {core_vuln:.2f}）",
            f"大限行【{dec['soul_branch']}(本命{dec['overlaps_natal_palace']})】飞禄入本命{dec['flights_to_natal']['禄']['target_natal_palace']}、飞忌入本命{dec['flights_to_natal']['忌']['target_natal_palace']}",
            f"流年行【{ann['soul_branch']}(本命{ann['overlaps_natal_palace']})】飞禄入本命{ann['flights_to_natal']['禄']['target_natal_palace']}、飞忌入本命{ann['flights_to_natal']['忌']['target_natal_palace']}",
            f"空间阳宅配合：办公/立向宜取【{'、'.join(yz['yang_facing_recommendations'][:2])}】，避开【{'、'.join(yz['taboo_facing_warnings'][:2]) or '生年忌冲方'}】",
        ]

        ai_esc = self.evaluate_ai_escalation(
            context="major_event",
            target_date=d.isoformat(),
            event_type=event_type,
            major_scores={"natal_score": natal_score, "timing_score": timing_score, "total_score": total_score},
        )

        return {
            "event_id": spec["event_id"],
            "title": spec["title"],
            "description": spec["description"],
            "target_date": d.isoformat(),
            "virtual_age": snap["virtual_age"],
            "verdict_tier": verdict_tier,
            "action_directive": action_directive,
            "scores": {
                "natal_foundation_score": natal_score,
                "temporal_resonance_score": timing_score,
                "combined_decision_score": total_score,
            },
            "natal_topic_grade": tdata["pattern_grade"],
            "calibrated_regime": tcal["calibrated_regime"],
            "tactical_steps": tactical_steps,
            "related_special_verdicts": sf_all[:8],
            "ai_escalation": ai_esc,
        }

    # ------------------------------------------------------------------
    # 5. 智能 AI 升级闸门 + 一键零幻觉断大事 AI 求测包生成器
    # ------------------------------------------------------------------
    def evaluate_ai_escalation(
        self,
        *,
        context: str = "general",
        target_date: str | None = None,
        event_type: str | None = None,
        daily_score: dict[str, Any] | None = None,
        major_scores: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        """判定当前问题是否完全由本地确定性引擎终结，抑或属于值得联动 AI 深度推演现实落地方案的 2% 复杂情形。"""
        d_str = target_date or Date.today().isoformat()
        snap = self.temp_eng.analyze_date(d_str)
        triggers: list[dict[str, str]] = []

        # 条件 1：出生时刻处于历史夏令时争议窗、子时换日边界或农历闰月
        bd = self.chart.birth.to_dict()
        if bd.get("dst_ambiguity") or bd.get("is_leap_month") or snap["calendar"].get("is_leap_month"):
            triggers.append({
                "code": "DUAL_CHART_OR_LEAP_BOUNDARY",
                "reason": "涉及历史夏令时临界或农历闰月双盘边界，可结合过往已发生大事由 AI 辅助比对定盘。",
            })

        # 条件 2：核心专题出现【禄忌双强剧烈交战（CONFLICT：>=3禄 且 >=3忌）】
        conflict_topics = [
            t["name"] for t in self.inf["topics"].values()
            if t["auspicious"]["max_lu_chain"] >= 3 and t["inauspicious"]["max_ji_count"] >= 3
        ]
        if context in ("major_event", "annual", "general") and conflict_topics:
            triggers.append({
                "code": "HIGH_LU_HIGH_JI_CONFLICT",
                "reason": f"【{'、'.join(conflict_topics[:3])}】呈多禄与多忌双强并见之大起大落结构，需结合现实行业筹码权衡攻守次序。",
            })

        # 条件 3：重大事项先天与运限一吉一凶反向撕裂（如先天大吉而流年大凶，或先天受破而大限逢禄）
        if major_scores:
            ns, ts = major_scores["natal_score"], major_scores["timing_score"]
            if (ns >= 1.5 and ts <= -1.5) or (ns <= -1.5 and ts >= 1.5):
                triggers.append({
                    "code": "NATAL_TIMING_DIVERGENCE",
                    "reason": f"断大事出现【命好限逆 / 命弱逢运】（先天分 {ns:+.2f} vs 运限分 {ts:+.2f}），适合将现实备选方案交由 AI 对照推演。",
                })

        # 条件 4：L4 级跨层多忌共振预警
        if (daily_score and daily_score.get("intensity_level") == "L4") or (
            snap["positions"]["annual"].get("triggers_natal_broken_structures") and snap["positions"]["decadal"].get("triggers_natal_broken_structures")
        ):
            triggers.append({
                "code": "L4_CRITICAL_CROSSROADS",
                "reason": "大限与流年同步触发原盘三忌以上受破连通管（L4级重大人生窗口），可联动 AI 制定细化风控预案。",
            })

        needs_ai = bool(triggers) and context != "daily" or (daily_score or {}).get("intensity_level") == "L4"
        recommendation = (
            "建议可按需联动 AI 深度推演现实方案（直接通过 MCP 连接 Codex/Claude，或复制下方【零幻觉求测事实包】投喂顶级推理模型）"
            if needs_ai
            else "无需调用 AI（本地梁派确定性引擎已完成 100% 精确裁断，0 Token 零幻觉）"
        )

        # 生成浓缩、零幻觉、防篡改的 AI 求测事实包（约 800–1,100 tokens）
        ev_title = MAJOR_EVENT_SPECS.get(event_type or "", {}).get("title", "综合重大事项研判")
        dec = snap["positions"]["decadal"]
        ann = snap["positions"]["annual"]
        mon = snap["positions"]["monthly"]
        sf_lines = [f"- [{x['code']}] {x['verdict']}" for grp in self.inf["special_formulas"].values() for x in grp][:8]
        topic_lines = [
            f"- {t['name']}：{t['pattern_grade']}（最高{t['auspicious']['max_lu_chain']}禄 / 单式最高{t['inauspicious']['max_ji_count']}忌）"
            for t in self.inf["topics"].values()
        ]
        prompt_packet = "\n".join([
            "【梁派飞星紫微斗数 · 本地确定性引擎已核验事实包（严禁重新排盘或混入三合/钦天别派伪诀）】",
            f"1. 命造基准：{bd.get('lunar')}（{self.chart.year_ganzhi}年 · {self.chart.birth.gender}命 · 命坐{self.chart.palaces[self.chart.soul].stem}{self.chart.soul} · {self.chart.ju_name}）",
            f"2. 生年四化：" + "、".join(f"{st}化{h}({self.inf_eng.name_of.get(self.chart.palace_of_star(st), '?')})" for h, st in self.chart.birth_transformations()),
            f"3. 推算时点：{d_str}（虚岁 {snap['virtual_age']}）｜ 大限：{dec.get('soul_branch')}(叠本{dec.get('overlaps_natal_palace')}) ｜ 流年：{ann.get('soul_branch')}(叠本{ann.get('overlaps_natal_palace')}) ｜ 流月：{mon.get('soul_branch') or '闰月留白'}",
            f"4. 全盘最旺宫位：" + "、".join(f"{x['palace']}({x['prosperity_index']})" for x in self.inf["calibration"]["most_prosperous_palaces"][:3]),
            f"5. 全盘最弱受破宫位：" + "、".join(f"{x['palace']}({x['vulnerability_index']}·{x['band']})" for x in self.inf["calibration"]["most_vulnerable_palaces"][:3]),
            "6. 十大专题确定性定品：",
            *topic_lines,
            "7. 已命中梁氏原典专论铁口：",
            *(sf_lines or ["- 无极端破格专论"]),
            f"8. 当前升级触发原因：{'；'.join(t['reason'] for t in triggers) if triggers else '用户主动发起重大现实决策深研'}",
            "",
            f"【请基于以上 100% 锁定的梁派飞星推理结果，针对『{ev_title}』与我补充的现实处境（行业/筹码/备选方案 A vs B），",
            "严格在梁派『宫位为骨、四化串连为筋、用归于体』框架内，推演具体进退时机、合同风控条款与最优行动路径，严禁自行编造盘面星曜！】",
        ])

        return {
            "needs_ai": needs_ai,
            "status_badge": "AI_OPTIONAL_ESCALATION" if needs_ai else "LOCAL_ENGINE_SUFFICIENT",
            "recommendation": recommendation,
            "triggers": triggers,
            "architecture_explanation": (
                "最优人机协同范式：①排盘、四化串连、单干互斥追忌、624象与每日/每月/每年/常规大事 100% 由本地引擎毫秒级完成（杜绝大模型排盘算错星曜之顽疾）；"
                "②唯有当遇到『禄忌双强剧烈冲突』『命好限逆重大抉择』或需将命理符号映射到复杂现实合同/多合伙人博弈时，才将上方已核验事实包一键交由 AI 做现实策略收敛。"
            ),
            "zero_hallucination_prompt_packet": prompt_packet,
        }
