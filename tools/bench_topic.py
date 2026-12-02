"""0.9 主题感知 80 年负载独立基准（与既有 daily/hourly 基线分开计量）。

分三段，口径与限制如实记录：
- natal_kernel：12 主题本命透镜/多路径/符号核一次性构建（缓存不变量）。
- slot_activation：在已持久化的 80 年日槽上抽样做主题增量激活；本命核走缓存。
- range_query：全区间主题索引查询（分页）；这是索引激活匹配，不是完整时序推断。

示例与统计均基于合成生辰；确定性符号结构不代表现实事件断言。
"""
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
from ziwei_e.pipeline import PipelineConfig
from ziwei_e.topic_engine import TopicEngine
from ziwei_e.topics import TOPICS

DAYS_80 = 29220


def _stats(times):
    if not times:
        return {}
    return {"p50": statistics.median(times),
            "p95": sorted(times)[int(len(times) * 0.95)], "max": max(times),
            "mean": statistics.mean(times)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=DAYS_80)
    parser.add_argument("--sample", type=int, default=150)
    parser.add_argument("--iterations", type=int, default=20)
    args = parser.parse_args()

    start = date(2000, 6, 15)
    days = [date.fromordinal(start.toordinal() + i) for i in range(args.days)]
    end = days[-1]
    topic_ids = [t.topic_id for t in TOPICS]

    with tempfile.TemporaryDirectory(prefix="ziwei-topic-bench-", dir=ROOT) as temp:
        filename = Path(temp) / "topic.sqlite3"
        chart = chart_from_datetime(datetime(2000, 6, 15, 12), "女")
        cfg = PipelineConfig.from_chart(chart)

        # A. 本命符号核构建（不变量缓存）
        engine = TopicEngine(chart, cfg)
        natal_times = []
        for _ in range(args.iterations):
            t = perf_counter()
            for tid in topic_ids:
                engine.natal(tid)
            natal_times.append(1000 * (perf_counter() - t))

        # B. 80 年逐日推演与持久化（基线口径，单独计时）
        store = Horizon(filename)
        profile = store.save_profile("合成示例", {"date": "2000-06-15 12:00", "gender": "女"})
        run = store.prepare(profile, chart, cfg, start, end, False)
        t = perf_counter()
        status = store.compute(run, chart, cfg)
        persist_seconds = perf_counter() - t
        assert status["complete"]

        # C. 抽样槽位主题增量激活（本命核已缓存，只合并当期信号）
        sample_days = days[::max(1, len(days) // args.sample)]
        activation_times, activation_hits = [], 0
        for d in sample_days:
            for tid in topic_ids:
                t = perf_counter()
                rec = store.topic_record(run, tid, d, "日", chart=chart, cfg=cfg)
                activation_times.append(1000 * (perf_counter() - t))
                activation_hits += rec["activation"]["family"] == "topic_activation"

        # D. 全区间主题索引查询（分页；索引激活匹配，非完整时序推断）
        query_times, query_totals = [], {}
        for tid in topic_ids:
            t = perf_counter()
            q = store.topic_query(run, tid, start, end, limit=50, offset=0,
                                  chart=chart, cfg=cfg)
            query_times.append(1000 * (perf_counter() - t))
            query_totals[tid] = q["pagination"]["total"]

        report = {
            "format": VERSION,
            "component": "topic_engine + horizon.topic_query",
            "platform": platform.platform(), "python": platform.python_version(),
            "chart": "synthetic 2000-06-15 12:00 女",
            "days": args.days, "topics": len(topic_ids),
            "iterations": args.iterations, "sample_slots": len(sample_days) * len(topic_ids),
            "natal_kernel_ms_per_chart": _stats(natal_times),
            "persist_80yr_seconds": persist_seconds,
            "slot_activation_ms": _stats(activation_times),
            "activation_hits": activation_hits,
            "range_query_ms": _stats(query_times),
            "range_query_totals": query_totals,
            "query_note": "range_query 为 SQLite 索引层主题宫位匹配；完整单槽符号核见 slot_activation。",
            "llm_calls": 0,
            "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss *
                              (1 if sys.platform == "darwin" else 1024),
            "database_bytes": filename.stat().st_size,
        }
        print(json.dumps(report, indent=2), flush=True)
        (ROOT / "docs" / "benchmark-topic-scan.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
