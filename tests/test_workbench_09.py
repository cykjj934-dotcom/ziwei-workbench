"""0.9 缺陷回归：身份/角色分离、流派全量隔离、证明完整性、多路径、Horizon/API/CLI 集成。"""
from datetime import date, datetime

from ziwei_e.chart import chart_from_datetime
from ziwei_e.config import PipelineConfig
from ziwei_e.daily import Static
from ziwei_e.horizon import Horizon
from ziwei_e.topics import TOPICS, resolve_topic
from ziwei_e.topic_reason import TopicReasoner
from ziwei_e.topic_scan import scan_topics
from ziwei_e.kernel import KernelBuilder
from ziwei_e import temporal

BIRTH = datetime(2008, 12, 17, 14, 7)
START = date(2027, 1, 4)
END = date(2027, 1, 17)


def _chart():
    return chart_from_datetime(BIRTH, "男")


def _cfg(chart, family="compiled", policy="documented"):
    return PipelineConfig.from_chart(chart, rule_family=family, compatibility_policy=policy)


def _kernel(chart, cfg, topic):
    static = Static(chart, cfg)
    lens = resolve_topic(chart, topic)
    reasoning = TopicReasoner(static).reason(lens)
    return static, lens, reasoning, KernelBuilder(static).build(lens, reasoning)


# ---------- 缺陷 1：宫位身份 ≠ 语境角色 ----------

def test_palace_job_is_real_palace_name_not_role_label():
    chart = _chart()
    lens = resolve_topic(chart, "wealth")
    d = lens.to_dict()
    entries = [d["primary"], *d["use_palaces"], *d["paired_palaces"]]
    assert entries
    for entry in entries:
        branch, job = entry["branch"], entry["job"]
        assert job == chart.palaces[branch].name          # 实体宫职名
        assert job not in ("体宫", "用宫")                # 角色标签不得充当宫职名
        if "roles" in entry:
            assert isinstance(entry["roles"], list)        # 语境角色单列


def test_activation_palaces_are_job_names():
    chart = _chart()
    lens = resolve_topic(chart, "wealth")
    roles = temporal.topic_activation_palaces(lens)
    assert roles[:1] == ["财帛"]
    assert set(roles) == {"财帛", "田宅", "福德", "命宫"}
    assert "体宫" not in roles and "用宫" not in roles


# ---------- 缺陷 2：全量流派隔离 ----------

def test_xu_config_isolation_across_all_topics():
    chart = _chart()
    cfg = _cfg(chart, family="xu")
    assert not cfg.permits("liang")
    static = Static(chart, cfg)
    for topic in (t.topic_id for t in TOPICS):
        lens = resolve_topic(chart, topic)
        reasoning = TopicReasoner(static).reason(lens)
        kernel = KernelBuilder(static).build(lens, reasoning)
        # 节点、边、证明、组合逐项审计：不得出现 liang 归属的正向结构
        assert all(n.school != "liang" for n in kernel.nodes)
        assert not [e for e in kernel.edges if e.school == "liang"]
        assert not [e for e in kernel.edges if e.relation == "corroborates"]
        assert not [e for e in kernel.edges if e.relation == "combo"]
        for proof in kernel.positive:
            assert not any("梁若瑜" in src for src in proof.sources)
        # 梁氏前提未放行须在负向证明/未决中留痕，而非静默产出
        assert kernel.negative


def test_isolated_policy_blocks_cross_school():
    chart = _chart()
    cfg = _cfg(chart, family="compiled", policy="isolated")
    static = Static(chart, cfg)
    for topic in ("home", "wealth", "career"):
        kernel = KernelBuilder(static).build(
            resolve_topic(chart, topic), TopicReasoner(static).reason(resolve_topic(chart, topic)))
        for e in kernel.edges:
            assert cfg.permits(e.school)


# ---------- 缺陷 3：证明超边完整性 ----------

def test_every_edge_bound_to_real_nodes_and_premises():
    chart = _chart()
    cfg = _cfg(chart)
    for topic in (t.topic_id for t in TOPICS):
        _, _, _, kernel = _kernel(chart, cfg, topic)
        node_ids = {n.node_id for n in kernel.nodes}
        for edge in kernel.edges:
            assert edge.node_ids, f"{edge.edge_id} 空证据节点列表"
            assert all(nid in node_ids for nid in edge.node_ids)
            assert edge.origin_ids or edge.relation == "use_to_body"
        for proof in kernel.positive:
            assert proof.premises
            for premise in proof.premises:
                if "node_id" in premise:
                    assert premise["node_id"] in node_ids
            for cond in proof.why_not:
                assert {"condition", "satisfied", "detail"} <= set(cond)


def test_dangling_structures_go_to_unresolved_not_edges():
    chart = _chart()
    cfg = _cfg(chart)
    _, _, _, kernel = _kernel(chart, cfg, "marriage")
    edge_nodes = {nid for e in kernel.edges for nid in e.node_ids}
    for n in kernel.nodes:
        # 未被任何超边引用的孤立节点不得伪装成已证结构；计入未决/反证。
        assert n.node_id in edge_nodes or n.kind == "natal" or kernel.unresolved


# ---------- 缺陷 4：多路径推理 ----------

def test_default_traversal_has_no_silent_depth_budget():
    chart = _chart()
    cfg = _cfg(chart)
    static = Static(chart, cfg)
    for topic in ("wealth", "career", "home"):
        lens = resolve_topic(chart, topic)
        res = TopicReasoner(static).reason(lens)  # max_depth 默认 None
        for path in res.paths:
            assert path["termination_code"]
            assert not path.get("truncated") or path["termination_code"] != "caller_limit"


def test_explicit_budget_marks_truncated_paths():
    chart = _chart()
    cfg = _cfg(chart)
    static = Static(chart, cfg)
    lens = resolve_topic(chart, "wealth")
    res = TopicReasoner(static).reason(lens, max_depth=1)
    limited = [p for p in res.paths if p.get("truncated")]
    # 显式预算下若截断，必须带截断标记与 caller_limit，不得记为完整链。
    for p in limited:
        assert p["termination_code"] == "caller_limit"
    scanned = scan_topics(static, topic_ids=["wealth"], max_depth=1)
    for p in scanned[0]["reasoning"]["paths"]:
        if p.get("truncated"):
            assert p["termination_code"] == "caller_limit"


def test_lu_corroboration_groups_by_same_star():
    chart = _chart()
    cfg = _cfg(chart)
    _, _, _, kernel = _kernel(chart, cfg, "wealth")
    for edge in kernel.edges:
        if edge.relation != "corroborates":
            continue
        nodes = [n for n in kernel.nodes if n.node_id in edge.node_ids]
        lu = [n for n in nodes if n.payload.get("hua") == "祿"]
        if lu:
            stars = {n.payload["star"] for n in lu}
            assert len(stars) == 1  # 禄会同仅合同星子群
        assert len(edge.origin_ids) >= 2  # 独立来源 ≥2 才成立


# ---------- 缺陷 5：Horizon / API / CLI 集成 ----------

def _workbench_db(tmp_path, hourly=True):
    chart = _chart()
    cfg = _cfg(chart)
    store = Horizon(tmp_path / "h09.db")
    profile = store.save_profile("合成", {"date": "2008-12-17 14:07", "gender": "男"})
    run = store.prepare(profile, chart, cfg, START, END, hourly)
    assert store.compute(run, chart, cfg)["complete"]
    return store, chart, cfg, profile, run


def test_topic_record_activation_and_persistent_conditions(tmp_path):
    store, chart, cfg, _, run = _workbench_db(tmp_path)
    rec = store.topic_record(run, "wealth", START, "日")
    assert rec["activation"]["family"] in ("topic_activation", "inactive")
    lens = rec["lens"]
    domain_jobs = {lens["primary"]["job"],
                   *(p["job"] for p in lens["use_palaces"]),
                   *(p["job"] for p in lens["paired_palaces"])}
    for cond in rec["activation"]["persistent_conditions"]:
        assert cond["family"] == "persistent_condition"
        assert cond["job"] in domain_jobs
    # 本命核结构随激活记录一并暴露
    assert rec["natal_kernel"]["edges"] is not None


def test_topic_query_pagination_and_range_constraints(tmp_path):
    store, chart, cfg, _, run = _workbench_db(tmp_path)
    q = store.topic_query(run, "wealth", START, END, limit=3, offset=0)
    assert q["pagination"]["total"] >= 0
    assert len(q["timeline"]) <= 3
    if q["pagination"]["more"]:
        page2 = store.topic_query(run, "wealth", START, END, limit=3, offset=3)
        first = {h["date"] for h in q["timeline"]}
        second = {h["date"] for h in page2["timeline"]}
        assert first.isdisjoint(second)
    # 区间外约束：查询落在已计算区间之外应为空
    outside = store.topic_query(run, "wealth", date(1990, 1, 1), date(1990, 2, 1))
    assert outside["timeline"] == []
    assert outside["pagination"]["total"] == 0


def test_same_day_hourly_topic_query(tmp_path):
    store, chart, cfg, _, run = _workbench_db(tmp_path, hourly=True)
    q = store.topic_query(run, "career", START, START, granularity="hourly")
    for hit in q["timeline"]:
        assert hit["date"] == START.isoformat()
        assert hit["slots"]  # 时辰槽位精确锚定
    rec = store.topic_record(run, "career", START, "午")
    assert rec["activation"]


def test_workbench_api_topic_routes(tmp_path):
    from ziwei_e.api import Workbench
    wb = Workbench(tmp_path)
    settings = {"name": "合成", "date": "2008-12-17 14:07", "gender": "男"}
    pid = wb.handle("/workbench/save", settings)["id"]
    st = wb.handle("/workbench/compute", {"profile": pid, "start": START.isoformat(),
                                          "end": END.isoformat(), "hourly": True})
    import time
    for _ in range(60):
        status = wb.handle("/workbench/status", {"run": st["id"]})
        if status["complete"]:
            break
        time.sleep(0.2)
    topics = wb.handle("/workbench/topics", {})
    assert len(topics["topics"]) == len(TOPICS)
    natal = wb.handle("/workbench/topic", {"run": st["id"], "topic": "wealth"})
    assert natal["lens"]["use_palaces"][0]["job"]
    assert natal["topic_id"] == "wealth" and natal["label"]
    natal_profile = wb.handle("/workbench/topic", {"profile": pid, "topic": "wealth"})
    assert natal_profile["label"] == natal["label"]
    assert natal_profile["lens"]["use_palaces"][0]["job"]
    rec = wb.handle("/workbench/topic", {"run": st["id"], "topic": "wealth",
                                        "date": START.isoformat(), "slot": "日"})
    assert "activation" in rec["result"]
    q = wb.handle("/workbench/topic_query", {"run": st["id"], "topic": "wealth",
                                              "limit": 5, "offset": 0})
    assert "pagination" in q and "timeline" in q


def test_cli_exposes_topic_commands():
    from ziwei_e.cli import build_parser
    parser = build_parser()
    actions = {a for a in parser._subparsers._group_actions[0].choices}
    assert {"topics", "topic"} <= actions


def test_persistence_reopen_restores_topic_natal(tmp_path):
    store, chart, cfg, _, run = _workbench_db(tmp_path)
    natal = store.topic_natal(run, "health", chart=chart, cfg=cfg)
    # 重开数据库（引擎缓存丢失，走 chart/cfg 重建本命不变量）
    reopened = Horizon(tmp_path / "h09.db")
    again = reopened.topic_natal(run, "health", chart=chart, cfg=cfg)
    assert natal["lens"] == again["lens"]
    rec = reopened.topic_record(run, "health", START, "日", chart=chart, cfg=cfg)
    assert rec["activation"]
