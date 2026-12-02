"""Synthetic regression fixtures for layer availability, two-Ji branches and time joins."""
from datetime import date, datetime
from types import SimpleNamespace

import pytest

from ziwei_e.advanced import recognition_premises
from ziwei_e.api import Workbench
from ziwei_e.chart import chart_from_datetime
from ziwei_e.feixing import FlyingGraph, Hop
from ziwei_e.horizon import Horizon
from ziwei_e.layers import build_horoscope, cross_relations
from ziwei_e.pipeline import Pipeline, PipelineConfig
from ziwei_e.temporal import timing_keys

BIRTH = datetime(2000, 6, 15, 12)
BOUNDARY = date(2027, 2, 4)


def test_decade_absence_both_edges():
    chart = chart_from_datetime(BIRTH, "女")
    pipe = Pipeline(chart)
    for day, reason in ((BIRTH.date(), "尚未起大限"), (date(2170, 6, 15), "超出已列大限")):
        record = pipe.execute(day).to_dict()
        dec = record["layers"]["大限"]
        assert not dec["available"] and not dec["palace_map"] and dec["extra"]["reason"] == reason
        assert all(signal["layer"] != "大限" for signal in record["signals"])
        assert {"D06", "D11"}.isdisjoint({rule["id"] for rule in record["rules"]})
        assert record["explanation"]["sanpan_liang"]["地盘"]["soul"] is None
    compat = build_horoscope(chart, BIRTH)
    assert not compat.to_dict()["decadal"]["available"]
    assert all(row["layer"] != "大限" for row in cross_relations(chart, compat))


def test_precise_li_chun_and_late_rat_projection():
    chart = chart_from_datetime(BIRTH, "女")
    cfg = PipelineConfig.from_chart(chart, day_boundary="zi00", liunian_divide="lichun")
    pipe = Pipeline(chart, cfg)
    before = pipe.execute_at(datetime(2027, 2, 4, 9, 45))
    after = pipe.execute_at(datetime(2027, 2, 4, 9, 47))
    # HKO reports 09:46. The morning traditionally remains Si hour on both sides.
    assert before.slot == after.slot == "巳"
    assert before.layers[1].ganzhi == "丙午" and after.layers[1].ganzhi == "丁未"
    assert before.layers[-1].extra["lichun_boundary"].startswith("2027-02-04T09:46")
    early, late = [pipe.execute_at(datetime(2027, 2, 4, h, 15)) for h in (0, 23)]
    assert early.slot == late.slot == "子" and early.date == late.date
    assert early.layers[-1].extra["ends"].endswith("01:00")
    assert late.layers[-1].extra["starts"].endswith("23:00")
    with pytest.raises(ValueError, match="墙钟"):
        pipe.execute_at(datetime.fromisoformat("2027-02-04T09:00+08:00"))


def test_two_ji_graph_and_independent_branch_termination():
    graph = object.__new__(FlyingGraph)
    graph.flights = lambda start, hua: {
        "子": [Hop("子", "庚", "忌", "天同", "丑"),
               Hop("子", "庚", "忌", "天相", "寅")],
        "丑": [Hop("丑", "甲", "忌", "太阳", "子")],
        "寅": [Hop("寅", "乙", "忌", "太阴", "寅", is_self=True)],
    }[start]
    lead = graph.trace("子", "忌", "忌").to_dict()
    assert lead["stars"] == ["天同", "太阳"]
    assert "闭环" in lead["termination"]
    assert lead["alternatives"][0]["stars"] == ["天相", "太阴"]
    assert "自化忌" in lead["alternatives"][0]["termination"]
    chart = chart_from_datetime(BIRTH, "女", school="lingdonglai")
    assert [star for hua, star in chart.birth_transformations() if hua == "忌"] == ["天同", "天相"]
    assert Pipeline(chart).mutagen("庚")["忌"] == ["天同", "天相"]


def test_both_recognition_conditions():
    # Deliberately vary one premise at a time, independent of placement code.
    roles = {"子": SimpleNamespace(name="官禄"), "丑": SimpleNamespace(name="财帛"),
             "午": SimpleNamespace(name="父母")}
    chart = SimpleNamespace(laiyin=["午"], palaces=roles)
    assert list(recognition_premises(chart, [("科", "文昌", "子")])) == [
        {"layer":"生年","hua":"科","star":"文昌","to":"子","from":"午","origin_role":"父母"}]
    assert not list(recognition_premises(chart, [("科", "文昌", "丑"), ("权", "文昌", "子")]))
    chart.laiyin = ["丑"]
    assert not list(recognition_premises(chart, [("科", "文昌", "子")]))


def test_source_pairings_require_liang_setting():
    chart = chart_from_datetime(BIRTH,"女")
    default = Pipeline(chart)
    month_only = Pipeline(chart, PipelineConfig.from_chart(chart, monthly_method="liang"))
    assert not any(rule.id == "D20" for rule in month_only.execute(BOUNDARY).rules)
    liang = Pipeline(chart, PipelineConfig.from_chart(chart, rule_family="liang"))
    assert not any(rule.id == "D20" for rule in default.execute(BOUNDARY).rules)
    rule = next(rule for rule in liang.execute(BOUNDARY).rules if rule.id == "D20")
    allowed = {frozenset(p) for p in (("命宫", "疾厄"), ("财帛", "田宅"), ("官禄", "兄弟"))}
    assert all(frozenset((chart.palaces[p["to"]].name, p["partner_role"])) in allowed for p in rule.proof)


def test_timing_identity_retains_source_star_and_decade():
    layers = {"大限":{"extra":{"age_range":"16-25"}}}
    rows = [{"id":"D06","proof":[{"from":"子","to":"午","star":"巨门","dec_job":"官禄",
                                   "stages":["流年","流月"]}]}]
    assert list(timing_keys(rows,layers)) == [
        ("16-25","子","午","巨门","官禄","流年"),("16-25","子","午","巨门","官禄","流月")]
    assert list(timing_keys(rows,{})) == []


def test_related_between_non_adjacent_periods_and_granularities(tmp_path):
    chart = chart_from_datetime(BIRTH,"女")
    store = Horizon(tmp_path/"time.db")
    profile = store.save_profile("合成",{"date":str(BIRTH)})
    run = store.prepare(profile,chart,PipelineConfig.from_chart(chart),date(2026,1,1),date(2029,1,1),True)
    key = "16-25|子|午|巨门|官禄|流日"
    with store.connect() as db:
        db.executemany("INSERT INTO terms VALUES (?, 'timing', ?, ?, ?)", [
            (run,key,date(2026,1,1).toordinal(),1),
            (run,key.replace("子", "辰"),date(2027,2,3).toordinal(),1),
            (run,key,date(2028,5,1).toordinal(),4),
        ])
    records = Horizon(store.path).related(run,BOUNDARY,[("timing",key)])["references"]
    assert records[0]["before"] == [{"date":"2026-01-01","slots":["日"]}]
    assert records[0]["after"] == [{"date":"2028-05-01","slots":["丑"]}]
    assert not store.related(run,BOUNDARY,[("timing",key)],granularity="daily")["references"][0]["after"]


def test_period_report_hour_and_daily_proof_survive_restart(tmp_path):
    wb = Workbench(tmp_path)
    settings = {"name":"合成","date":"2000-06-15 12:00","gender":"女","monthly_method":"liang"}
    profile = wb.handle("/workbench/save",settings)["id"]
    chart = chart_from_datetime(BIRTH,"女")
    cfg = PipelineConfig.from_chart(chart,monthly_method="liang")
    run = wb.store.prepare(profile,chart,cfg,date(2027,2,1),date(2027,2,12),True)
    wb.store.compute(run,chart,cfg)
    restored = Workbench(tmp_path)
    for kind in ("year","month"):
        report = restored.handle("/workbench/period",{"run":run,"kind":kind,"date":str(BOUNDARY)})
        assert report["representative"]["proof"]
        assert "12 天" in report["period"][0]
    hit = restored.handle("/workbench/get",{"run":run,"date":str(BOUNDARY),"slot":"巳"})
    assert hit["result"] == wb.store.get(run,BOUNDARY,"巳")


def test_recognition_subrule_emits_natal_and_activation_evidence():
    chart = chart_from_datetime(datetime(1990, 6, 15, 12), "女")
    result = Pipeline(chart).execute(date(2027, 1, 1))
    rule = next(rule for rule in result.rules if rule.id == "D21")
    first = rule.proof[0]
    assert first["star"] == "太阴" and first["to"] == "丑"
    assert first["origin_role"] == "官禄"
    assert first["activation"]["target"] == first["to"]
