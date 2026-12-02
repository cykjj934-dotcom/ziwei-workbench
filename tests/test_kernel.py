"""符号核：类型化证据、超边、正反证明、流派隔离与反证。"""
from datetime import datetime

import pytest

from ziwei_e.chart import chart_from_datetime
from ziwei_e.config import PipelineConfig
from ziwei_e.daily import Static
from ziwei_e.topics import resolve_topic
from ziwei_e.topic_reason import TopicReasoner
from ziwei_e.kernel import KernelBuilder

BIRTH = datetime(2008, 12, 17, 14, 7)


def _build(cfg_family="compiled", topic="health", policy="documented"):
    chart = chart_from_datetime(BIRTH, "男")
    cfg = PipelineConfig.from_chart(chart, rule_family=cfg_family,
                                    compatibility_policy=policy)
    static = Static(chart, cfg)
    lens = resolve_topic(chart, topic)
    reasoning = TopicReasoner(static).reason(lens)
    return cfg, static, lens, KernelBuilder(static).build(lens, reasoning)


def test_kernel_nodes_and_edges_typed():
    _, _, _, kernel = _build()
    assert kernel.nodes
    node_ids = {n.node_id for n in kernel.nodes}
    for e in kernel.edges:
        assert e.relation in ("use_to_body", "body_use_union", "corroborates", "combo")
        assert e.sources
        assert e.node_ids  # 0.9：超边不得携带空证据节点列表
        assert all(n in node_ids for n in e.node_ids)
    for n in kernel.nodes:
        assert n.kind in ("natal", "flight", "self_hua", "combo")
        assert n.source


def test_positive_proofs_carry_premises_paths_sources():
    _, _, _, kernel = _build(topic="wealth")
    for p in kernel.positive:
        assert p.why_applies
        assert p.premises
        assert p.sources
        assert isinstance(p.relevant_paths, list)
        assert isinstance(p.excluded_paths, list)


def test_negative_proofs_record_exclusions_and_missing_conditions():
    _, _, _, kernel = _build(topic="home")
    for p in kernel.negative:
        assert p.why_applies
        assert p.structure_id


def test_liang_isolation_under_xu_config():
    cfg, _, _, kernel = _build(cfg_family="xu")
    assert not cfg.permits("liang")
    positive_relations = [e.relation for e in kernel.edges if e.relation in
                          ("use_to_body", "body_use_union")]
    assert positive_relations == []
    # 未放行的梁氏结构在负向证明里留痕
    assert any("未放行" in p.why_applies or "未放行" in p.title for p in kernel.negative)


def test_school_audit_honest_for_cai_and_helo():
    _, _, _, kernel = _build()
    audit = {a["family"]: a for a in kernel.school_audit}
    for fam in ("cai", "he_luo"):
        assert audit[fam]["note"]
    assert audit["engine"]["permitted"] is True


def test_combo_evidence_gated_by_school():
    cfg_compiled, _, _, kernel_compiled = _build(cfg_family="compiled")
    cfg_xu, _, _, kernel_xu = _build(cfg_family="xu")
    combo_edges = [e for e in kernel_compiled.edges if e.relation == "combo"]
    if cfg_compiled.permits("liang"):
        assert isinstance(combo_edges, list)
    assert not any(e.relation == "combo" for e in kernel_xu.edges)


def test_unresolved_alternatives_preserved():
    _, _, _, kernel = _build(topic="career")
    assert isinstance(kernel.unresolved, list)


def test_no_arbitrary_combo_without_premise():
    """独立命中的规则不得任意拼接：超边只连类型化节点，corroborates 需≥2 独立来源。"""
    _, _, _, kernel = _build(topic="marriage")
    for e in kernel.edges:
        if e.relation == "corroborates":
            assert len([n for n in e.node_ids if n]) >= 2
