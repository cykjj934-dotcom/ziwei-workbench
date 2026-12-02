"""Independent synthetic cases and functional data-integrity checks."""
from datetime import date, datetime, timedelta
import json
from types import SimpleNamespace

import pytest

from ziwei_e import xiang
from ziwei_e.api import Workbench, dispatch
from ziwei_e.chart import chart_from_datetime, rebase_chart
from ziwei_e.compose import evaluate
from ziwei_e.daily import RuleHit, Static
from ziwei_e.facts import LayerFacts
from ziwei_e.fullscan import FullScan
from ziwei_e.horizon import Horizon, SLOTS
from ziwei_e.pipeline import Pipeline, PipelineConfig
from ziwei_e.runtime_coverage import RuntimeTracker, use_tracker
from ziwei_e.temporal import compare

BIRTH = datetime(2000, 6, 15, 12)
D = date(2027, 2, 4)


def synthetic():
    return chart_from_datetime(BIRTH, "女")


@pytest.mark.parametrize("school,ji", [
    ("tongxing", "天同"), ("quanshu", "天同"), ("zhongzhou", "天同"),
    ("beixiang", "天相"), ("lingdonglai", "天同"),
])
def test_effective_school_sets_natal_star_and_chart(school, ji):
    cfg = PipelineConfig(sihua=school, soul_star_method="nianzhi")
    pipe = Pipeline(synthetic(), cfg)
    assert pipe.chart.school == school
    assert pipe.chart.sihua["忌"] == ji
    assert pipe.static.birth["忌"][0] == ji
    palace = pipe.chart.palaces[pipe.chart.palace_of_star(ji)]
    assert next(s for s in palace.stars if s.name == ji).mutagen == "忌"
    assert pipe.chart.soul_star == "廉贞"
    if school == "lingdonglai":
        assert {star for star, _ in pipe.static.hua_entries("庚", "忌")} == {"天同", "天相"}
        assert {hop.star for hop in pipe.fg.flights("辰", "忌")} == {"天同", "天相"}


def test_archived_natal_chart_facts_survive_rebasing():
    chart = synthetic()
    rebased = rebase_chart(chart, "午")
    assert rebased.palaces["午"].name == "命宫"
    assert rebased.palaces["巳"].name == "兄弟"
    for branch, original in chart.palaces.items():
        assert {s.name for s in original.stars if s.kind != "major"} == {
            s.name for s in rebased.palaces[branch].stars if s.kind != "major"}
        assert original.stem == rebased.palaces[branch].stem
        assert original.ages == rebased.palaces[branch].ages


def test_lichun_at_time_and_age_after_sixty_years():
    pipe = Pipeline(synthetic(), PipelineConfig(liunian_divide="lichun"))
    # 2027 Li Chun is approximately 09:46 Beijing time; 09:00 and 11:00 bracket it.
    assert pipe.layer_facts_with_hour(D, 5)[1].ganzhi == "丙午"
    assert pipe.layer_facts_with_hour(D, 6)[1].ganzhi == "丁未"
    assert pipe.layer_facts(date(2064, 2, 5))[1].age == 65
    assert pipe.layer_facts(date(2064, 2, 3))[1].age == 64


def test_leap_month_reference_and_hour_palace():
    pipe = Pipeline(synthetic())
    # Hong Kong Observatory 2020 calendar: leap month four starts May 23.
    before = pipe.layer_facts(date(2020, 6, 6))
    after = pipe.layer_facts(date(2020, 6, 7))
    assert (before[2].extra["lunar_month"], before[3].extra["lunar_day"]) == (4, 15)
    assert (after[2].extra["lunar_month"], after[3].extra["lunar_day"]) == (5, 16)
    for d in (date(2020, 6, 6), date(2020, 11, 1)):
        ordered = [pipe.layer_facts_with_hour(d, i)[-1] for i in range(12)]
        assert [lf.branch for lf in ordered] == list("子丑寅卯辰巳午未申酉戌亥")
        assert len({lf.soul for lf in ordered}) == 12
        assert all(lf.palace_map[lf.soul] == "命宫" for lf in ordered)
    assert pipe.layer_facts_with_hour(D, 0)[-1].extra["starts"] == "2027-02-03T23:00"
    midnight = Pipeline(synthetic(), PipelineConfig(day_boundary="zi00"))
    assert midnight.layer_facts_with_hour(D, 0)[-1].extra["starts"] == "2027-02-04T00:00"


def test_temporal_turn_keeps_prior_state():
    prior = {("流日", "禄", "天同", "子"), ("流日", "科", "左辅", "午")}
    current = {("流日", "忌", "天同", "子"), ("流时", "禄", "天同", "子")}
    actual = {(e.kind, e.hua, e.star, e.previous_hua) for e in compare(prior, current)}
    assert actual == {("转折", "忌", "天同", "禄"), ("归结", "科", "左辅", ""), ("缘起", "禄", "天同", "")}


def test_coverage_does_not_borrow_counts():
    pipe = Pipeline(synthetic())
    tracker = RuntimeTracker()
    with use_tracker(tracker):
        xiang.sanpan(pipe.chart, "liang")
        xiang.huigui_taiji(pipe.chart, pipe.fg, "子")
    report = tracker.report()
    assert "T053" in report and "T058" in report
    assert "T035" not in report and "T036" not in report


def test_compositions_require_structured_premises():
    static = SimpleNamespace(
        cfg=PipelineConfig(),
        fg=SimpleNamespace(flights=lambda source, hua: [
            SimpleNamespace(target="午", star="巨门", source=source)]),
        name_of={"午": "命宫", "辰": "官禄"}, birth={"禄": ("天梁", "辰"), "科": ("文曲", "午")})
    position = {"from": "子", "layer": "大限", "to": "午",
                "star": "巨门", "hua": "忌", "dec_job": "官禄"}
    conflicting = {"source": "丑", "to": "午", "star": "巨门", "job": "官禄"}
    d05 = {"layer": "流日", "to": "午", "star": "太阳", "hua": "忌"}
    def hits(stages, steps):
        rules = [RuleHit(k, k, "test", "日", ["premise"], ["相同显示文本"], p, "fixture")
                 for k, p in (("D06", [{**position, "stages": stages}]), ("D05", [d05]), ("D11", steps))]
        return {c.id: c for c in evaluate(None, static, {"rules": rules, "signals": []}, [])}
    monthly = hits(["流年", "流月"], [conflicting])
    assert {"C04", "C05"} == set(monthly)
    assert "C06" not in monthly
    complete = hits(["流年", "流月", "流日"], [{**conflicting, "source": "子"}])
    assert {"C03", "C04", "C05", "C09"} == set(complete)
    assert "C04" in complete["C09"].members


def test_multilayer_non_ji_resonance():
    static = Static(synthetic())
    # 丙干天同化禄，出生年为庚。这两层为独立激活。
    rows = [LayerFacts("流年", "丙", "午", "午"), LayerFacts("流日", "丙", "午", "午")]
    rule = next(r for r in static.evaluate(rows)["rules"] if r.id == "D03")
    assert any(p["star"] == "天同" and p["hua"] == "禄" and
               set(p["layers"]) == {"流年", "流日"} for p in rule.proof)


def canonical(row):
    return json.loads(json.dumps(row, ensure_ascii=False))


def test_full_dict_equivalence_single_batch_and_api():
    chart = synthetic()
    pipe = Pipeline(chart)
    batch = FullScan(chart, D - timedelta(days=1), D).build(hourly=True)
    for i, slot in enumerate(SLOTS):
        expected = pipe.execute(D, i - 1 if i else None).to_dict()
        actual = (batch.get(str(D))["hours"][i-1] if i else
                  {**batch.get(str(D)), "slot": "日"})
        assert {k: actual[k] for k in expected} == expected
        api = dispatch("/detail", {"birth": "2000-06-15 12:00", "gender": "女", "window": 0,
                                    "date": str(D), "slot": slot})
        if not i:
            api["slot"] = "日"
        assert {k: api[k] for k in expected} == expected
        ids = {node["id"] for node in expected["proof"] if "id" in node}
        assert all(node["from"] in ids and node["to"] in ids for node in expected["proof"] if "from" in node)
        assert len(ids) == sum("id" in item for item in expected["proof"])


def test_interrupted_run_resumes_and_round_trips(tmp_path, monkeypatch):
    chart = synthetic()
    cfg = PipelineConfig.from_chart(chart)
    store = Horizon(tmp_path / "test.db")
    identity = store.save_profile("合成盘", {"date": "2000-06-15 12:00", "gender": "女"})
    last = D + timedelta(days=2)
    run = store.prepare(identity, chart, cfg, D, last, True)
    actual = Pipeline.execute

    def interrupted(self, d, t_idx=None, **kwargs):
        if d == D + timedelta(days=1) and t_idx == 4:
            raise RuntimeError("模拟中断")
        return actual(self, d, t_idx, **kwargs)
    with monkeypatch.context() as m:
        m.setattr(Pipeline, "execute", interrupted)
        with pytest.raises(RuntimeError, match="模拟中断"):
            store.compute(run, chart, cfg, batch_days=1)
    reopened = Horizon(store.path)
    assert reopened.status(run)["done"] == 1
    assert reopened.get(run, last) is None
    assert reopened.compute(run, chart, cfg)["complete"]
    assert len(reopened.calendar(run, D, last)) == 3
    hits = reopened.search(run, "rule", "D01", D, last, granularity="hourly")["hits"]
    assert all("日" not in hit["slots"] for hit in hits)
    direct = Pipeline(chart, cfg)
    exported = [json.loads(line) for line in reopened.export(run)]
    assert len(exported) == 3 * 13 + 1
    for ordinal in range(3):
        day = D + timedelta(days=ordinal)
        for i, slot in enumerate(SLOTS):
            expected = canonical(direct.execute(day, i - 1 if i else None).to_dict())
            assert reopened.get(run, day, slot) == expected == exported[1 + 13 * ordinal + i]
    configured = PipelineConfig.from_chart(chart, monthly_method="liang")
    assert store.prepare(identity, chart, configured, D, last, True) != run


def test_workbench_loads_same_profile_on_restart(tmp_path):
    wb = Workbench(tmp_path)
    identity = wb.handle("/workbench/save", {"name":"合成", "date":"2000-06-15 12:00",
                                             "gender":"女", "school":"beixiang"})["id"]
    restarted = Workbench(tmp_path)
    assert restarted.handle("/workbench/profiles", {})["profiles"] == [{"id": identity, "name":"合成"}]
    chart = restarted.handle("/workbench/chart", {"profile": identity})
    assert chart["chart"]["school"] == "beixiang"
    assert chart["config"]["sihua"] == "beixiang"


def test_background_composition_requires_shared_target():
    base = {"layer": "流日", "hua": "忌", "star": "太阳", "to": "午"}
    d02 = RuleHit("D02", "同位忌", "xu", "日", [], [], [{**base, "kind": "真同位忌"}], "fixture")
    d04 = RuleHit("D04", "交会忌", "xu", "日", [], [], [base], "fixture")
    def compositions(branch):
        signal = SimpleNamespace(layer="大限", hua="忌", star="巨门", target=branch)
        ev = {"rules": [d02, d04], "signals": [signal]}
        return {c.id for c in evaluate(None, SimpleNamespace(cfg=PipelineConfig()), ev, [])}
    assert "C08" in compositions("午")
    assert "C08" not in compositions("子")
