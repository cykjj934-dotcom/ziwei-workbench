"""跨主题确定性扫描：对每个独立定义的主题分别立透镜、推理、建核。

不调用 LLM；主题集合来自 topics.TOPICS 注册表。各主题独立计算，互不借用太极。
"""
from __future__ import annotations

from .topics import TOPICS, resolve_topic
from .topic_reason import TopicReasoner
from .kernel import KernelBuilder


def scan_topics(static, *, topic_ids=None, max_depth: int | None = None) -> list[dict]:
    """返回每个主题的透镜、推理结果与符号核（可序列化 dict）。"""
    reasoner = TopicReasoner(static)
    builder = KernelBuilder(static)
    ids = topic_ids or [t.topic_id for t in TOPICS]
    out = []
    for topic_id in ids:
        lens = resolve_topic(static.chart, topic_id)
        reasoning = reasoner.reason(lens, max_depth=max_depth)
        kernel = builder.build(lens, reasoning)
        out.append({"topic_id": topic_id, "lens": lens.to_dict(),
                    "reasoning": reasoning.to_dict(), "kernel": kernel.to_dict()})
    return out
