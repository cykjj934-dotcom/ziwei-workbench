from datetime import date, datetime
from types import SimpleNamespace

from ziwei_e import constants as C, recognition, relationship
from ziwei_e.api import Workbench
from ziwei_e.chart import chart_from_datetime
from ziwei_e.facts import palace_roles
from ziwei_e.feixing import Hop
from ziwei_e.pipeline import Pipeline, PipelineConfig
from ziwei_e.report import render_markdown, verify_result


def fixture():
    chart = chart_from_datetime(datetime(2000, 6, 15, 16), "女")
    origins = {}
    graph = SimpleNamespace(
        flight=lambda b, h: origins.get((b, h), Hop(b, chart.palaces[b].stem, h, "空", None)),
        flights=lambda b, h: [graph.flight(b, h)],
    )
    ctx = SimpleNamespace(chart=chart, fg=graph, birth_keys=set(), birth_rows=[])
    return chart, origins, ctx


def row(branch):
    return SimpleNamespace(soul=branch, palace_map=palace_roles(branch), age=20, extra={"year": 2020})


def test_dating_example_requires_exact_source_and_same_carrier():
    chart, flight, ctx = fixture()
    home, friends = map(chart.branch_by_name, ("田宅", "仆役"))
    flight[home, "权"] = Hop(home, chart.palaces[home].stem, "权", "天同", friends)
    ctx.birth_keys.add(("禄", "天同", friends))
    evidence, = relationship.assess_year(ctx, row(chart.soul), row(home), relationship.DATING)["paths"]
    assert evidence["matched"] and evidence["birth"]["star"] == "天同"
    assert evidence["flights"][0]["source"] == home
    ctx.birth_keys = {("禄", "太阴", friends)}
    assert not relationship.assess_year(ctx, row(chart.soul), row(home), relationship.DATING)["paths"][0]["matched"]


def test_formal_examples_require_continuation_and_independent_same_star_coarrival():
    chart, flight, ctx = fixture()
    friends, spouse, migration, parents = map(chart.branch_by_name, ("仆役", "夫妻", "迁移", "父母"))
    a = row(friends)
    src = C.shift(friends, -C.PALACE_NAMES.index("夫妻"))
    flight[src, "权"] = Hop(src, chart.palaces[src].stem, "权", "天同", friends)
    ctx.birth_keys.add(("禄", "天同", friends))
    assert not relationship.assess_year(ctx, row(chart.soul), a, relationship.FORMAL)["paths"][0]["matched"]
    flight[friends, "忌"] = Hop(friends, chart.palaces[friends].stem, "忌", "文曲", spouse)
    assert relationship.assess_year(ctx, row(chart.soul), a, relationship.FORMAL)["paths"][0]["matched"]

    a = row(C.shift(migration, C.PALACE_NAMES.index("夫妻")))
    fortune = C.shift(a.soul, -C.PALACE_NAMES.index("福德"))
    decade = row(C.shift(chart.soul, C.PALACE_NAMES.index("福德")))
    flight[migration, "禄"] = Hop(migration, chart.palaces[migration].stem, "禄", "天梁", chart.soul)
    flight[chart.soul, "忌"] = Hop(chart.soul, chart.palaces[chart.soul].stem, "忌", "廉贞", parents)
    flight[fortune, "禄"] = Hop(fortune, chart.palaces[fortune].stem, "禄", "紫微", parents)
    assert not relationship.assess_year(ctx, decade, a, relationship.FORMAL)["paths"][1]["matched"]
    flight[fortune, "禄"] = Hop(fortune, chart.palaces[fortune].stem, "禄", "廉贞", parents)
    evidence = relationship.assess_year(ctx, decade, a, relationship.FORMAL)["paths"][1]
    assert evidence["matched"]
    assert evidence["flights"][-1]["source"] != evidence["flights"][1]["source"]
    assert {h["target"] for h in evidence["flights"][-2:]} == {parents}


def test_analysis_routes_dating_separately_and_keeps_first_age_unverified(tmp_path):
    wb = Workbench(tmp_path)
    settings = {"date": "2000-06-15 16:00", "gender": "女", "rule_family": "liang"}
    pid = wb.handle("/workbench/save", {"name": "合成", **settings})["id"]
    args = {"topic": "marriage", "profile": pid, "question": "第一个对象什么时候有",
            "start": "2027-02-05", "end": "2027-02-07"}
    report = wb.handle("/workbench/analysis", args)
    assert report["event_type"] == "dating_start"
    assert recognition.resolve_event("marriage", "何时结婚")["event_id"] == "relationship_establishment"
    assert recognition.resolve_event("marriage", "什么时候认识对方")["event_id"] == "meet"
    assert verify_result(report)["ok"] and "流年逐条对照" in render_markdown(report)
    timing = report["timing"]
    assert timing["supported_precision"] == ["year"] and timing["year_audit"]["first_age"] is None
    assert timing["candidate_windows"] == [] and timing["month_windows"] == []
    previous, following = timing["year_audit"]["years"]
    assert (previous["year"], previous["end"], following["year"], following["start"]) == (
        2026, "2027-02-05", 2027, "2027-02-06")

    chart = chart_from_datetime(datetime(2000, 6, 15, 16), "女")
    cfg = PipelineConfig.from_chart(chart, liunian_divide="lichun")
    pipe = Pipeline(chart, cfg)
    for year in (2026, 2027, 2028):
        cut = relationship._year_start(year, "lichun")
        assert pipe.layer_facts(cut)[1].extra["year"] == year
    denied = PipelineConfig.from_chart(chart, rule_family="xu")
    assert relationship.annual_audit(chart, denied, date(2027, 1, 1), date(2027, 12, 31),
                                     relationship.DATING)["status"] == "school_excluded"


def test_real_synthetic_chart_matching_case_still_has_no_first_age(tmp_path):
    wb = Workbench(tmp_path)
    profile = wb.handle("/workbench/save", {"name": "合成", "date": "1985-07-15 22:00",
                                           "gender": "女", "rule_family": "liang"})["id"]
    out = wb.handle("/workbench/analysis", {"profile": profile, "topic": "marriage",
                     "event_type": "dating_start", "start": "2030-04-01", "end": "2030-04-01"})
    audit = out["timing"]["year_audit"]
    path, = audit["years"][0]["paths"]
    assert out["result_status"] == "partial" and audit["first_age"] is None
    assert path["matched"] and path["evidence_id"] in out["event_chain"]["preconditions"]
    assert verify_result(out)["ok"] and "全项匹配" in render_markdown(out)
