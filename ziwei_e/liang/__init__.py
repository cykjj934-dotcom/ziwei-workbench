"""梁派飞星紫微斗数纯命理确定性符号推理、624象精解、六层运限与实证核验子系统（ziwei_e.liang）。"""
from __future__ import annotations

from .dsl import CONCLUSION_STATES, RULE_STATES, RuleSpec, load_rules, rule_by_id, validate_ruleset
from .inference import (
    LIANG_TOPIC_SPECS,
    QUESTION_SELECTION_GUIDES,
    CanonicalEdge,
    Conclusion,
    LiangInferenceEngine,
    canonical_conclusion_id,
    canonical_evidence_id,
    tarjan_scc,
)
from .nlg import LiangNLGEngine
from .provenance import (
    LIANG_HUA_QUALITIES,
    LIANG_PALACE_DOMAINS,
    QUESTION_RESOLUTION_LEDGER,
    load_liang_primary_data,
    load_source_registry,
    lookup_624_symbol,
    source_by_id,
    special_course_doctrines,
    star_definitions_map,
)
from .storage import WorkbenchStorage, compute_deterministic_cache_key
from .temporal import LiangTemporalEngine, TemporalConfig
from .verifier import (
    run_all_three_validation_tiers,
    run_tier_a_chart_validation,
    run_tier_b_rule_validation,
    run_tier_c_historical_evaluation,
    verify_chart_and_proofs,
)

__all__ = [
    "CONCLUSION_STATES",
    "LIANG_HUA_QUALITIES",
    "LIANG_PALACE_DOMAINS",
    "LIANG_TOPIC_SPECS",
    "QUESTION_RESOLUTION_LEDGER",
    "QUESTION_SELECTION_GUIDES",
    "RULE_STATES",
    "CanonicalEdge",
    "Conclusion",
    "LiangInferenceEngine",
    "LiangNLGEngine",
    "LiangTemporalEngine",
    "RuleSpec",
    "TemporalConfig",
    "WorkbenchStorage",
    "canonical_conclusion_id",
    "canonical_evidence_id",
    "compute_deterministic_cache_key",
    "load_liang_primary_data",
    "load_rules",
    "load_source_registry",
    "lookup_624_symbol",
    "rule_by_id",
    "run_all_three_validation_tiers",
    "run_tier_a_chart_validation",
    "run_tier_b_rule_validation",
    "run_tier_c_historical_evaluation",
    "source_by_id",
    "special_course_doctrines",
    "star_definitions_map",
    "tarjan_scc",
    "validate_ruleset",
    "verify_chart_and_proofs",
]
