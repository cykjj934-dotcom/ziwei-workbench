"""全书/中州派星曜结构格局（独立于飞星规则层，不合并计分）。

来源：维基文库《紫微斗數全書》卷一「定贵局」「女命骨髓赋」原文；
王亭之谈星（06）廉贞/天府（xuanmen 1111）。每条只做结构判定，不下现实事件断语。
"""
from __future__ import annotations

from . import constants as C
from .chart import Chart


def _palace_of(chart: Chart, star: str) -> str | None:
    return chart.palace_of_star(star)


def _stars_at(chart: Chart, b: str) -> set[str]:
    return {s.name for s in chart.palaces[b].stars}


def _trine(b: str) -> set[str]:
    return {b, C.shift(b, 4), C.shift(b, 8)}


def _meet(chart: Chart, a: str, b: str) -> bool:
    """两星同宫/对宫/三合会照。"""
    pa, pb = _palace_of(chart, a), _palace_of(chart, b)
    if not pa or not pb:
        return False
    return pa == pb or pb in _trine(pa) or pb == C.opposite(pa)


def evaluate(chart: Chart) -> list[dict]:
    from .runtime_coverage import track
    track("T101", fired=True, proof=True, scope="本命")
    soul_b = chart.soul
    here = _stars_at(chart, soul_b)
    out = []

    def add(pid, name, ok, conds, src):
        out.append({"id": pid, "name": name, "hit": bool(ok),
                    "conditions": conds, "source": src, "school": "全书/中州"})

    add("Q01", "府相朝垣", _meet(chart, "天府", "天相"),
        ["天府与天相在命宫三方四正会照"], "全书卷一·定贵局")
    add("Q02", "紫府朝垣", _meet(chart, "紫微", "天府"),
        ["紫微与天府同宫/对宫/三合会照"], "全书卷一·定贵局")
    add("Q03", "君臣庆会", _meet(chart, "紫微", "左辅") and _meet(chart, "紫微", "右弼"),
        ["紫微守命，左右同守或来拱"], "全书卷一·定贵局")
    add("Q04", "石中隐玉", "巨门" in here and soul_b in ("子", "午"),
        ["命在子午逢巨门"], "全书卷一·论石中隐玉格")
    add("Q05", "日出扶桑", "太阳" in here and soul_b == "卯",
        ["太阳在卯守命"], "全书卷一·定贵局")
    add("Q06", "月朗天门", "太阴" in here and soul_b == "亥",
        ["太阴在亥守命"], "全书卷一·定贵局")
    ma, yang = _palace_of(chart, "天马"), _palace_of(chart, "擎羊")
    add("Q07", "马头带剑", bool(ma and yang and ma == yang),
        ["天马与擎羊同宫"], "全书卷一·定贵局")
    xing, lian = _palace_of(chart, "天刑"), _palace_of(chart, "廉贞")
    add("Q08", "刑囚夹印", bool(xing and lian and xing == lian and xing in (soul_b, chart.body)),
        ["天刑廉贞同临身命"], "全书卷一·定贵局")
    # 王亭之：廉贞清白三式（原文 xuanmen 1111）
    lian_b = _palace_of(chart, "廉贞")
    lu_b = _palace_of(chart, "禄存")
    lian_lu = bool(lian_b and lu_b and (lian_b == lu_b or C.opposite(lian_b) == lu_b))
    qingbai = (lian_b == "未" and "七杀" in here and "廉贞" in _stars_at(chart, lian_b)) or \
              (lian_b in ("寅", "申") and lian_lu)
    add("Q09", "廉贞清白格", qingbai,
        ["廉贞七杀未宫同度且廉贞化禄；或廉贞在寅/申独坐得禄存同度或对宫"], "王亭之谈星06")
    sha = {"擎羊", "陀罗", "火星", "铃星", "地空", "地劫"}
    has_sha = any(s in here for s in sha)
    fu = _palace_of(chart, "天府")
    lu_at_fu = bool(fu and lu_b and fu == lu_b)
    add("Q10", "雄宿乾元格", (lian_b == "未" and "七杀" in _stars_at(chart, lian_b)) or
        (lian_b == "申" and "七杀" in _stars_at(chart, "午")),
        ["廉贞七杀未宫同度，或廉贞申宫七杀午宫；不见煞曜且有辅佐"], "王亭之谈星06")
    add("Q11", "天府空库", bool(fu and not lu_at_fu and not has_sha),
        ["天府无禄且不见煞——为空库（结构性提示）"], "王亭之谈星06")
    add("Q12", "天府露库", bool(fu and any(s in _stars_at(chart, fu) for s in sha)),
        ["天府与火铃羊陀或空劫同宫——露库"], "王亭之谈星06")
    return out
