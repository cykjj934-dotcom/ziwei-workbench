"""Measure engine operations on synthetic charts and retain evidence-stage counts."""
from datetime import date, datetime, timedelta
import json
import runpy
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ziwei_e.api import Workbench
from ziwei_e.chart import chart_from_datetime
from ziwei_e.compose import ACTIVATION as COMPOSITE_ACTIVATION, SPECS
from ziwei_e.daily import ACTIVATION as ATOMIC_ACTIVATION
from ziwei_e.constants import SCHOOLS
from ziwei_e.horizon import anniversary
from ziwei_e.pipeline import Pipeline, PipelineConfig
from ziwei_e.rules import registry
from ziwei_e.runtime_coverage import RuntimeTracker, use_tracker


def main():
    audit = runpy.run_path(str(ROOT / "tests/test_workbench_06.py"))
    with tempfile.TemporaryDirectory() as directory:
        targeted = {entry: audit["exercise_registered_path"](entry, Path(directory) / entry)
                    for entry in audit["AUDIT_IDS"]}
    tracker = RuntimeTracker(batch=True)
    start = date(2000, 6, 15)
    with use_tracker(tracker):
        chart = chart_from_datetime(datetime(2000, 6, 15, 12), "女")
        end = anniversary(start) - timedelta(days=1)
        pipeline = Pipeline(chart, start=start, end=end)
        pipeline.fg.zhuan_ji(chart.soul)
        pipeline.fg.zhui_ji(chart.soul)
        pipeline.fg.zhui_lu(chart.soul)
        for ordinal in range(start.toordinal(), end.toordinal() + 1):
            pipeline.execute(date.fromordinal(ordinal))
        for school in SCHOOLS:
            chart = chart_from_datetime(datetime(2012, 5, 30, 23, 10), "男", school=school)
            for month_method in ("doujun", "zhixing", "liang"):
                cfg = PipelineConfig.from_chart(chart, liunian_divide="lichun", monthly_method=month_method)
                pipeline = Pipeline(chart, cfg)
                for day in (date(2027, 2, 4), date(2020, 6, 7), date(2064, 2, 5)):
                    for slot in range(12):
                        pipeline.execute(day, slot)
        Pipeline(chart, PipelineConfig.from_chart(chart, rule_family="liang")).execute(date(2027, 1, 1), 9)
        recognition_chart = chart_from_datetime(datetime(1990, 6, 15, 12), "女")
        Pipeline(recognition_chart).execute(date(2027, 1, 1))
        from ziwei_e.daily import Static
        from ziwei_e.topic_scan import scan_topics
        topic_static = Static(recognition_chart, PipelineConfig.from_chart(recognition_chart))
        scan_topics(topic_static)
        with tempfile.TemporaryDirectory() as directory:
            workbench = Workbench(Path(directory))
            p = workbench.handle("/workbench/save",
                                 {"name": "合成", "date": "2000-06-15 12:00", "gender": "女"})["id"]
            chart = chart_from_datetime(datetime(2000, 6, 15, 12), "女")
            cfg = PipelineConfig.from_chart(chart)
            workbench.handle("/workbench/chart", {"profile": p})
            start = date(2027, 1, 1)
            run = workbench.store.prepare(p, chart, cfg, start, start + timedelta(days=70), True)
            workbench.store.compute(run, chart, cfg)
            workbench.store.get(run, start, "子")
            workbench.store.search(run, "rule", "D01", start, start)
            for offset in range(0, 70, 7):
                workbench.store.related_to_record(run, workbench.store.get(run, start + timedelta(days=offset)))
            from ziwei_e.topics import resolve_topic
            workbench.store.topic_timeline(run, resolve_topic(chart, "career"), start,
                                           start + timedelta(days=70))
            workbench.store.topic_query(run, "wealth", start, start + timedelta(days=70),
                                        chart=chart, cfg=cfg)
            workbench.store.topic_record(run, "wealth", start, "日", chart=chart, cfg=cfg)
            workbench.handle("/workbench/topics", {})
    tests = subprocess.run([sys.executable, "-m", "pytest", "-o", "addopts=", "--collect-only", "-q"],
                           cwd=ROOT, check=True, capture_output=True, text=True).stdout.splitlines()
    tests = {line.removeprefix("tests/").split("[", 1)[0]
             for line in tests if line.startswith("tests/") and "::" in line}
    counts = tracker.report()
    reg = registry()["techniques"]
    keys = ("calls", "evaluated", "not_applicable", "fired", "not_fired",
            "proof", "composite", "temporal", "narrative")
    implementations = [{"id": c.id, "name": c.name, "status": "implemented" if COMPOSITE_ACTIVATION[c.id] else "blocked", "module": "compose.evaluate",
                        "source": c.source, "requires": list(c.required)}
                       for c in SPECS]
    implementations.extend([
        {"id":"D20", "name":"共宗双宫参照", "status":"implemented", "module":"advanced.add_verified",
         "source":"梁若瑜公开原文", "test_ref":"test_advanced_pass.py::test_source_pairings_require_liang_setting"},
        {"id":"D21", "name":"生年科与来因宫双条件", "status":"implemented", "module":"advanced.recognition_premises",
         "source":"许铨仁公开讲课整理", "test_ref":"test_advanced_pass.py::test_both_recognition_conditions"}])
    provenance = json.loads((ROOT / "ziwei_e/data/provenance.json").read_text())
    checks = {rid: {"positive":"test_workbench_06.py::test_independent_hourly_chain_activation",
                    "negative":"test_workbench_06.py::test_transfer_premises"}
              for rid in ("D14", "D16", "D17")}
    checks.update({
        "D06": {"positive":"test_reference_rules.py::test_reference_d06_yingqi_position",
                "boundary":"test_advanced_pass.py::test_timing_identity_retains_source_star_and_decade",
                "exception":"test_advanced_pass.py::test_decade_absence_both_edges"},
        "D20": {"positive":"test_advanced_pass.py::test_source_pairings_require_liang_setting",
                "negative":"test_advanced_pass.py::test_source_pairings_require_liang_setting"},
        "D21": {"positive":"test_advanced_pass.py::test_both_recognition_conditions",
                "negative":"test_advanced_pass.py::test_both_recognition_conditions"},
        "T064": {"positive":"test_workbench_regression.py::test_temporal_turn_keeps_prior_state",
                 "negative":"test_advanced_pass.py::test_related_between_non_adjacent_periods_and_granularities"},
    }
    )
    rows = []
    for item in [*reg, *implementations]:
        tracking = item.get("track_id", item["id"])
        entry = {**item, "track_id": tracking, **{k: counts.get(tracking, {}).get(k, 0) for k in keys}}
        row_source = provenance.get(item["id"], provenance.get(tracking))
        entry["verification"] = row_source or {"level":"原登记引用；本轮未逐式独立校勘",
                                                "source":item.get("source",""),
                                                "limit":"只有显示的测试与运行证据计入本轮验收。"}
        scope = {**ATOMIC_ACTIVATION, **COMPOSITE_ACTIVATION}.get(tracking)
        if scope is not None:
            entry["activation_layers"] = list(scope)
            entry["hourly_applicable"] = "流时" in scope
        if item["id"] in targeted:
            entry["targeted_receipt"] = targeted[item["id"]]
        entry["integrated_subrules"] = {"T055":["D15"], "T059":["D20"], "T060":["D21"], "T062":["D14","D16","D17"]}.get(item["id"], [])
        entry["layers_observed"] = counts.get(tracking, {}).get("scopes", [])
        entry["role"] = ("integrated_rule" if tracking.startswith(("D", "C")) else
                         "observed_operator" if entry["calls"] else "registered")
        entry["test_categories"] = {k:v for k,v in checks.get(tracking,{}).items() if v in tests}
        ref = entry.get("test_ref")
        entry["test_collected"] = bool(ref and ref in tests)
        entry["test_in_release"] = entry["test_collected"]
        rows.append(entry)
    known = {"registered": len(reg), "with_calls": sum(bool(r["calls"]) for r in rows[:len(reg)]),
             "audited_legacy_paths": len(targeted), "implemented_declared": sum(r["status"] == "implemented" for r in reg),
             "compositions_fired": [r["id"] for r in rows[len(reg):] if r["fired"] and r["id"].startswith("C")]}
    out = {"version": registry()["version"], "workload": "80 years daily; 540 double-hour slots across five schools; storage smoke",
           "measurement": "calls at marked operations; only actual D/C proof emissions are asserted, not original-text fidelity",
           "summary": known, "rows": rows, "raw_counters": counts, "legacy_targeted_receipts": targeted}
    path = ROOT / "docs"
    (path / "coverage.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    lines = ["# 规则与运行覆盖", "",
             "样本为合成命盘的一套 80 年逐日推演、五套四化表的 540 个时辰及存盘查询。",
             "声明状态来自注册表。运行次数只反映本次样本经过的埋点。D/C 规则分开记录条件、证据、组合引用与叙述。",
             "旧套件的私有盘输入换为合成样本，保留测试标识。21 项专项运行回执见 coverage.json 及 LEGACY_COVERAGE.md。",
             "", f"注册 {known['registered']} 项，声明完整 {known['implemented_declared']} 项，"
             f"主运行样本覆盖 {known['with_calls']} 个注册埋点，另逐项核对 21 个历史零调用条目。", "",
             "| ID | 技法 | 状态 | 来源 | 调用 | 判定 | 不适用 | 成立 | 证据 | 组合引用 | 跨期 | 叙述 | 测试 |",
             "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for row in rows:
        source = row.get("source", "").replace("|", "／").replace("\n", " ")
        tested = row.get("test_ref") or "—"
        if row["test_collected"] and not row["test_in_release"]:
            tested += "（本地旧套件）"
        elif tested != "—" and not row["test_collected"]:
            tested += "（引用未收集）"
        ident = row["id"] if row["track_id"] == row["id"] else row["id"] + "/" + row["track_id"]
        lines.append(f"| {ident} | {row['name']} | {row['status']} | {source} | {row['calls']} | "
                     f"{row['evaluated']} | {row['not_applicable']} | {row['fired']} | {row['proof']} | "
                     f"{row['composite']} | {row['temporal']} | {row['narrative']} | {tested} |")
    (path / "RUNTIME_COVERAGE.md").write_text("\n".join(lines) + "\n")
    print(json.dumps(known, ensure_ascii=False))


if __name__ == "__main__":
    main()
