"""架构层回归：事件本体、统一协议、工具注册中心、编排器、报告与校验。"""
from datetime import date, datetime

from ziwei_e.chart import chart_from_datetime
from ziwei_e.config import PipelineConfig
from ziwei_e.horizon import Horizon
from ziwei_e import ontology, protocol, registry, report, orchestrator, handlers, recognition

BIRTH = datetime(2008, 12, 17, 14, 7)
START = date(2027, 1, 4)
END = date(2027, 1, 17)


def _chart():
    return chart_from_datetime(BIRTH, "男")


def _cfg(chart):
    return PipelineConfig.from_chart(chart, rule_family="compiled", compatibility_policy="documented")


def _db(tmp_path, hourly=True):
    chart = _chart()
    cfg = _cfg(chart)
    store = Horizon(tmp_path / "arch.db")
    profile = store.save_profile("合成", {"date": "2008-12-17 14:07", "gender": "男"})
    run = store.prepare(profile, chart, cfg, START, END, hourly)
    assert store.compute(run, chart, cfg)["complete"]
    return store, chart, cfg, profile, run


# ---------- 事件本体 ----------

def test_ontology_integrity():
    events = ontology.list_events()
    assert events
    ids = {e["event_id"] for e in events}
    assert "relationship_establishment" in ids
    for e in events:
        assert e["topic_id"] in {t["topic_id"] for t in ontology.list_topic_tree()}
        assert e["primary_palaces"] and e["required_palaces"]
        assert e["status"] in ("implemented", "partial", "blocked", "unknown")
        assert all(p in ontology.PRECISION for p in e["supported_precision"])
        if e["status"] != "blocked":
            assert e["rule_refs"], e["event_id"]
    # 主题树与事件列表一致
    tree = {t["topic_id"]: [x["event_id"] for x in t["events"]] for t in ontology.list_topic_tree()}
    for e in events:
        assert e["event_id"] in tree[e["topic_id"]]


def test_ontology_kb_refs_resolve():
    from ziwei_e import case_library
    kb = {d["rule_ref"].replace("KB/", "") for d in case_library.doctrine_index()}
    kb_text = "\n".join(p.read_text(encoding="utf-8", errors="ignore")
                        for p in case_library._kb_files())
    for e in ontology.list_events():
        refs = e["rule_refs"]
        assert refs and all(isinstance(r, str) and len(r) >= 3 for r in refs), e["event_id"]
        for ref in refs:
            # 编号必须是完整引用（KB/… 或 RC-…），不得出现逐字符拆分的脏编号。
            assert ref.startswith(("KB/", "RC-")), (e["event_id"], ref)
            if ref.startswith("KB/"):
                assert ref.split()[0].replace("KB/", "") in kb, (e["event_id"], ref)
            elif ref.startswith("RC-"):
                assert ref in kb_text, (e["event_id"], ref)


def test_describe_unknown_event_raises():
    try:
        ontology.describe_event("nope")
        assert False, "应抛 ValueError"
    except ValueError:
        pass


# ---------- 统一协议 ----------

def test_protocol_empty_result_is_null():
    r = protocol.new_result("Q1", "wealth", "income")
    assert r["result_status"] == "unknown"
    assert r["timing"]["year"] is None
    assert r["person_profile"]["appearance_symbols"] == []
    assert r["event_chain"]["outcome"] == []
    assert r["calculation_metadata"]["llm_used_for_reasoning"] is False


def test_protocol_evidence_and_violations():
    r = protocol.new_result("Q2", "marriage", "relationship_establishment")
    ev = protocol.attach_evidence(r, "夫妻宫权忌", rule_refs=["KB/感情婚姻.md"],
                                 chain_stage="initial_stage")
    assert r["event_chain"]["initial_stage"] == [ev]
    assert protocol.consistency_violations(r) == []
    # 挂一个不存在的证据编号必须被校验抓到
    r["event_chain"]["origin"].append("E-missing")
    assert any("不存在的证据" in v for v in protocol.consistency_violations(r))


# ---------- 工具注册中心 ----------

def test_registry_lists_all_tools():
    caps = registry.list_capabilities()
    names = [t["name"] for t in caps]
    assert "run_event_analysis" in names and "verify_result" in names
    assert len(names) == len(set(names))
    for t in caps:
        assert t["summary"] and t["returns"] and t["precision"]
        assert t["status"] in ("implemented", "partial", "stub")
    desc = registry.describe_tool("trace_backward")
    assert desc["needs_run"] is True


def test_registry_unknown_tool_raises():
    try:
        registry.describe_tool("no_such_tool")
        assert False
    except ValueError:
        pass


def test_registry_handlers_all_wired():
    names = {t["name"] for t in registry.list_capabilities()}
    assert names == set(handlers.HANDLERS)


def test_handler_dispatch_wired_to_kernel(tmp_path):
    from types import SimpleNamespace
    store, chart, cfg, profile, run = _db(tmp_path)
    wb = SimpleNamespace(store=store)
    base = {"profile": profile, "run": run}

    caps = handlers.call(wb, "list_capabilities", {})
    assert len(caps["tools"]) == 24
    desc = handlers.call(wb, "describe_tool", {"tool": "trace_backward"})
    assert desc["status"] == "implemented"

    events = handlers.call(wb, "search_events", {**base, "topic": "wealth",
                                                  "start": START.isoformat(), "end": END.isoformat()})
    assert "timeline" in events
    fwd = handlers.call(wb, "trace_forward", {**base, "topic": "wealth", "date": START.isoformat()})
    assert "timeline" in fwd
    timing = handlers.call(wb, "resolve_timing", {**base, "topic": "wealth"})
    assert "supported_precision" in timing
    back = handlers.call(wb, "trace_backward", {**base, "topic": "wealth", "date": START.isoformat()})
    assert "preconditions" in back
    cmp_period = handlers.call(wb, "compare_periods", {**base, "kind": "month", "day": START.isoformat()})
    assert "primary" in cmp_period
    palace = handlers.call(wb, "get_palace", {**base, "palace": "财帛"})
    assert palace["palace"]["name"] == "财帛"
    prof = handlers.call(wb, "analyze_profile", base)
    assert prof["status"] == "partial"
    assert prof["appearance_symbols"] == [] and prof["meeting_context_symbols"] == []
    assert prof["personality_symbols"] and all(
        s["rule_ref"] == "KB/04_星曜本义.md" and s["trait"] for s in prof["personality_symbols"])
    evidence = handlers.call(wb, "get_evidence", {**base, "topic": "wealth"})
    assert "positive_proofs" in evidence

    try:
        handlers.call(wb, "no_such_tool", base)
        assert False, "未知工具应抛 ValueError"
    except ValueError:
        pass


# ---------- 编排器 ----------

def test_orchestrator_natal_partial(tmp_path):
    store, chart, cfg, profile, _ = _db(tmp_path)
    res = orchestrator.analyze(store, chart=chart, cfg=cfg, topic_id="wealth", profile=profile)
    assert res["topic"] == "wealth"
    assert res["calculation_metadata"]["llm_used_for_reasoning"] is False
    assert res["natal_kernel"] if "natal_kernel" in res else True
    outcome = res["outcome"]
    assert outcome["lean"] in protocol.OUTCOME_LEANS
    assert outcome["positive_count"] <= len(res["supporting_evidence"])
    assert outcome["counter_count"] <= len(res["counterevidence"])
    assert outcome["note"]
    assert report.verify_result(res)["ok"]


def test_orchestrator_alternatives_have_clean_labels(tmp_path):
    store, chart, cfg, profile, _ = _db(tmp_path)
    res = orchestrator.analyze(store, chart=chart, cfg=cfg, topic_id="wealth", profile=profile)
    alts = res["alternative_interpretations"]
    assert alts
    for a in alts:
        assert a["school"] and a["label"]
        assert not str(a["label"]).startswith("{")


def test_orchestrator_record_with_window(tmp_path):
    store, chart, cfg, _, run = _db(tmp_path)
    res = orchestrator.analyze(store, chart=chart, cfg=cfg, topic_id="wealth",
                               run=run, date_str=START.isoformat(), slot="日",
                               start=START.isoformat(), end=END.isoformat())
    assert res["event_type"] is None
    assert res["timing"]["candidate_windows"]  # 前向窗口
    assert res["supporting_evidence"] or res["result_status"] in ("no_evidence", "partial")
    assert report.verify_result(res)["ok"]
    md = report.render_markdown(res)
    assert "断事报告" in md and "边界" in md


def test_orchestrator_blocked_event_short_circuit(tmp_path):
    store, chart, cfg, profile, _ = _db(tmp_path)
    res = orchestrator.analyze(store, chart=chart, cfg=cfg, topic_id="career",
                               event_type="major_direction", profile=profile)
    assert res["result_status"] == "blocked"
    assert res["supporting_evidence"] == []


def test_option_ranking_categorizes_and_sorts(tmp_path):
    store, chart, cfg, profile, _ = _db(tmp_path)
    options = [
        {"letter": "A", "text": "賣樓而得財純利63萬"},
        {"letter": "B", "text": "被騙破財而分手"},
        {"letter": "C", "text": "此年病危壽元有礙"},
    ]
    res = orchestrator.analyze(store, chart=chart, cfg=cfg, topic_id="wealth",
                               profile=profile, options=options)
    rank = res["option_ranking"]
    by = {r["letter"]: r for r in rank["ranking"]}
    assert by["A"]["category_events"] and by["A"]["polarity"] == "positive"
    assert by["B"]["category_events"] and by["B"]["polarity"] == "negative"
    assert by["C"]["health_tag"] is True
    assert "longevity_risk" in by["C"]["category_events"]
    assert by["C"]["polarity"] == "negative"
    md = report.render_markdown(res)
    assert "选项排序" in md and "传统取象" in md


def test_health_longevity_events_are_partial(tmp_path):
    store, chart, cfg, profile, _ = _db(tmp_path)
    health_ids = {e["event_id"] for e in ontology.list_events("health")}
    for eid in ("body_mind_state", "symptom_tendency", "longevity_risk", "injury_accident"):
        assert eid in health_ids
        assert ontology.EVENT_BY_ID[eid].status == "partial"
    res = orchestrator.analyze(store, chart=chart, cfg=cfg, topic_id="health",
                               event_type="longevity_risk", profile=profile)
    assert res["result_status"] in ("partial", "unknown")
    assert report.verify_result(res)["ok"]
    assert recognition.resolve_event("health", "今年身体多病，注意外伤")["event_id"] == "symptom_tendency"
    assert recognition.resolve_event("health", "问寿元劫数")["event_id"] == "longevity_risk"


# ---------- API 接线 ----------

def test_case_library_offline_search():
    import json
    from ziwei_e import case_library
    stats = case_library.case_count()
    assert stats["total"] > 0
    hits = case_library.search_cases(topic="marriage")
    assert hits and all(h["topic_id"] == "marriage" for h in hits)
    assert all(h["boundary"] != "excluded" for h in hits)
    # excluded.jsonl 条目不得漏进检索库
    excl_path = case_library.BENCHMARK_DIR / "excluded.jsonl"
    if excl_path.exists():
        excl_ids = {json.loads(line).get("question_id") or json.loads(line).get("case_id")
                    for line in excl_path.read_text().splitlines() if line.strip()}
        loaded_ids = {r.get("question_id") or r.get("case_id") for r in case_library._load_cases()}
        assert not (excl_ids & loaded_ids)
    # output 案例必须带可引用出处
    out = [h for h in case_library.search_cases(include_reference=True) if h["boundary"] == "output"]
    assert out and all(h.get("source") or h.get("source_url") or h.get("provenance") for h in out)
    # 参考类默认不返回
    ref = case_library.search_cases(include_reference=False)
    assert all(h["boundary"] != "reference_only" for h in ref)
    ref2 = case_library.search_cases(include_reference=True)
    assert any(h["boundary"] == "reference_only" for h in ref2)
    # 事件过滤
    est = case_library.search_cases(topic="marriage", event_id="relationship_establishment")
    assert all(h["event_id"] == "relationship_establishment" for h in est)


def test_doctrine_search_local_only():
    from ziwei_e import case_library
    entries = case_library.search_doctrine("夫妻宫")
    assert entries
    assert all(e["rule_ref"].startswith("KB/") for e in entries)
    assert all(e["heading"] and e["snippet"] for e in entries)
    assert case_library.search_doctrine("") == []


def test_api_search_routes(tmp_path):
    from ziwei_e.api import Workbench
    wb = Workbench(tmp_path)
    cases = wb.handle("/workbench/search_cases", {"topic": "wealth", "limit": 5})
    assert len(cases["cases"]) <= 5
    docs = wb.handle("/workbench/search_doctrine", {"query": "财帛", "limit": 5})
    assert docs["entries"]
    cov = wb.handle("/workbench/rule_coverage", {})
    assert cov["cases"]["total"] > 0 and cov["doctrine"]


def test_llm_policy_modes():
    from ziwei_e import llm_policy
    p = llm_policy.default_policy()
    assert p.mode == "algorithm_only" and not p.allow_external_calls
    c = llm_policy.from_settings({"llm_mode": "algorithm_controlled", "llm_provider": "local"})
    assert c.allow_external_calls and c.polish_only and not c.allow_new_facts
    h = llm_policy.from_settings({"llm_mode": "hybrid"})
    assert h.mode == "algorithm_only"  # 预留回落
    try:
        llm_policy.from_settings({"llm_mode": "nope"})
        assert False
    except ValueError:
        pass


def test_orchestrator_stamps_llm_metadata(tmp_path):
    store, chart, cfg, profile, _ = _db(tmp_path)
    from ziwei_e.llm_policy import from_settings
    res = orchestrator.analyze(
        store, chart=chart, cfg=cfg, topic_id="wealth", profile=profile,
        llm_policy=from_settings({"llm_mode": "algorithm_controlled"}))
    meta = res["calculation_metadata"]
    assert meta["llm_mode"] == "algorithm_controlled"
    assert meta["llm_used_for_reasoning"] is False


def test_benchmark_report_concordance():
    import json
    from pathlib import Path
    report = Path(__file__).resolve().parents[1] / "docs" / "benchmark-cases.json"
    if not report.exists():
        return  # 未生成基准报告时跳过
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["stats"]["computable"] > 200
    assert data["concordance"]["soul_star"] >= 0.99
    assert data["concordance"]["body_star"] >= 0.99
    assert data["concordance"]["five_elements_ju"] >= 0.99
    by_id = {c["question_id"]: c for c in data["cases"]}
    for qid in ("mlb_ftb_0151", "mlb_ftb_0152", "mlb_ftb_0153", "mlb_ftb_0154"):
        c = by_id[qid]
        assert c["soul_match"] and c["body_match"] and c["ju_match"]


def test_recognition_resolves_events():
    from ziwei_e import recognition
    r = recognition.resolve_event("marriage", "命主何年結婚？")
    assert r["event_id"] == "relationship_establishment" and r["matched_by"] == "keyword"
    r2 = recognition.resolve_event("wealth", "命主何年結婚？")
    assert r2["event_id"] is None  # 跨主题不硬配
    r3 = recognition.resolve_event("career", "想换工作", hint="career_change")
    assert r3["event_id"] == "career_change"
    r4 = recognition.resolve_event("career", "結婚", hint="relationship_establishment")
    assert r4["event_id"] is None
    r5 = recognition.resolve_event("wealth", "")
    assert r5["event_id"] is None
    # 扩充同义词归类（限定主题内）
    assert recognition.resolve_event("travel", "留学")["event_id"] == "study_abroad"
    assert recognition.resolve_event("wealth", "财务波动")["event_id"] == "finance_change"
    assert recognition.resolve_event("health", "情绪压力")["event_id"] == "body_mind_state"
    assert recognition.resolve_event("friends", "合作伙伴")["event_id"] == "partner_relation"
    assert recognition.resolve_event("home", "家产")["event_id"] == "family_asset"
    assert recognition.resolve_event("career", "转学")["event_id"] == "study_environment"
    assert recognition.resolve_event("spirit", "享福")["event_id"] == "lifestyle"
    #  blocked 事件可被识别，由编排器短路
    assert recognition.resolve_event("travel", "留学")["status"] == "blocked"


def test_recognition_keywords_valid_and_uncrossed():
    from ziwei_e import ontology, recognition
    topic_of = {e["event_id"]: e["topic_id"] for e in ontology.list_events()}
    assert not [k for k in recognition.EVENT_KEYWORDS if k not in topic_of]
    # 同一关键词不得在同一主题内归属两个事件（跨主题复用允许，识别时按主题过滤）。
    by_topic_kw: dict[tuple[str, str], set[str]] = {}
    for eid, kws in recognition.EVENT_KEYWORDS.items():
        for kw in kws:
            by_topic_kw.setdefault((topic_of[eid], kw), set()).add(eid)
    assert all(len(v) == 1 for v in by_topic_kw.values())


def test_orchestrator_recognizes_from_question(tmp_path):
    store, chart, cfg, profile, _ = _db(tmp_path)
    res = orchestrator.analyze(store, chart=chart, cfg=cfg, topic_id="marriage",
                                profile=profile, question="命主何年結婚？")
    assert res["event_type"] == "relationship_establishment"


def test_api_llm_policy_route(tmp_path):
    from ziwei_e.api import Workbench
    wb = Workbench(tmp_path)
    pol = wb.handle("/workbench/llm_policy", {"llm_mode": "algorithm_only"})
    assert pol["mode"] == "algorithm_only"
    pol2 = wb.handle("/workbench/llm_policy", {"llm_mode": "hybrid"})
    assert pol2["mode"] == "algorithm_only"


def test_api_evidence_routes(tmp_path):
    from ziwei_e.api import Workbench
    import time
    wb = Workbench(tmp_path)
    pid = wb.handle("/workbench/save", {"name": "合成", "date": "2008-12-17 14:07",
                                         "gender": "男"})["id"]
    st = wb.handle("/workbench/compute", {"profile": pid, "start": START.isoformat(),
                                          "end": END.isoformat(), "hourly": True})
    for _ in range(60):
        if wb.handle("/workbench/status", {"run": st["id"]})["complete"]:
            break
        time.sleep(0.2)
    ev = wb.handle("/workbench/evidence", {"run": st["id"], "topic": "wealth",
                                           "date": START.isoformat(), "slot": "日"})
    assert "positive_proofs" in ev and "activation_signals" in ev
    ce = wb.handle("/workbench/counterevidence", {"run": st["id"], "topic": "wealth"})
    assert "negative_proofs" in ce and "unresolved" in ce


def test_api_ontology_capabilities_and_analysis(tmp_path):
    from ziwei_e.api import Workbench
    import time
    wb = Workbench(tmp_path)
    pid = wb.handle("/workbench/save", {"name": "合成", "date": "2008-12-17 14:07",
                                         "gender": "男"})["id"]
    st = wb.handle("/workbench/compute", {"profile": pid, "start": START.isoformat(),
                                          "end": END.isoformat(), "hourly": True})
    for _ in range(60):
        status = wb.handle("/workbench/status", {"run": st["id"]})
        if status["complete"]:
            break
        time.sleep(0.2)

    ont = wb.handle("/workbench/ontology", {})
    assert ont["tree"] and ont["events"]
    caps = wb.handle("/workbench/capabilities", {})
    assert any(t["name"] == "run_event_analysis" for t in caps["tools"])
    desc = wb.handle("/workbench/describe_tool", {"tool": "search_events"})
    assert desc["name"] == "search_events"

    res = wb.handle("/workbench/analysis", {"run": st["id"], "topic": "wealth",
                                            "date": START.isoformat(), "slot": "日"})
    assert res["query_id"] and res["result_status"] in ("formed", "partial", "no_evidence")
    verified = wb.handle("/workbench/verify", {"result": res})
    assert verified["ok"]
    rep = wb.handle("/workbench/report", {"result": res})
    assert "断事报告" in rep["report"]
