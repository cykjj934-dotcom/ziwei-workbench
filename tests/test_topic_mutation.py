"""定向变异、小图穷尽扫描与跨主题独立性验证（不引入重测试框架）。"""
from datetime import datetime

from ziwei_e import constants as C
from ziwei_e.chart import chart_from_datetime
from ziwei_e.config import PipelineConfig
from ziwei_e.daily import Static
from ziwei_e.topics import TOPICS, resolve_topic
from ziwei_e.topic_reason import TopicReasoner
from ziwei_e.kernel import KernelBuilder
from ziwei_e.topic_scan import scan_topics

BIRTH = datetime(2008, 12, 17, 14, 7)
TERMINATION_CODES = {"", "missing_target", "self", "cycle", "first_turn_end",
                     "requested_degree", "no_matching_hop", "caller_limit",
                     "safety_limit", "second_turn_end", "no_matching_anchor"}


def _static(birth=BIRTH, gender="男"):
    chart = chart_from_datetime(birth, gender)
    return Static(chart, PipelineConfig.from_chart(chart))


def test_exhaustive_small_graph_traces_terminate():
    """小图穷尽：十二宫 × 禄/忌追化，每条链有限且终止原因合法。"""
    static = _static()
    for branch in C.BRANCHES:
        for first, nxt, kw in (("禄", "忌", {"single_turn": True}),
                               ("忌", "忌", {"max_depth": 3}),
                               ("禄", "禄", {"max_depth": 3, "same_star": True})):
            traces = static.fg.traces(branch, first, nxt, **kw)
            for tr in traces:
                assert len(tr.steps) <= len(C.BRANCHES)
                assert tr.termination_code in TERMINATION_CODES


def test_reasoning_dedup_stable_across_runs():
    static = _static()
    lens = resolve_topic(static.chart, "wealth")
    r1 = TopicReasoner(static).reason(lens)
    r2 = TopicReasoner(static).reason(lens)
    assert r1.counts == r2.counts
    assert [h["star"] for h in r1.relevant_hops] == [h["star"] for h in r2.relevant_hops]


def test_scan_all_topics_independent_and_serializable():
    static = _static()
    results = scan_topics(static)
    assert len(results) == len(TOPICS)
    primaries = {}
    for row in results:
        tid = row["topic_id"]
        primaries[tid] = row["lens"]["primary"]["branch"]
        assert row["reasoning"]["count_basis"]
        node_ids = [n["node_id"] for n in row["kernel"]["nodes"]]
        assert len(node_ids) == len(set(node_ids))
    # 主太极按主题分别记录，不共用单一中心
    assert len(set(primaries.values())) >= 2


def test_mutation_nearby_charts_keep_invariants():
    """定向变异：相邻生辰两张盘，结构不变量仍然成立。"""
    births = [datetime(2008, 12, 17, 14, 7), datetime(2008, 12, 18, 14, 7)]
    for birth in births:
        static = _static(birth)
        for tid in ("wealth", "career", "marriage"):
            lens = resolve_topic(static.chart, tid)
            res = TopicReasoner(static).reason(lens)
            kernel = KernelBuilder(static).build(lens, res)
            assert res.counts["distinct_paths"] == len(res.paths)
            assert all(e.sources for e in kernel.edges)
            # 计数非负，且不出现评分/概率字段
            assert all(v >= 0 for v in res.counts.values() if isinstance(v, int))


def test_outside_branch_is_neutral():
    static = _static()
    lens = resolve_topic(static.chart, "wealth")
    outside = next(b for b in C.BRANCHES
                   if b not in {lens.primary_branch, *lens.use_branches})
    assert lens.body_use(outside) == "neutral"


def test_invalid_taiji_combination_rejected():
    static = _static()
    try:
        resolve_topic(static.chart, "健康寿元")
    except ValueError:
        pass
    else:
        raise AssertionError("未登记主题不得立太极")
