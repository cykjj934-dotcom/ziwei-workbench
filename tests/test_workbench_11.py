from datetime import date, timedelta
from types import SimpleNamespace

from ziwei_e.api import _chart
from ziwei_e.constants import BRANCHES, shift
from ziwei_e.feixing import FlyingGraph, Hop
from ziwei_e.pipeline import Pipeline, PipelineConfig
from ziwei_e.references import audit, chart_readings
from ziwei_e.rule_engine import RuleEngine
from ziwei_e.topic_engine import TopicEngine


def test_complete_matrix_retains_limits_of_conditional_sources():
    result = audit()
    assert result["totals"] == {
        "birth": {"indexed": 48, "verified": 48},
        "flight": {"indexed": 528, "verified": 528},
        "self": {"indexed": 48, "verified": 48},
    }
    assert len({item["key"] for item in result["rows"]}) == 624
    assert all(item["source"]["url"].startswith("https://") for item in result["rows"])
    assert all(item["origin"] != item["target"] for item in audit(kind="flight")["rows"])
    assert all(item["origin"] == item["target"] for item in audit(kind="self")["rows"])
    assert not audit(only_missing=True)["rows"]
    lu, = audit(kind="self", origin="仆役", hua="禄")["rows"]
    ji, = audit(kind="self", origin="仆役", hua="忌")["rows"]
    assert lu["source"]["url"].endswith("hot_120674.html") and "廉贞、贪狼" in lu["source_scope"]
    assert ji["source"]["url"].endswith("hot_212500.html") and "天机" in ji["source_scope"]
    assert lu["reading"] is None and ji["reading"] is None
    row, = audit(kind="flight", origin="子女", target="父母", hua="科")["rows"]
    assert row["source"]["url"].endswith("hot_172544.html") and row["reading"]
    assert all(case["status"] != "independent_dated" for case in result["cases"])


def test_p096_requires_true_self_lu_and_separate_source_same_star():
    chart = _chart({"date": "2000-06-15 16:00", "gender": "女"})
    soul = chart.soul
    before, after = shift(soul, -1), shift(soul, 1)
    physical_lu = Hop(soul, "甲", "禄", "廉贞", soul, is_self=True)
    wrong_source = Hop(soul, "甲", "忌", "廉贞", soul, is_self=True)
    wrong_star = Hop(before, "乙", "忌", "太阴", soul)
    same_star = Hop(after, "丙", "忌", "廉贞", soul)
    unrelated = Hop(before, "乙", "忌", "廉贞", after)
    jis = [wrong_source, wrong_star, same_star, unrelated]
    graph = SimpleNamespace(all_flights=lambda: [physical_lu], flights_by_hua=lambda _: jis)
    static = SimpleNamespace(chart=chart, fg=graph, birth_rows=[],
                             cfg=PipelineConfig(rule_family="liang"))
    main, composed = chart_readings(static)["self"]
    assert main["subrule"] == "T056-P096"
    assert composed["proof"] == [physical_lu.to_dict(), same_star.to_dict()]
    jis.remove(same_star)
    assert [r["subrule"] for r in chart_readings(static)["self"]] == ["T056-P096"]
    graph.all_flights = lambda: [Hop(soul, "甲", "禄", "廉贞", shift(soul, 6), is_vis_self=True)]
    assert not chart_readings(static)


def test_readings_in_real_chart_use_family_and_exact_physical_placements():
    chart = _chart({"date": "2000-06-15 16:00", "gender": "女"})
    liang = TopicEngine(chart, PipelineConfig.from_chart(chart, rule_family="liang"))
    xu = TopicEngine(chart, PipelineConfig.from_chart(chart, rule_family="xu"))
    entries = liang.natal_summary("children")["source_readings"]
    assert entries and not xu.natal_summary("children")["source_readings"]
    assert not liang.natal_summary("health")["source_readings"]
    for entry in entries:
        if entry.get("proof"):
            proof, = entry["proof"]
            assert proof["target"] == entry["target"] and proof["star"] == entry["star"]
        else:
            assert (entry["hua"], entry["star"], entry["target"]) in liang.static.birth_rows


def test_calendar_fixtures_recompute_at_actual_dates():
    for fixture in audit()["calendars"]:
        chart = _chart({"date": fixture["sample"], "gender": fixture["gender"]})
        cfg = PipelineConfig.from_chart(chart, rule_family="liang", monthly_method="liang",
                                        liuri_method="tradition")
        pipe = Pipeline(chart, cfg)
        for row in fixture["dates"]:
            civil = date.fromisoformat(row["date"])
            _, annual, month, day = pipe.layer_facts(civil)
            assert (month.soul, day.soul) == (row["month_soul"], row["day_soul"])
            if "month_role" in row:
                assert chart.palaces["寅"].name == annual.name_at(month.soul) == "官禄"
                assert chart.palaces[month.soul].name == row["month_role"]
                assert pipe.layer_facts(civil + timedelta(days=1))[-1].soul == shift(day.soul, 1)
            else:
                assert (month.extra["civil_lunar_month"], day.extra["lunar_day"],
                        month.extra["is_leap"], month.extra["lunar_month"]) == (
                            row["lunar_month"], row["lunar_day"], row["is_leap"], row["effective_month"])


def test_qipu_candidates_keep_paths_without_claiming_rescue_or_firing():
    chart = _chart({"date": "2000-06-15 16:00", "gender": "女"})
    graph = FlyingGraph(chart)
    seen = set()
    for period in BRANCHES:
        engine = RuleEngine(chart, graph)
        for result in engine.run(decadal_branch=period, include_xiang=False):
            if result.id not in ("QIPU-jueming", "QIPU-yiqi"):
                continue
            assert result.status == "blocked"
            assert all(c.ok is None for c in result.conditions if "救应" in c.desc)
            for proof in result.proof:
                seen.add(result.id)
                assert proof["decadal_branch"] == period
                assert proof["flights"]
                for hop in proof["flights"]:
                    assert hop in [x.to_dict() for x in graph.flights(hop["source"], hop["hua"])]
    assert seen == {"QIPU-jueming", "QIPU-yiqi"}
