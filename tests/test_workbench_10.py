from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest

from ziwei_e import constants as C
from ziwei_e.advanced import lu_linked_quan, natal_lu_in_life
from ziwei_e.api import Workbench, _chart, _cfg_from
from ziwei_e.config import PipelineConfig
from ziwei_e.feixing import Hop
from ziwei_e.horizon import SLOTS
from ziwei_e.option_match import rank_options
from ziwei_e.protocol import new_result
from ziwei_e.pipeline import Pipeline

START = date(2027, 1, 1)


@pytest.fixture
def workbench(tmp_path):
    wb = Workbench(tmp_path)
    setting = {"name": "合成", "date": "2000-06-15 12:00", "gender": "女"}
    profile = wb.handle("/workbench/save", setting)["id"]
    chart = _chart(setting)
    cfg = _cfg_from(setting, chart)
    run = wb.store.prepare(profile, chart, cfg, START, START + timedelta(days=5), True)
    wb.store.compute(run, chart, cfg)
    return wb, profile, run


def test_actual_hourly_analysis_uses_canonical_record(workbench):
    wb, profile, run = workbench
    req = {"profile": profile, "run": run, "date": str(START), "slot": "酉", "topic": "wealth"}
    topic = wb.handle("/workbench/topic", req)["result"]
    assert topic["date"] == str(START) and topic["slot"] == "酉"
    active = topic["activation"]["signals"]
    assert active
    assert wb.handle("/workbench/evidence", req)["activation_signals"] == active
    trace = wb.handle("/workbench/tool", {**req, "tool": "trace_backward"})
    assert trace["signals"] == active

    analysis = wb.handle("/workbench/analysis", {**req, "event_type": "income", "query_id": "F1"})
    assert analysis["result_status"] == "partial"
    hits = [e for e in analysis["supporting_evidence"] if e["evidence_kind"] == "activation_signal"]
    assert len(hits) == len(active)
    assert not any(r["condition"] == "missing_record" for r in analysis["unresolved_conditions"])
    assert wb.handle("/workbench/verify", {"result": analysis})["ok"]
    assert wb.handle("/workbench/analysis", {**req, "event_type": "income", "query_id": "F1"}) == analysis


def test_topic_and_run_identity_checked(workbench):
    wb, profile, run = workbench
    with pytest.raises(ValueError, match="不匹配"):
        wb.handle("/workbench/analysis", {"run": run, "topic": "wealth", "event_type": "enrollment"})
    alternative = wb.handle("/workbench/save", {"name":"合成 B", "date":"1990-01-01 12:00"})["id"]
    assert alternative != profile
    with pytest.raises(ValueError, match="不匹配"):
        wb.handle("/workbench/analysis", {"run": run, "profile": alternative, "topic": "wealth"})


def test_period_binding_and_exact_slot(workbench):
    wb, _, run = workbench
    record = wb.handle("/workbench/topic", {"topic": "wealth", "run": run, "date": str(START)})["result"]
    branch = record["lens"]["primary"]["branch"]
    outside = C.opposite(branch)
    with wb.store.connect() as db:
        db.execute("DELETE FROM terms WHERE run=? AND kind='timing_dependency'", (run,))
        d06 = f"12-21|辰|{branch}|巨门|财帛|2026|2026:11:False:11:doujun"
        wrong = f"12-21|辰|{outside}|巨门|财帛|2026|2026:11:False:11:doujun"
        db.executemany("INSERT INTO terms VALUES (?, 'timing_dependency', ?, ?, ?)", [
            (run, d06 + "|流月", START.toordinal(), 1),
            (run, d06 + "|流月", START.toordinal() + 2, 1),
            (run, d06 + "|流日", START.toordinal() + 1, 1),
            (run, d06 + "|流时", START.toordinal() + 1, 1 << SLOTS.index("酉")),
            (run, wrong + "|流日", START.toordinal() + 3, 1),
            (run, f"D12|辛|辰|流月忌宫|{branch}|武曲|2026|2026:11:False:11:doujun|流日",
             START.toordinal() + 4, 1),
        ])
    query = {"topic":"wealth", "run":run, "start":str(START), "end":str(START + timedelta(days=5))}
    daily = wb.handle("/workbench/topic_timing", query)
    assert [(r["rule"], r["start"], r["end"]) for r in daily["month_windows"]] == [("D06", "2027-01-01", "2027-01-03")]
    assert [(r["date"], [p["rule"] for p in r["evidence"]]) for r in daily["day_windows"]] == [
        ("2027-01-02", ["D06"]), ("2027-01-05", ["D12"])]
    assert wb.handle("/workbench/topic_timing", {**query,"slot":"申"})["day_windows"] == []
    hourly = wb.handle("/workbench/topic_timing", {**query,"slot":"酉"})
    assert hourly["day_windows"][0]["evidence"][0]["stage"] == "流时"
    assert daily["totals"] == {"months": 1, "days": 2}


def test_index_pagination_and_anchor_range(workbench):
    wb, _, run = workbench
    p = {"topic": "wealth", "run": run, "limit": 2, "granularity": "hourly"}
    all_rows = wb.handle("/workbench/topic_query", {**p, "limit": 30})["timeline"]
    assert len(all_rows) >= 4
    second = wb.handle("/workbench/topic_query", {**p, "offset": 2})["timeline"]
    assert second == all_rows[2:4]
    assert all(row["slots"] == sorted(row["slots"], key=SLOTS.index) for row in second)
    anchored = wb.handle("/workbench/topic_query", {**p, "granularity": "all",
                        "anchor": str(START), "slot": "巳", "start": str(START), "end": str(START)})
    hits = [item for ref in anchored["references"] for side in ("before", "after") for item in ref[side]]
    assert hits and all(item["date"] == str(START) and "日" not in item["slots"] and "巳" not in item["slots"] for item in hits)


def test_options_abstain_on_ties_and_exclude_health():
    res = new_result("T", "wealth", "income")
    out = rank_options([{"letter":"A","text":"进财"}, {"letter":"B","text":"进财"},
                        {"letter":"C","text":"进财且病危"}], res)
    assert out["top_letter"] is None
    assert not next(row for row in out["ranking"] if row["letter"] == "C")["eligible"]


def test_primary_sourced_natal_lu_and_quan_gate():
    chart = _chart({"date": "2000-06-15 12:00", "gender": "女"})
    static = SimpleNamespace(chart=chart, cfg=PipelineConfig(rule_family="liang"),
                             birth_rows=[("禄", "太阳", chart.soul)])
    hit, = natal_lu_in_life(static)
    assert hit["subrule"] == "T056-P050"
    assert {(r["base"], r["relative_role"]) for r in hit["relative_roles"]} == {
        ("仆役", "疾厄"), ("夫妻", "福德"), ("父母", "兄弟")}
    static.birth_rows = [("科", "太阳", chart.soul)]
    assert not natal_lu_in_life(static)
    first = Hop("子", "甲", "忌", "武曲", "酉")
    rule = {"id": "D17", "proof": [{"layer": "流时", "chain": [first.to_dict()],
                                     "co_arrivals": [{"source": "丑", "star": "武曲"}]}]}
    static.quan_by_carrier = {("酉", "武曲"): [
        Hop("辰", "庚", "权", "武曲", "酉"),
        Hop("丑", "庚", "权", "武曲", "酉")]}
    out, = lu_linked_quan(static, [rule], {"酉"})
    assert out["quan"]["source"] == "辰" and out["layer"] == "流时"
    assert not lu_linked_quan(static, [], {"酉"})
    static.cfg = PipelineConfig(rule_family="xu")
    assert not lu_linked_quan(static, [rule], {"酉"})


@pytest.mark.parametrize("new_year,expected_annual,expected_month,expected_day", [
    (date(2024, 2, 10), "辰", "午", "未"),
    (date(2025, 1, 29), "巳", "未", "申"),
])
def test_liang_month_uses_annual_role_and_day_advances(new_year, expected_annual, expected_month, expected_day):
    chart = _chart({"date": "2000-06-15 12:00", "gender": "女"})
    assert chart.palaces["寅"].name == "福德"
    cfg = PipelineConfig.from_chart(chart, monthly_method="liang", liuri_method="tradition")
    pipe = Pipeline(chart, cfg)
    _, annual, month, day = pipe.layer_facts(new_year)
    assert annual.soul == expected_annual
    assert annual.name_at(expected_month) == "福德"
    assert month.soul == expected_month and day.soul == expected_day
    assert (month.extra["civil_lunar_month"], day.extra["lunar_day"]) == (1, 1)
    assert pipe.layer_facts(new_year + timedelta(days=1))[-1].soul == C.shift(expected_day, 1)


def test_liang_day_projection_has_month_role_and_family_gate():
    from ziwei_e.topic_engine import TopicEngine

    chart = _chart({"date": "2000-06-15 12:00", "gender": "女"})
    cfg = PipelineConfig.from_chart(chart, rule_family="liang", monthly_method="liang", liuri_method="tradition")
    d = date(2025, 1, 29)
    record = Pipeline(chart, cfg).execute(d, 9).to_dict()
    projection = TopicEngine(chart, cfg).activate("marriage", record)["day_in_month"]
    assert projection and all(p["lunar_month"] == 1 and p["layer"] == "流日" and p["month_soul"] == "未"
                              for p in projection)
    month_roles = record["layers"]["流月"]["palace_map"]
    for p in projection:
        assert p["monthly_role"] == month_roles[p["to"]]
        assert any(s["layer"] == "流日" and (s["hua"], s["star"], s["target"]) == (p["hua"], p["star"], p["to"])
                   for s in record["signals"])
    isolated = PipelineConfig.from_chart(chart, rule_family="xu", monthly_method="liang", liuri_method="tradition")
    assert TopicEngine(chart, isolated).activate("marriage", record)["day_in_month"] == []


def test_loopback_http_bind_does_not_resolve_hostname(monkeypatch):
    import socket
    from ziwei_e.api import Handler, LoopbackHTTPServer

    def unexpected(*args):
        pytest.fail("loopback server attempted reverse DNS")

    monkeypatch.setattr(socket, "getfqdn", unexpected)
    with LoopbackHTTPServer(("127.0.0.1", 0), Handler) as server:
        assert server.server_name == "127.0.0.1"
        assert server.server_port > 0
