"""Independent synthetic inputs for the 0.6 rule and runtime-coverage audit."""
from datetime import date, datetime, timedelta
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from ziwei_e import constants as C
from ziwei_e.api import Workbench, dispatch
from ziwei_e.calendar import BirthData, true_solar_time
from ziwei_e.chart import chart_from_datetime, rebase_chart
from ziwei_e.compose import ACTIVATION as COMPOSITE_ACTIVATION, evaluate
from ziwei_e.config import PipelineConfig
from ziwei_e.daily import ACTIVATION, Signal, Static
from ziwei_e.fastscan import FastScan
from ziwei_e.feixing import FlyingGraph, Hop
from ziwei_e.fullscan import FullScan
from ziwei_e.horizon import Horizon
from ziwei_e.patterns_quanshu import evaluate as evaluate_quanshu
from ziwei_e.pipeline import Pipeline
from ziwei_e.rules import sihua_variant_report
from ziwei_e.runtime_coverage import RuntimeTracker, use_tracker

BIRTH = datetime(2000, 6, 15, 12)
DAY = date(2027, 1, 1)
AUDIT_IDS = tuple("T008 T031 T033 T051 T063 T066 T067 T068 T069 T070 T071 T073 T077 "
                  "T078 T079 T080 T095 T096 T097 T098 T101".split())


def synthetic():
    return chart_from_datetime(BIRTH, "女")


def test_independent_hourly_chain_activation():
    engine = Pipeline(synthetic())
    daily = {rule.id: rule.proof for rule in engine.execute(DAY).rules}
    slot = engine.execute(DAY, 9)
    hourly = {rule.id: rule.proof for rule in slot.rules}
    for rule_id, hua in (("D14", "忌"), ("D16", "禄"), ("D17", "禄")):
        proof = hourly[rule_id]
        assert [row for row in proof if row["layer"] == "流日"] == daily.get(rule_id, [])
        independent = [row for row in proof if row["layer"] == "流时"]
        assert independent
        for row in independent:
            assert row["hua"] == hua
            assert (row["layer"], hua, row["star"], row["to"]) in engine.static.signal_keys(slot.layers)
            assert row["chain"][0]["source"] == row["to"]
            assert row["chain"][0]["hua"] == "忌"
            assert not row["truncated"]
    assert "D17" not in daily


@pytest.mark.parametrize("origin_hua,anchor_hua,anchor_star,expected_turns,expected_pursuit", [
    ("禄", "禄", "巨门", 2, True),
    ("禄", "禄", "太阴", 1, False),
    ("禄", "忌", "巨门", 1, False),
    ("忌", "忌", "太阴", 2, False),
])
def test_transfer_premises(origin_hua, anchor_hua, anchor_star, expected_turns, expected_pursuit):
    # Synthetic graph with known endpoints. Unlisted palace stems are immaterial.
    first = Hop("子", "甲", "忌", "巨门", "卯")
    second = Hop("卯", "乙", "忌", "武曲", "午")
    flights = {("子", "忌"): [first], ("卯", "忌"): [second]}
    static = Static.__new__(Static)
    static.chart = SimpleNamespace(soul="亥")
    static.fg = SimpleNamespace(flights=lambda b, h: flights.get((b, h), []))
    static.birth_rows = [(anchor_hua, anchor_star, "卯")]
    static._turns = {}
    static._build_transfer_cache()
    rules = {}
    static._add_transfer_rules([Signal("流时", origin_hua, "贪狼", "子", "命宫")],
                               lambda rid, name, fam, scope, cond, ev, proof, src: rules.update({rid: proof}))
    hits = rules["D16" if origin_hua == "禄" else "D14"]
    assert len(hits[0]["chain"]) == expected_turns
    assert hits[0]["termination_code"] == ("second_turn_end" if expected_turns == 2 else "first_turn_end")
    assert ("D17" in rules) == expected_pursuit
    if expected_pursuit:
        assert rules["D17"][0]["co_arrivals"] == [{"kind": "生年", "hua": "禄", "star": "巨门", "to": "卯"}]


def test_graph_endings_and_requested_degrees():
    graph = FlyingGraph.__new__(FlyingGraph)
    branches = C.BRANCHES[:7]
    edges = dict(zip(branches, branches[1:] + branches[:1]))
    graph.flights = lambda b, h: [Hop(b, "甲", h, "巨门", edges[b], edges[b] == b)]
    assert len(graph.zhui_ji("子").steps) == 7
    assert graph.zhui_ji("子").termination_code == "cycle"
    limited = graph.zhui_ji("子", 3).to_dict()
    assert limited["truncated"] and limited["termination_code"] == "caller_limit"
    assert graph.zhuan_ji("子").termination_code == "first_turn_end"
    assert graph.zhuan_ji("子", max_depth=0).truncated
    for degree in (2, 3):
        requested = graph.du_zhuan_ji("子", degree).to_dict()
        assert len(requested["steps"]) == degree + 1
        assert requested["degree_reached"] and not requested["truncated"]
        assert requested["termination_code"] == "requested_degree"
    edges["丑"] = None
    missed = graph.du_zhuan_ji("子").to_dict()
    assert missed["termination_code"] == "missing_target" and not missed["degree_reached"]
    edges["丑"] = "丑"
    assert graph.zhui_ji("子").termination_code == "self"


@pytest.mark.parametrize("rule_id", tuple(ACTIVATION))
def test_temporal_scope_is_observed(rule_id):
    chart = chart_from_datetime(BIRTH.replace(hour=8), "女") if rule_id == "D10" else synthetic()
    engine = Pipeline(chart)
    observed = set()
    for i in range(10):
        d = DAY + timedelta(i)
        for h in (None, *range(12)):
            row = engine.execute(d, h)
            observed.update(p["layer"] for rule in row.rules if rule.id == rule_id for p in rule.proof)
    assert observed and observed <= set(ACTIVATION[rule_id])
    assert ("流时" in observed) == ("流时" in ACTIVATION[rule_id])


def test_composition_scope_and_school():
    chart = synthetic()
    for family in ("xu", "liang", "shared", "qipu"):
        cfg = PipelineConfig.from_chart(chart, rule_family=family, compatibility_policy="isolated")
        result = Pipeline(chart, cfg).execute(DAY, 9)
        assert all(rule.school in (family, "engine") for rule in result.rules)
        assert all(combo.spec.school == family for combo in result.combos)
        assert {"C05", "C06"}.isdisjoint(combo.id for combo in result.combos)
    compiled = Pipeline(chart).execute(DAY, 9)
    for combo in compiled.combos:
        assert combo.id != "C06"
        if combo.id in ("C01", "C02", "C08"):
            assert all(key.layer in COMPOSITE_ACTIVATION[combo.id] or key.layer in ("宫干", "大限", "流年")
                       for key in combo.keys)


def test_hour_only_premise_does_not_trigger_daily_composite():
    from ziwei_e.daily import RuleHit

    d02 = {"layer": "流时", "hua": "忌", "star": "太阳", "to": "午", "kind": "真同位忌"}
    d04 = {"layer": "流时", "hua": "忌", "star": "太阳", "to": "午"}
    d15 = {"layer": "流时", "hua": "禄", "star": "巨门", "to": "午",
           "activation_star": "太阴", "lu_from": "亥", "ji_from": "辰"}
    ev = {"rules": [RuleHit(k, k, "xu", "日时", [], [], [p], "fixture")
                    for k, p in (("D02", d02), ("D04", d04), ("D15", d15))],
          "signals": [Signal("流年", "忌", "天同", "午", "官禄")]}
    combos = evaluate(None, SimpleNamespace(cfg=PipelineConfig()), ev, [])
    assert {c.id for c in combos} == {"C01", "C02"}


def test_placement_and_table_are_independent():
    chart = synthetic()
    cfg = PipelineConfig.from_chart(chart, natal_convention="zhongzhou")
    zhongzhou_natal = Pipeline(chart, cfg).chart
    assert zhongzhou_natal.placement_school == "zhongzhou"
    assert zhongzhou_natal.sihua_school == chart.sihua_school
    assert zhongzhou_natal.sihua == chart.sihua
    assert zhongzhou_natal.meta["soul_star_method"] == "年支"
    explicit = Pipeline(chart, PipelineConfig.from_chart(chart, sihua="zhongzhou",
                                                         natal_convention="standard")).chart
    assert explicit.placement_school == "tongxing" and explicit.sihua_school == "zhongzhou"
    assert explicit.meta["soul_star_method"] == "命宫支"
    with pytest.raises(ValueError, match="单派"):
        Pipeline(chart, PipelineConfig(compatibility_policy="isolated"))


def test_horizon_period_binding_excludes_other_year_and_leap_month(tmp_path):
    chart = synthetic()
    store = Horizon(tmp_path / "audit.db")
    profile = store.save_profile("合成", {"date": "2000-06-15 12:00", "gender": "女"})
    start, end = date(2026, 1, 1), date(2028, 1, 1)
    run = store.prepare(profile, chart, PipelineConfig.from_chart(chart), start, end, True)
    step = {"from": "子", "to": "午", "star": "巨门", "dec_job": "官禄", "stages": ["流年", "流月", "流日"]}
    rules = [{"id": "D06", "proof": [step]}]

    def record(d, year=2027, leap=False):
        return {"date": d.isoformat(), "slot": "日", "signals": [], "rules": rules,
                "combos": [], "echo": [], "temporal_events": [],
                "layers": {"大限": {"extra": {"age_range": "25-34"}}, "流年": {"extra": {"year": year}},
                           "流月": {"extra": {"civil_lunar_year": year, "civil_lunar_month": 4,
                                             "is_leap": leap, "lunar_month": 4, "method": "doujun"}}}}

    samples = [record(start, 2026), record(DAY + timedelta(3)), record(DAY + timedelta(14), leap=True)]
    with store.connect() as db:
        for row in samples:
            ordinal = date.fromisoformat(row["date"]).toordinal()
            db.executemany("INSERT INTO terms VALUES (?, ?, ?, ?, ?)",
                           [(run, kind, value, ordinal, 1) for kind, value in store.search_terms(row)])
    refs = store.related_to_record(run, record(DAY))["references"]
    inherited = [r for r in refs if r["relation"] == "background_inheritance"]
    recurrence = [r for r in refs if r["relation"] == "structural_recurrence"]
    assert inherited and not any(r["before"] for r in inherited)
    assert any(r["before"] == [{"date": str(start), "slots": ["日"]}] for r in recurrence)
    monthly = [r for r in inherited if r["dependency"]["lunar_month_identity"]]
    assert monthly and all([item["date"] for item in r["after"]] == ["2027-01-04"] for r in monthly)
    assert any(len(r["after"]) == 2 for r in inherited if not r["dependency"]["lunar_month_identity"])


def exercise_registered_path(entry, tmp_path):
    """Run and check one path, returning its actual individual runtime receipt."""
    chart = synthetic()
    tracker = RuntimeTracker()
    with use_tracker(tracker):
        if entry == "T008":
            assert any(star.brightness for palace in synthetic().palaces.values() for star in palace.stars
                       if star.kind == "major")
        elif entry == "T031":
            actual = FlyingGraph(chart).principle_checks()
            expected = [h for h in FlyingGraph(chart).flights_by_hua("忌")
                        if h.source != chart.soul and h.target == C.opposite(chart.soul)]
            assert {(h.source, h.star) for h in expected} == {
                (row["source"], row["star"]) for row in actual
                if row["rule"] == "理则三/五" and row["source"] != chart.soul}
        elif entry == "T033":
            engine = Pipeline(chart_from_datetime(BIRTH.replace(hour=8), "女"))
            statuses = [engine.execute(DAY + timedelta(i)).rules for i in range(10)]
            assert any(r.id == "D10" for rules in statuses for r in rules)
        elif entry == "T051":
            assert C.SIX_INNER | C.SIX_OUTER == set(C.PALACE_NAMES) and not C.SIX_INNER & C.SIX_OUTER
            assert len(FlyingGraph(chart).patterns(chart.soul)) == 13
        elif entry == "T063":
            scan = FullScan(chart, DAY, DAY + timedelta(1)).build()
            assert len(scan.records) == 2
            return scan.rt.report()[entry]
        elif entry == "T066":
            assert len(sihua_variant_report()["庚"]["忌"]) == 3
        elif entry == "T067":
            zhongzhou = chart_from_datetime(BIRTH, "女", natal_convention="zhongzhou")
            assert zhongzhou.meta["tianshang_swap"] and zhongzhou.soul_star == C.SOUL_STAR[chart.birth.year_branch]
        elif entry == "T068":
            before = BirthData(datetime(2020, 6, 6, 12), "女")
            after = BirthData(datetime(2020, 6, 7, 12), "女")
            assert before.is_leap_month and after.is_leap_month
            assert (before.month_for_palace, after.month_for_palace) == (4, 5)
        elif entry == "T069":
            dt, minutes = true_solar_time(BIRTH, 110.0)
            assert -42 < minutes < -38 and dt < BIRTH
        elif entry == "T070":
            dt = datetime(2000, 6, 15, 23)
            assert BirthData(dt, "男", day_boundary="zi23").day_ganzhi != BirthData(dt, "男", day_boundary="zi00").day_ganzhi
        elif entry == "T071":
            assert dispatch("/chart", {"date": "2000-06-15 12:00"})["soul_branch"]
        elif entry == "T073":
            assert set(("天伤", "天使", "年解", "天巫")) <= {s.name for p in synthetic().palaces.values() for s in p.stars}
        elif entry == "T077":
            scan = FastScan(chart, DAY, DAY + timedelta(1)).build()
            assert scan.query(str(DAY))["date"] == str(DAY)
        elif entry == "T078":
            wb = Workbench(tmp_path / "wb")
            pid = wb.handle("/workbench/save", {"name": "合成", "date": "2000-06-15 12:00"})["id"]
            assert wb.handle("/workbench/chart", {"profile": pid})["graph"]["edges"]
        elif entry == "T079":
            root = Path(__file__).resolve().parents[1]
            result = json.loads((root / "docs/xcheck_iztro_report.json").read_text())
            assert result["checked"] == result["cases"] == 388 and result["mismatch_count"] == 0
            assert result["engine"] == f"ziwei-engine {C.ENGINE_VERSION}"
            return {"external_cases": 388, "mismatches": 0}
        elif entry == "T080":
            for method in PipelineConfig.VALID["monthly_method"]:
                engine = Pipeline(chart, PipelineConfig.from_chart(chart, monthly_method=method))
                assert engine.layer_facts(DAY)[2].extra["method"] == method
            assert len(tracker.report()[entry]["scopes"]) == 3
        elif entry in ("T095", "T096"):
            store = Horizon(tmp_path / "audit.db")
            cfg = PipelineConfig.from_chart(chart)
            profile = store.save_profile("合成", {"date": "2000-06-15 12:00", "gender": "女"})
            run = store.prepare(profile, chart, cfg, DAY, DAY, True)
            assert store.compute(run, chart, cfg)["complete"]
            assert store.get(run, DAY, "酉")["slot"] == "酉"
            assert store.search(run, "rule", "D14", DAY, DAY)["hits"]
        elif entry == "T097":
            target = chart.branch_by_name("福德")
            moved = rebase_chart(chart, target)
            assert moved.soul == target and len([s for p in moved.palaces.values() for s in p.major()]) == 14
            assert moved.soul != chart.soul
        elif entry == "T098":
            old = C.SIHUA_BASE["庚"]
            replacement = (*old[:2], "天府", old[-1])
            assert C.sihua_table("tongxing", {"庚": replacement})["庚"] == replacement != old
        elif entry == "T101":
            rows = evaluate_quanshu(chart)
            assert rows and all("id" in row for row in rows)
        else:
            raise AssertionError(entry)
    return tracker.report()[entry]


@pytest.mark.parametrize("entry", AUDIT_IDS)
def test_registered_path_receipt(entry, tmp_path):
    receipt = exercise_registered_path(entry, tmp_path)
    assert receipt.get("calls", receipt.get("external_cases", 0)) > 0


def test_three_layer_composite_requires_independent_hour_premise():
    from ziwei_e.facts import LayerFacts

    static = Static(synthetic())
    base = [LayerFacts(layer, "丙", "午", "午") for layer in ("流年", "流日")]
    hourly = [*base, LayerFacts("流时", "丙", "午", "午")]
    no_hour = evaluate(static.chart, static, static.evaluate(base), base)
    with_hour = evaluate(static.chart, static, static.evaluate(hourly), hourly)
    assert not any(c.id == "C07" for c in no_hour)
    composite = next(c for c in with_hour if c.id == "C07")
    assert {k.layer for k in composite.keys if k.star == "天同" and k.hua == "禄"} == {"流年", "流日", "流时"}


def test_new_independent_anchor_supports_third_turn():
    ji = {("子", "忌"): Hop("子", "甲", "忌", "巨门", "卯"),
          ("卯", "忌"): Hop("卯", "乙", "忌", "武曲", "午"),
          ("午", "忌"): Hop("午", "丙", "忌", "太阳", "申")}
    lu = {("午", "禄"): Hop("午", "丙", "禄", "武曲", "午", True)}
    static = Static.__new__(Static)
    static.chart = SimpleNamespace(soul="亥")
    paths = ji | lu
    static.fg = SimpleNamespace(flights=lambda b, h: [paths[b, h]] if (b, h) in paths else [])
    static.birth_rows = [("禄", "巨门", "卯")]
    static._turns = {}
    static._build_transfer_cache()
    path, = static._turns["禄", "子"]
    assert [hop["target"] for hop in path["chain"]] == ["卯", "午", "申"]
    assert path["later_turn_premises"][0][0]["kind"] == "自化"
    assert path["termination_code"] == "no_matching_anchor" and not path["truncated"]
