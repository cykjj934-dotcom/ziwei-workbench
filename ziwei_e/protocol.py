"""统一断事结果协议（Structured Result Protocol）。

所有引擎与工具向编排器回传的结论，都收敛为本模块定义的结构；空值表示
「尚未计算或依据不足」，不得用空字符串占位成具体结论。

每条结论字段单独保存证据编号与适用条件；大模型（若启用）只能整理语言，
不能把候选窗口改写成必然事件，也不能为缺失的人物取象编造细节。
"""
from __future__ import annotations

from .constants import ENGINE_VERSION, RULESET_VERSION

RESULT_STATUSES = ("unknown", "formed", "partial", "blocked", "no_evidence")
SUPPORT_LEVELS = ("formed", "corroborating", "weak", "counter")

_CHAIN_KEYS = ("origin", "preconditions", "initial_stage", "development", "outcome", "follow_up")


def _evidence_id(result: dict) -> str:
    return f"E-{len(result['supporting_evidence']) + len(result['counterevidence']) + 1:04d}"


def new_result(query_id: str, topic: str, event_type: str | None) -> dict:
    """构造空结果骨架；所有结论字段默认为空值/空列表。"""
    return {
        "query_id": query_id,
        "topic": topic,
        "event_type": event_type,
        "result_status": "unknown",
        "timing": {
            "year": None, "month": None, "day": None,
            "candidate_windows": [], "month_windows": [], "topic_activations": [],
            "supported_precision": None,
        },
        "person_profile": {
            "appearance_symbols": [], "personality_symbols": [],
            "background_symbols": [], "meeting_context_symbols": [],
        },
        "event_chain": {k: [] for k in _CHAIN_KEYS},
        "supporting_evidence": [],
        "counterevidence": [],
        "alternative_interpretations": [],
        "rule_sources": [],
        "unresolved_conditions": [],
        "outcome": {"lean": "undetermined", "positive_count": 0, "counter_count": 0,
                    "inner_landings": [], "outer_landings": [], "note": ""},
        "option_ranking": [],
        "calculation_metadata": {
            "engine_version": ENGINE_VERSION,
            "rule_version": RULESET_VERSION,
            "llm_used_for_reasoning": False,
        },
    }


def attach_evidence(result: dict, claim: str, *, rule_refs: list[str] | None = None,
                    condition: str = "", support_level: str = "corroborating",
                    evidence_kind: str = "rule", chain_stage: str | None = None) -> str:
    """登记一条证据并返回编号；可挂到事件链某一阶段。"""
    if support_level not in SUPPORT_LEVELS:
        raise ValueError(f"非法支持等级：{support_level}")
    ev_id = _evidence_id(result)
    entry = {
        "evidence_id": ev_id, "claim": claim,
        "rule_refs": list(rule_refs or []), "condition": condition,
        "support_level": support_level, "evidence_kind": evidence_kind,
    }
    result["supporting_evidence"].append(entry)
    if chain_stage in _CHAIN_KEYS:
        result["event_chain"][chain_stage].append(ev_id)
    for ref in entry["rule_refs"]:
        if ref not in result["rule_sources"]:
            result["rule_sources"].append(ref)
    return ev_id


def attach_counterevidence(result: dict, claim: str, *, rule_refs: list[str] | None = None,
                            condition: str = "") -> str:
    ev_id = _evidence_id(result)
    result["counterevidence"].append({
        "evidence_id": ev_id, "claim": claim, "rule_refs": list(rule_refs or []),
        "condition": condition, "support_level": "counter",
    })
    for ref in (rule_refs or []):
        if ref not in result["rule_sources"]:
            result["rule_sources"].append(ref)
    return ev_id


def add_alternative(result: dict, label: str, school: str, note: str) -> None:
    result["alternative_interpretations"].append({"school": school, "label": label, "note": note})


def add_unresolved(result: dict, condition: str, detail: str) -> None:
    result["unresolved_conditions"].append({"condition": condition, "detail": detail})


OUTCOME_LEANS = ("undetermined", "favorable", "unfavorable", "mixed")


def set_outcome(result: dict, *, lean: str, positive_count: int, counter_count: int,
                inner_landings: list[str], outer_landings: list[str], note: str = "") -> None:
    """登记结构倾向（成/破/相持/未决）及自用粗估强度。"""
    if lean not in OUTCOME_LEANS:
        raise ValueError(f"非法倾向：{lean!r}")
    result["outcome"] = {
        "lean": lean, "positive_count": positive_count, "counter_count": counter_count,
        "inner_landings": list(dict.fromkeys(inner_landings)),
        "outer_landings": list(dict.fromkeys(outer_landings)),
        "note": note,
    }


def set_status(result: dict, status: str) -> None:
    if status not in RESULT_STATUSES:
        raise ValueError(f"非法结果状态：{status}")
    result["result_status"] = status


def attach_window(result: dict, *, start: str | None = None, end: str | None = None,
                  slot: str | None = None, evidence_id: str | None = None, note: str = "",
                  evidence: list[dict] | None = None) -> None:
    result["timing"]["candidate_windows"].append(
        {"start": start, "end": end, "slot": slot, "evidence_id": evidence_id,
         "note": note, "evidence": evidence or []})


def profile_symbols(result: dict, kind: str, symbols: list[str]) -> None:
    """登记传统取象符号；kind ∈ appearance/personality/background/meeting_context。"""
    key = f"{kind}_symbols"
    if key not in result["person_profile"]:
        raise ValueError(f"非法取象字段：{kind}")
    result["person_profile"][key].extend(symbols)


def consistency_violations(result: dict) -> list[str]:
    """校验：非空结论必须挂证据；反证/备选不得提升为定论。

    返回违规说明列表；空列表表示通过。
    """
    violations: list[str] = []
    ev_ids = {e["evidence_id"] for e in result["supporting_evidence"]}
    for stage, ids in result["event_chain"].items():
        for ev_id in ids:
            if ev_id not in ev_ids:
                violations.append(f"事件链阶段 {stage} 引用了不存在的证据 {ev_id}")
    if result["result_status"] == "formed":
        if not result["supporting_evidence"]:
            violations.append("状态为 formed 但无支撑证据")
    year_audit = result["timing"].get("year_audit")
    if year_audit:
        if year_audit.get("first_age") is not None:
            violations.append("年度例证缺少首段交往当事记录")
        for row in year_audit["years"]:
            for path in row["paths"]:
                if path["matched"] != all(c["ok"] for c in path["checks"]):
                    violations.append("年度例证与前件状态不符")
                if path["matched"] and path.get("evidence_id") not in ev_ids:
                    violations.append("年度例证缺少引用证据")
    for window in result["timing"]["candidate_windows"]:
        if window.get("evidence_id") not in ev_ids:
            violations.append("日槽窗口缺实际验证证据")
        if not window.get("evidence") or any(
                p.get("rule") not in ("D06", "D12") or p.get("stage") not in ("流日", "流时")
                for p in window["evidence"]):
            violations.append("日槽窗口缺有效日时阶段")
    # 反证不得计入支撑证据
    counter_ids = {e["evidence_id"] for e in result["counterevidence"]}
    if ev_ids & counter_ids:
        violations.append("同一编号同时出现在支撑证据与反证中")
    return violations
