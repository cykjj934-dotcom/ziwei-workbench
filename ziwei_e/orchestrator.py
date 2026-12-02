"""高级入口编排器（run_event_analysis）。

自动汇编本命符号核、当期激活、候选窗口、前因追溯、后果追踪、正反证与备选解读，
输出统一协议结果。所有实质判断来自本地内核；本层只做归集与证据挂接，不做自由联想。
"""
from __future__ import annotations

import uuid
from datetime import date, timedelta

from . import ontology, protocol, topics, recognition, option_match, relationship
from .horizon import anniversary
from .constants import SIX_INNER, SIX_OUTER
from .llm_policy import LLMPolicy, default_policy


def _signal_claim(sig: dict) -> str:
    layer = sig.get("layer", "")
    hua = sig.get("hua", "")
    star = sig.get("star", "")
    target = sig.get("target_name") or sig.get("target", "")
    return f"{layer}{hua}{star}→{target}".strip("→ ")


def analyze(store, *, chart, cfg, topic_id: str, event_type: str | None = None,
            run: str | None = None, profile: str | None = None,
            date_str: str | None = None, slot: str = "日",
            start: str | None = None, end: str | None = None,
            query_id: str | None = None, question: str | None = None,
            options: list[dict] | None = None,
            llm_policy: LLMPolicy | None = None) -> dict:
    identity = run or profile
    if not identity:
        raise ValueError("需要 run 或 profile 之一")
    if topic_id not in topics.TOPIC_BY_ID:
        raise ValueError(f"未知主题：{topic_id!r}")

    recognition_note = None
    if not event_type and question:
        resolved = recognition.resolve_event(topic_id, question)
        event_type = resolved["event_id"]
        recognition_note = resolved.get("note")
    ev = ontology.describe_event(event_type, topic_id=topic_id) if event_type else None
    result = protocol.new_result(query_id or "Q-" + uuid.uuid4().hex[:6],
                                 topic_id, event_type)
    if recognition_note:
        protocol.add_unresolved(result, "event_recognition", recognition_note)
    policy = llm_policy or default_policy()
    result["calculation_metadata"]["llm_mode"] = policy.mode
    result["calculation_metadata"]["llm_used_for_reasoning"] = False
    result["calculation_metadata"]["llm_note"] = policy.note
    if ev:
        result["timing"]["supported_precision"] = list(ev["supported_precision"])
        for ref in ev["rule_refs"]:
            if ref not in result["rule_sources"]:
                result["rule_sources"].append(ref)

    if ev and ev["status"] == "blocked":
        protocol.set_status(result, "blocked")
        protocol.add_unresolved(result, "event_blocked",
                                f"事件「{ev['label']}」规则资料不足，按边界不输出结论。")
        return result

    if topic_id == "health":
        result["timing"]["supported_precision"] = ["natal"]
        protocol.set_status(result, "partial")
        protocol.add_unresolved(result, "abstract_only", "相关条款仅供查询宫位与四化的传统结构。")
        return result

    # ---- 本命符号核 ----
    natal = store.topic_natal(identity, topic_id, chart=chart, cfg=cfg)
    kernel = natal.get("natal_kernel") or natal.get("kernel") or {}

    for reading in natal.get("source_readings", []):
        protocol.attach_evidence(result, reading["meaning"], rule_refs=[reading["source"]],
                                 condition=reading["subrule"], evidence_kind="source_reading",
                                 chain_stage="origin")

    for proof in kernel.get("positive_proofs", []):
        protocol.attach_evidence(
            result, proof.get("why_applies") or proof.get("title", ""),
            rule_refs=proof.get("sources", []), condition=proof.get("title", ""),
            support_level="formed", evidence_kind="natal_proof", chain_stage="origin")
    for proof in kernel.get("negative_proofs", []):
        protocol.attach_counterevidence(
            result, proof.get("why_applies") or proof.get("title", ""),
            rule_refs=proof.get("sources", []), condition="反向证明")
    for unresolved in kernel.get("unresolved", []):
        protocol.add_unresolved(result, unresolved.get("condition", "unknown"),
                                unresolved.get("detail", ""))
    for src in kernel.get("sources", []):
        if src not in result["rule_sources"]:
            result["rule_sources"].append(src)
    for alt in kernel.get("school_audit", []):
        school = alt.get("family") or alt.get("school") or "unknown"
        label = alt.get("label") or school
        note = alt.get("note") or ("未放行" if alt.get("permitted") is False else "")
        protocol.add_alternative(result, label, school, str(note))

    # ---- 结构倾向（成/破/相持/未决）：只归并既有正反证与六内/六外落点 ----
    pos_proofs = kernel.get("positive_proofs", [])
    # 流派未放行登记的反证（N-school-*）是门控说明，不计入真实反证。
    neg_real = [p for p in kernel.get("negative_proofs", [])
                if str(p.get("structure_id", "")).startswith("N-detach")]
    inner, outer = [], []
    for node in kernel.get("nodes", []):
        job = (node.get("payload") or {}).get("job")
        if job in SIX_INNER:
            inner.append(job)
        elif job in SIX_OUTER:
            outer.append(job)
    if pos_proofs and not neg_real:
        lean = "favorable"
    elif neg_real and not pos_proofs:
        lean = "unfavorable"
    elif pos_proofs and neg_real:
        lean = "mixed"
    else:
        lean = "undetermined"
    protocol.set_outcome(
        result, lean=lean, positive_count=len(pos_proofs), counter_count=len(neg_real),
        inner_landings=inner, outer_landings=outer,
        note="逐条列示本命正反证及六内六外落点。")

    spec = topics.TOPIC_BY_ID[topic_id]
    for excluded in spec.excluded:
        if excluded:
            protocol.add_alternative(result, spec.label, spec.school, f"排除项：{excluded}")

    # These events use their own annual source premises. Generic D06/D12
    # proximity provides no additional evidence for the event.
    if event_type in relationship.EVENTS:
        stored = store.status(run) if run else {}
        default_start = date.today() if date_str is None else date.fromisoformat(date_str)
        qstart = date.fromisoformat(start or stored["start"]) if start or stored else default_start
        qend = date.fromisoformat(end or stored["end"]) if end or stored else anniversary(qstart, 10) - timedelta(days=1)
        audit = relationship.annual_audit(chart, cfg, qstart, qend, event_type)
        timing = result["timing"]
        timing["year_audit"] = audit
        timing["supported_precision"] = ["year"]
        timing["range"] = {"start": str(qstart), "end": str(qend)}
        for row in audit["years"]:
            for path in row["paths"]:
                if path["matched"]:
                    path["evidence_id"] = protocol.attach_evidence(
                        result, f"{row['year']} 流年 · {path['label']}",
                        rule_refs=[path["source"], audit["source"]], condition=path["rule"],
                        evidence_kind="annual_case_pattern", chain_stage="preconditions")
        patterns_found = any(path["matched"] for row in audit["years"] for path in row["paths"])
        protocol.set_status(result, "partial" if patterns_found else "unknown")
        if audit["status"] == "school_excluded":
            protocol.add_unresolved(result, "school_excluded", "所选规则口径不启用梁氏例证。")
        else:
            protocol.add_unresolved(result, "event_outcome_unverified",
                                    "年度证据只代表公开案例结构的比对，实际开始交往以及是否首次须由当事记录确认。")
        if options:
            result["option_ranking"] = option_match.rank_options(options, result)
        return result

    # ---- 单槽当期激活 ----
    record = None
    if date_str and run:
        d_obj = date.fromisoformat(date_str)
        record = store.topic_record(run, topic_id, d_obj, slot, chart=chart, cfg=cfg)
        rec = record
        if "activation" not in rec:
            record = None
            protocol.add_unresolved(result, "missing_record",
                                    "该日期无已缓存记录（可能不在已计算区间内）。")
            protocol.set_status(result, "no_evidence")
        else:
            record = rec
            act = rec["activation"]
            signals = act.get("signals", [])
            for sig in signals:
                protocol.attach_evidence(
                    result, _signal_claim(sig),
                    condition="当期主题宫位内的飞化事实", support_level="corroborating",
                    evidence_kind="activation_signal", chain_stage="initial_stage")
            for cond in act.get("persistent_conditions", []):
                protocol.attach_evidence(
                    result, f"常驻体象：{cond.get('hua','')}{cond.get('star','')}→{cond.get('job','')}",
                    condition="生年常驻",
                    support_level="corroborating", evidence_kind="persistent",
                    chain_stage="origin")
            for reading in rec.get("source_readings", []):
                quan = reading["quan"]
                protocol.attach_evidence(result, f"{reading['layer']} · 禄会同星权 · {quan['star']} {quan['source']}→{quan['target']}",
                                         rule_refs=[reading["source"]], condition=reading["subrule"],
                                         evidence_kind="source_reading", chain_stage="preconditions")
            for item in rec.get("day_in_month", []):
                protocol.attach_evidence(result, f"流日{item['day_stem']}化{item['hua']}{item['star']}入流月{item['monthly_role']}",
                                         rule_refs=[item["source"]], condition=item["subrule"],
                                         evidence_kind="month_projection", chain_stage="preconditions")
            for ref in rec["references"]:
                dependency = ref.get("dependency")
                if not dependency:
                    continue
                rule_id = "D12" if dependency["family"] == "month_day_funnel" else "D06"
                protocol.attach_evidence(
                    result, f"{rule_id} · {dependency['stage']} · {' / '.join(dependency['edge'])}",
                    rule_refs=[rule_id], condition="期间绑定与落宫一致",
                    support_level="corroborating", evidence_kind="temporal_dependency",
                    chain_stage="preconditions")
            if signals:
                protocol.set_status(result, "partial" if ev or not act["matched_edge_ids"] else "formed")
            else:
                protocol.set_status(result, "partial" if pos_proofs else "no_evidence")

    if run:
        status = store.status(run)
        qstart = date.fromisoformat(start or status["start"])
        qend = date.fromisoformat(end or status["end"])
        granularity = "daily" if slot == "日" else "hourly"
        query = store.topic_query(run, topic_id, qstart, qend, slot=slot, granularity=granularity,
                                  chart=chart, cfg=cfg, exact_slot=True)
        timing = result["timing"]
        timing["topic_activations"] = [hit for hit in query["timeline"] if slot in hit["slots"]]
        timing["activation_totals"] = query["pagination"]["total"]
        windows = store.topic_timing(run, topic_id, qstart, qend, slot=slot,
                                     required_jobs=ev["required_palaces"] if ev else (),
                                     chart=chart, cfg=cfg)
        timing["month_windows"] = windows["month_windows"]
        timing["coverage"] = windows["coverage"]
        timing["totals"] = windows["totals"]
        if ev:
            protocol.add_unresolved(result, "event_timing_unverified",
                                    "下列窗口对应宫位飞化结构。具体事项的时间须另核事件前提。")
        for hit in windows["day_windows"]:
            codes = list(dict.fromkeys(p["rule"] for p in hit["evidence"]))
            label = " / ".join(codes)
            ev_id = protocol.attach_evidence(result, f"{hit['date']} {hit['slot']} · {label}",
                                             rule_refs=codes, condition="指定期间和所问宫位",
                                             evidence_kind="timing_window")
            protocol.attach_window(result, start=hit["date"], end=hit["date"], slot=hit["slot"],
                                   note=label, evidence_id=ev_id, evidence=hit["evidence"])

    if not record and result["result_status"] == "unknown":
        # 仅有本命核，无当期事实
        protocol.set_status(result, "partial" if kernel.get("positive_proofs") else "unknown")

    if options:
        result["option_ranking"] = option_match.rank_options(options, result)

    return result
