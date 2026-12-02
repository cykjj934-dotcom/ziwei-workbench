"""象义解释层：宫位语义词库 × 星曜质性 × 四化语义 × 层位 → 模板化象义候选。

设计约束（任务书第七阶段）：
- 不依赖大模型；同一象义只输出一次（按 key 去重）；
- 象义库收录适用条件与限制条件；条件不足时输出"未形成明确象义"，不补写情节；
- 输出为象义候选，不是现实事件断言。
"""
from __future__ import annotations

PALACE_DOMAIN = {
    "命宫": "自我、性格、人生主轴",
    "兄弟": "同辈、手足、合作资源",
    "夫妻": "伴侣、亲密关系、对待",
    "子女": "子女、桃花、创造产出",
    "财帛": "钱财、现金流、价值交换",
    "疾厄": "身体、情绪、压力承载",
    "迁移": "外出、环境、社会接触面",
    "仆役": "朋友、同事、下属、人际网络",
    "官禄": "学业、事业、职位、考核",
    "田宅": "家庭、居所、资产、根基",
    "福德": "精神、兴趣、福报、内在满足",
    "父母": "父母、长辈、文书、庇荫",
}

STAR_QUALITY = {
    "紫微": "主导、尊贵、要面子",
    "天机": "思虑、变动、策划",
    "太阳": "名誉、付出、外显",
    "武曲": "财、执行、刚硬",
    "天同": "安逸、情绪、福气",
    "廉贞": "纪律、欲望、边界",
    "天府": "库藏、稳定、保守",
    "太阴": "①睡眠 ②情绪 ③母亲/女性",
    "贪狼": "欲望、交际、多才",
    "巨门": "口舌、是非、暗面",
    "天相": "文书、合约、协调",
    "天梁": "庇护、老成、规矩",
    "七杀": "竞争、压力、决断",
    "破军": "破耗、变动、重来",
    "文昌": "文书、考试、条理",
    "文曲": "才艺、言辞、异路功名",
    "左辅": "助力、辅佐",
    "右弼": "助力、人缘",
    "天魁": "男性贵人、机会",
    "天钺": "女性贵人、机会",
    "禄存": "守成、积蓄、自保",
    "天马": "奔波、迁移、变动",
    "擎羊": "冲突、锐利、边界",
    "陀罗": "拖延、纠缠、暗磨",
    "火星": "急躁、突发、爆发",
    "铃星": "焦虑、暗火、惊扰",
    "地空": "空转、失落、精神性",
    "地劫": "破耗、被夺、意外",
    "红鸾": "喜庆、婚恋信号",
    "天喜": "喜庆、生育、欢愉",
    "天刑": "规约、约束、纪律",
    "天姚": "桃花、风情、人缘",
    "华盖": "孤高、宗教、才艺",
    "咸池": "桃花、情欲",
    "孤辰": "孤离、独处",
    "寡宿": "孤离、寡合",
}

HUA_SEMANTICS = {
    "禄": "缘起、获得、流畅、投入",
    "权": "掌控、扩张、承担、强势",
    "科": "名分、文书、缓和、显现",
    "忌": "执念、亏欠、阻碍、收藏",
}

# 星曜本象优先表（04 §2 的机器可读版；日级候选生成必用）
BENXIANG_PRIORITY = {
    "太阴": ["睡眠", "情绪", "母亲/女性长辈"],
    "武曲": ["财", "刚克冲突", "节奏"],
    "天同": ["懒散情绪", "舒缓", "福德失"],
    "廉贞": ["纪律", "感情纠葛", "契约"],
    "巨门": ["口舌是非", "隐伏", "隐私"],
    "贪狼": ["欲望桃花", "交际", "多才艺"],
    "七杀": ["压力", "竞争", "决断"],
    "破军": ["破耗", "变动", "重建"],
    "天机": ["思虑", "变动", "策划"],
    "太阳": ["名誉", "外显", "男性长辈"],
    "天府": ["财库", "稳定", "保守"],
    "天相": ["文书合约", "协调", "和事"],
    "天梁": ["庇护", "规矩", "老成"],
    "文昌": ["文书", "考试", "条理"],
    "文曲": ["才艺", "言辞", "异路"],
    "擎羊": ["锐利", "冲突"],
    "陀罗": ["拖延", "纠缠"],
    "火星": ["急躁", "突发"],
    "铃星": ["焦虑", "惊扰"],
}

# 各层力量范围（层级天花板；用于强度定级）
LAYER_CEILING = {"本命": "终身底色", "大限": "十年主题", "流年": "一年主题",
                 "流月": "一月主题", "流日": "当日象义", "流时": "本时辰象义"}


def signal_key(sig: dict) -> tuple:
    return (sig.get("level"), sig.get("hua"), sig.get("star"), sig.get("target"))


def merge_signals(signals: list[dict]) -> list[dict]:
    """同一飞化关系（层不同但同化星同落宫）合并，层位并列——不重复累加象数。"""
    merged: dict[tuple, dict] = {}
    for s in signals:
        k = (s.get("hua"), s.get("star"), s.get("target"))
        if k in merged:
            lv = merged[k]["levels"]
            if s["level"] not in lv:
                lv.append(s["level"])
            merged[k]["sources"].extend(x for x in s.get("sources", []) if x not in merged[k]["sources"])
            merged[k]["background"] = merged[k].get("background", True) and s.get("background", False)
        else:
            merged[k] = {**s, "levels": [s["level"]],
                         "sources": list(s.get("sources", [s["level"]]))}
    return list(merged.values())


# T057：人／事／物三解维度（公开课程确认存在三个维度；逐条落宫与转化条件未取得）。
THREE_AXES = ("人", "事", "物")


def three_axis_candidates(target_name: str) -> dict:
    """人／事／物三解的抽象候选槽位（知识库层，不做自动判定）。

    只回显宫职领域词与三个维度标签；不把任一维度定为结论，也不补写
    逐条落宫映射。缺逐条落宫和转化条件前，``decision`` 恒为 ``None``。
    """
    from .runtime_coverage import track
    track("T057", query_only=True, scope="释义候选")
    return {"axes": list(THREE_AXES), "target": target_name,
            "domain": PALACE_DOMAIN.get(target_name, ""), "decision": None,
            "note": "三解仅为释义候选；缺逐条落宫与转化条件，不作自动判定。"}


def render_signal(sig: dict) -> str:
    """单条象义候选文本（模板语法，无大模型）。"""
    target_name = sig.get("target_name", "")
    domain = PALACE_DOMAIN.get(target_name, "")
    if target_name in PALACE_DOMAIN:
        from .runtime_coverage import track
        track("T056", query_only=True, scope="宫职语义词库")
    star_q = STAR_QUALITY.get(sig.get("star", ""), "")
    hua_sem = HUA_SEMANTICS.get(sig.get("hua", ""), "")
    levels = "/".join(sig.get("levels", [sig.get("level", "")]))
    src = sig.get("source_name", "")
    parts = [f"{levels}·{target_name}：{src}干化{sig.get('hua')}{sig.get('star')}"
             f"（{hua_sem}；{star_q}）落{domain}"]
    cands = BENXIANG_PRIORITY.get(sig.get("star", ""))
    if cands:
        parts.append("候选象优先序：" + "→".join(cands))
    if sig.get("conditions"):
        parts.append("成立条件：" + "；".join(sig["conditions"]))
    parts.append(f"力量范围：{LAYER_CEILING.get(sig.get('levels', [''])[-1] if sig.get('levels') else sig.get('level', ''), '未定')}")
    return "｜".join(parts)


def render_day(record: dict) -> str:
    lines = [f"【{record['date']}】虚岁{record['age']} "
             f"大限{record['decadal']['ganzhi']} 流年{record['yearly']['ganzhi']} "
             f"流月{record['monthly']['ganzhi']} 流日{record['daily']['ganzhi']}"]
    if record.get("patterns"):
        lines.append("  格局命中：" + "、".join(record["patterns"]))
    bg = [x for x in record.get("signals", []) if x.get("background")]
    act = [x for x in record.get("signals", []) if not x.get("background")]
    if bg:
        lines.append("  背景层（大限/流年，常驻不逐日断）：" +
                     "、".join(f"{b['levels'][-1]}化{b['hua']}{b['star']}入{b['target_name']}" for b in bg))
    if not act and not record.get("relations"):
        lines.append("  未形成明确象义（当日层无规则命中，不补写情节）")
        return "\n".join(lines)
    for x in act:
        lines.append("  · " + render_signal(x))
    if record.get("chain"):
        lines.append("  符号转变：" + "；".join(record["chain"]))
    return "\n".join(lines)


def coverage_note() -> str:
    return ("象义层为规则模板生成：宫职对象+四化变化+星曜质性+运限位置+成立条件。"
            "综合论断与语气润色属可选大模型模块，核心引擎关闭大模型仍可独立运行。")
