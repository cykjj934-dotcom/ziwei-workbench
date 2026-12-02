"""Instrument representative phase boundaries in a separate benchmark process."""
from collections import defaultdict
from datetime import date, datetime
from functools import wraps
import json
from pathlib import Path
import tempfile
from time import perf_counter
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ziwei_e import compose, daily, horizon, narrative
from ziwei_e.chart import chart_from_datetime
from ziwei_e.pipeline import Pipeline, PipelineConfig


def main():
    metrics = defaultdict(lambda: {"seconds": 0.0, "calls": 0})

    def watch(owner, attr, key):
        original = getattr(owner, attr)

        @wraps(original)
        def timed(*args, **kwargs):
            start = perf_counter()
            try:
                return original(*args, **kwargs)
            finally:
                metrics[key]["seconds"] += perf_counter() - start
                metrics[key]["calls"] += 1
        setattr(owner, attr, timed)

    watch(Pipeline, "execute", "slot_total_includes_phases")
    watch(Pipeline, "_proof_graph", "proof")
    watch(daily.Static, "evaluate", "atomic_rules")
    watch(compose, "evaluate", "compositions")
    watch(daily, "explain", "structured_explanation")
    watch(narrative, "build", "narrative")
    watch(horizon, "encode", "json_serialization")
    start, end = date(2027, 1, 1), date(2027, 12, 31)
    c = chart_from_datetime(datetime(2000, 6, 15, 12), "女")
    cfg = PipelineConfig.from_chart(c)
    with tempfile.TemporaryDirectory(dir=ROOT, prefix="ziwei-phases-") as directory:
        h = horizon.Horizon(Path(directory) / "bench.sqlite3")
        profile = h.save_profile("合成盘", {"date": "2000-06-15 12:00", "gender": "女"})
        run = h.prepare(profile, c, cfg, start, end, True)
        clock = perf_counter()
        status = h.compute(run, c, cfg)
        total = perf_counter() - clock
        assert status["complete"]
    report = {"days": status["days"], "slots": status["days"] * 13,
              "timings": metrics, "elapsed_with_store_seconds": total,
              "serialization_compression_and_storage_seconds":
                  total - metrics["slot_total_includes_phases"]["seconds"]}
    (ROOT / "docs" / "benchmark-phases.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
