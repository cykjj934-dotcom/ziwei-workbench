"""Compare the text/structure option baseline with competition answer labels.

This reports abstention and all attempted answers. Source rows remain external to
the report, and the answer label is read only after the option scores are produced.
"""
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ziwei_e import option_match, orchestrator, ontology
from ziwei_e.chart import chart_from_datetime
from ziwei_e.config import PipelineConfig
from ziwei_e.topic_engine import TopicEngine
from bench_cases import _birth_dt, CASES


def main():
    excluded = Counter()
    results = []
    seen = set()

    for rec in (json.loads(line) for line in CASES.read_text().splitlines() if line.strip()):
        options = rec.get("options") or []
        topic, event = rec["topic_id"], rec.get("event_id")
        if rec["provenance"] != "official" or rec["boundary"] != "output":
            excluded["outside_official_output"] += 1
            continue
        if not event or ontology.describe_event(event)["topic_id"] != topic:
            excluded["no_specific_event_label"] += 1
            continue
        if not options or topic == "health" or any(option_match.categorize_option(opt["text"])["health_tag"] for opt in options):
            excluded["missing_options_or_abstract_only"] += 1
            continue
        birth = rec["birth"]
        if birth.get("calendar_type") != "solar" or not (dt := _birth_dt(birth)) or not birth.get("gender"):
            excluded["unusable_chart_input"] += 1
            continue
        key = re.sub(r"[\W_]+", "", rec["question"].casefold())
        signature = (key, tuple(sorted(re.sub(r"[\W_]+", "", opt["text"].casefold()) for opt in options)))
        if signature in seen:
            excluded["duplicate_text_and_options"] += 1
            continue
        seen.add(signature)
        chart = chart_from_datetime(dt, birth["gender"], year_divide="lichun")
        cfg = PipelineConfig.from_chart(chart)
        engine = TopicEngine(chart, cfg)

        class NatalOnly:
            def topic_natal(self, _, topic_id, **unused):
                return engine.natal_summary(topic_id)

        report = orchestrator.analyze(NatalOnly(), chart=chart, cfg=cfg, topic_id=topic,
                                     event_type=event, profile="benchmark")
        actual = option_match.rank_options(options, report, benchmark=True)["top_letter"]
        expected = rec["answer"].strip().upper()
        if expected not in {opt["letter"] for opt in options}:
            excluded["unusable_answer_label"] += 1
            continue
        results.append({"question_id": rec["question_id"], "topic": topic, "event_type": event,
                        "choices": len(options), "answer": expected, "baseline_choice": actual,
                        "correct": None if actual is None else actual == expected})
    attempted = [r for r in results if r["baseline_choice"] is not None]
    correct = sum(r["correct"] is True for r in attempted)
    report = {
        "source_sha256": hashlib.sha256(CASES.read_bytes()).hexdigest(),
        "scope": "已导入的官方题目标签；含混合赛题，使用本命结构和选项文本；无日期标签、未作为独立盲测。",
        "eligible": len(results), "attempted": len(attempted), "abstained": len(results) - len(attempted),
        "correct": correct, "attempted_accuracy": correct / len(attempted) if attempted else None,
        "all_case_exact_match": correct / len(results) if results else None,
        "excluded": dict(excluded), "results": results,
    }
    (ROOT / "docs" / "benchmark-answers.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print({k: v for k, v in report.items() if k not in ("results",)})


if __name__ == "__main__":
    main()
