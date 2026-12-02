"""Small sourced subrules with explicit activation evidence."""
from .constants import PALACE_NAMES, shift
from .runtime_coverage import track

LIANG_PAIRS = (("命宫", "疾厄"), ("财帛", "田宅"), ("官禄", "兄弟"))
LIANG = "https://www.transtar-csft-liang.url.tw/hot_155392-cn.html"
XU = "https://www.ziweicn.com/yiyuxinshu/baijiazatan/4152.html"
LIANG_NATAL_LU = "https://www.transtar-csft-liang.url.tw/hot_251925.html"
LIANG_QUAN = "https://www.transtar-csft-liang.url.tw/hot_118673.html"


def natal_lu_in_life(static):
    """The one P050 case supported by the public course excerpt."""
    if not static.cfg.permits("liang"):
        return []
    chart = static.chart
    rows = []
    for hua, star, branch in static.birth_rows:
        if hua != "禄" or branch != chart.soul:
            continue
        roles = []
        for base, relative in (("仆役", "疾厄"), ("夫妻", "福德"), ("父母", "兄弟")):
            origin = chart.branch_by_name(base)
            if shift(origin, -PALACE_NAMES.index(relative)) == branch:
                roles.append({"base": base, "from": origin, "relative_role": relative, "target": branch})
        rows.append({"subrule": "T056-P050", "family": "liang", "layer": "生年", "hua": hua,
                     "star": star, "target": branch, "palace": "命宫", "relative_roles": roles,
                     "meaning": "命宫作思考与自我调适取象；按论题另查交友、夫妻或父母的相对宫职。",
                     "source": LIANG_NATAL_LU})
    track("T056", fired=bool(rows), proof=bool(rows), scope="六七二象P050")
    return rows


def lu_linked_quan(static, rules, domain):
    """Identify Quan attached to the same Lu carrier already established in D17."""
    if not static.cfg.permits("liang"):
        return []
    result = []
    for rule in rules:
        if rule["id"] != "D17":
            continue
        for step in rule["proof"]:
            first = step["chain"][0]
            target, star = first["target"], first["star"]
            if target not in domain:
                continue
            lu_sources = {a.get("source") for a in step["co_arrivals"]}
            for hop in static.quan_by_carrier.get((target, star), ()):
                if hop.source == first["source"] or hop.source in lu_sources:
                    continue
                result.append({"subrule": "T062-LU-QUAN", "family": "liang",
                               "layer": step["layer"], "first_ji": first,
                               "lu_sources": step["co_arrivals"], "quan": hop.to_dict(),
                               "source": LIANG_QUAN})
    track("T062", fired=bool(result), proof=bool(result), scope="禄会同星权")
    return result


def liang_daily_month_projection(static, layers, signals, domain):
    """Read a daily-stem flight in the actual monthly palace map (Liang P182)."""
    if not (static.cfg.permits("liang") and static.cfg.monthly_method == "liang"
            and static.cfg.liuri_method == "tradition"):
        return []
    month = layers.get("流月", {})
    day = layers.get("流日", {})
    year = layers.get("流年", {})
    if not month.get("palace_map") or not day.get("stem") or not month.get("extra"):
        return []
    meta = month["extra"]
    source = "https://www.transtar-csft-liang.url.tw/hot_239585-cn.html"
    return [{"subrule": "LIANG-DAY-MONTH", "family": "liang", "layer": "流日",
             "day_stem": day["stem"], "day_from": day["soul"], "month_soul": month["soul"],
             "annual_year": year.get("extra", {}).get("year"),
             "lunar_year": meta["civil_lunar_year"], "lunar_month": meta["civil_lunar_month"],
             "is_leap": meta["is_leap"], "effective_lunar_month": meta["lunar_month"],
             "hua": sig["hua"], "star": sig["star"], "to": sig["target"],
             "monthly_role": month["palace_map"][sig["target"]],
             "natal_role": static.name_of[sig["target"]], "source": source}
            for sig in signals if sig["layer"] == "流日" and sig["target"] in domain]


def recognition_premises(chart, birth_rows):
    """The two stated palace conditions from the public lesson transcript."""
    for hua, star, branch in birth_rows:
        if hua != "科" or not branch or chart.palaces[branch].name not in ("命宫", "父母", "官禄"):
            continue
        for origin in chart.laiyin:
            if chart.palaces[origin].name in ("父母", "官禄"):
                yield {"layer": "生年", "hua": hua, "star": star, "to": branch,
                       "from": origin, "origin_role": chart.palaces[origin].name}


def add_verified(static, signals, add):
    chart = static.chart
    if static.cfg.rule_family == "liang":
        pairs = {role: partner for a, b in LIANG_PAIRS for role, partner in ((a, b), (b, a))}
        hits = [(signal, pairs[signal.target_name]) for signal in signals
                if signal.layer in ("流日", "流时") and signal.target_name in pairs]
        if hits:
            add("D20", "梁氏共宗双宫参照", "liang", "日时",
                ["梁氏口径；当日或时辰化象落在原文列举的宫职"],
                [f"{s.layer}{s.hua}{s.star}入{s.target_name}，同时参照{other}的宫职象义。"
                 for s, other in hits],
                [{"layer": s.layer, "hua": s.hua, "star": s.star, "to": s.target,
                  "partner": chart.branch_by_name(other), "partner_role": other} for s, other in hits],
                LIANG)
        if not hits:
            track("D20", fired=False, scope="日时")

    # Compute once per natal chart; the evidence is included only where that
    # natal palace is actually relevant to a transformation in the slot.
    if not static.cfg.permits("xu"):
        track("D21", not_applicable=True, scope="本命／日时")
        return
    premises = static.recognition
    if not premises:
        track("D21", not_applicable=True, scope="本命／日时")
        return
    matches = [(p, s) for p in premises for s in signals
               if p["to"] == s.target and s.layer in ("流日", "流时")]
    if matches:
        add("D21", "生年科与来因宫会参", "xu", "本命／日时",
            ["生年科在命、父母或官禄；来因宫在父母或官禄；日时触及同一落宫供查询"],
            ["可从名分、认可或课业表现理解生年科。来因宫作为独立条件列证。"],
            [{**p, "activation": s.to_dict()} for p, s in matches], XU)
    else:
        track("D21", fired=False, scope="本命／日时")
