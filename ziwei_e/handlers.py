"""注册中心工具的本地 handler 包装层。

注册中心（registry.py）只声明工具元数据；本模块把每个工具名绑定到一段调用本地
内核/案例库/报告层的真实处理逻辑。规则：

- 实质判断只来自既有 Horizon / TopicEngine / Pipeline 与本地案例、规则表；
- 索引命中不等于应期定论，返回结构中保留该说明；
- 证据不足或资料缺失时返回空列表/unknown/stub 标记，不自由补象义；
- 不在本层联网检索，也不调用外部大模型。
"""
from __future__ import annotations

from datetime import date, datetime

from . import ontology, registry, report, orchestrator, case_library, topics, llm_policy
from .pipeline import Pipeline


# ---------------------------------------------------------------- 上下文

def _load_context(wb, payload: dict) -> dict:
    """解析 profile/run，重建命盘与配置。"""
    prow = wb.store.analysis_profile(payload.get("run"), payload.get("profile"))
    settings = wb.store.profile(prow)
    from .api import _chart, _cfg_from  # 惰性导入避免模块循环
    chart = _chart(settings)
    cfg = _cfg_from(settings, chart)
    return {"profile": prow, "run": payload.get("run"), "settings": settings,
            "chart": chart, "cfg": cfg}


def _identity(ctx: dict) -> str:
    return ctx["run"] or ctx["profile"]


def _range(wb, ctx: dict, payload: dict) -> tuple[date, date]:
    status = wb.store.status(_identity(ctx))
    start = date.fromisoformat(payload["start"]) if payload.get("start") else date.fromisoformat(status["start"])
    end = date.fromisoformat(payload["end"]) if payload.get("end") else date.fromisoformat(status["end"])
    return start, end


# ---------------------------------------------------------------- 工具实现

def _list_capabilities(_wb, _ctx, _payload):
    return {"tools": registry.list_capabilities()}


def _describe_tool(_wb, _ctx, payload):
    return registry.describe_tool(payload["tool"])


def _list_topics(_wb, _ctx, _payload):
    return {"tree": ontology.list_topic_tree(), "topics": topics.list_topics()}


def _describe_event(_wb, _ctx, payload):
    return ontology.describe_event(payload["event_id"])


def _get_chart(wb, ctx, payload):
    engine = Pipeline(ctx["chart"], ctx["cfg"])
    return {"chart": engine.chart.to_dict(), "layer": payload.get("layer", "natal")}


def _get_palace(_wb, ctx, payload):
    name = payload["palace"]
    palace = ctx["chart"].palace_by_name(name)
    return {"palace": palace.to_dict()}


def _get_transformations(_wb, ctx, payload):
    engine = Pipeline(ctx["chart"], ctx["cfg"])
    return {"graph": engine.fg.export_graph(), "depth": payload.get("depth")}


def _run_event_analysis(wb, ctx, payload):
    policy = llm_policy.from_settings(payload)
    return orchestrator.analyze(
        wb.store, chart=ctx["chart"], cfg=ctx["cfg"], topic_id=payload["topic"],
        event_type=payload.get("event_type"), run=ctx["run"], profile=ctx["profile"],
        date_str=payload.get("date"), slot=payload.get("slot", "日"),
        start=payload.get("start"), end=payload.get("end"),
        query_id=payload.get("query_id"), question=payload.get("question"),
        options=payload.get("options"),
        llm_policy=policy)


def _search_events(wb, ctx, payload):
    start, end = _range(wb, ctx, payload)
    res = wb.store.topic_query(
        _identity(ctx), payload["topic"], start, end,
        anchor=payload.get("anchor"), slot=payload.get("slot", "日"),
        granularity=payload.get("granularity", "daily"),
        limit=int(payload.get("limit", 50)), chart=ctx["chart"], cfg=ctx["cfg"])
    res["note"] = "索引层宫位命中，不等同于完整时序推断或应期定论。"
    return res


def _trace_backward(wb, ctx, payload):
    if not ctx["run"]:
        raise ValueError("追溯前因需要已计算区间 run")
    d = date.fromisoformat(payload["date"])
    slot = payload.get("slot", "日")
    record = wb.store.topic_record(ctx["run"], payload["topic"], d, slot,
                                   chart=ctx["chart"], cfg=ctx["cfg"])
    rec = record
    if "activation" not in rec:
        return {"topic": payload["topic"], "date": payload["date"], "slot": slot,
                "preconditions": [], "status": "no_record"}
    refs = rec["references"]
    preconditions = [
        {"relation": ref.get("relation") or ref.get("kind", ""),
         "value": ref.get("value", ""), "dependency": ref.get("dependency")}
        for ref in refs]
    return {"topic": payload["topic"], "date": payload["date"], "slot": slot,
            "preconditions": preconditions,
            "signals": rec.get("activation", {}).get("signals", [])}


def _trace_forward(wb, ctx, payload):
    start = date.fromisoformat(payload["date"]) if payload.get("date") else None
    _, end = _range(wb, ctx, payload)
    if start is None:
        start = date.fromisoformat(wb.store.status(_identity(ctx))["start"])
    res = wb.store.topic_query(
        _identity(ctx), payload["topic"], start, end,
        slot=payload.get("slot", "日"), granularity=payload.get("granularity", "daily"),
        limit=int(payload.get("limit", 50)), chart=ctx["chart"], cfg=ctx["cfg"])
    res["note"] = "后续窗口为索引命中，不构成走向断言。"
    return res


def _resolve_timing(wb, ctx, payload):
    start, end = _range(wb, ctx, payload)
    res = wb.store.topic_query(
        _identity(ctx), payload["topic"], start, end,
        slot=payload.get("slot", "日"), granularity=payload.get("granularity", "daily"),
        limit=int(payload.get("limit", 100)), chart=ctx["chart"], cfg=ctx["cfg"])
    event = ontology.describe_event(payload["event_type"], topic_id=payload["topic"]) if payload.get("event_type") else None
    res["supported_precision"] = event["supported_precision"] if event else None
    if payload["topic"] == "health" or (event and event["status"] == "blocked"):
        return {"timeline": [], "month_windows": [], "day_windows": [], "supported_precision": ["natal"],
                "note": "本请求只提供宫位四化的结构查阅。"}
    res.update(wb.store.topic_timing(_identity(ctx), payload["topic"], start, end,
                                    slot=payload.get("slot", "日"),
                                    required_jobs=event["required_palaces"] if event else (),
                                    chart=ctx["chart"], cfg=ctx["cfg"]))
    res["note"] = "宫位命中、月段证据与日槽证据分别记录。"
    return res


_MAJOR_STARS = {"紫微", "天机", "太阳", "武曲", "天同", "廉贞", "天府", "太阴",
                "贪狼", "巨门", "天相", "天梁", "七杀", "破军"}


def _star_trait_map() -> dict[str, str]:
    """从本地规则表 04_星曜本义.md 解析主星核心义；解析不到则返回空表，不补象义。"""
    for path in case_library._kb_files():
        if path.name != "04_星曜本义.md":
            continue
        traits: dict[str, str] = {}
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not line.startswith("|"):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 4 and cells[0] in _MAJOR_STARS:
                traits[cells[0]] = cells[2]
        return traits
    return {}


def _profile_symbols(palace, role: str, traits: dict[str, str]) -> list[dict]:
    out: list[dict] = []
    if palace is None:
        return out
    for star in palace.stars:
        if star.kind != "major":
            continue
        trait = traits.get(star.name)
        out.append({
            "star": star.name, "palace": palace.name, "role": role,
            "trait": trait, "mutagen": star.mutagen or None,
            "rule_ref": "KB/04_星曜本义.md" if trait else None,
            "note": "星性本义索引；四化质变与落宫配宫未在本条展开",
        })
    return out


def _analyze_profile(_wb, ctx, _payload):
    chart = ctx["chart"]
    traits = _star_trait_map()
    ming = next((p for p in chart.palaces.values() if p.name == "命宫"), None)
    body = next((p for p in chart.palaces.values() if p.is_body), None)
    personality = _profile_symbols(ming, "命宫", traits)
    background = _profile_symbols(body, "身宫", traits)
    status = "partial" if personality or background else "no_evidence"
    return {"status": status,
            "appearance_symbols": [], "personality_symbols": personality,
            "background_symbols": background, "meeting_context_symbols": [],
            "rule_sources": ["KB/04_星曜本义.md"] if personality or background else [],
            "note": "外貌/性格/背景为传统星曜取象，非客观识别；未来人物身份不作推断；星受四化或落宫后须按质变重解。"}


def _compare_periods(wb, ctx, payload):
    kind = payload.get("kind", "month")
    day = date.fromisoformat(payload["day"])
    primary = wb.store.period_report(_identity(ctx), kind, day)
    out = {"kind": kind, "primary": primary}
    if payload.get("day2"):
        out["secondary"] = wb.store.period_report(
            _identity(ctx), kind, date.fromisoformat(payload["day2"]))
    out["note"] = "对照仅比较已缓存区间内的结构命中与依赖，不输出吉凶评分。"
    return out


def _get_evidence(wb, ctx, payload):
    identity = _identity(ctx)
    natal = wb.store.topic_natal(identity, payload["topic"], chart=ctx["chart"], cfg=ctx["cfg"])
    kernel = natal.get("natal_kernel") or natal.get("kernel") or {}
    out = {"topic": payload["topic"],
           "positive_proofs": kernel.get("positive_proofs", []),
           "activation_signals": []}
    if payload.get("date") and ctx["run"]:
        rec = wb.store.topic_record(
            ctx["run"], payload["topic"], date.fromisoformat(payload["date"]),
            payload.get("slot", "日"), chart=ctx["chart"], cfg=ctx["cfg"])
        if "activation" in rec:
            out["activation_signals"] = rec["activation"].get("signals", [])
    return out


def _get_counterevidence(wb, ctx, payload):
    identity = _identity(ctx)
    natal = wb.store.topic_natal(identity, payload["topic"], chart=ctx["chart"], cfg=ctx["cfg"])
    kernel = natal.get("natal_kernel") or natal.get("kernel") or {}
    return {"topic": payload["topic"],
            "negative_proofs": kernel.get("negative_proofs", []),
            "counterevidence": kernel.get("counterevidence", []),
            "unresolved": kernel.get("unresolved", []),
            "school_audit": kernel.get("school_audit", [])}


def _search_cases(_wb, _ctx, payload):
    return {"cases": case_library.search_cases(
        topic=payload.get("topic"), event_id=payload.get("event_id"),
        keyword=payload.get("keyword"), include_reference=bool(payload.get("include_reference")),
        limit=int(payload.get("limit", 20)))}


def _search_doctrine(_wb, _ctx, payload):
    return {"entries": case_library.search_doctrine(
        payload.get("query", ""), limit=int(payload.get("limit", 20)))}


def _get_rule_coverage(_wb, _ctx, _payload):
    return {"cases": case_library.case_count(), "doctrine": case_library.doctrine_index()}


def _render_chart(wb, ctx, _payload):
    return _get_chart(wb, ctx, {})


def _render_graph(_wb, ctx, payload):
    engine = Pipeline(ctx["chart"], ctx["cfg"])
    graph = engine.fg.export_graph()
    if payload.get("topic"):
        graph["topic"] = payload["topic"]
    return {"graph": graph}


def _render_timeline(wb, ctx, payload):
    if ctx["run"]:
        base = {"months": wb.store.timeline(ctx["run"])}
    else:
        base = {"months": []}
    if payload.get("topic"):
        start, end = _range(wb, ctx, payload)
        base["topic_timeline"] = wb.store.topic_query(
            _identity(ctx), payload["topic"], start, end,
            slot=payload.get("slot", "日"), limit=int(payload.get("limit", 50)),
            chart=ctx["chart"], cfg=ctx["cfg"])
    return base


def _export_report(_wb, _ctx, payload):
    return {"report": report.render_markdown(payload["result"])}


def _verify_result(_wb, _ctx, payload):
    return report.verify_result(payload["result"])


HANDLERS: dict[str, callable] = {
    "list_capabilities": _list_capabilities,
    "describe_tool": _describe_tool,
    "list_topics": _list_topics,
    "describe_event": _describe_event,
    "get_chart": _get_chart,
    "get_palace": _get_palace,
    "get_transformations": _get_transformations,
    "run_event_analysis": _run_event_analysis,
    "search_events": _search_events,
    "trace_backward": _trace_backward,
    "trace_forward": _trace_forward,
    "resolve_timing": _resolve_timing,
    "analyze_profile": _analyze_profile,
    "compare_periods": _compare_periods,
    "get_evidence": _get_evidence,
    "get_counterevidence": _get_counterevidence,
    "search_cases": _search_cases,
    "search_doctrine": _search_doctrine,
    "get_rule_coverage": _get_rule_coverage,
    "render_chart": _render_chart,
    "render_graph": _render_graph,
    "render_timeline": _render_timeline,
    "export_report": _export_report,
    "verify_result": _verify_result,
}


def call(wb, tool: str, payload: dict) -> dict:
    """按注册中心工具名分发到本地 handler。"""
    if tool not in HANDLERS:
        raise ValueError(f"未知工具：{tool!r}；可选 {sorted(HANDLERS)}")
    needs_context = registry.describe_tool(tool)["needs_run"] or tool in (
        "get_chart", "get_palace", "get_transformations", "render_chart", "render_graph",
        "render_timeline")
    ctx = _load_context(wb, payload) if needs_context else None
    return HANDLERS[tool](wb, ctx, payload)
