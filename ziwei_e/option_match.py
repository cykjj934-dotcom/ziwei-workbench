"""选项归类与候选排序（本地纯文本 + 结构倾向匹配）。

自用工具：把问答选项按关键词归入二级事件类别，结合本命结构倾向（outcome.lean）
与候选时间窗口给出排序。纪律：
- 归类只做文本关键词匹配与既有结构对照，不反推未在盘上的新规则；
- 排序分数是传统语境下的相对契合度，不是概率，也不保证选中项；
- 健康/外伤/寿元类选项单独打标签，按传统符号匹配参与排序，但不作医学诊断、不定死亡时间。
"""
from __future__ import annotations

import re

from . import ontology, recognition

_POSITIVE_WORDS = (
    "得財", "得财", "進財", "进财", "賺錢", "赚钱", "大賺", "大赚", "創業", "创业",
    "升職", "升职", "晉升", "晋升", "錄取", "录取", "買房", "买房", "成家", "結婚",
    "结婚", "合夥", "合伙", "得子", "生子", "順利", "順遂", "增權", "增权", "得到",
)
_NEGATIVE_WORDS = (
    "破財", "破财", "分手", "離婚", "离婚", "辭職", "辞职", "失業", "失业",
    "被騙", "被骗", "呃錢", "凶", "離開", "离开", "受傷", "受伤", "爭吵", "争吵",
    "是非", "官司", "官符", "破耗", "挫折", "冷落", "孤", "重病", "病危", "疾病", "殘", "残",
    "病", "不適", "不适", "劫数", "劫數", "外傷", "外伤", "車禍", "车祸", "血光",
)
_HEALTH_TAG_WORDS = (
    "死亡", "喪", "丧", "殘", "残", "重病", "疾病", "生病", "車禍", "车祸", "血光",
    "災難", "灾难", "病危", "壽", "寿元", "壽命", "寿命", "受傷", "受伤", "外傷", "外伤", "病", "血光",
)
_YEAR_RE = re.compile(r"(?:19|20)\d{2}|[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]")

_KW_EVENT: dict[str, str] = {
    kw: event_id for event_id, kws in recognition.EVENT_KEYWORDS.items() for kw in kws
}
_EVENT_TOPIC: dict[str, str] = {e.event_id: e.topic_id for e in ontology.EVENTS}


def _match_events(text: str) -> list[str]:
    return list(dict.fromkeys(eid for kw, eid in _KW_EVENT.items() if kw in text))


def categorize_option(text: str) -> dict:
    t = text or ""
    events = _match_events(t)
    polarity = "neutral"
    negative = any(w in t for w in _NEGATIVE_WORDS)
    positive = any(w in t for w in _POSITIVE_WORDS)
    if negative and positive:
        polarity = "mixed"
    elif negative:
        polarity = "negative"
    elif positive:
        polarity = "positive"
    health_tag = any(w in t for w in _HEALTH_TAG_WORDS)
    years = _YEAR_RE.findall(t)
    return {
        "category_events": events,
        "polarity": polarity,
        "health_tag": health_tag,
        "year_tags": years,
    }


def rank_options(options: list[dict], result: dict, *, benchmark=False) -> dict:
    """对选项排序。options: [{letter, text}]；result 为协议结果对象。"""
    outcome = result.get("outcome", {})
    lean = outcome.get("lean", "undetermined")
    result_topic = result["topic"]
    window_years = {
        (w.get("start") or "")[:4] for w in result.get("timing", {}).get("candidate_windows", [])
        if w.get("start")
    }
    ranking: list[dict] = []
    for opt in options or []:
        text = opt.get("text", "")
        cat = categorize_option(text)
        score = 0
        reasons: list[str] = []
        if cat["category_events"]:
            score += 2
            reasons.append(f"类别命中：{'/'.join(cat['category_events'])}")
            if any(_EVENT_TOPIC.get(e) == result_topic for e in cat["category_events"]):
                score += 1
                reasons.append("类别属于当前主题")
        if cat["year_tags"]:
            hit_year = any(y[:4] in window_years or y in "".join(window_years)
                           for y in cat["year_tags"])
            if hit_year:
                score += 2
                reasons.append("年份落在候选窗口")
            else:
                reasons.append("年份未落在候选窗口")
        if lean == "favorable" and cat["polarity"] == "positive":
            score += 1
            reasons.append("倾向与正向事项一致")
        elif lean == "unfavorable" and cat["polarity"] == "negative":
            score += 1
            reasons.append("倾向与反向事项一致")
        elif cat["polarity"] != "neutral" and (
            (lean == "favorable" and cat["polarity"] == "negative")
            or (lean == "unfavorable" and cat["polarity"] == "positive")):
            score -= 1
            reasons.append("倾向与事项极性相反")
        eligible = (not cat["health_tag"] and
                    any(_EVENT_TOPIC.get(e) == result_topic for e in cat["category_events"]))
        if cat["health_tag"]:
            reasons.append("健康/外伤/寿元条款仅作传统结构分类")
        if not eligible:
            score = 0
        ranking.append({
            "letter": opt.get("letter"), "text": text,
            "category_events": cat["category_events"], "polarity": cat["polarity"],
            "health_tag": cat["health_tag"], "year_tags": cat["year_tags"],
            "score": score, "eligible": eligible, "reasons": reasons,
        })
    ranking.sort(key=lambda r: (-r["score"], str(r["letter"])))
    eligible = [row for row in ranking if row["eligible"] and row["score"] > 0]
    top = (eligible[0]["letter"] if benchmark and eligible and
           (len(eligible) == 1 or eligible[0]["score"] > eligible[1]["score"]) else None)
    return {
        "ranking": ranking,
        "top_letter": top,
        "note": "按专题整理选项及其传统取象，答案栏保留待核。",
    }
