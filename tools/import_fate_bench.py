"""离线导入 fate-bench 公开数据集到本地案例库（只取紫微盘，八字剔除）。

纪律：
- 死亡/疾病/灾劫/官非/外貌/笼统运势类按边界排除出输出层，仅留在 excluded.jsonl 备查。
- 性格/外貌类为传统取象，不是客观识别，标 reference_only。
- official 答案优先；third-party 答案在记录中保留 provenance 标记，不作定论。
- 本脚本只读第三方仓库原始 JSON，不联网；产物落在 ziwei_e/data/benchmark/。

用法：
    .venv/bin/python tools/import_fate_bench.py \
        --source ../04_第三方源码库_repos/fate-bench/data
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# 类别 → 一级主题；None 表示该类别按边界排除
CATEGORY_TOPIC: dict[str, str | None] = {
    "婚姻": "marriage",
    "财运": "wealth",
    "事业": "career",
    "学业": "career",
    "子女": "children",
    "家庭": "home",
    "性格": "self",
    "朋友": "friends",
    "人际": "friends",
    "手足": "siblings",
    "长辈": "elders",
    "外出": "travel",
    "健康": None,
    "灾劫": None,
    "官非": None,
    "外貌": None,
    "运势": None,
}

# 命中即按边界排除出输出层（死亡/疾病/灾劫等），与类别标签无关
EXCLUSION_KEYWORDS = ("身亡", "死亡", "去世", "仙逝", "病故", "病逝", "疾病", "罹",
                      "災劫", "灾劫", "破相", "意外", "兇", "凶禍")

from ziwei_e import ontology, recognition  # noqa: E402

EVENT_KEYWORDS = recognition.EVENT_KEYWORDS

# 主题内合法事件白名单（与 ontology.EVENTS 对齐，防止关键词跨主题误配）
TOPIC_EVENTS: dict[str, set[str]] = {}
for ev in ontology.EVENTS:
    TOPIC_EVENTS.setdefault(ev.topic_id, set()).add(ev.event_id)

REFERENCE_ONLY_CATEGORIES = {"性格", "外貌"}


def _event_id_for(question: str, topic_id: str | None) -> str | None:
    if not topic_id:
        return None
    q = question or ""
    for event_id, kws in EVENT_KEYWORDS.items():
        if event_id in TOPIC_EVENTS.get(topic_id, set()) and any(k in q for k in kws):
            return event_id
    return None


def _boundary(category: str | None, topic_id: str | None, question: str = "") -> tuple[str, str | None]:
    if any(k in (question or "") for k in EXCLUSION_KEYWORDS):
        return "excluded", "death_or_harm"
    if topic_id is None:
        return "excluded", "category_out_of_scope"
    if category in REFERENCE_ONLY_CATEGORIES:
        return "reference_only", "symbol_projection"
    return "output", None


def _ziwei_snapshot(charts: dict | None) -> dict | None:
    if not charts:
        return None
    zt = charts.get("ziwei")
    if not zt:
        return None
    # 只保留紫微盘体，八字盘整体剔除
    return {
        "soul": zt.get("soul"),
        "body": zt.get("body"),
        "five_elements_class": zt.get("five_elements_class"),
        "palaces": zt.get("palaces", []),
    }


def _birth(birth_info: dict | None, resolved: dict | None = None) -> dict:
    if not birth_info:
        return {}
    hour = birth_info.get("clock_hour")
    minute = birth_info.get("clock_minute")
    if resolved and resolved.get("hour") is not None:
        hour, minute = resolved.get("hour"), resolved.get("minute", 0)
    return {
        "calendar_type": birth_info.get("calendar_type"),
        "year": birth_info.get("year"),
        "month": birth_info.get("month"),
        "day": birth_info.get("day"),
        "shichen": birth_info.get("shichen"),
        "hour_start": birth_info.get("hour_start"),
        "hour_end": birth_info.get("hour_end"),
        "hour": hour,
        "minute": minute,
        "gender": birth_info.get("gender"),
        "location": birth_info.get("location"),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, help="fate-bench data 目录")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    src = Path(args.source)
    out = Path(args.out) if args.out else ROOT / "ziwei_e" / "data" / "benchmark"
    out.mkdir(parents=True, exist_ok=True)

    provenance: dict[str, str] = {}
    qa_path = src / "hkjfma_qa.json"
    if qa_path.exists():
        for q in json.loads(qa_path.read_text(encoding="utf-8")):
            provenance[q["id"]] = q.get("answer_provenance") or "unknown"

    rows = [json.loads(line) for line in (src / "fate_bench.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]

    kept, excluded = [], []
    cat_counter = Counter()
    boundary_counter = Counter()
    topic_counter = Counter()
    missing_ziwei = 0

    for r in rows:
        category = r.get("category")
        question = r.get("question", "")
        topic_id = CATEGORY_TOPIC.get(category, None)
        event_id = _event_id_for(question, topic_id)
        boundary, excl_reason = _boundary(category, topic_id, question)
        zt = _ziwei_snapshot(r.get("charts"))
        if zt is None:
            missing_ziwei += 1
        record = {
            "question_id": r.get("id"),
            "case_id": r.get("case_id"),
            "source": r.get("source"),
            "year": r.get("year"),
            "edition": r.get("edition"),
            "master": r.get("master"),
            "provenance": provenance.get(r.get("id"), "unknown"),
            "category_raw": category,
            "topic_id": topic_id,
            "event_id": event_id,
            "boundary": boundary,
            "exclusion_reason": excl_reason,
            "question": question,
            "question_en": r.get("question_en"),
            "options": r.get("options", []),
            "answer": r.get("answer"),
            "birth": _birth(r.get("birth_info"), r.get("resolved_time")),
            "ziwei": zt,
            "source_url": r.get("source_url"),
        }
        cat_counter[category or "未标注"] += 1
        boundary_counter[boundary] += 1
        if topic_id:
            topic_counter[topic_id] += 1
        (excluded if boundary == "excluded" else kept).append(record)

    with (out / "cases.jsonl").open("w", encoding="utf-8") as f:
        for rec in kept:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    with (out / "excluded.jsonl").open("w", encoding="utf-8") as f:
        for rec in excluded:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    manifest = {
        "dataset": "fate-bench",
        "source_repo": "https://github.com/shunshi-ai/fate-bench",
        "license": "数据 CC BY 4.0；代码 MIT（以原仓库 LICENSE 为准）",
        "total_rows": len(rows),
        "kept": len(kept),
        "excluded": len(excluded),
        "missing_ziwei_chart": missing_ziwei,
        "boundary_counts": dict(boundary_counter),
        "category_counts": dict(cat_counter),
        "topic_counts": dict(topic_counter),
        "boundary_policy": {
            "output": "可进入检索与案例对照；结论仍须本地内核证据支撑",
            "reference_only": "传统取象参考，不作客观人物/性格识别",
            "excluded": "健康/灾劫/官非/外貌/笼统运势，仅备查，不进软件输出",
        },
        "provenance_policy": "official 答案优先；third-party 仅作旁证；answer 为竞赛题选项，不构成断语",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
