"""主题约束多路径推理：独立来源、去重、对宫、反向聚合、终止与计数纪律。"""
from datetime import datetime

import pytest

from ziwei_e.chart import chart_from_datetime
from ziwei_e.config import PipelineConfig
from ziwei_e.daily import Static
from ziwei_e.topics import resolve_topic
from ziwei_e.topic_reason import TopicReasoner

BIRTH = datetime(2008, 12, 17, 14, 7)


@pytest.fixture(scope="module")
def static():
    chart = chart_from_datetime(BIRTH, "男")
    return Static(chart, PipelineConfig.from_chart(chart))


def _reason(static, topic_id):
    lens = resolve_topic(static.chart, topic_id)
    return lens, TopicReasoner(static).reason(lens)


def test_relevant_hops_dedup_and_in_domain(static):
    lens, res = _reason(static, "wealth")
    relevant = {lens.primary_branch, *lens.use_branches, *lens.paired_branches,
                *lens.secondary_taiji}
    keys = set()
    for hop in res.relevant_hops:
        assert hop["source"] in relevant or hop["target"] in relevant
        key = (hop["source"], hop["stem"], hop["hua"], hop["star"], hop["target"])
        assert key not in keys  # 同一关系不重复计
        keys.add(key)


def test_independent_origins_tracked(static):
    _, res = _reason(static, "health")
    origins = {(o["source"], o["hua"]) for o in res.origins}
    assert len(origins) == len(res.origins)  # 来源+四化独立登记
    for o in res.origins:
        assert o["stars"]


def test_opposite_palace_mirror(static):
    _, res = _reason(static, "career")
    mirrors = res.linkage["opposite_mirror"]
    assert mirrors
    for m in mirrors:
        assert m["mirror"]
        assert m["relation"] in ("忌沖", "祿權科照")
    ji_mirrors = [m for m in mirrors if m["hop"]["hua"] == "忌"]
    assert all(m["relation"] == "忌沖" for m in ji_mirrors)


def test_backward_aggregation_targets_taiji(static):
    lens, res = _reason(static, "marriage")
    targets = {h["target"] for h in res.backward}
    assert targets <= {lens.primary_branch, *lens.secondary_taiji}
    for h in res.backward:
        assert h["source"] != h["target"]


def test_detached_use_links_are_counterevidence(static):
    lens, res = _reason(static, "home")
    relevant = {lens.primary_branch, *lens.use_branches, *lens.paired_branches,
                *lens.secondary_taiji}
    for row in res.counterevidence:
        assert row["source"] in lens.use_branches
        assert row["target"] not in relevant


def test_unsupported_quan_pursuit_declared(static):
    _, res = _reason(static, "wealth")
    quan = [u for u in res.unsupported if u["feature"] == "同星追權"]
    assert quan and quan[0]["status"] == "blocked"


def test_counts_are_structural_not_scores(static):
    _, res = _reason(static, "self")
    assert "distinct_paths" in res.counts
    assert isinstance(res.counts["distinct_paths"], int)
    assert "score" not in res.counts and "probability" not in res.count_basis.lower()
    assert "不换算为概率或轻重等级" in res.count_basis


def test_path_linkage_and_termination(static):
    _, res = _reason(static, "wealth")
    for p in res.paths:
        assert p["linkage"] in ("use_to_body", "body_to_use", "within_taiji", "out_of_scope", "empty")
        assert p["termination_code"]  # 每条路径显式终止原因


def test_property_grid_across_charts_and_topics():
    """属性化网格：多组合成生辰 × 主题，结构不变量始终成立。"""
    births = [datetime(1990, 3, 5, 8, 0), datetime(1985, 9, 20, 22, 30),
              datetime(2001, 1, 1, 12, 0), datetime(1977, 11, 11, 4, 45)]
    topics = ("wealth", "career", "marriage", "home", "spirit")
    for birth in births:
        chart = chart_from_datetime(birth, "女")
        static = Static(chart, PipelineConfig.from_chart(chart))
        for tid in topics:
            lens = resolve_topic(chart, tid)
            res = TopicReasoner(static).reason(lens)
            relevant = {lens.primary_branch, *lens.use_branches, *lens.paired_branches,
                        *lens.secondary_taiji}
            for hop in res.relevant_hops:
                assert hop["source"] in relevant or hop["target"] in relevant
            assert res.counts["distinct_paths"] == len(res.paths)
