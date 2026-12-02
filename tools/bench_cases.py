"""离线基准校验：把本地导入的 fate-bench 案例与引擎排盘结果对照。

只做**结构层**核对（命宫身宫主星、五行局是否与基准盘一致），并统计本命符号核
在各主题是否产生正向证明；不做应期/答案对错评分（竞赛选项是旁证，且多数开放题
未归类到二级事件）。

用法：
    .venv/bin/python tools/bench_cases.py
产物：docs/benchmark-cases.json
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ziwei_e.chart import chart_from_datetime  # noqa: E402
from ziwei_e.config import PipelineConfig  # noqa: E402
from ziwei_e.topic_engine import TopicEngine  # noqa: E402

CASES = ROOT / "ziwei_e" / "data" / "benchmark" / "cases.jsonl"
OUT = ROOT / "docs" / "benchmark-cases.json"


def _birth_dt(b: dict) -> datetime | None:
    try:
        year, month, day = b["year"], b["month"], b["day"]
        if b.get("hour") is not None:
            hour, minute = int(b["hour"]), int(b.get("minute") or 0)
        else:
            hour = ((b.get("hour_start") or 12) + (b.get("hour_end") or 13)) // 2
            minute = 30
        return datetime(year, month, day, hour, minute)
    except (KeyError, TypeError, ValueError):
        return None


def main() -> None:
    recs = [json.loads(line) for line in CASES.read_text(encoding="utf-8").splitlines() if line.strip()]
    results: list[dict] = []
    stats = {"total": len(recs), "computable": 0, "soul_match": 0, "body_match": 0,
             "ju_match": 0, "with_proofs": 0, "errors": 0, "skipped": 0}

    for rec in recs:
        b = rec.get("birth") or {}
        zt = rec.get("ziwei") or {}
        dt = _birth_dt(b) if b.get("calendar_type") == "solar" else None
        if dt is None or not b.get("gender"):
            stats["skipped"] += 1
            results.append({"question_id": rec["question_id"], "status": "skipped",
                            "reason": "birth incomplete or non-solar"})
            continue
        try:
            # 公开基准盘（iztro 等）按立春换年；对照口径统一用 lichun，
            # 避免春节前后出生者被正月初一口径误排年干支。
            chart = chart_from_datetime(dt, b["gender"], year_divide="lichun")
            cfg = PipelineConfig.from_chart(chart, rule_family="compiled",
                                            compatibility_policy="documented")
            soul_ok = chart.soul_star == zt.get("soul")
            body_ok = chart.body_star == zt.get("body")
            ju_ok = chart.ju_name == zt.get("five_elements_class")
            proofs = 0
            topic = rec.get("topic_id")
            if topic:
                summary = TopicEngine(chart, cfg).natal_summary(topic)
                proofs = len(summary["kernel"].get("positive_proofs", []))
            stats["computable"] += 1
            stats["soul_match"] += int(soul_ok)
            stats["body_match"] += int(body_ok)
            stats["ju_match"] += int(ju_ok)
            stats["with_proofs"] += int(proofs > 0)
            results.append({
                "question_id": rec["question_id"], "topic_id": topic,
                "event_id": rec.get("event_id"), "status": "ok",
                "soul_match": soul_ok, "body_match": body_ok, "ju_match": ju_ok,
                "positive_proofs": proofs,
                "provenance": rec.get("provenance"),
            })
        except Exception as exc:  # 单盘失败不打断整批
            stats["errors"] += 1
            results.append({"question_id": rec["question_id"], "status": "error",
                            "reason": str(exc)})

    n = stats["computable"] or 1
    report = {
        "stats": stats,
        "concordance": {
            "soul_star": round(stats["soul_match"] / n, 4),
            "body_star": round(stats["body_match"] / n, 4),
            "five_elements_ju": round(stats["ju_match"] / n, 4),
            "natal_proofs_present": round(stats["with_proofs"] / n, 4),
        },
        "note": "结构层对照；不含应期与答案评分。对照口径为立春换年（lichun）；基准盘未校正真太阳时。",
        "cases": results,
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"stats": stats, "concordance": report["concordance"]},
                      ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
