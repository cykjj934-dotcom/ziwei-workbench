"""Topic Lens 确定性选题测试：太极/中太极/体用归类与主题隔离。"""
from datetime import datetime

import pytest

from ziwei_e import constants as C
from ziwei_e.chart import chart_from_datetime
from ziwei_e.topics import (TOPICS, TOPIC_BY_ID, list_topics, resolve_topic,
                            he_luo_partner, BODY_PALACES, USE_PALACES)

BIRTH = datetime(2008, 12, 17, 14, 7)


@pytest.fixture(scope="module")
def chart():
    return chart_from_datetime(BIRTH, "男")


def test_registry_is_complete_and_valid():
    assert len(TOPICS) == len(TOPIC_BY_ID)
    for t in TOPICS:
        assert t.primary_job in C.PALACE_NAMES
        assert all(j in C.PALACE_NAMES for j in t.use_jobs)
        assert t.topic_id and t.label and t.doctrine
    assert list_topics()[0]["topic_id"] in TOPIC_BY_ID


def test_resolve_wealth_taiji_and_body_use(chart):
    lens = resolve_topic(chart, "wealth")
    primary = chart.branch_by_name("财帛")
    assert lens.primary_branch == primary
    # 中太极：命宫 + 主题宫
    assert set(lens.secondary_taiji) == {chart.soul, primary}
    use_jobs = [chart.palaces[b].name for b in lens.use_branches]
    assert set(use_jobs) == {"田宅", "福德", "命宫"}
    assert lens.body_use(primary) == "body"
    assert all(lens.body_use(b) == "use" for b in lens.use_branches)
    # 体用角色标签来自传统分组
    assert "六内" in lens.contextual_roles[primary] or "六外" in lens.contextual_roles[primary]


def test_no_global_taiji_shared_across_topics(chart):
    self_lens = resolve_topic(chart, "self")
    wealth_lens = resolve_topic(chart, "wealth")
    assert self_lens.primary_branch == chart.soul
    # 不同主题立不同主太极；不得退回单一命宫中心
    assert wealth_lens.primary_branch != chart.soul


def test_unknown_topic_raises(chart):
    with pytest.raises(ValueError):
        resolve_topic(chart, "not_a_topic")


def test_he_luo_partner_bidirectional():
    assert he_luo_partner("命宫") == "疾厄"
    assert he_luo_partner("疾厄") == "命宫"
    assert he_luo_partner("官禄") == "子女"
    assert he_luo_partner("仆役") is None or he_luo_partner("仆役") == "夫妻"


def test_exhaustive_topics_resolve_without_error(chart):
    """小图穷尽：每个已登记主题都能确定性解析，宫位身份合法。"""
    for t in TOPICS:
        lens = resolve_topic(chart, t.topic_id)
        assert lens.primary_branch in C.BRANCHES
        assert all(b in C.BRANCHES for b in lens.use_branches)
        assert lens.primary_job in BODY_PALACES + USE_PALACES
        d = lens.to_dict()
        assert d["primary"]["job"] == t.primary_job
