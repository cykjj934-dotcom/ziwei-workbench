"""Run one workload in a fresh process. Examples and metrics contain synthetic inputs."""
import argparse
from datetime import date, datetime
import json
from pathlib import Path
import platform
import resource
import statistics
import sys
import tempfile
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ziwei_e.chart import chart_from_datetime
from ziwei_e.horizon import Horizon, VERSION
from ziwei_e.pipeline import Pipeline, PipelineConfig


def timed_queries(store, run, days, slot):
    times = []
    for d in days:
        start = perf_counter()
        assert store.get(run, d, slot)["slot"] == slot
        times.append(1000 * (perf_counter() - start))
    return {"p50": statistics.median(times), "p95": sorted(times)[int(len(times) * .95)],
            "max": max(times)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("daily", "hourly"))
    parser.add_argument("--days", type=int, default=29220)
    args = parser.parse_args()
    hourly = args.mode == "hourly"
    start = date(2000, 6, 15)
    days = [date.fromordinal(start.toordinal() + i) for i in range(args.days)]
    end = days[-1]
    with tempfile.TemporaryDirectory(prefix="ziwei-bench-", dir=ROOT) as temp:
        filename = Path(temp) / "test.sqlite3"
        t = perf_counter()
        chart = chart_from_datetime(datetime(2000, 6, 15, 12), "女")
        cfg = PipelineConfig.from_chart(chart)
        startup = perf_counter() - t
        core = None
        if not hourly:
            t = perf_counter()
            engine = Pipeline(chart, cfg, start, end)
            for d in days:
                slot = engine.execute(d)
                assert slot.proof and slot.explanation["narrative"]["sections"]
            core = perf_counter() - t
        store = Horizon(filename)
        profile = store.save_profile("合成示例", {"birth": "2000-06-15 12:00", "gender": "女"})
        run = store.prepare(profile, chart, cfg, start, end, hourly)
        t = perf_counter()
        status = store.compute(run, chart, cfg)
        persistence = perf_counter() - t
        assert status["complete"]
        with store.connect() as db:
            count = db.execute("SELECT count(*) FROM results WHERE run=?", (run,)).fetchone()[0]
            assert count == len(days) * (13 if hourly else 1)
        del store
        t = perf_counter()
        store = Horizon(filename)
        assert store.status(run) == status
        reopen = perf_counter() - t
        t = perf_counter()
        first = store.get(run, end, "亥" if hourly else "日")
        cold = 1000 * (perf_counter() - t)
        warm = timed_queries(store, run, days[::max(1, len(days)//150)], "亥" if hourly else "日")
        examples = {"profile": "synthetic", "range": status,
                    "timeline": store.timeline(run),
                    "first": store.get(run, start), "last": first,
                    "sample": store.get(run, days[len(days)//2], "午" if hourly else "日")}
        (ROOT / "docs" / "examples" / f"80yr-{args.mode}.json").write_text(
            json.dumps(examples, ensure_ascii=False, indent=2), encoding="utf-8")
        report = {"format": VERSION, "mode": args.mode, "hardware": platform.platform(),
                  "python": platform.python_version(), "cold_process": True,
                  "restart_test": "fresh connection; OS page cache retained",
                  "storage": "external APFS workspace", "rows": count, "days": args.days,
                  "daily_rows": args.days, "hour_rows": count - args.days,
                  "chart_seconds": startup, "core_daily_seconds": core,
                  "full_inference_and_persist_seconds": persistence, "reopen_seconds": reopen,
                  "first_after_reopen_ms": cold, "indexed_query_ms": warm,
                  "database_bytes": filename.stat().st_size,
                  "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss *
                  (1 if sys.platform == "darwin" else 1024), "llm_calls": 0}
        print(json.dumps(report, indent=2), flush=True)
        (ROOT / "docs" / f"benchmark-{args.mode}.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
