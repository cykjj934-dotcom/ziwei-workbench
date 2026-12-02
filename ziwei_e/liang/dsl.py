"""强类型、版本化、可执行的梁派飞星声明式规则语言（Rule DSL，Section 6）。

严格不变量：
1. 每条规则必须完整具备全部 24 个规范字段（缺一不可，加载期强校验）。
2. 规则实现状态仅限：``VERIFIED`` / ``PARTIALLY_VERIFIED`` / ``DISPUTED`` / ``UNSUPPORTED`` / ``DEPRECATED``。
3. 运行时结论状态仅限：``SUPPORTED`` / ``REFUTED`` / ``CONFLICT`` / ``UNKNOWN`` / ``NOT_APPLICABLE``。
4. 缺失信息一律求值为 ``UNKNOWN``，严禁当成 ``FALSE`` / ``REFUTED``。
5. 严禁任何未经单独实证校准的任意数值权重、概率、置信度或吉凶打分。
6. 安全解析：纯声明式 AST 谓词匹配，严禁 ``eval()`` / ``exec()`` 或动态代码执行。
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from .provenance import source_by_id

RULE_STATES = frozenset({"VERIFIED", "PARTIALLY_VERIFIED", "DISPUTED", "UNSUPPORTED", "DEPRECATED"})
CONCLUSION_STATES = frozenset({"SUPPORTED", "REFUTED", "CONFLICT", "UNKNOWN", "NOT_APPLICABLE"})

REQUIRED_RULE_FIELDS = (
    "rule_id",
    "school_id",
    "rule_version",
    "source_id",
    "source_location",
    "source_evidence_type",
    "prerequisites",
    "predicates",
    "temporal_scope",
    "subject_scope",
    "body_palaces",
    "use_palaces",
    "carrier_constraints",
    "positive_conditions",
    "negative_conditions",
    "exception_conditions",
    "dependencies",
    "continuation_conditions",
    "termination_conditions",
    "priority_source",
    "conclusions",
    "interpretation_template",
    "validation_cases",
    "implementation_status",
)

ALLOWED_PREDICATE_OPS = frozenset({
    "fact_exists",
    "fact_equals",
    "fact_in",
    "fact_count_gte",
    "fact_count_eq",
    "chain_exists",
    "axis_two_ends_ji",
    "same_palace_ji_convergence",
    "same_star_lu_ji",
    "diff_star_lu_ji",
    "same_star_lu_quan",
    "quan_invalidated_by_outer_lu",
    "rival_quan_from_friends",
    "same_palace_hua_pair",
    "ke_carrier_check",
    "ti_yong_relation",
    "trine_group_sit_shine",
    "gongzong_pair_active",
    "temporal_layer_defined",
    "self_hua_count_gte",
    "unsupported_branch_notice",
    "disputed_convention_notice",
})


@dataclass(frozen=True, slots=True)
class RuleSpec:
    rule_id: str
    school_id: str
    rule_version: str
    source_id: str
    source_location: str
    source_evidence_type: str
    prerequisites: tuple[dict[str, Any], ...]
    predicates: tuple[dict[str, Any], ...]
    temporal_scope: tuple[str, ...]
    subject_scope: tuple[str, ...]
    body_palaces: tuple[str, ...]
    use_palaces: tuple[str, ...]
    carrier_constraints: dict[str, Any]
    positive_conditions: tuple[dict[str, Any], ...]
    negative_conditions: tuple[dict[str, Any], ...]
    exception_conditions: tuple[dict[str, Any], ...]
    dependencies: tuple[str, ...]
    continuation_conditions: tuple[str, ...]
    termination_conditions: tuple[str, ...]
    priority_source: str
    conclusions: tuple[dict[str, Any], ...]
    interpretation_template: str
    validation_cases: tuple[str, ...]
    implementation_status: str
    title: str = ""
    category: str = ""
    question_links: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "RuleSpec":
        missing = [f for f in REQUIRED_RULE_FIELDS if f not in raw]
        if missing:
            raise ValueError(f"规则 {raw.get('rule_id', '?')} 缺失必填字段: {missing}")
        status = raw["implementation_status"]
        if status not in RULE_STATES:
            raise ValueError(f"规则 {raw['rule_id']} 状态非法: {status!r}")
        for pred in raw["predicates"]:
            op = pred.get("op")
            if op not in ALLOWED_PREDICATE_OPS:
                raise ValueError(f"规则 {raw['rule_id']} 使用未授权谓词算子: {op!r}")
        # 禁止任何任意数值权重或概率字段混入规则定义
        forbidden_keys = {"weight", "score", "probability", "confidence", "auspiciousness_score"}
        raw_str_keys = {k for k in raw} | {k for c in raw["conclusions"] for k in c}
        if raw_str_keys & forbidden_keys:
            raise ValueError(f"规则 {raw['rule_id']} 含禁止的任意数值权重/概率字段: {raw_str_keys & forbidden_keys}")
        return cls(
            rule_id=str(raw["rule_id"]),
            school_id=str(raw["school_id"]),
            rule_version=str(raw["rule_version"]),
            source_id=str(raw["source_id"]),
            source_location=str(raw["source_location"]),
            source_evidence_type=str(raw["source_evidence_type"]),
            prerequisites=tuple(raw["prerequisites"]),
            predicates=tuple(raw["predicates"]),
            temporal_scope=tuple(raw["temporal_scope"]),
            subject_scope=tuple(raw["subject_scope"]),
            body_palaces=tuple(raw["body_palaces"]),
            use_palaces=tuple(raw["use_palaces"]),
            carrier_constraints=dict(raw["carrier_constraints"]),
            positive_conditions=tuple(raw["positive_conditions"]),
            negative_conditions=tuple(raw["negative_conditions"]),
            exception_conditions=tuple(raw["exception_conditions"]),
            dependencies=tuple(raw["dependencies"]),
            continuation_conditions=tuple(raw["continuation_conditions"]),
            termination_conditions=tuple(raw["termination_conditions"]),
            priority_source=str(raw["priority_source"]),
            conclusions=tuple(raw["conclusions"]),
            interpretation_template=str(raw["interpretation_template"]),
            validation_cases=tuple(raw["validation_cases"]),
            implementation_status=status,
            title=str(raw.get("title", "")),
            category=str(raw.get("category", "")),
            question_links=tuple(raw.get("question_links", ())),
            limitations=tuple(raw.get("limitations", ())),
        )

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        for k, v in list(d.items()):
            if isinstance(v, tuple):
                d[k] = list(v)
        return d


DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "liang_rule_dsl.json"


@lru_cache(maxsize=1)
def load_rules() -> tuple[RuleSpec, ...]:
    payload = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    rules = tuple(RuleSpec.from_dict(r) for r in payload["rules"])
    validate_ruleset(rules)
    return rules


@lru_cache(maxsize=1)
def rule_by_id() -> dict[str, RuleSpec]:
    return {r.rule_id: r for r in load_rules()}


def validate_ruleset(rules: tuple[RuleSpec, ...] | list[RuleSpec]) -> dict[str, Any]:
    """静态校验整套声明式规则库（唯一性、来源存在性、依赖闭合、无循环依赖）。"""
    sources = source_by_id()
    by_id: dict[str, RuleSpec] = {}
    errors: list[str] = []
    for r in rules:
        if r.rule_id in by_id:
            errors.append(f"重复规则编号: {r.rule_id}")
        by_id[r.rule_id] = r
        if r.source_id not in sources:
            errors.append(f"{r.rule_id} 引用了未注册的 source_id: {r.source_id}")
    for r in rules:
        for dep in r.dependencies:
            if dep not in by_id:
                errors.append(f"{r.rule_id} 依赖不存在的规则: {dep}")

    # 拓扑分层与依赖环检测（Stratified Dependency Check）
    visiting: set[str] = set()
    visited: set[str] = set()
    strata: dict[str, int] = {}

    def dfs(rid: str) -> int:
        if rid in strata:
            return strata[rid]
        if rid in visiting:
            errors.append(f"规则依赖图存在环路: {rid}")
            return 0
        visiting.add(rid)
        spec = by_id[rid]
        level = 0
        for dep in spec.dependencies:
            if dep in by_id:
                level = max(level, dfs(dep) + 1)
        visiting.remove(rid)
        visited.add(rid)
        strata[rid] = level
        return level

    for rid in by_id:
        dfs(rid)

    if errors:
        raise ValueError("规则库校验失败: " + "；".join(errors))
    return {
        "ok": True,
        "total_rules": len(by_id),
        "max_stratum": max(strata.values(), default=0),
        "strata": strata,
        "by_status": {
            st: sum(1 for r in by_id.values() if r.implementation_status == st)
            for st in sorted(RULE_STATES)
        },
    }
