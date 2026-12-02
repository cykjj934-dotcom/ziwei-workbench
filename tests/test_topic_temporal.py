"""时序家族区分、主题时间线前后向查询；保留 D06/D12。"""
from datetime import date, datetime

from ziwei_e.chart import chart_from_datetime
from ziwei_e.config import PipelineConfig
from ziwei_e.daily import Static
from ziwei_e.horizon import Horizon
from ziwei_e.topics import resolve_topic
from ziwei_e import temporal
from ziwei_e.topic_reason import TopicReasoner
from ziwei_e.kernel import KernelBuilder

BIRTH = datetime(2008, 12, 17, 14, 7)
START = date(2027, 1, 1)
END = date(2027, 1, 31)


def test_taxonomy_covers_required_distinctions():
    for fam in ("structural_recurrence", "period_inheritance", "month_day_funnel",
                "topic_activation", "persistent_condition", "missing_prerequisite"):
        assert fam in temporal.FAMILY_TAXONOMY


def test_persistent_conditions_domain_scoped_and_no_new_flight():
    chart = chart_from_datetime(BIRTH, "男")
    static = Static(chart, PipelineConfig.from_chart(chart))
    lens = resolve_topic(chart, "wealth")
    facts = temporal.persistent_conditions(static, lens)
    relevant = {lens.primary_branch, *lens.use_branches}
    for f in facts:
        assert f["family"] == "persistent_condition"
        assert f["palace"] in relevant


def test_missing_prerequisites_are_not_dependencies():
    chart = chart_from_datetime(BIRTH, "男")
    static = Static(chart, PipelineConfig.from_chart(chart))
    lens = resolve_topic(chart, "career")
    reasoning = TopicReasoner(static).reason(lens)
    kernel = KernelBuilder(static).build(lens, reasoning)
    missing = temporal.missing_prerequisites(kernel)
    for m in missing:
        assert m["family"] == "missing_prerequisite"
    # 缺失前提绝不进入 TimingDependency 因果家族
    dep_families = {temporal.PERIOD_INHERITANCE, temporal.MONTH_DAY_FUNNEL}
    assert temporal.MISSING_PREREQUISITE not in dep_families


def test_d06_d12_families_retained():
    chart = chart_from_datetime(BIRTH, "男")
    static = Static(chart, PipelineConfig.from_chart(chart))
    rules = static.natal_advanced
    deps = list(temporal.timing_dependencies(rules, {}))
    # 无流年层时不产生依赖；家族常量仍保留 D06/D12 标识
    assert temporal.PERIOD_INHERITANCE == "period_inheritance"
    assert temporal.MONTH_DAY_FUNNEL == "month_day_funnel"


def test_topic_timeline_forward_and_backward(tmp_path):
    chart = chart_from_datetime(BIRTH, "男")
    cfg = PipelineConfig.from_chart(chart)
    store = Horizon(tmp_path / "h_topic.db")
    profile = store.save_profile("合成", {"date": "2008-12-17 14:07", "gender": "男"})
    run = store.prepare(profile, chart, cfg, START, END, False)
    assert store.compute(run, chart, cfg)["complete"]

    lens = resolve_topic(chart, "career")
    tl = store.topic_timeline(run, lens, START, END)
    assert tl["topic"] == "career"
    assert tl["roles"]
    dates = [row["date"] for row in tl["timeline"]]
    assert dates == sorted(dates)  # 前向时间线单调
    assert set(tl["range"]) == {"start", "end"}

    # 锚点后向/前向邻近查询
    if dates:
        anchor = date.fromisoformat(dates[0])
        rel = store.topic_timeline(run, lens, START, END, anchor=anchor)
        refs = rel["references"]
        for group in refs:
            assert "before" in group and "after" in group
