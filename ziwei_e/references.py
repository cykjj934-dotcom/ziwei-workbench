"""Offline index of public Flying Star lessons and source-verification records."""
from functools import lru_cache
from pathlib import Path
import json

from .constants import HUA, PALACE_NAMES

_KIND = {"birth": "生年", "self": "自化", "flight": "飞宫"}


@lru_cache(maxsize=1)
def _data():
    return json.loads(Path(__file__).with_name("data").joinpath("reference_audit.json").read_text(encoding="utf-8"))


def _key(kind, origin, target, hua):
    return ":".join((kind, origin, target, hua))


def _label(kind, origin, target, hua):
    if kind == "birth":
        return f"生年{hua}坐{target}"
    if kind == "self":
        return f"{origin}自化{hua}"
    return f"{origin}化{hua}入{target}"


def audit(*, kind="", origin="", target="", hua="", only_missing=False):
    for value, choices in ((kind, _KIND), (origin, PALACE_NAMES), (target, PALACE_NAMES), (hua, HUA)):
        if value and value not in choices:
            raise ValueError(f"未知校勘筛选项 {value!r}")
    data = _data()
    rows = []
    totals = {name: {"indexed": 0, "verified": 0} for name in _KIND}
    for landing in PALACE_NAMES:
        for transformation in HUA:
            for form, source in (("birth", ""), *(("self" if p == landing else "flight", p)
                                                   for p in PALACE_NAMES)):
                key = _key(form, source, landing, transformation)
                receipt = data["headings"].get(key)
                meaning = data["readings"].get(key)
                totals[form]["indexed"] += 1
                totals[form]["verified"] += receipt is not None
                if ((kind and kind != form) or (origin and source != origin)
                        or (target and landing != target) or (hua and transformation != hua)
                        or (only_missing and receipt)):
                    continue
                rows.append({"key": key, "label": _label(form, source, landing, transformation),
                             "kind": _KIND[form], "origin": source, "target": landing, "hua": transformation,
                             "status": "verified" if receipt else "unverified",
                             "source": data["lessons"].get(receipt),
                             "source_scope": data["source_scopes"].get(key),
                             "reading": meaning["meaning"] if meaning else None})
    return {"totals": totals, "rows": rows, "book": data["book"], "qipu": data["qipu"],
            "cases": data["cases"], "calendars": data["calendars"],
            "semantic_readings": len(data["readings"])}


def chart_readings(static):
    """Assess physical birth, self and directed-flight identities before reading."""
    if not static.cfg.permits("liang"):
        return {}
    data = _data()
    chart = static.chart
    by_topic = {}

    def add(kind, origin, landing, hua, star, hop=None):
        if not landing:
            return
        a = chart.palaces[origin].name if origin else ""
        b = chart.palaces[landing].name
        key = _key(kind, a, b, hua)
        rule = data["readings"].get(key)
        if not rule:
            return
        doc = data["lessons"][rule.get("lesson") or data["headings"][key]]
        entry = {"subrule": rule.get("id", f"T056-{key}"), "family": "liang", "layer": "本命",
                 "kind": _KIND[kind], "hua": hua, "star": star, "from": origin,
                 "target": landing, "palace": b, "label": _label(kind, a, b, hua),
                 "meaning": rule["meaning"], "source": doc["url"], "source_title": doc["title"]}
        if hop:
            entry["proof"] = [hop.to_dict()]
        for topic in rule["topics"]:
            by_topic.setdefault(topic, []).append(entry)
        if rule.get("same_star_ji") and hop:
            for ji in static.fg.flights_by_hua("忌"):
                if ji.source != origin and (ji.target, ji.star) == (landing, star):
                    extra = {**entry, **rule["same_star_ji"], "proof": [hop.to_dict(), ji.to_dict()]}
                    for topic in rule["topics"]:
                        by_topic[topic].append(extra)

    for hua, star, landing in static.birth_rows:
        add("birth", None, landing, hua, star)
    for hop in static.fg.all_flights():
        add("self" if hop.is_self else "flight", hop.source, hop.target, hop.hua, hop.star, hop)
    return by_topic
