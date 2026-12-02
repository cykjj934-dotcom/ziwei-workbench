"""0.7 定向回归：同日时辰排序、配置作用域、时序依赖家族、抽象三解候选。"""
from datetime import date, datetime, timedelta

from ziwei_e import constants as C
from ziwei_e.chart import chart_from_datetime
from ziwei_e.config import (PipelineConfig, CONFIG_SCOPE, FAMILY_KIND, FAMILY_LABELS,
                            COMBINED_FAMILY)
from ziwei_e.horizon import Horizon, SLOTS
from ziwei_e.interpret import PALACE_DOMAIN, three_axis_candidates
from ziwei_e.pipeline import Pipeline
from ziwei_e.temporal import timing_dependencies, timing_keys, funnel_keys

BIRTH = datetime(2000, 6, 15, 12)
DAY = date(2027, 1, 1)


def _store(tmp_path):
    chart = chart_from_datetime(BIRTH, "女")
    store = Horizon(tmp_path / "h07.db")
    profile = store.save_profile("合成", {"date": "2000-06-15 12:00", "gender": "女"})
    run = store.prepare(profile, chart, PipelineConfig.from_chart(chart),
                        date(2026, 1, 1), date(2028, 1, 1), True)
    return store, run


def _insert(db, run, day, mask, value="x"):
    db.execute("INSERT INTO terms VALUES (?, 'signal', ?, ?, ?)",
               (run, value, day.toordinal(), mask))


# ---------------- 同日时辰时序排序 ----------------

def test_related_same_day_hourly_ordering(tmp_path):
    store, run = _store(tmp_path)
    # 子=bit1 丑=bit2 寅=bit3；锚点取丑。
    anchor_mask = (1 << 1) | (1 << 2) | (1 << 3)
    with store.connect() as db:
        _insert(db, run, DAY - timedelta(days=1), 8190)
        _insert(db, run, DAY, anchor_mask)
        _insert(db, run, DAY + timedelta(days=1), 8190)

    refs = store.related(run, DAY, [("signal", "x")], granularity="hourly",
                        anchor_slot="丑")["references"][0]
    # 同日较早时辰先于跨日；同日较晚时辰先于跨日。
    assert refs["before"][0] == {"date": str(DAY), "slots": ["子"]}
    assert refs["before"][1]["date"] == str(DAY - timedelta(days=1))
    assert refs["after"][0] == {"date": str(DAY), "slots": ["寅"]}
    assert refs["after"][1]["date"] == str(DAY + timedelta(days=1))
    # 锚点时辰本身不出现在任一侧。
    assert "丑" not in refs["before"][0]["slots"]
    assert "丑" not in refs["after"][0]["slots"]


def test_related_daily_anchor_excludes_anchor_day_hours(tmp_path):
    store, run = _store(tmp_path)
    with store.connect() as db:
        _insert(db, run, DAY - timedelta(days=1), 1)
        _insert(db, run, DAY, 8190)  # 锚点日虽有时辰，但日基准不回取同日
        _insert(db, run, DAY + timedelta(days=1), 1)
    refs = store.related(run, DAY, [("signal", "x")], granularity="daily",
                        anchor_slot="日")["references"][0]
    assert refs["before"] == [{"date": str(DAY - timedelta(days=1)), "slots": ["日"]}]
    assert refs["after"] == [{"date": str(DAY + timedelta(days=1)), "slots": ["日"]}]


def test_related_rejects_unknown_slot(tmp_path):
    store, run = _store(tmp_path)
    import pytest
    with pytest.raises(ValueError, match="时辰基准无效"):
        store.related(run, DAY, [("signal", "x")], anchor_slot="午x")


# ---------------- 配置作用域与规则家族 ----------------

def test_zhui_lu_toggle_does_not_affect_transfer_engine():
    chart = chart_from_datetime(BIRTH, "女")
    proofs = {}
    for flag in (True, False):
        cfg = PipelineConfig.from_chart(chart, zhui_lu_same_star=flag)
        res = Pipeline(chart, cfg).execute(DAY).to_dict()
        proofs[flag] = {r["id"]: r["proof"] for r in res["rules"] if r["id"] in ("D16", "D17")}
    assert proofs[True] == proofs[False]


def test_zhui_lu_toggle_changes_specialized_trace():
    fg = Pipeline(chart_from_datetime(BIRTH, "女")).fg
    same = fg.zhui_lu(fg.chart.soul, 3, same_star=True).to_dict()["stars"]
    cross = fg.zhui_lu(fg.chart.soul, 3, same_star=False).to_dict()["stars"]
    assert same != cross


def test_family_classification_and_scope_registry():
    assert FAMILY_KIND["engine"] == "shared"
    assert all(FAMILY_KIND[f] == "school_specific"
               for f in ("xu", "liang", "qipu", "cai", "he_luo", "zhongzhou", "beipai"))
    assert COMBINED_FAMILY == "combined"
    assert set(FAMILY_LABELS) == set(FAMILY_KIND)
    scope = CONFIG_SCOPE["zhui_lu_same_star"]
    assert scope["applies_to"] and scope["does_not_affect"]
    assert "D16/D17" in scope["does_not_affect"]


def test_permits_family_policy():
    chart = chart_from_datetime(BIRTH, "女")
    compiled = PipelineConfig.from_chart(chart, rule_family="compiled",
                                         compatibility_policy="documented")
    assert compiled.permits("engine") and compiled.permits("xu") and compiled.permits("liang")
    assert not compiled.permits("qipu")
    single = PipelineConfig.from_chart(chart, rule_family="xu")
    assert single.permits("xu") and not single.permits("liang")


# ---------------- 时序依赖：继承 vs 结构重现 vs 月日漏斗 ----------------

def _d06_rules():
    step = {"from": "子", "to": "午", "star": "巨门", "dec_job": "官禄",
            "stages": ["流年", "流月", "流日"]}
    return [{"id": "D06", "proof": [step]}]


def _layers(year=2027, leap=False, month=4, stem="丁", soul="未"):
    return {"大限": {"extra": {"age_range": "25-34"}}, "流年": {"extra": {"year": year}},
            "流月": {"stem": stem, "soul": soul,
                     "extra": {"civil_lunar_year": year, "civil_lunar_month": month,
                               "is_leap": leap, "lunar_month": month, "method": "doujun"}}}


def test_d06_keys_are_recurrence_and_inheritance_bound():
    keys = list(timing_keys(_d06_rules(), _layers()))
    assert keys and all(k[-1] in ("流年", "流月", "流日") for k in keys)
    deps = list(timing_dependencies(_d06_rules(), _layers()))
    assert deps and all(d.family == "period_inheritance" for d, _ in deps)
    year_bound = [d for d, _ in deps if not d.month_identity]
    month_bound = [d for d, _ in deps if d.month_identity]
    assert year_bound and month_bound


def test_d12_funnel_dependency_binds_same_month_only():
    rules = [{"id": "D12", "proof": [
        {"layer": "流日", "hua": "忌", "star": "太阴", "to": "酉", "anchor": "流月忌宫"}]}]
    month_a = _layers(stem="丁", soul="未")
    month_b = _layers(month=5, stem="戊", soul="申")
    keys_a = list(funnel_keys(rules, month_a))
    keys_b = list(funnel_keys(rules, month_b))
    assert keys_a and keys_a[0][0] == "D12"
    deps_a = list(timing_dependencies(rules, month_a))
    funnel = [d for d, _ in deps_a if d.family == "month_day_funnel"]
    assert funnel and funnel[0].month_identity
    # 同一农历月身份一致；跨月身份不同。
    dep_a = funnel[0]
    deps_b = list(timing_dependencies(rules, month_b))
    funnel_b = [d for d, _ in deps_b if d.family == "month_day_funnel"][0]
    assert dep_a.month_identity != funnel_b.month_identity
    assert keys_a[0][:3] != keys_b[0][:3]


def test_no_funnel_without_month_layer():
    rules = [{"id": "D12", "proof": [
        {"layer": "流日", "hua": "忌", "star": "太阴", "to": "酉", "anchor": "流月忌宫"}]}]
    layers = {"大限": {"extra": {"age_range": "25-34"}}, "流年": {"extra": {"year": 2027}}}
    assert list(funnel_keys(rules, layers)) == []
    assert not any(d.family == "month_day_funnel" for d, _ in timing_dependencies(rules, layers))


def test_structural_recurrence_rules_do_not_become_dependencies():
    # D15/D03 是结构重现或静态投影，不登记跨期继承依赖。
    rules = [{"id": "D15", "proof": []}, {"id": "D03", "proof": []}]
    assert list(timing_keys(rules, _layers())) == []
    assert list(timing_dependencies(rules, _layers())) == []


# ---------------- T056 / T057 知识库层 ----------------

def test_palace_domain_covers_twelve_roles():
    assert set(PALACE_DOMAIN) == set(C.PALACE_NAMES)


def test_three_axis_candidates_are_abstract():
    cand = three_axis_candidates("疾厄")
    assert cand["axes"] == ["人", "事", "物"]
    assert cand["decision"] is None
    assert cand["domain"] and "不作自动判定" in cand["note"]
    assert three_axis_candidates("不存在宫职")["domain"] == ""
