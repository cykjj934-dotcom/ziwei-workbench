"""Recompute specific annual Flying Star motifs from Liang's public examples."""
from datetime import date, time, timedelta

from lunar_python import Lunar

from . import constants as C
from .calendar import lichun_at
from .pipeline import Pipeline

ANNUAL_METHOD = "https://www.transtar-csft-liang.url.tw/hot_223981-cn.html"
P114 = "https://www.transtar-csft-liang.url.tw/hot_224855-cn.html"
P116 = "https://www.transtar-csft-liang.url.tw/hot_225376.html"
ROOTS = "https://www.transtar-csft-liang.url.tw/hot_119162.html"
DATING = "dating_start"
FORMAL = "relationship_establishment"
EVENTS = (DATING, FORMAL)


def _year_start(year, divide):
    if divide == "lichun":
        mark = lichun_at(year)
        # Daily facts in Pipeline sample at noon.
        return mark.date() + timedelta(days=int(mark.time() > time(12)))
    first = Lunar.fromYmd(year, 1, 1).getSolar()
    return date(first.getYear(), first.getMonth(), first.getDay())


def _hop(chart, hop):
    return {**hop.to_dict(), "source_job": chart.palaces[hop.source].name,
            "target_job": chart.palaces[hop.target].name if hop.target else None}


def _receipt(rule, label, source, checks, chart, hops, natal_carrier=None):
    proof = {"flights": [_hop(chart, h) for h in hops]}
    if natal_carrier:
        hua, star, branch = natal_carrier
        proof["birth"] = {"hua": hua, "star": star, "target": branch,
                          "target_job": chart.palaces[branch].name}
    return {"rule": rule, "label": label, "source": source,
            "matched": all(ok for _, ok in checks),
            "checks": [{"label": desc, "ok": ok} for desc, ok in checks], **proof}


def assess_year(static, decada, year, event):
    """Bind the public examples to physical palaces and stars, preserving failed premises."""
    chart, graph = static.chart, static.fg
    life = year.soul
    spouse = next(branch for branch, role in year.palace_map.items() if role == "夫妻")
    fortune = next(branch for branch, role in year.palace_map.items() if role == "福德")
    home, friends, natal_spouse, marriage_home = (
        chart.branch_by_name(role) for role in ("田宅", "仆役", "夫妻", "父母"))
    life_quan = graph.flight(life, "权")
    life_ji = graph.flights(life, "忌")
    spouse_quan = graph.flight(spouse, "权")
    spouse_lu = graph.flight(spouse, "禄")
    if event == DATING:
        birth_lu = ("禄", life_quan.star, friends)
        paths = [_receipt(
            "R-P114-DATING", "流命宫权会本命交友生年禄", P114,
            (("流命叠本命田宅", life == home),
             ("流命宫原宫干权落本命交友", life_quan.target == friends),
             ("权与交友生年禄同星同宫", birth_lu in static.birth_keys)),
            chart, (life_quan,), birth_lu if birth_lu in static.birth_keys else None)]
        paths[0]["context"] = {"annual_home_ji_out": life == home and
                               any(h.target == C.opposite(home) for h in life_ji)}
    else:
        birth_lu = ("禄", spouse_quan.star, life)
        returns = [h for h in life_ji if h.target == natal_spouse]
        paths = [_receipt(
            "R-P114-FORMAL", "流夫妻宫权会流命生年禄，再转入本命夫妻", P114,
            (("流命叠本命交友", life == friends),
             ("流夫妻宫原宫干权落流命", spouse_quan.target == life),
             ("流命见同星生年禄", birth_lu in static.birth_keys),
             ("禄所在宫转忌入本命夫妻", bool(returns))),
            chart, (spouse_quan, *(returns or life_ji)),
            birth_lu if birth_lu in static.birth_keys else None)]
        dec_fortune = next((branch for branch, role in decada.palace_map.items()
                            if role == "福德"), None)
        fortune_lu = graph.flight(fortune, "禄")
        transferred = graph.flights(spouse_lu.target, "忌") if spouse_lu.target else []
        converged = [h for h in transferred if (h.target, h.star) == (marriage_home, fortune_lu.star)]
        paths.append(_receipt(
            "R-P116-FORMAL", "流夫妻飞禄入大限福德，转忌会流福同星禄", P116,
            (("流夫妻叠本命迁移", spouse == chart.branch_by_name("迁移")),
             ("流夫妻禄落本命命宫并叠大限福德", spouse_lu.target == chart.soul == dec_fortune),
             ("流福德宫独立飞禄落本命父母", fortune_lu.source != spouse_lu.target
              and fortune_lu.target == marriage_home),
             ("转忌与流福德飞禄在本命父母同星会合", bool(converged))),
            chart, (spouse_lu, *(converged or transferred), fortune_lu)))
    dec_spouse = next((branch for branch, role in decada.palace_map.items()
                       if role == "夫妻"), None)
    return {"year": year.extra["year"], "nominal_age": year.age,
            "annual_life": {"branch": life, "natal_role": chart.palaces[life].name,
                            "natal_stem": chart.palaces[life].stem},
            "annual_spouse": {"branch": spouse, "natal_role": chart.palaces[spouse].name,
                              "natal_stem": chart.palaces[spouse].stem},
            "decadal_spouse_birth_ji": [{"star": star, "branch": branch}
                                       for hua, star, branch in static.birth_rows
                                       if hua == "忌" and branch == dec_spouse],
            "diagnostic_flights": [_hop(chart, h) for h in (life_quan, *life_ji, spouse_lu, spouse_quan)],
            "paths": paths}


def annual_audit(chart, cfg, start: date, end: date, event: str):
    """List annual comparisons without assuming event history from a natal chart."""
    if end < start or not 1600 <= start.year <= end.year <= 2400:
        raise ValueError("关系复核日期须介于 1600–2400 年，且结束日期不能早于开始日期")
    if not cfg.permits("liang"):
        return {"source": ANNUAL_METHOD, "year_basis": cfg.liunian_divide,
                "status": "school_excluded", "natal": [], "years": [], "first_age": None}
    pipe = Pipeline(chart, cfg)
    static = pipe.static
    chart = static.chart
    dob = chart.birth.input_solar.date()
    graph = static.fg
    spouse = chart.branch_by_name("夫妻")
    origins = [chart.branch_by_name(role) for role in ("命宫", "疾厄", "福德", "迁移")]
    natal = [{"source": ROOTS, **_hop(chart, h)}
             for b in origins for hua in ("禄", "忌") for h in graph.flights(b, hua)
             if h.target == spouse or (b != origins[-1] and h.target and h.star in ("廉贞", "贪狼"))]
    def age(d):
        return d.year - dob.year - ((d.month, d.day) < (dob.month, dob.day))

    rows = []
    start = max(start, dob)
    for civil_year in range(start.year - 1, end.year + 1):
        first = max(start, _year_start(civil_year, cfg.liunian_divide))
        last = min(end, _year_start(civil_year + 1, cfg.liunian_divide) - timedelta(days=1))
        if first > last:
            continue
        decada, year, *_ = pipe.layer_facts(first)
        row = assess_year(static, decada, year, event)
        rows.append({**row, "start": first.isoformat(), "end": last.isoformat(),
                     "age_range": [age(first), age(last)]})
    return {"source": ANNUAL_METHOD, "year_basis": cfg.liunian_divide,
            "status": "examples_only", "natal": natal, "years": rows, "first_age": None}
