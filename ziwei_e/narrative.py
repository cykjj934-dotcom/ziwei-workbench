"""纯算法十段式推演叙述：任意日期的完整传统象义，可追溯、无大模型。

十段（任务书第四轮 §8）：
1 本命结构 → 2 大限/流年背景 → 3 流月前 conditions → 4 流日/流时引动 →
5 成立高阶技法 → 6 技法联系 → 7 传统象义候选 → 8 前后时间窗 →
9 其他候选与限制 → 10 推演依据。
"""
from __future__ import annotations

from . import xiang
from .chart import Chart
from .interpret import HUA_SEMANTICS, PALACE_DOMAIN

SECTION_NAMES = ["本命相关结构", "大限与流年背景", "流月前置条件", "流日/流时引动",
                 "成立的高阶飞星技法", "技法之间的联系", "符合条件的传统象义候选",
                 "前后时间窗口", "其他候选及限制条件", "完整推演依据"]


def build(chart: Chart, rec: dict, static=None, facts=None) -> dict:
    from .runtime_coverage import track
    track("T100", fired=True, proof=True, scope="解释")
    track("T065", fired=True, proof=True, scope="解释")
    e = rec.get("explanation") or {}
    layers = rec.get("layers") or {}
    act = e.get("active") or []
    bg = e.get("background") or []
    combos = rec.get("combos") or []
    links = (rec.get("context") or {}).get("links") or {}
    sec = {}

    # 1
    landing = static.natal_landing if static else chart.sihua_landing()
    sec[1] = {"命宫": chart.soul, "身宫": chart.body, "五行局": chart.ju_name,
              "命主": chart.soul_star, "身主": chart.body_star, "来因宫": chart.laiyin,
              "生年四化落宫": landing}
    if static and len(static.birth_rows) > 4:
        sec[1]["生年多化证据"] = [{"hua": h, "star": star, "branch": b}
                                  for h, star, b in static.birth_rows]
    # 2
    sec[2] = {"大限": layers.get("大限"), "流年": layers.get("流年"),
              "背景象": bg, "说明": "大限与流年提供各自有效期间的背景条件。"}
    # 3
    sec[3] = {"流月": layers.get("流月"), "流月象": e.get("month_context") or [],
              "应期锚": rec.get("echo") or []}
    # 4
    sec[4] = {"流日": layers.get("流日"), "流时": layers.get("流时"),
              "引动": act, "触发宫": e.get("trigger")}
    # 5
    sec[5] = {"规则": e.get("techniques") or [], "组合": [c["name"] for c in combos],
              "候选条件": e.get("preconditions") or []}
    # 6
    sec[6] = [{"组合": c["name"], "成员": c["members"], "共享证据": c["shared_evidence"],
               "链": c["chain"], "限制": c["limits"]} for c in combos]
    # 7
    cands = []
    for s in act:
        meaning = HUA_SEMANTICS[s["hua"]]
        domain = PALACE_DOMAIN.get(s["target_name"], "")
        cands.append(f"{s['layer']}化{s['hua']}{s['star']}入本命{s['target_name']}，"
                     f"该宫传统取象为{domain}。化{s['hua']}可从{meaning}取义。")
    for combo in combos:
        cands.append(f"{combo['name']}成立于{'、'.join(combo['shared_evidence'][:2])}。")
    for rule in rec.get("rules", ()):
        if rule["id"] in ("D20", "D21"):
            cands.extend(rule["evidence"])
    sec[7] = cands or ["此槽无已落宫的流日或流时化象。"]
    # 8
    sec[8] = {"前应期日": links.get("echo_before", [])[-3:], "后应期日": links.get("echo_after", [])[:3],
              "同象前置": links.get("same_key_before", [])[-3:],
              "同象后续": links.get("same_key_after", [])[:3],
              "说明": "此处记录同一证据的时间关系。可在区间索引中继续核对。"}
    # 9
    sec[9] = {"限制": e.get("limits") or [], "未满足": [c.get("limits") for c in combos if c.get("limits")],
              "非应期日": not bool(rec.get("echo"))}
    # 10
    proof = []
    for r in rec.get("rules") or []:
        if r.get("status", "fired") == "fired":
            track(r["id"], narrative=True, scope=r["scope"])
            proof.append(rule_reference(r))
    sec[10] = {"飞星规则证明": proof,
               "回归太极": e.get("huigui_taiji") or [], "命名": e.get("naming") or {},
               "口径": chart.school}
    return {"date": rec.get("date"), "sections": sec,
            "disclaimer": "全部为传统规则推演的象义候选与依据；不作医学诊断，不推定死亡年月，现实吉凶以实际为准。"}


def rule_reference(rule):
    return {key: rule[key] for key in ("id", "name", "evidence", "proof", "source")}


def render(n: dict) -> str:
    out = [f"【{n['date']}】十段式推演（纯算法）"]
    for i, name in enumerate(SECTION_NAMES, 1):
        v = n["sections"][i]
        if isinstance(v, dict):
            body = "; ".join(f"{k}: {x}" for k, x in v.items() if k != "proof" and k != "飞星规则证明")
        else:
            body = "; ".join(str(x) for x in v)
        out.append(f"{i}. {name}：{body}")
        if i == 10:
            for p in v.get("飞星规则证明", [])[:6]:
                out.append(f"   - {p['id']} {p['name']}：{p['evidence'][0] if p['evidence'] else ''}")
    out.append(n["disclaimer"])
    return "\n".join(out)
