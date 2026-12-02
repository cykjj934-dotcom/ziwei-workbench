"""Symbolic differences between adjacent slots and bounded date queries."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TemporalEvent:
    kind: str
    layer: str
    hua: str
    star: str
    target: str
    previous_hua: str = ""

    def to_dict(self):
        return {"kind": self.kind, "layer": self.layer, "hua": self.hua,
                "star": self.star, "target": self.target, "previous_hua": self.previous_hua}

    def label(self, name_of):
        role = name_of.get(self.target, self.target)
        if self.kind == "转折":
            return f"转折 {self.star}在{role}：{self.previous_hua}→{self.hua}（{self.layer}）"
        return f"{self.kind} {self.hua}{self.star}→{role}（{self.layer}）"


def compare(previous, current):
    from .runtime_coverage import track
    reversal = {"禄": "忌", "忌": "禄"}
    out = []
    for layer, hua, star, target in sorted(current - previous):
        opposite = reversal.get(hua)
        if opposite and (layer, opposite, star, target) in previous:
            out.append(TemporalEvent("转折", layer, hua, star, target, opposite))
        else:
            out.append(TemporalEvent("缘起", layer, hua, star, target))
    for layer, hua, star, target in sorted(previous - current):
        if (layer, reversal.get(hua), star, target) not in current:
            out.append(TemporalEvent("归结", layer, hua, star, target))
    track("T064", fired=bool(out), proof=bool(out), scope="时序")
    return out


def context(history, target_index, window):
    """Return dates with matching active-layer signals and background switches."""
    out = {"same_key_before": [], "same_key_after": [], "echo_before": [],
           "echo_after": [], "layer_switch": [], "rule_transitions": []}

    def active(row):
        return {(s["layer"], s["hua"], s["star"], s["target"]) for s in row["signals"]
                if s["layer"] in ("流日", "流时")}

    target = active(history[target_index])
    previous = None
    low = max(0, target_index - window)
    high = min(len(history), target_index + window + 1)
    for i in range(low, high):
        r = history[i]
        side = "before" if i < target_index else "after"
        if i != target_index:
            if active(r) & target:
                out[f"same_key_{side}"].append(r["date"])
            if r["echo"]:
                out[f"echo_{side}"].append(r["date"])
        for event in r.get("temporal_events", ()):
            if event["kind"] == "转折":
                out["rule_transitions"].append({"date": r["date"], "event": event})
        background = {key: {"ganzhi": f["ganzhi"], "soul": f["soul"]}
                      for key, f in r["layers"].items() if key in ("大限", "流年", "流月")}
        if previous is not None and background != previous:
            out["layer_switch"].append({"date": r["date"], "from": previous, "to": background})
        previous = background
    return out


def timing_keys(rules, layers):
    """Yield the same decade and flight identity at each verified refinement stage.

    These keys describe a *structural recurrence*: the same physical D06 edge
    reappearing in another slot. They are not, by themselves, an inherited
    dependency; period binding is added by ``timing_dependencies``.
    """
    decade = layers.get("大限", {}).get("extra", {}).get("age_range")
    if not decade:
        return
    for rule in rules:
        if rule["id"] != "D06":
            continue
        for p in rule["proof"]:
            edge = (decade, p["from"], p["to"], p["star"], p["dec_job"])
            for stage in p["stages"]:
                yield (*edge, stage)


# D12 应期漏斗的月→日锚点（登记教材：年定有无→月定月份→日定动作）。
# 仅同一农历月内成立；月层缺失时不登记依赖。
FUNNEL_ANCHORS = ("流月忌宫", "流月命宫", "日命=月忌")


def funnel_keys(rules, layers):
    """Within-month D12 anchors: month stem/soul bound to the day Ji landing.

    This is a bounded *within-period* dependency (month narrows the day slot),
    distinct from D06's cross-period inheritance. It is keyed by the same
    lunar month identity so other days of the month share the anchor, while
    other months do not.
    """
    month = layers.get("流月")
    if not month or not month.get("stem"):
        return
    for rule in rules:
        if rule["id"] != "D12":
            continue
        for p in rule["proof"]:
            if p.get("anchor") in FUNNEL_ANCHORS:
                edge = ("D12", month["stem"], month["soul"], p["anchor"], p["to"], p["star"])
                yield (*edge, "流日")


# ---- 时序家族分类（任务 6）----
# 仅在传统教义给出精确前提时登记为依赖；其余类别只做标注，不推因果。
STRUCTURAL_RECURRENCE = "structural_recurrence"   # 结构重现：同一物理边复现，非继承因果
PERIOD_INHERITANCE = "period_inheritance"         # D06 有效跨期继承
MONTH_DAY_FUNNEL = "month_day_funnel"            # D12 月→日窗口细化
TOPIC_ACTIVATION = "topic_activation"            # 主题激活：槽位信号落入既定主题宫位域
PERSISTENT_CONDITION = "persistent_condition"     # 持续符号条件：生年/背景结构在场，无新飞化
MISSING_PREREQUISITE = "missing_prerequisite"     # 缺失/失效前提：不登记为因果依赖

FAMILY_TAXONOMY = {
    STRUCTURAL_RECURRENCE: "结构重现：同一物理边在另一槽位复现，本身不构成继承因果。",
    PERIOD_INHERITANCE: "有效时序继承：D06 跨期绑定，前提随期次延续。",
    MONTH_DAY_FUNNEL: "时序窗口细化：D12 月锚点在同一农历月内收窄日槽位。",
    TOPIC_ACTIVATION: "主题激活：当期信号落入既定主题透镜的宫位域；仅作主题绑定，不推事件。",
    PERSISTENT_CONDITION: "持续符号条件：生年/背景结构在当期持续在场，不新增飞化链条。",
    MISSING_PREREQUISITE: "缺失或失效前提：前提不足，显式排除，不登记为因果依赖。",
}


def topic_activation_palaces(lens) -> list[str]:
    """主题域内宫职名（供索引 palace 项匹配）；不含对宫冲照的默认推断。

    宫职名取自 ``palace_names``（实体宫位身份），不使用语境角色标签。
    """
    names = [lens.primary_job]
    names.extend(lens.job_of(b) for b in lens.use_branches)
    return list(dict.fromkeys(n for n in names if n))


def persistent_conditions(static, lens) -> list[dict]:
    """生年四化在主题域内的持续在场事实；不产生新的时序继承。"""
    relevant = {lens.primary_branch, *lens.use_branches, *lens.paired_branches,
                *lens.secondary_taiji}
    out = []
    for hua, star, target in static.birth_rows:
        if target in relevant:
            out.append({"family": PERSISTENT_CONDITION, "hua": hua, "star": star,
                        "palace": target, "job": static.name_of[target],
                        "note": "生年体象持续在场；当期是否应事须另看飞化激活。"})
    return out


def missing_prerequisites(kernel) -> list[dict]:
    """未决替代与缺失前提；标记为 missing_prerequisite，禁止当作已成立依赖。"""
    out = []
    for alt in kernel.unresolved:
        out.append({"family": MISSING_PREREQUISITE, **alt})
    for proof in kernel.negative:
        for cond in proof.missing_conditions:
            out.append({"family": MISSING_PREREQUISITE, "structure": proof.structure_id,
                        "reason": cond})
    return out


@dataclass(frozen=True, slots=True)
class TimingDependency:
    """A bound temporal relationship inside an actual period.

    ``family`` distinguishes:
    - ``period_inheritance``: D06 physical flight inherited across year/month/day/hour;
    - ``month_day_funnel``: D12 month anchor narrowing the day slot within one lunar month.
    """
    edge: tuple[str, ...]
    annual_year: int
    month_identity: str = ""
    family: str = "period_inheritance"

    def index_key(self, stage):
        return "|".join((*self.edge, str(self.annual_year), self.month_identity, stage))


def timing_dependencies(rules, layers, *, keys=None):
    """Yield ``(TimingDependency, stage)`` pairs.

    ``keys`` supplies precomputed D06 structural keys only; it does **not**
    gate D12 funnel generation. The D06 cross-period inheritance and the D12
    within-month funnel are separate generations, so both reach the persistent
    reverse index even when D06 keys were precomputed upstream.
    """
    year = layers.get("流年", {}).get("extra", {}).get("year")
    if year is None:
        return
    month = layers.get("流月", {}).get("extra", {})
    month_identity = ":".join(str(month[key]) for key in
                              ("civil_lunar_year", "civil_lunar_month", "is_leap", "lunar_month", "method")) if month else ""
    d06_keys = timing_keys(rules, layers) if keys is None else keys
    for *edge, stage in d06_keys:
        yield TimingDependency(tuple(edge), year), stage
        if month_identity and stage != "流年":
            yield TimingDependency(tuple(edge), year, month_identity), stage
    if month_identity:
        for *edge, stage in funnel_keys(rules, layers):
            yield TimingDependency(tuple(edge), year, month_identity, "month_day_funnel"), stage
