"""象法层：双象六组语义、三象缘起、法象归宗、太极转换、理则一/六。

全部为结构化算子（不是断语库）：输出「结构+条件+来源」，语义文本按表取用。
来源：ziwei-feixing 09 §3（许铨仁双象六组）、03（钦天太极/来因）、07（法象归宗）。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import constants as C
from .chart import Chart
from .feixing import FlyingGraph

# 双象六组：族属 + 财官局 + 婚姻桃花局（09 §3 表）
DUAL_TABLE = {
    frozenset({"禄", "权"}): {"族属": "不同族", "财官": "多元跨业、版图扩大、财官皆美",
                              "婚恋": "泛水桃花，多且不专情"},
    frozenset({"禄", "科"}): {"族属": "不同族", "财官": "因名得利、知识产权、师之辈",
                              "婚恋": "良性桃花，有缘有情，好聚好散"},
    frozenset({"权", "科"}): {"族属": "同族", "财官": "专技立身（工程师/技师），象二数一",
                              "婚恋": "一明一暗、一前一后"},
    frozenset({"禄", "忌"}): {"族属": "同族", "财官": "起伏大、变化大、周转大",
                              "婚恋": "通常双忌论大凶（两例外：忌逢生年禄、生年禄自化忌）"},
    frozenset({"权", "忌"}): {"族属": "不同族", "财官": "技术谋生、不在生涯规划内",
                              "婚恋": "来急去快、一刀两断；交通意外象强"},
    frozenset({"科", "忌"}): {"族属": "不同族", "财官": "上班格、教育著作服务业",
                              "婚恋": "藕断丝连、纠缠啰嗦、拖拉"},
}

SCENARIOS = ["飞宫双象", "生年双象", "自化双象", "生年逢自化", "飞宫逢自化", "飞宫逢生年"]

# 河图宫位等号（07 §：论事双宫同参）
HELO_PAIRS = [("命宫", "疾厄", "一六共宗"), ("兄弟", "迁移", "二七同道"), ("夫妻", "仆役", "三八为朋"),
              ("子女", "官禄", "四九为友"), ("财帛", "田宅", "五十同途")]


def helo_partner(palace_name: str) -> tuple[str, str] | None:
    from .runtime_coverage import track
    track("T059", fired=True, proof=True, scope="计算")
    """河图等号：返回 (对宫职, 口诀)；无则 None。"""
    for a, b, motto in HELO_PAIRS:
        if palace_name == a:
            return b, motto
        if palace_name == b:
            return a, motto
    return None


@dataclass
class Contributor:
    hua: str
    star: str
    source: str            # 宫支或"生年"
    kind: str              # birth / fly / self / vis


def palace_contributors(chart: Chart, graph: FlyingGraph) -> dict[str, list[Contributor]]:
    """每宫收到的全部象：生年四化 / 自化 / 视同自化 / 十二宫飞入。"""
    out: dict[str, list[Contributor]] = {b: [] for b in C.BRANCHES}
    # 生年
    for hua, star in chart.birth_transformations():
        b = chart.palace_of_star(star)
        if b:
            out[b].append(Contributor(hua, star, "生年", "birth"))
    # 自化 / 视同自化
    for b in C.BRANCHES:
        for h in graph.self_hua(b):
            out[b].append(Contributor(h.hua, h.star, b, "self"))
        for h in graph.vis_self_hua(b):
            out[C.opposite(b)].append(Contributor(h.hua, h.star, b, "vis"))
    # 飞入（排除自化/视同自化，避免重复计）
    for h in graph.all_flights():
        if h.target and not h.is_self and not h.is_vis_self:
            out[h.target].append(Contributor(h.hua, h.star, h.source, "fly"))
    return out


def _pair_meta(h1: str, h2: str) -> dict:
    key = frozenset({h1, h2})
    meta = DUAL_TABLE.get(key)
    if not meta:
        return {"族属": "同象叠", "财官": "同化叠加，力量加倍", "婚恋": "同化叠加"}
    return dict(meta)


def dual_pairs(chart: Chart, graph: FlyingGraph) -> list[dict]:
    from .runtime_coverage import track
    track("T028", fired=True, proof=True, scope="计算")
    """同宫双象：语义归类 + 成立场景 + 例外提示。"""
    contribs = palace_contributors(chart, graph)
    out = []
    for b, items in contribs.items():
        if len(items) < 2:
            continue
        pairs = []
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, c = items[i], items[j]
                if a.source == c.source and a.kind == c.kind == "fly":
                    continue
                kinds = {a.kind, c.kind}
                if kinds == {"fly"}:
                    scen = "飞宫双象"
                elif kinds == {"birth"}:
                    scen = "生年双象"
                elif kinds == {"self"}:
                    scen = "自化双象"
                elif kinds == {"birth", "self"}:
                    scen = "生年逢自化"
                elif kinds == {"fly", "self"}:
                    scen = "飞宫逢自化"
                elif kinds == {"fly", "birth"}:
                    scen = "飞宫逢生年"
                else:
                    scen = "混合双象"
                meta = _pair_meta(a.hua, c.hua)
                exception = ""
                if {a.hua, c.hua} == {"禄", "忌"}:
                    if a.kind == "birth" and a.hua == "禄" and c.kind == "self" and c.hua == "忌":
                        exception = "生年禄自化忌=禄忌相抵，起伏中有救"
                pairs.append({"hua": [a.hua, c.hua], "stars": [a.star, c.star],
                              "sources": [a.source, c.source], "scenario": scen,
                              "族属": meta["族属"], "财官": meta["财官"], "婚恋": meta["婚恋"],
                              "exception": exception})
        if pairs:
            out.append({"palace": b, "palace_name": chart.palaces[b].name, "pairs": pairs})
    return out


def triple_palaces(chart: Chart, graph: FlyingGraph) -> list[dict]:
    from .runtime_coverage import track
    track("T054", fired=True, proof=True, scope="计算")
    """三象缘起：同宫三象以上（结构检测，组合语义按双象分解）。"""
    contribs = palace_contributors(chart, graph)
    out = []
    for b, items in contribs.items():
        if len(items) < 3:
            continue
        has_ji = any(x.hua == "忌" for x in items)
        groups = sorted({"禄忌" if x.hua in ("禄", "忌") else "权科" for x in items})
        out.append({
            "palace": b, "palace_name": chart.palaces[b].name,
            "count": len(items),
            "huas": [x.hua for x in items],
            "stars": [x.star for x in items],
            "sources": [x.source for x in items],
            # 三象缘起六法（09 §4）：组合必须有化忌否则无吉凶；取用须分禄忌/权科两组
            "valid_has_ji": has_ji,
            "groups": groups,
            "helo": helo_partner(chart.palaces[b].name),
            "decomposition": [f"{items[i].hua}{items[i].star}+{items[j].hua}{items[j].star}"
                              for i in range(len(items)) for j in range(i + 1, min(i + 2, len(items)))
                              if i != j][:3],
        })
    return out


def faxiang_guizong(chart: Chart, graph: FlyingGraph) -> list[dict]:
    from .runtime_coverage import track
    track("T052", fired=True, proof=True, scope="计算")
    """法象归宗：每一自化/视同自化，归还到同类生年四化所在宫（体的归宿）。"""
    birth_palace = {}
    for hua, star in chart.birth_transformations():
        b = chart.palace_of_star(star)
        if b:
            birth_palace.setdefault(hua, []).append(b)
    out = []
    for b in C.BRANCHES:
        for h in graph.self_hua(b) + graph.vis_self_hua(b):
            for target in dict.fromkeys(birth_palace.get(h.hua, [None])):
                out.append({
                    "from": b, "from_name": chart.palaces[b].name,
                    "hua": h.hua, "star": h.star,
                    "kind": "自化" if h.is_self else "视同自化",
                    "guizong": target,
                    "guizong_name": chart.palaces[target].name if target else None,
                    "note": "用归还体：自化之气最终归同类生年四化之宫" if target else "同类生年四化不在盘，无法归宗",
                })
    return out


# ---------------- 太极 ----------------
def rotate_palaces(base: str) -> dict[str, str]:
    """以任一宫为太极点，逆布十二宫职：{branch: 宫职}。"""
    return {C.shift(base, -i): C.PALACE_NAMES[i] for i in range(12)}


def taiji_overlap(chart: Chart, layer_soul: str) -> list[dict]:
    from .runtime_coverage import track
    track("T050", fired=True, proof=True, scope="计算")
    """立太极：层位命宫为太极点，输出每支的「本命宫职 × 层宫职」重叠。"""
    layer_map = rotate_palaces(layer_soul)
    return [{"branch": b, "natal": chart.palaces[b].name, "layer": layer_map[b],
             "is_taiji": b == layer_soul} for b in (C.shift("寅", i) for i in range(12))]


def liuqin_convert(chart: Chart, base_branch: str, target_branch: str) -> dict:
    """六亲宫职转换：以 base 宫为新太极，target 支在新体系中的宫职。"""
    layer_map = rotate_palaces(base_branch)
    return {"base": base_branch, "base_natal": chart.palaces[base_branch].name,
            "target": target_branch, "target_natal": chart.palaces[target_branch].name,
            "converted": layer_map[target_branch],
            "algorithm": "以 base 为命宫逆布十二宫（六亲配宫法）"}


# ---------------- 回归太极（梁若瑜：用归于体） ----------------
def huigui_taiji(chart: Chart, graph: FlyingGraph, base: str, hua: str = "忌") -> dict:
    from .runtime_coverage import track

    """借宫为用：以 base 宫为太极飞化，落点必须按**本命盘宫职**释义（用归于体）。

    原文（梁若瑜官网 hot_161865）：「借宫看六亲事，飞化的落点宫位必须归回本命盘的宫位解释，
    谓之回归太极。譬如兄弟忌入夫妻，可解释成兄弟对感情专执；若解释成兄弟化忌入他的兄弟，那是乱了方向。」
    """
    return huigui_rows(chart, graph, base, hua)[0]


def huigui_rows(chart, graph, base, hua):
    return [_huigui_hop(chart, base, hua, hop) for hop in graph.flights(base, hua)]


def _huigui_hop(chart, base, hua, hop):
    from .runtime_coverage import track
    track("T053", fired=bool(hop.target), proof=bool(hop.target), scope="本命")
    if not hop.target:
        return {"base": base, "hua": hua, "star": hop.star, "landing": None}
    rotated = rotate_palaces(base)[hop.target]
    return {"base": base, "base_natal": chart.palaces[base].name, "hua": hua, "star": hop.star,
            "landing": hop.target,
            "landing_natal": chart.palaces[hop.target].name,     # ✅ 正确释象方向
            "landing_rotated_DO_NOT_USE": rotated,               # ❌ 误读方向（如"兄弟忌入他的兄弟"）
            "formula": f"{chart.palaces[base].name}化{hua}{hop.star}入本命{chart.palaces[hop.target].name}"}


def sanpan(chart: Chart, tradition: str = "liang", decadal_soul: str | None = None,
           yearly_soul: str | None = None) -> dict:
    from .runtime_coverage import track
    track("T058", fired=True, proof=True, scope="本命")
    """天地人三盘（三传承并列，不合并）：
    - liang：天=本命(静盘)、地=大限、人=流年；三盘契应论时间（梁若瑜 hot_117577）
    - cai：子午卯酉=天盘、丑未辰戌=地盘、寅申巳亥=人盘（蔡明宏秘仪，四正/四库/四马）
    - wang：天=原命图、地=以身宫为命宫重排、人=以福德宫为命宫重排（王亭之）
    """
    if tradition == "liang":
        return {"tradition": "梁氏飞星", "天盘": {"soul": chart.soul, "role": "静盘·原命盘"},
                "地盘": {"soul": decadal_soul, "role": "大限盘·十年"},
                "人盘": {"soul": yearly_soul, "role": "流年盘·一年"},
                "rule": "静盘显象，动盘契应时间；三盘须互相契应"}
    if tradition == "cai":
        def cls(b):
            return "天盘" if b in ("子", "午", "卯", "酉") else "地盘" if b in ("丑", "未", "辰", "戌") else "人盘"
        return {"tradition": "蔡明宏·飞星秘仪", "palaces": {b: cls(b) for b in C.BRANCHES},
                "rule": "三合宫位论法之增补：四正为天、四库为地、四马为人"}
    from .chart import rebase_chart
    return {"tradition": "王亭之", "天盘": rebase_chart(chart, chart.soul).meta["rebase"],
            "地盘": rebase_chart(chart, chart.body).meta["rebase"],
            "人盘": rebase_chart(chart, chart.branch_by_name("福德")).meta["rebase"],
            "rule": "以身宫/福德宫为命宫从头安星"}


# ---------------- 理则一 / 六 ----------------
def principle_one(graph: FlyingGraph) -> list[dict]:
    from .runtime_coverage import track
    track("T029", fired=True, proof=True, scope="计算")
    """理则一（互为阴阳）：每一飞化 A→B 读作 A宫+B宫=象。"""
    out = []
    for h in graph.all_flights():
        if not h.target:
            continue
        a = graph.chart.palaces[h.source].name
        b = graph.chart.palaces[h.target].name
        out.append({"source": h.source, "target": h.target, "hua": h.hua, "star": h.star,
                    "formula": f"{a}+{b}={h.hua}象", "note": "A+B 合一太极取象（结构式）"})
    return out


def principle_six(chart: Chart, layers: list[tuple[str, str]]) -> dict:
    from .runtime_coverage import track
    track("T034", fired=True, proof=True, scope="计算")
    """理则六（宫职由小归大）：重叠宫以时间区间大者命名。

    layers: [(层名, 该层命宫支)]，按时间跨度从大到小传入，如
    [("本命", chart.soul), ("大限", dec), ("流年", year), ("流月", month), ("流日", day)]
    """
    order = {"本命": 0, "大限": 1, "流年": 2, "流月": 3, "流日": 4, "流时": 5}
    layers = sorted(layers, key=lambda x: order.get(x[0], 9))
    maps = [(name, rotate_palaces(soul)) for name, soul in layers]
    rows = []
    for b in (C.shift("寅", i) for i in range(12)):
        names = [(name, mapping[b]) for name, mapping in maps]
        # 主名取时间跨度最大者的宫职
        primary = names[0]
        rows.append({"branch": b, "primary_layer": primary[0], "primary_name": primary[1],
                     "all": [{"layer": n, "name": v} for n, v in names]})
    return {"order": [x[0] for x in layers], "rows": rows}


def xiang_summary(chart: Chart, graph: FlyingGraph) -> dict:
    return {"dual": dual_pairs(chart, graph), "triple": triple_palaces(chart, graph),
            "faxiang": faxiang_guizong(chart, graph)}
