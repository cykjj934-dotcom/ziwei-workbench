"""梁派飞星结构能量轻重校准、六亲借盘全序、斗数阳宅十二方位与《紫微斗数全书》古籍星格对照引擎。

严格遵循两大铁律：
1. 主推理权唯一归属梁若瑜飞星体系（宫位为骨、四化串连为筋脉、星性为皮毛；唯独太阳太阴审庙旺失辉 P150）。
2. 古籍《紫微斗数全书》卷一四十九格（定富局6/定贵局27/定贫贱局8/定杂局8）与《斗数骨髓赋》经本仓库本地 17,280 盘（60甲子×12农历月×24节气/时位空间）几何可达性穷举校核，并对照 Renhuai123/ziwei-doushu 与 learnwithu/mingli-master 公开盘点后，
   以显式【古籍全书星格对照】分层输出，补充星曜静态底色与空宫借星参考，绝不越权覆盖梁派飞星串连结论。
"""
from __future__ import annotations

from typing import Any

from .. import constants as C
from ..chart import Chart
from ..palace_graph import EXPRESSION_PALACES, FOUR_TRINE_GROUPS, trine_group_of

LONGEVITY_STARS = frozenset({"紫微", "天相", "天同", "天梁", "贪狼"})
HORSE_STARS = frozenset({"天机", "太阳", "左辅", "右弼", "文昌", "文曲"})
WINDFALL_STARS = frozenset({"破军", "贪狼", "廉贞"})
PEACH_STARS = frozenset({"廉贞", "贪狼"})
SHA_HARD = frozenset({"擎羊", "陀罗", "火星", "铃星"})
SHA_KONG = frozenset({"地空", "地劫"})
SHA_ALL = SHA_HARD | SHA_KONG
JI_AUX_STARS = frozenset({"左辅", "右弼", "文昌", "文曲", "天魁", "天钺", "禄存", "天马"})
KONG_WANG_STARS = frozenset({"旬空", "副旬", "截路", "截空", "空亡", "副截", "地空", "地劫"})

BRANCH_DIRECTION_META: dict[str, tuple[str, int, str]] = {
    "子": ("正北", 0, "坎水"),
    "丑": ("东北偏北", 30, "艮土墓库"),
    "寅": ("东北偏东", 60, "艮木驿马"),
    "卯": ("正东", 90, "震木"),
    "辰": ("东南偏东", 120, "巽土墓库"),
    "巳": ("东南偏南", 150, "巽火驿马"),
    "午": ("正南", 180, "离火"),
    "未": ("西南偏南", 210, "坤土墓库"),
    "申": ("西南偏西", 240, "坤金驿马"),
    "酉": ("正西", 270, "兑金"),
    "戌": ("西北偏西", 300, "乾土墓库"),
    "亥": ("西北偏北", 330, "乾水驿马"),
}

# 梁派多忌非线性破败阶跃基准（独门心法14 hot_118520：1忌为劳/住、2忌为病、3忌为破、4忌为败、5忌以上灰飞烟灭）
JI_ESCALATION_WEIGHT = {0: 0.0, 1: 0.85, 2: 2.20, 3: 4.50, 4: 8.00, 5: 11.50, 6: 14.50}
# 梁派同星追禄复利阶跃基准（hot_118673 / hot_248001）
LU_ESCALATION_WEIGHT = {0: 0.0, 1: 1.00, 2: 2.30, 3: 4.00, 4: 6.20, 5: 8.80, 6: 11.50}


def _ji_curve(n: int) -> float:
    if n <= 0:
        return 0.0
    if n in JI_ESCALATION_WEIGHT:
        return JI_ESCALATION_WEIGHT[n]
    return 14.50 + (n - 6) * 2.50


def _lu_curve(n: int) -> float:
    if n <= 0:
        return 0.0
    if n in LU_ESCALATION_WEIGHT:
        return LU_ESCALATION_WEIGHT[n]
    return 11.50 + (n - 6) * 2.20


# ----------------------------------------------------------------------
# 1. 太阳太阴明暗校准（P150 hot_251932）与空宫借对宫星性校准
# ----------------------------------------------------------------------
def evaluate_sun_moon_calibration(chart: Chart) -> dict[str, Any]:
    """梁派唯一采信的庙旺失辉规则：唯独太阳（寅..午庙旺、申..子失辉）与太阴（酉..丑庙旺、卯..未失辉）。"""
    records: list[dict[str, Any]] = []
    for star_name in ("太阳", "太阴"):
        b = chart.palace_of_star(star_name)
        if not b:
            continue
        pal = chart.palaces[b]
        st = next((s for s in pal.stars if s.name == star_name), None)
        br = (st.brightness if st else "") or C.BRIGHTNESS[star_name][C.yin_idx(b)]
        if br in ("庙", "旺"):
            state = "BRIGHT"
            lu_mult, ji_mult = 1.15, 0.90
            desc = f"{star_name}居{b}宫（{pal.name}）得辉【{br}】：吉化光辉倍增，逢单忌亦有亮光缓冲"
        elif br in ("陷", "不"):
            state = "DIM_REVERSED"
            lu_mult, ji_mult = 0.88, 1.22
            desc = f"{star_name}居{b}宫（{pal.name}）失辉【{br}】（日月落陷失辉）：逢化忌则目疾/神经/妇科或对应六亲劳损加倍"
        else:
            state = "NEUTRAL"
            lu_mult, ji_mult = 1.00, 1.00
            desc = f"{star_name}居{b}宫（{pal.name}）亮度【{br}】：中平守常"
        records.append({
            "star": star_name,
            "branch": b,
            "palace": pal.name,
            "brightness": br,
            "state": state,
            "lu_multiplier": lu_mult,
            "ji_multiplier": ji_mult,
            "summary": desc,
        })

    both_dim = sum(1 for r in records if r["state"] == "DIM_REVERSED") == 2
    both_bright = sum(1 for r in records if r["state"] == "BRIGHT") == 2
    overall = (
        "日月并明（太阳太阴双双庙旺得辉）"
        if both_bright
        else ("日月双陷失辉（太阳太阴双双落陷失辉，一生劳碌奔波，尤忌日月再逢多忌）" if both_dim else "日月一明一暗或中平（分宫审视）")
    )
    return {
        "source_id": "SRC-2A-H251932",
        "overall": overall,
        "both_bright": both_bright,
        "both_dim": both_dim,
        "items": records,
        "by_star": {r["star"]: r for r in records},
    }


def evaluate_empty_palace_borrowing(chart: Chart) -> dict[str, dict[str, Any]]:
    """空宫飞化与借对宫星性参考：宫干飞化权重恒为 1.00（梁派铁律），星性皮毛参考对宫主星（无煞 0.70 / 见煞 0.50）。"""
    out: dict[str, dict[str, Any]] = {}
    for b in C.BRANCHES:
        pal = chart.palaces[b]
        majors = pal.major()
        if not majors:
            opp_b = C.opposite(b)
            opp_pal = chart.palaces[opp_b]
            opp_sha = [s.name for s in opp_pal.stars if s.name in SHA_ALL]
            star_coeff = 0.50 if opp_sha else 0.70
            out[b] = {
                "branch": b,
                "palace": pal.name,
                "is_empty_major": True,
                "palace_stem_authority": 1.00,
                "borrowed_from_branch": opp_b,
                "borrowed_from_palace": opp_pal.name,
                "borrowed_majors": opp_pal.major(),
                "opposite_sha": opp_sha,
                "star_imagery_coefficient": star_coeff,
                "note": f"{pal.name}无主星：飞化仍以本宫{pal.stem}干100%主事；星性皮毛兼参对宫{opp_pal.name}（{','.join(opp_pal.major()) or '亦空'}，星性参考系数{star_coeff:.2f}）。",
            }
        else:
            out[b] = {
                "branch": b,
                "palace": pal.name,
                "is_empty_major": False,
                "palace_stem_authority": 1.00,
                "borrowed_from_branch": None,
                "borrowed_majors": [],
                "opposite_sha": [],
                "star_imagery_coefficient": 1.00,
                "note": "",
            }
    return out


# ----------------------------------------------------------------------
# 2. 六亲全序借盘与双胞胎立极引擎（hot_117577, P30, P56, P82, P100, hot_495045）
# ----------------------------------------------------------------------
RELATIVE_SPECS: tuple[tuple[str, str, str, str], ...] = (
    ("father", "父亲", "父母", "父母宫正位（父疾线）"),
    ("mother", "母亲", "兄弟", "父亲（父母宫）之夫妻位 = 兄弟宫（P100）"),
    ("paternal_grandfather", "祖父", "福德", "父亲（父母宫）之父母位 = 福德宫（P100）"),
    ("paternal_grandmother", "祖母", "命宫", "祖父（福德宫）之夫妻位 = 本命宫重叠（P100）"),
    ("great_grandfather", "曾祖父", "田宅", "祖父（福德宫）之父母位 = 田宅宫"),
    ("maternal_grandfather", "外祖父", "官禄", "母亲（兄弟宫）之父母位 = 官禄宫"),
    ("maternal_grandmother", "外祖母", "迁移", "外祖父（官禄宫）之夫妻位 = 迁移宫"),
    ("brother_1", "长兄（或大弟）", "兄弟", "兄弟宫正位（顺数第1位，P82）"),
    ("brother_2", "二兄/二弟（双胞胎次胎）", "夫妻", "自兄弟宫逆排宫序之顺时针下一宫 = 夫妻宫（P82）"),
    ("brother_3", "三兄/三弟", "子女", "顺时针第三位 = 子女宫（P82）"),
    ("sister_1", "大姐（或大妹）", "父母", "自父母宫起逆时针第一位 = 父母宫（P82/P100）"),
    ("sister_2", "二姐（或二妹）", "福德", "逆时针第二位 = 福德宫（P82/P100）"),
    ("sister_3", "三姐（或三妹）", "田宅", "逆时针第三位 = 田宅宫（P100）"),
    ("spouse_1", "原配配偶", "夫妻", "夫妻宫正位（婚姻偕老与能否再婚总枢，hot_120673）"),
    ("spouse_2", "二婚对象（桃花外缘）", "子女", "已离异前提下参看子女宫（未破夫妻格则作外遇位，P51/hot_120673）"),
    ("spouse_3", "三婚对象", "财帛", "顺数第三位 = 财帛宫（兼原配婚姻对待位）"),
    ("son_1", "长子", "子女", "子女宫正位（顺数第1子，P100）"),
    ("son_2", "次子", "财帛", "自子女宫顺时针第二位 = 财帛宫（P100）"),
    ("son_3", "三子", "疾厄", "自子女宫顺时针第三位 = 疾厄宫（P100）"),
    ("daughter_1", "长女", "兄弟", "借兄弟宫为命宫（逆数第1女，P100）"),
    ("daughter_2", "次女", "命宫", "借本命宫重叠（逆数第2女，P100）"),
    ("daughter_3", "三女", "父母", "借父母宫为命宫（逆数第3女，P100）"),
    ("eldest_daughter_in_law", "长媳", "疾厄", "长子（子女宫）之夫妻位 = 疾厄宫（P36）"),
    ("nephew", "侄儿", "财帛", "长兄（兄弟宫）之子女位 = 财帛宫（P36）"),
    ("grandson", "长孙", "迁移", "长子（子女宫）之子女位 = 迁移宫（P36）"),
    ("twin_second", "孪生另一胎（依性别排行四路分派）", "兄弟", "双胞胎兄弟无兄借兄弟/有兄借夫妻；姊妹无姐借父母/有姐借福德；龙凤胎先验盘定主再借对应男/女六亲位（hot_495045）"),
)


def resolve_twin_borrowed_palace(
    gender: str,
    *,
    has_older_same_sex_sibling: bool = False,
    twin_kind: str = "same_sex",
) -> dict[str, str]:
    """严格依梁若瑜《双胞胎》(hot_495045) 四路分派另一双胞胎借宫位置。"""
    if twin_kind == "dragon_phoenix":
        # 龙凤胎：先验明本盘归属男胎或女胎；男盘主看龙凤姊妹借父母(无姐)/福德(有姐)，女盘主看龙凤兄弟借兄弟(无兄)/夫妻(有兄)
        if gender == "男":
            pal = "福德" if has_older_same_sex_sibling else "父母"
            rule = "龙凤胎（已验本盘属男主）：另一女胎按姊妹位逆数（无姐借父母宫，已有一姐借福德宫）"
        else:
            pal = "夫妻" if has_older_same_sex_sibling else "兄弟"
            rule = "龙凤胎（已验本盘属女主）：另一男胎按兄弟位顺数（无兄借兄弟宫，已有一兄借夫妻宫）"
    elif gender == "女":
        pal = "福德" if has_older_same_sex_sibling else "父母"
        rule = "双胞胎姊妹（hot_495045）：无姐姐借父母宫（逆数第1女），已有一位姐姐借福德宫（逆数第2女）"
    else:
        pal = "夫妻" if has_older_same_sex_sibling else "兄弟"
        rule = "双胞胎兄弟（hot_495045）：无哥哥借兄弟宫（顺数第1男），已有一位哥哥借夫妻宫（顺数第2男）"
    return {"borrowed_palace": pal, "rule_basis": rule}


def compute_borrowed_relatives(chart: Chart, all_edges: list[Any], name_of: dict[str, str], branch_of: dict[str, str]) -> dict[str, Any]:
    """全量推演 26 席六亲与双胞胎借宫之命、疾、福、财、夫、迁及坐冲忌象（归回原盘太极）。"""
    incoming_non_self_ji: dict[str, list[Any]] = {b: [] for b in C.BRANCHES}
    incoming_lu_quan: dict[str, list[Any]] = {b: [] for b in C.BRANCHES}
    self_ji_set: set[str] = set()
    for e in all_edges:
        ed = e.to_dict() if hasattr(e, "to_dict") else e
        tb = ed.get("target_branch")
        if not tb:
            continue
        if ed["hua"] == "忌":
            if ed["is_self"]:
                self_ji_set.add(tb)
            else:
                incoming_non_self_ji[tb].append(ed)
        elif ed["hua"] in ("禄", "权") and not ed["is_self"]:
            incoming_lu_quan[tb].append(ed)

    items: list[dict[str, Any]] = []
    double_ji_alerts: list[dict[str, Any]] = []

    has_older_sib = bool(chart.meta.get("has_older_same_sex_sibling", False))
    twin_kind = str(chart.meta.get("twin_kind", "same_sex"))
    twin_dispatch = resolve_twin_borrowed_palace(
        chart.birth.gender,
        has_older_same_sex_sibling=has_older_sib,
        twin_kind=twin_kind,
    )

    for rel_id, rel_name, natal_pal, formula_desc in RELATIVE_SPECS:
        if rel_id == "twin_second":
            natal_pal = twin_dispatch["borrowed_palace"]
            formula_desc = twin_dispatch["rule_basis"]
        ming_b = branch_of[natal_pal]
        opp_b = C.opposite(ming_b)
        jie_b = C.shift(ming_b, -5)
        fude_b = C.shift(ming_b, -10)
        caibo_b = C.shift(ming_b, -4)
        fuqi_b = C.shift(ming_b, -2)

        sit_ji = len({x["source_id"] for x in incoming_non_self_ji[ming_b]})
        clash_ji = len({x["source_id"] for x in incoming_non_self_ji[opp_b]})
        jie_ji = len({x["source_id"] for x in incoming_non_self_ji[jie_b]})
        fude_ji = len({x["source_id"] for x in incoming_non_self_ji[fude_b]})
        sit_lu_q = len({x["source_id"] for x in incoming_lu_quan[ming_b]})
        shine_lu_q = len({x["source_id"] for x in incoming_lu_quan[opp_b]})

        total_axis_ji = sit_ji + clash_ji
        has_five_omen = sit_ji >= 2 or clash_ji >= 2 or total_axis_ji >= 2
        if has_five_omen:
            verdict = (
                f"借命【{natal_pal}({ming_b})】坐{sit_ji}忌、受对宫{name_of[opp_b]}冲{clash_ji}忌（合{total_axis_ji}忌）："
                "触发梁氏P30/P56六亲双忌铁律（防促寿伤病、性格行为扭曲、破相或人生大起落）"
            )
            if sit_lu_q + shine_lu_q >= 2:
                verdict += f"，兼得{sit_lu_q + shine_lu_q}重禄权护持可缓灾增福"
        elif sit_lu_q + shine_lu_q >= 2 and jie_ji <= 1:
            verdict = f"借命【{natal_pal}({ming_b})】坐照{sit_lu_q + shine_lu_q}重禄权且无双忌冲破：缘厚得力、运途顺遂"
        else:
            verdict = f"借命【{natal_pal}({ming_b})】坐{sit_ji}忌冲{clash_ji}忌，借疾【{name_of[jie_b]}】{jie_ji}忌，格局平稳守常"

        row = {
            "relative_id": rel_id,
            "relative_name": rel_name,
            "borrowed_ming_palace": natal_pal,
            "borrowed_ming_branch": ming_b,
            "borrowed_jie_palace": name_of[jie_b],
            "borrowed_jie_branch": jie_b,
            "borrowed_fude_palace": name_of[fude_b],
            "borrowed_fude_branch": fude_b,
            "borrowed_caibo_palace": name_of[caibo_b],
            "borrowed_fuqi_palace": name_of[fuqi_b],
            "formula": formula_desc,
            "sit_ji_count": sit_ji,
            "clash_ji_count": clash_ji,
            "jie_ji_count": jie_ji,
            "fude_ji_count": fude_ji,
            "lu_quan_support": sit_lu_q + shine_lu_q,
            "self_ji_out": ming_b in self_ji_set,
            "triggers_p56_five_omens": has_five_omen,
            "verdict": verdict,
        }
        items.append(row)
        if has_five_omen and rel_id in ("father", "mother", "spouse_1", "brother_1", "sister_1", "son_1", "daughter_1", "paternal_grandfather"):
            double_ji_alerts.append(row)

    return {
        "source_ids": ["SRC-2A-H117577", "SRC-2A-H161866", "SRC-2A-H172548", "SRC-2A-H205985", "SRC-2A-H212499", "SRC-2A-H495045"],
        "count": len(items),
        "items": items,
        "by_id": {r["relative_id"]: r for r in items},
        "core_kin_double_ji_alerts": double_ji_alerts,
    }


# ----------------------------------------------------------------------
# 3. 梁氏斗数阳宅十二方位堪舆引擎（P48 hot_170711 / P118 hot_228785 / P121 hot_233372）
# ----------------------------------------------------------------------
def compute_yangzhai_layout(chart: Chart, all_edges: list[Any], name_of: dict[str, str]) -> dict[str, Any]:
    """按本命生年四化与命宫干四化精确排定十二地支方位之动阳立向位、静阴坐山位、文昌书房位与忌冲禁向位。"""
    soul_b = chart.soul
    sectors: list[dict[str, Any]] = []
    yang_best: list[str] = []
    yin_best: list[str] = []
    study_best: list[str] = []
    taboo_facing: list[str] = []

    edges_dict = [e.to_dict() if hasattr(e, "to_dict") else e for e in all_edges]

    for b in C.BRANCHES:
        pal = chart.palaces[b]
        opp_b = C.opposite(b)
        compass, deg, trigram = BRANCH_DIRECTION_META[b]

        core_lu_q = [
            e for e in edges_dict
            if e["target_branch"] == b and e["hua"] in ("禄", "权")
            and (e["origin_kind"] == "birth" or e["source_branch"] == soul_b or e["source_palace"] == "田宅")
            and not e["is_self"]
        ]
        core_ke = [
            e for e in edges_dict
            if e["target_branch"] == b and e["hua"] == "科"
            and (e["origin_kind"] == "birth" or e["source_branch"] == soul_b)
        ]
        sit_jis = [e for e in edges_dict if e["target_branch"] == b and e["hua"] == "忌" and not e["is_self"]]
        opp_jis = [e for e in edges_dict if e["target_branch"] == opp_b and e["hua"] == "忌" and not e["is_self"]]
        birth_ji_here = any(e["origin_kind"] == "birth" for e in sit_jis)
        birth_ji_clash = any(e["origin_kind"] == "birth" for e in opp_jis)
        self_ji = any(e["source_branch"] == b and e["hua"] == "忌" and e["is_self"] for e in edges_dict)

        ji_n = len({e["source_id"] for e in sit_jis})
        clash_n = len({e["source_id"] for e in opp_jis})

        # 原典定性（P48/P118 禄权动阳立向、科忌静阴坐山；P121 向生年忌位致重病破耗实例）+ 工程化阈值映射（ji_n>=2/clash_n>=2 依「二忌为病」通则量化）
        if birth_ji_here or birth_ji_clash or ji_n >= 2 or clash_n >= 2:
            suitability = "TABOO_FACING"
            usage = "禁作大门立向/纳气口（P118定性避凶+P121向生年忌致病破耗实例；多忌阈值依「二忌为病」工程化映射）；仅宜作杂物退避或静闭处理"
            taboo_facing.append(f"{b}方({compass}·{pal.name})")
        elif core_lu_q and ji_n == 0 and clash_n == 0 and not self_ji:
            suitability = "YANG_DYNAMIC_OPTIMAL"
            usage = "上吉动阳方：最宜立向、开门、玄关、客厅、神龛、办公桌朝向或厨房纳气（向阳门第春常早）"
            yang_best.append(f"{b}方({compass}·{pal.name})")
        elif ji_n == 1 and clash_n == 0 and not self_ji and trine_group_of(pal.name) in ("命三方", "田宅三方"):
            suitability = "YIN_STATIC_OPTIMAL"
            usage = "上吉静阴方：干净单忌入收藏位，最宜作屋宅坐山、主卧安床、财库保险柜或储藏室（守成不败）"
            yin_best.append(f"{b}方({compass}·{pal.name})")
        elif core_ke or any(s.name in ("文昌", "文曲") for s in pal.stars) and ji_n == 0:
            suitability = "STUDY_CULTURE_OPTIMAL"
            usage = "少阴文质方：宜设书房、文昌桌、茶室或静修视听空间"
            study_best.append(f"{b}方({compass}·{pal.name})")
        else:
            suitability = "NEUTRAL"
            usage = "中平次要空间（次卧、走道过渡或一般起居）"

        sectors.append({
            "branch": b,
            "compass": compass,
            "degrees": deg,
            "trigram": trigram,
            "palace": pal.name,
            "ganzhi": pal.stem + b,
            "core_lu_quan_count": len(core_lu_q),
            "sit_ji_count": ji_n,
            "clash_ji_count": clash_n,
            "suitability": suitability,
            "recommended_usage": usage,
        })

    # 若无零忌纯禄权方，回退选取生年禄/命禄所在宫作为次优动阳参考
    if not yang_best:
        for s in sectors:
            if s["core_lu_quan_count"] > 0 and s["suitability"] != "TABOO_FACING":
                yang_best.append(f"{s['branch']}方({s['compass']}·{s['palace']})")
    if not yin_best:
        tz_b = chart.branch_by_name("田宅")
        yin_best.append(f"{tz_b}方({BRANCH_DIRECTION_META[tz_b][0]}·田宅)")

    return {
        "source_ids": ["SRC-2A-H170711", "SRC-2A-H228785", "SRC-2A-H233372"],
        "yang_facing_recommendations": yang_best,
        "yin_sitting_recommendations": yin_best,
        "study_ke_recommendations": study_best,
        "taboo_facing_warnings": taboo_facing,
        "sectors": sectors,
    }


# ----------------------------------------------------------------------
# 4. 《紫微斗数全书》卷一四十九格 + 《骨髓赋》严格几何可达对照层
# ----------------------------------------------------------------------
def evaluate_classical_patterns(chart: Chart, mixed: dict[str, Any] | None = None) -> dict[str, Any]:
    """严格按《紫微斗数全书》卷一四表（定富6/定贵27/定贫贱8/定杂8）及《骨髓赋》原注实现，标注与梁派飞星合参关系。"""
    soul_b = chart.soul
    body_b = chart.body
    opp_soul = C.opposite(soul_b)
    prev_soul = C.shift(soul_b, -1)
    next_soul = C.shift(soul_b, 1)
    sf_branches = (soul_b, C.shift(soul_b, 4), C.shift(soul_b, 8), opp_soul)

    def has_star(b: str, name: str) -> bool:
        return any(s.name == name for s in chart.palaces[b].stars)

    def has_hua(b: str, hua: str) -> bool:
        return any(s.mutagen == hua for s in chart.palaces[b].stars)

    def star_br(b: str, name: str) -> str:
        st = next((s for s in chart.palaces[b].stars if s.name == name), None)
        return st.brightness if st else ""

    def is_miao_wang(b: str, name: str) -> bool:
        return star_br(b, name) in ("庙", "旺")

    def is_xian(b: str, name: str) -> bool:
        return star_br(b, name) == "陷"

    def is_kong(b: str) -> bool:
        return any(s.name in KONG_WANG_STARS for s in chart.palaces[b].stars)

    def ji_aux_count(b: str) -> int:
        n = sum(1 for s in chart.palaces[b].stars if s.name in JI_AUX_STARS)
        n += sum(1 for h in ("禄", "权", "科") if has_hua(b, h))
        return n

    sf_all_stars = {s.name for b in sf_branches for s in chart.palaces[b].stars}
    sf_majors = {s.name for b in sf_branches for s in chart.palaces[b].stars if s.kind == "major"}
    if not chart.palaces[soul_b].major():
        sf_majors |= set(chart.palaces[opp_soul].major())
    sf_sha_hard = sum(1 for b in sf_branches for s in chart.palaces[b].stars if s.name in SHA_HARD)

    matched: list[dict[str, Any]] = []

    def add_pat(code: str, name: str, category: str, polarity: str, source: str, desc: str, status: str = "derivable"):
        matched.append({
            "code": code,
            "name": name,
            "school_badge": "古籍全书星格对照",
            "category": category,
            "polarity": polarity,
            "geometric_status": status,
            "source": source,
            "description": desc,
            "liang_calibration_note": "古籍静态星格仅定先天器局底色；实际成败富贵一律以梁派四化飞化串连与是否入库定夺。",
        })

    # --- A. 《全书·定富局》可达四格 ---
    wu_b = chart.palace_of_star("武曲")
    cai_b = chart.branch_by_name("财帛")
    tz_b = chart.branch_by_name("田宅")
    guan_b = chart.branch_by_name("官禄")
    if wu_b and has_star(C.shift(wu_b, -1), "太阴") and has_star(C.shift(wu_b, 1), "太阳") and wu_b in (soul_b, cai_b):
        add_pat("QS-FU-02", "日月夹财", "定富局", "auspicious", "《紫微斗数全书·定富局》#2", "武曲守命或财帛，太阴在前、太阳在后夹守，主财源厚实。")
    if has_star(soul_b, "天马") and has_star(prev_soul, "武曲") and has_star(next_soul, "禄存"):
        add_pat("QS-FU-03", "财禄夹马", "定富局", "auspicious", "《紫微斗数全书·定富局》#3", "天马守命，武曲与禄存前后夹守，动中生财。")
    if has_star(tz_b, "太阳") and has_star(tz_b, "太阴"):
        add_pat("QS-FU-05", "日月照璧", "定富局", "auspicious", "《紫微斗数全书·定富局》#5", "太阳太阴同临丑未墓库田宅宫，主置产聚富、不动产丰厚。")
    if soul_b == "午" and chart.palaces["午"].major() == ["太阳"]:
        add_pat("QS-FU-06", "金灿光辉", "定富局", "auspicious", "《紫微斗数全书·定富局》#6", "太阳午宫独守命垣，日丽中天，声名显达。")

    # --- B. 《全书·定贵局》核心可达格 ---
    if not is_kong(soul_b) and ji_aux_count(soul_b) > 0 and (
        (has_star(prev_soul, "太阳") and has_star(next_soul, "太阴"))
        or (has_star(prev_soul, "太阴") and has_star(next_soul, "太阳"))
    ):
        add_pat("QS-GUI-01", "日月夹命", "定贵局", "auspicious", "《紫微斗数全书·定贵局》#1", "日月前后夹命且不坐空亡、本宫会吉，主贵显丰足。")
    if chart.palace_of_star("太阳") == "卯" and ("卯" in (soul_b, guan_b)):
        add_pat("QS-GUI-02", "日出扶桑（日照雷门）", "定贵局", "auspicious", "《紫微斗数全书·定贵局》#2", "太阳在卯庙地守命或官禄，朝气蓬勃、名显贵达。")
    if soul_b == "亥" and has_star("亥", "太阴"):
        add_pat("QS-GUI-03", "月朗天门（月落亥宫）", "定贵局", "auspicious", "《紫微斗数全书·定贵局》#3", "太阴在亥庙地守命，清贵聪敏、富而且贵。")
    if tz_b == "子" and has_star("子", "太阴"):
        add_pat("QS-GUI-04", "月生沧海", "定贵局", "auspicious", "《紫微斗数全书·定贵局》#4", "太阴在子宫守田宅，清淑积富。")
    if has_star(soul_b, "紫微") and (
        ({"左辅", "右弼"} <= sf_all_stars)
        or (has_star(prev_soul, "左辅") and has_star(next_soul, "右弼"))
        or (has_star(prev_soul, "右弼") and has_star(next_soul, "左辅"))
    ):
        add_pat("QS-GUI-05", "辅弼拱主 / 君臣庆会", "定贵局", "auspicious", "《紫微斗数全书·定贵局》#5/#6", "紫微守命得左辅右弼同守或拱夹，统御得助、贵人扶持。")
    if (has_star(soul_b, "天魁") and has_star(opp_soul, "天钺")) or (has_star(soul_b, "天钺") and has_star(opp_soul, "天魁")):
        add_pat("QS-GUI-09", "坐贵向贵", "定贵局", "auspicious", "《紫微斗数全书·定贵局》#9", "天魁天钺一守命一拱照，文章盖世、逢凶有贵人提拔。")
    if has_star(soul_b, "七杀") and soul_b in ("子", "午", "寅", "申"):
        add_pat("QS-GUI-11", "七杀朝斗", "定贵局", "auspicious", "《紫微斗数全书·定贵局》#11", "七杀于子午寅申守命，威权果决、开疆辟土。")
    if chart.palace_of_star("太阳") == "巳" and chart.palace_of_star("太阴") == "酉" and soul_b in ("巳", "酉"):
        add_pat("QS-GUI-12", "日月并明", "定贵局", "auspicious", "《紫微斗数全书·定贵局》#12", "太阳居巳、太阴居酉守命，光明磊落、志向高远。", "disputed")
    if soul_b == "未" and not chart.palaces["未"].major() and has_star("丑", "太阳") and has_star("丑", "太阴"):
        add_pat("QS-GUI-13", "明珠出海", "定贵局", "auspicious", "《紫微斗数全书·定贵局》#13", "命安未宫无主星，对宫丑位日月同度拱照，主才学清贵。")
    if has_star(soul_b, "太阳") and has_star(soul_b, "太阴"):
        add_pat("QS-GUI-14", "日月同临", "定贵局", "auspicious", "《紫微斗数全书·定贵局》#14", "丑未宫太阳太阴同守命垣，刚柔相济。")
    if (has_star(soul_b, "廉贞") and has_star(soul_b, "天刑")) or (has_star(body_b, "廉贞") and has_star(body_b, "天刑")):
        add_pat("QS-GUI-15", "刑囚夹印（廉刑同临）", "定贵局", "neutral", "《紫微斗数全书·定贵局》#15", "天刑廉贞同临身命，主军警司法纪律威权，忌再逢多忌防官非血光。")
    if all(any(has_hua(b, h) for b in sf_branches) for h in ("禄", "权", "科")):
        add_pat("QS-GUI-16", "科权禄拱（三奇加会）", "定贵局", "auspicious", "《紫微斗数全书·定贵局》#16", "生年化禄、化权、化科齐会命宫三方四正，名利权柄兼备。")
    tan_b = chart.palace_of_star("贪狼")
    huo_b = chart.palace_of_star("火星")
    ling_b = chart.palace_of_star("铃星")
    if has_star(soul_b, "贪狼") and (has_star(soul_b, "火星") or has_star(soul_b, "铃星")) and is_miao_wang(soul_b, "贪狼"):
        hl_label = "火贪同宫上格" if has_star(soul_b, "火星") else "铃贪同宫上格"
        add_pat("QS-GUI-17", f"贪火/贪铃相逢（{hl_label}）", "定贵局", "auspicious", "《紫微斗数全书·定贵局》#17", "贪狼与火星/铃星同守命垣庙旺，主突发横发之机（见空劫羊陀须置产锁库）。")
    elif tan_b and tan_b in (soul_b, cai_b, guan_b):
        tan_trine = (tan_b, C.shift(tan_b, 4), C.shift(tan_b, 8), C.opposite(tan_b))
        huo_meet = bool(huo_b and huo_b in tan_trine and huo_b != tan_b)
        ling_meet = bool(ling_b and ling_b in tan_trine and ling_b != tan_b)
        if huo_meet or ling_meet:
            parts_hl = []
            if huo_meet:
                parts_hl.append(f"火星({huo_b})三合会{tan_b}宫贪狼")
            if ling_meet:
                parts_hl.append(f"铃星({ling_b})三合会{tan_b}宫贪狼")
            add_pat("QS-GUI-17B", "火铃三合会贪结构（拱照次格·非同宫守命上格）", "定贵局次格", "neutral", "《紫微斗数全书》三合拱照", f"{'、'.join(parts_hl)}：属三方会照次格而非同度守命上格，具阶段性项目偏财机缘，遇空劫羊陀夹会务须锁库。")
    if soul_b in ("寅", "申") and {chart.palace_of_star("天府"), chart.palace_of_star("天相")} == {cai_b, guan_b}:
        add_pat("QS-GUI-19", "府相朝垣", "定贵局", "auspicious", "《紫微斗数全书·定贵局》#19", "命居寅申，天府天相分守财帛官禄朝拱，食禄丰厚、组织稳健。")
    if soul_b in ("寅", "申") and has_star(soul_b, "紫微") and has_star(soul_b, "天府"):
        add_pat("QS-GUI-20", "紫府同宫（紫府朝垣）", "定贵局", "auspicious", "《紫微斗数全书·定贵局》#20", "寅申宫紫微天府同守命垣，帝相并临。")
    if soul_b == "卯" and has_star("卯", "巨门") and has_star("卯", "天机"):
        add_pat("QS-GUI-24", "巨机居卯", "定贵局", "auspicious", "《紫微斗数全书·定贵局》#24", "巨门天机同守卯命，辩才企划俱佳。")
    if has_star(soul_b, "禄存") and has_hua(opp_soul, "禄"):
        add_pat("QS-GUI-25", "明禄暗禄", "定贵局", "auspicious", "《紫微斗数全书·定贵局》#25", "禄存守命、对宫生年化禄暗拱，财源双美。")

    # --- C. 《全书·定贫贱局》八格警示 ---
    if is_kong(soul_b) and has_star(soul_b, "廉贞"):
        add_pat("QS-PIN-01", "生不逢时", "定贫贱局", "caution", "《紫微斗数全书·定贫贱局》#1", "命坐空亡逢廉贞，古论怀才不遇，须检视飞星禄链有无破局救应。")
    if (has_star(soul_b, "禄存") or has_hua(soul_b, "禄")) and has_star(soul_b, "地空") and has_star(soul_b, "地劫"):
        add_pat("QS-PIN-02", "禄逢两杀（两重华盖）", "定贫贱局", "caution", "《紫微斗数全书·定贫贱局》#2/#8", "命宫双禄或禄星逢地空地劫同度，财来财去宜务虚学艺。")
    if (has_star(soul_b, "武曲") and has_star(body_b, "廉贞")) or (has_star(soul_b, "廉贞") and has_star(body_b, "武曲")):
        add_pat("QS-PIN-05", "财与囚仇", "定贫贱局", "caution", "《紫微斗数全书·定贫贱局》#5", "武曲财星与廉贞囚星分守身命，防因财起争讼是非。")
    if has_star(soul_b, "破军") and is_xian(soul_b, "破军"):
        add_pat("QS-PIN-06", "破军陷守命", "定贫贱局", "caution", "《紫微斗数全书·定贫贱局》#6", "破军落陷守命，奔波破旧立新，宜凭专技闯荡。")

    # --- D. 《斗数骨髓赋》高频大格与凶夹格 ---
    if {"七杀", "破军", "贪狼"} <= sf_majors:
        add_pat("GSF-SPL", "杀破狼格", "骨髓赋大格", "neutral", "《斗数骨髓赋》", "七杀破军贪狼会齐命三方，开创闯荡、大起大落之动态格局。")
    if sum(1 for s in ("天机", "太阴", "天同", "天梁") if s in sf_majors) >= 3 and not ({"七杀", "破军", "贪狼"} & sf_majors):
        add_pat("GSF-JYTL", "机月同梁格", "骨髓赋大格", "auspicious", "《紫微斗数全书》&《骨髓赋》", "机月同梁会命三方，善企划幕僚、公职文教、医疗专业。")
    if {"太阳", "天梁"} <= sf_majors and "文昌" in sf_all_stars and ("禄存" in sf_all_stars or any(has_hua(b, "禄") for b in sf_branches)):
        add_pat("GSF-YLCL", "阳梁昌禄格", "骨髓赋大格", "auspicious", "《紫微斗数全书·阳梁昌禄》", "太阳天梁文昌禄星齐会，科甲考试、学术法政权威之格。")
    lucun_b = chart.palace_of_star("禄存")
    b_lu_b = next((b for b in C.BRANCHES if has_hua(b, "禄")), None)
    if lucun_b in sf_branches and b_lu_b in sf_branches and lucun_b != b_lu_b:
        if lucun_b != soul_b and b_lu_b != soul_b:
            add_pat("GSF-SLCY", "双禄朝垣格（三方双禄朝拱正格）", "骨髓赋大格", "auspicious", "《紫微斗数全书》：财官二处与迁移，双禄逢之最有奇", f"禄存({lucun_b})与生年化禄({b_lu_b})分居财官迁三方朝拱命垣，财源丰沛。")
        else:
            add_pat("GSF-SLCY", "双禄会命结构（一禄坐命·一禄朝拱）", "骨髓赋富格", "auspicious", "《紫微斗数全书》&《骨髓赋》（区分于财官迁双禄朝垣）", f"禄存({lucun_b})与生年化禄({b_lu_b})一坐命垣一居三方会合（注：若禄存坐命则擎羊陀罗必夹命宫，财旺而宜稳健锁库）。")
    if soul_b == "午" and has_star("午", "擎羊"):
        add_pat("GSF-MTDJ", "马头带箭格（午宫擎羊）", "骨髓赋特殊格", "neutral", "《斗数骨髓赋》", "午宫擎羊守命，威镇边疆、高压逆境破局而后成。")
    if has_hua(soul_b, "忌") and ((has_star(prev_soul, "擎羊") and has_star(next_soul, "陀罗")) or (has_star(prev_soul, "陀罗") and has_star(next_soul, "擎羊"))):
        add_pat("GSF-YTJJ", "羊陀夹忌", "骨髓赋凶格", "caution", "《斗数骨髓赋·羊陀夹忌》", "禄存坐命逢生年忌，前后擎羊陀罗夹守，防孤克刑伤。")
    if (has_star(prev_soul, "火星") and has_star(next_soul, "铃星")) or (has_star(prev_soul, "铃星") and has_star(next_soul, "火星")):
        add_pat("GSF-HLJM", "火铃夹命", "骨髓赋凶格", "caution", "《紫微斗数全书》", "火星铃星前后夹命，刚烈急躁、环境波动。")
    if (has_star(prev_soul, "地空") and has_star(next_soul, "地劫")) or (has_star(prev_soul, "地劫") and has_star(next_soul, "地空")):
        add_pat("GSF-KJJM", "空劫夹命", "骨髓赋凶格", "caution", "《斗数骨髓赋》", "地空地劫前后夹命，宜哲思玄学技术，忌高杠杆投机。")
    if {"铃星", "文昌", "陀罗", "武曲"} <= {s.name for s in chart.palaces[soul_b].stars}:
        add_pat("GSF-LCTW", "铃昌陀武", "骨髓赋凶格", "caution", "《斗数骨髓赋·铃昌陀武》", "铃昌陀武同聚命垣，防突发挫败与文书财务险阻。")

    # 三维行为特质量化（参考 MIT learnwithu/ziwei，结合梁派命疾福结构校准）
    risk_tol = 5 if any(p["code"] in ("GSF-SPL", "GSF-MTDJ", "QS-GUI-11") for p in matched) else (2 if any(p["code"] == "GSF-JYTL" for p in matched) else 3)
    aggr = 5 if risk_tol == 5 else (2 if any(p["code"] in ("QS-GUI-19", "GSF-JYTL") for p in matched) else 3)
    resil = max(1, min(5, 4 - (1 if sf_sha_hard >= 3 else 0) + (1 if any(p["polarity"] == "auspicious" for p in matched) else 0)))

    return {
        "source_ids": ["SRC-2B-WIKISOURCE-QUANSHU", "SRC-2C-RENHUAI-ZIWEI-DOUSHU", "SRC-2C-BONUS-LEARNWITHU-ZIWEI"],
        "matched_count": len(matched),
        "patterns": matched,
        "documented_unreachable_quanshu_patterns": [
            "财荫夹印（天梁恒居天相顺时针后1宫，武曲天相宫距恒为偶数，安星几何永不可夹）",
            "荫印拱身（天梁天相恒相邻差1宫，永不可同入三方拱冲位）",
            "财印夹禄（天梁天相恒相邻，永不可分居命宫两侧）",
            "马头带剑·马有刃原注（天马居寅申巳亥，擎羊恒在禄存后1宫，马羊永不同宫）",
            "文星暗拱·昌曲夹命原注（文昌文曲宫距恒为偶数，永不可相邻夹命）",
            "金舆扶驾·紫微日月夹（紫微太阳宫距恒为9，日月永不可前后夹紫微）",
        ],
        "behavioral_dimensions": {
            "risk_tolerance_1_to_5": risk_tol,
            "decision_aggressiveness_1_to_5": aggr,
            "adversity_resilience_1_to_5": resil,
        },
    }


# ----------------------------------------------------------------------
# 5. 全盘宫位脆弱度/兴旺度与十大量级权重校准模型
# ----------------------------------------------------------------------
def compute_structural_calibration(
    chart: Chart,
    *,
    all_edges: list[Any],
    lu_chains: dict[str, dict[str, Any]],
    ji_chains: dict[str, dict[str, Any]],
    topics_out: dict[str, dict[str, Any]],
    mixed: dict[str, Any],
    name_of: dict[str, str],
    branch_of: dict[str, str],
) -> dict[str, Any]:
    """综合梁派生年/命干主权、四组三方入库系数、多忌非线性阶跃、追禄复利、偏财三星与日月明暗校准。"""
    sun_moon = evaluate_sun_moon_calibration(chart)
    empty_borrowing = evaluate_empty_palace_borrowing(chart)
    relatives = compute_borrowed_relatives(chart, all_edges, name_of, branch_of)
    yangzhai = compute_yangzhai_layout(chart, all_edges, name_of)
    classical = evaluate_classical_patterns(chart, mixed)

    sm_by_star = sun_moon["by_star"]
    edges_d = [e.to_dict() if hasattr(e, "to_dict") else e for e in all_edges]

    # 逐宫计算【兴旺度指数 prosperity_index】与【脆弱度指数 vulnerability_index】
    palace_weights: dict[str, dict[str, Any]] = {}
    for b in C.BRANCHES:
        pname = name_of[b]
        opp_b = C.opposite(b)
        grp = trine_group_of(pname)
        is_inner_storage = grp in ("命三方", "田宅三方")

        in_lu = [e for e in edges_d if e["target_branch"] == b and e["hua"] == "禄" and not e["is_self"]]
        in_qu = [e for e in edges_d if e["target_branch"] == b and e["hua"] == "权" and not e["is_self"]]
        in_ke = [e for e in edges_d if e["target_branch"] == b and e["hua"] == "科" and not e["is_self"]]
        shine_lu_q = [e for e in edges_d if e["target_branch"] == opp_b and e["hua"] in ("禄", "权") and not e["is_self"]]
        in_ji = [e for e in edges_d if e["target_branch"] == b and e["hua"] == "忌" and not e["is_self"]]
        clash_ji = [e for e in edges_d if e["target_branch"] == opp_b and e["hua"] == "忌" and not e["is_self"]]
        self_ji = any(e["source_branch"] == b and e["hua"] == "忌" and e["is_self"] for e in edges_d)
        self_lu = any(e["source_branch"] == b and e["hua"] == "禄" and e["is_self"] for e in edges_d)

        # 源头权重：生年/命宫=1.00，六内=0.85，六外=0.75
        def _src_w(e: dict[str, Any]) -> float:
            if e["origin_kind"] == "birth" or e["source_palace"] == "命宫":
                base = 1.00
            elif e["source_palace"] in C.SIX_INNER:
                base = 0.85
            else:
                base = 0.75
            if e["star"] in sm_by_star:
                base *= sm_by_star[e["star"]]["lu_multiplier" if e["hua"] != "忌" else "ji_multiplier"]
            return base

        sit_factor = 1.15 if is_inner_storage else 0.75
        shine_factor = 1.10 if pname in ("命宫", "财帛", "官禄") else 0.85
        lc = lu_chains[f"palace:{pname}"]
        windfall_bonus = 1.18 if any(st["edge"]["star"] in WINDFALL_STARS for st in lc["steps"]) else 1.00

        prosperity = (
            sum(_src_w(e) for e in in_lu) * 1.20 * sit_factor
            + sum(_src_w(e) for e in in_qu) * 0.90 * sit_factor
            + sum(_src_w(e) for e in in_ke) * 0.45
            + sum(_src_w(e) for e in shine_lu_q) * 0.65 * shine_factor
            + _lu_curve(lc["lu_count"]) * 0.45 * windfall_bonus
            + lc["quan_count"] * 0.35
        )

        ji_src_cnt = len({e["source_id"] for e in in_ji})
        clash_src_cnt = len({e["source_id"] for e in clash_ji})
        # 单忌入命三方/田宅三方属凝敛守成（微劳而非破败）
        if ji_src_cnt == 1 and clash_src_cnt == 0 and is_inner_storage and not self_ji:
            vuln = 0.35
        else:
            vuln = _ji_curve(ji_src_cnt) + _ji_curve(clash_src_cnt) * 1.15
            if any(e["origin_kind"] == "birth" or e["source_palace"] == "命宫" for e in in_ji + clash_ji):
                vuln *= 1.12
            if any(e["star"] in sm_by_star and sm_by_star[e["star"]]["state"] == "DIM_REVERSED" for e in in_ji + clash_ji):
                vuln *= 1.18
            if self_ji:
                vuln = vuln * 1.25 + 0.80 if (ji_src_cnt + clash_src_cnt) >= 2 else max(0.60, vuln * 0.70 + 0.50)
            if self_lu and ji_src_cnt >= 1:
                vuln += 1.20  # 同宫露白夺禄风险

        # 同星双忌/双禄校准修正
        for x in mixed["same_star_lu_ji"]:
            if x["branch"] == b:
                if x["verdict"] == "double_ji":
                    vuln += 2.20
                elif x["verdict"] == "double_lu":
                    prosperity += 2.20

        if vuln >= 6.5:
            band = "L4_CRITICAL_VULNERABLE"
        elif vuln >= 3.5:
            band = "L3_HIGH_PRESSURE"
        elif vuln >= 1.8:
            band = "L2_MODERATE_FRICTION"
        elif vuln >= 0.7:
            band = "L1_MILD_LABOR"
        else:
            band = "L0_CLEAN_STABLE"

        palace_weights[b] = {
            "branch": b,
            "palace": pname,
            "trine_group": grp,
            "prosperity_index": round(prosperity, 2),
            "vulnerability_index": round(vuln, 2),
            "net_structural_balance": round(prosperity - vuln, 2),
            "sit_ji_sources": ji_src_cnt,
            "clash_ji_sources": clash_src_cnt,
            "lu_chain_count": lc["lu_count"],
            "quan_chain_count": lc["quan_count"],
            "self_ji": self_ji,
            "vulnerability_band": band,
            "empty_palace_info": empty_borrowing[b],
        }

    # 主题级校准优先级与净能量定级
    topic_calibration: dict[str, dict[str, Any]] = {}
    for tid, tdata in topics_out.items():
        max_lu = tdata["auspicious"]["max_lu_chain"]
        max_qu = max((c.get("quan_count", 0) for c in tdata["auspicious"].get("chains", ())), default=0)
        max_ji = tdata["inauspicious"]["max_ji_count"]
        body_bs = [branch_of[p] for p in tdata["bodies"] if p in branch_of]
        body_pros = sum(palace_weights[b]["prosperity_index"] for b in body_bs) / max(1, len(body_bs))
        body_vuln = sum(palace_weights[b]["vulnerability_index"] for b in body_bs) / max(1, len(body_bs))

        ausp_power = round(_lu_curve(max_lu) + max_qu * 0.65 + body_pros * 0.50, 2)
        inausp_power = round(_ji_curve(max_ji) + body_vuln * 0.50, 2)
        net = round(ausp_power - inausp_power, 2)

        if max_lu >= 4 and max_ji >= 4:
            regime = "大起大落·禄忌双强剧烈震荡格（先成后破或历劫大成，全视大限顺逆）"
        elif net >= 4.5 and max_ji <= 2:
            regime = "上上清奇·厚禄入库成格"
        elif net >= 1.8:
            regime = "中上顺遂·吉大于凶"
        elif net >= -1.2:
            regime = "中平守成·劳中求进"
        elif max_ji >= 4:
            regime = "重破防灾·四忌以上业力大破（宜静守避险）"
        else:
            regime = "偏弱受阻·忌重于禄（宜守不宜攻）"

        topic_calibration[tid] = {
            "topic_id": tid,
            "name": tdata["name"],
            "auspicious_power": ausp_power,
            "inauspicious_power": inausp_power,
            "net_balance": net,
            "calibrated_regime": regime,
            "priority_rank_score": round(max(ausp_power, inausp_power), 2),
        }

    most_vulnerable = sorted(palace_weights.values(), key=lambda x: x["vulnerability_index"], reverse=True)[:4]
    most_prosperous = sorted(palace_weights.values(), key=lambda x: x["prosperity_index"], reverse=True)[:4]
    priority_topics = sorted(topic_calibration.values(), key=lambda x: x["priority_rank_score"], reverse=True)

    return {
        "calibration_version": "1.1.0",
        "methodology": "梁派四化源头权重(生年=命干=1.0) × 阴阳三方坐照入库系数 × 多忌非线性阶跃(1劳/2病/3破/4败) × 同星追禄复利 × 唯独太阳太阴明暗修正(P150)",
        "sun_moon_brightness": sun_moon,
        "empty_palace_borrowing": empty_borrowing,
        "palace_weights": palace_weights,
        "most_vulnerable_palaces": [
            {"branch": x["branch"], "palace": x["palace"], "vulnerability_index": x["vulnerability_index"], "band": x["vulnerability_band"]}
            for x in most_vulnerable
        ],
        "most_prosperous_palaces": [
            {"branch": x["branch"], "palace": x["palace"], "prosperity_index": x["prosperity_index"], "lu_chain": x["lu_chain_count"]}
            for x in most_prosperous
        ],
        "topic_calibration": topic_calibration,
        "priority_ranked_topics": [x["topic_id"] for x in priority_topics],
        "borrowed_relatives": relatives,
        "yangzhai_layout": yangzhai,
        "classical_patterns": classical,
    }
