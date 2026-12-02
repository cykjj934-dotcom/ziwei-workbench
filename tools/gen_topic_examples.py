"""Generate anonymous topic-lens / kernel / activation proof examples for the 0.9 archive."""
import json
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ziwei_e.chart import chart_from_datetime
from ziwei_e.config import PipelineConfig
from ziwei_e.daily import Static
from ziwei_e.topic_scan import scan_topics
from ziwei_e.topic_engine import TopicEngine
from ziwei_e.pipeline import Pipeline


def main():
    chart = chart_from_datetime(datetime(2008, 12, 17, 14, 7), "男")
    cfg = PipelineConfig.from_chart(chart)
    static = Static(chart, cfg)
    results = scan_topics(static, topic_ids=["wealth", "marriage", "home", "health"])
    payload = {
        "profile": "synthetic",
        "note": "符号核为确定性证据结构；输出是象义候选与条件，不是现实事件断言。",
        "topics": [],
        "activation_example": None,
    }
    for row in results:
        kernel = row["kernel"]
        payload["topics"].append({
            "topic_id": row["topic_id"],
            "lens": row["lens"],
            "counts": row["reasoning"]["counts"],
            "count_basis": row["reasoning"]["count_basis"],
            "positive_proofs": kernel["positive_proofs"],
            "negative_proofs": kernel["negative_proofs"],
            "unresolved": kernel["unresolved"],
            "school_audit": kernel["school_audit"],
        })
    engine = TopicEngine(chart, cfg)
    rec = Pipeline(chart, cfg).execute(date(2027, 1, 15)).to_dict()
    payload["activation_example"] = engine.activate("wealth", rec)
    out = ROOT / "docs" / "examples" / "topic-kernel.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"written {out} ({len(payload['topics'])} topics)")


if __name__ == "__main__":
    main()
