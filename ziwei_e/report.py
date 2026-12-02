"""本地报告生成器（不依赖大模型）。

把统一协议结果渲染为结构化文本；每条结论挂证据编号。``verify_result`` 复用
协议一致性校验，报告展示前必须通过校验；违规项原样列出，不掩饰。
"""
from __future__ import annotations

from . import protocol

_STATUS_LABEL = {
    "unknown": "依据不足（未知）", "formed": "结构成局", "partial": "部分成立/苗头",
    "blocked": "规则 blocked，不下结论", "no_evidence": "无缓存记录",
}
_OUTCOME_LABEL = {
    "undetermined": "未决（正反证不足）", "favorable": "倾向成",
    "unfavorable": "倾向破", "mixed": "正反相持",
}
_CHAIN_LABEL = [
    ("origin", "前因/本命"), ("preconditions", "前置条件"), ("initial_stage", "初期显现"),
    ("development", "发展"), ("outcome", "结果"), ("follow_up", "后续"),
]


def verify_result(result: dict) -> dict:
    violations = protocol.consistency_violations(result)
    return {"ok": not violations, "violations": violations}


def render_markdown(result: dict) -> str:
    v = verify_result(result)
    lines: list[str] = []
    topic = result.get("topic", "")
    event = result.get("event_type") or "（未指定事件）"
    lines.append(f"# 断事报告 · {topic} / {event}")
    lines.append("")
    lines.append(f"- 状态：{_STATUS_LABEL.get(result['result_status'], result['result_status'])}")
    lines.append(f"- 引擎版本：{result['calculation_metadata']['engine_version']}；"
                 f"规则版本：{result['calculation_metadata']['rule_version']}；"
                 f"推理是否使用大模型：{'是' if result['calculation_metadata']['llm_used_for_reasoning'] else '否（本地算法）'}")
    if not v["ok"]:
        lines.append(f"- ⚠️ 一致性校验未通过：{'; '.join(v['violations'])}")
    outcome = result.get("outcome", {})
    if outcome:
        lines.append(f"- 结构倾向：{_OUTCOME_LABEL.get(outcome['lean'], outcome['lean'])}"
                     f"（正向 {outcome['positive_count']} / 反证 {outcome['counter_count']}）")
        if outcome.get("inner_landings"):
            lines.append(f"- 六内落点：{'、'.join(outcome['inner_landings'])}")
        if outcome.get("outer_landings"):
            lines.append(f"- 六外落点：{'、'.join(outcome['outer_landings'])}")
        if outcome.get("note"):
            lines.append(f"- 倾向说明：{outcome['note']}")
    opt_rank = result.get("option_ranking") or {}
    ranking = opt_rank.get("ranking") or []
    if ranking:
        lines.append("## 选项排序")
        for r in ranking:
            tag = " 🔝" if r["letter"] == opt_rank.get("top_letter") else ""
            blocked = "（传统取象资料分类）" if r.get("health_tag") else ""
            lines.append(f"- {r['letter']}. {r['text']}（契合度 {r['score']}）{tag}{blocked}")
            if r["reasons"]:
                lines.append(f"  - 依据：{'；'.join(r['reasons'])}")
        if opt_rank.get("note"):
            lines.append(f"- 说明：{opt_rank['note']}")
        lines.append("")

    ev_by_id = {e["evidence_id"]: e for e in result["supporting_evidence"]}

    chain = result.get("event_chain", {})
    for key, label in _CHAIN_LABEL:
        ids = chain.get(key, [])
        if not ids:
            continue
        lines.append(f"## {label}")
        for ev_id in ids:
            ev = ev_by_id.get(ev_id)
            if ev:
                lines.append(f"- [{ev_id}] {ev['claim']}"
                             + (f"（依据：{', '.join(ev['rule_refs'])}）" if ev["rule_refs"] else ""))
        lines.append("")

    audit = result.get("timing", {}).get("year_audit")
    if audit:
        lines.append("## 流年逐条对照")
        lines.append(f"以本命宫干飞化。 [梁氏原文]({audit['source']})")
        for year in audit["years"]:
            lines.append(f"- {year['year']} 流年 · 周岁 {'–'.join(map(str, dict.fromkeys(year['age_range'])))}")
            for path in year["paths"]:
                checks = "、".join(c["label"] for c in path["checks"] if not c["ok"])
                detail = f"缺 {checks}" if checks else f"全项匹配 [{path['evidence_id']}]"
                lines.append(f"  - {path['label']} · {detail}。[例文]({path['source']})")
        lines.append("")

    months = result.get("timing", {}).get("month_windows", [])
    if months:
        lines.append("## 月段飞化证据")
        for m in months:
            lines.append(f"- {m['start']} 至 {m['end']} · {m['rule']} · {m['target_role']} · {' / '.join(m['edge'])}")
        lines.append("")
    windows = result.get("timing", {}).get("candidate_windows", [])
    if windows:
        lines.append("## 日时窗口及证据")
        for w in windows:
            lines.append(f"- {w['start'] or '?'} {w.get('slot') or ''} · {w.get('note', '')} · [{w.get('evidence_id')}]")
        lines.append("")

    profile = result.get("person_profile", {})
    symbols = [s for v in profile.values() for s in v]
    if symbols:
        lines.append("## 人物传统取象（非客观识别）")
        lines.append("、".join(symbols))
        lines.append("")

    counters = result.get("counterevidence", [])
    if counters:
        lines.append("## 反向证据")
        for c in counters:
            lines.append(f"- [{c['evidence_id']}] {c['claim']}")
        lines.append("")

    alts = result.get("alternative_interpretations", [])
    if alts:
        lines.append("## 流派备选解读")
        for a in alts:
            lines.append(f"- 【{a['school']}】{a['label']}：{a['note']}")
        lines.append("")

    unresolved = result.get("unresolved_conditions", [])
    if unresolved:
        lines.append("## 未决条件 / 缺环")
        for u in unresolved:
            lines.append(f"- {u['condition']}：{u['detail']}")
        lines.append("")

    refs = result.get("rule_sources", [])
    if refs:
        lines.append("## 规则来源")
        lines.append("、".join(refs))
        lines.append("")

    lines.append("---")
    lines.append("边界说明　窗口表示指定口径下的飞化条件成立，具体事项需另核事件前提。")
    return "\n".join(lines)
