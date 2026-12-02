"""断事事件本体（Event Ontology）。

把「什么时候认识对象／什么时候交往／关系为什么变化」这类自然语言问题，
映射到机器可执行的二级事件类别：每类事件绑定主审宫位、必要配宫、规则引用、
支持的时间精度与实现状态。

纪律（对应用户架构规范）：
- 每个二级事件必须有传统规则依据；无依据的条目状态为 blocked/unknown，程序不得自由联想。
- 外貌、性格、动机字段属传统取象，不是对未来人物的客观识别；证据不足返回 unknown。
- 健康/寿元类按传统符号结构呈现；星曜身体取象不等于医学诊断，寿元层只呈现风险结构，不推定死亡年月。
- 规则引用编号对应本地资料库 `07_紫微资料库/` 与引擎内核模块；等级与出处见来源目录。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .topics import TOPIC_BY_ID


@dataclass(frozen=True, slots=True)
class EventType:
    event_id: str
    topic_id: str
    label: str
    definition: str
    primary_palaces: tuple[str, ...]
    required_palaces: tuple[str, ...]
    rule_refs: tuple[str, ...]
    supported_precision: tuple[str, ...]
    status: str                       # implemented / partial / blocked / unknown
    note: str = ""


# 时间精度层级（由粗到细）
PRECISION = ("natal", "decadal", "year", "month", "day", "hour")


def _ev(event_id, topic_id, label, definition, primary, required, refs,
        precision, status, note="") -> EventType:
    if topic_id not in TOPIC_BY_ID:
        raise ValueError(f"事件 {event_id} 绑定未知主题 {topic_id!r}")
    # 单条引用/宫位写成字符串时归一化为一元组，避免 tuple(str) 被逐字符拆开。
    if isinstance(primary, str):
        primary = (primary,)
    if isinstance(required, str):
        required = (required,)
    if isinstance(refs, str):
        refs = (refs,)
    return EventType(event_id, topic_id, label, definition, tuple(primary),
                     tuple(required), tuple(refs), tuple(precision), status, note)


EVENTS: tuple[EventType, ...] = (
    # ---- 感情 ----
    _ev("meet", "marriage", "相识", "与异性初次进入同一社交/生活语境；以夫妻宫、福德宫为体，迁移宫看外缘场合。",
        ("夫妻", "福德", "迁移"), ("夫妻",),
        ("KB/感情婚姻.md §一", "RC-xu1-ch5-01"), ("decadal", "year", "month"), "partial",
        "认识对象的具体身份为取象，不做客观人物识别。"),
    _ev("contact", "marriage", "接触", "既有缘之后产生往来互动；看夫妻宫与财帛（婚后对待前置）、仆役（配偶身体位）交易。",
        ("夫妻", "财帛", "仆役"), ("夫妻",),
        ("KB/感情婚姻.md §一"), ("year", "month"), "partial"),
    _ev("affinity", "marriage", "好感", "缘浓或缘变的倾向；夫妻宫生年禄/权/科/忌底色，科主念旧缘续。",
        ("夫妻", "福德"), ("夫妻",),
        ("KB/感情婚姻.md §二", "RC-xu1-ch5-03"), ("natal", "decadal"), "partial"),
    _ev("interaction", "marriage", "互动", "相处过程中的对待与摩擦；夫妻合财帛看婚后对待，权忌主争执变动。",
        ("夫妻", "财帛"), ("夫妻",),
        ("KB/感情婚姻.md §一", "RC-xu1-ch5-01"), ("year", "month"), "partial"),
    _ev("dating_start", "marriage", "开始交往", "双方明确开始交往；按公开的传统案例检查年度飞化线索。",
        ("夫妻", "仆役", "田宅"), ("夫妻",),
        ("RC-liang-romance-p114",), ("year",), "partial",
        "首次交往及周岁须按实际交往记录确认。"),
    _ev("relationship_establishment", "marriage", "关系建立", "婚姻或正式关系的年度案例结构校核。",
        ("夫妻", "福德", "财帛", "疾厄", "仆役", "田宅"), ("夫妻",),
        ("RC-liang-romance-p114", "RC-liang-romance-p116"), ("year",), "partial",
        "按公开婚姻样例检查年度结构，成婚时间须由实际记录确认。"),
    _ev("relationship_change", "marriage", "关系变化", "关系转折、离合；绝情位（田宅，夫之奴仆）垂象，权忌/禄忌组引爆。",
        ("夫妻", "田宅", "仆役"), ("夫妻",),
        ("KB/感情婚姻.md §四", "RC-xu3-ch3-04", "RC-xu1-ch5-09"), ("year", "month"), "partial"),

    # ---- 学业 ----
    _ev("study_state", "career", "学习状态", "学业专注与压力状态；官禄为用、命宫为体，福德看心神。",
        ("官禄", "命宫", "福德"), ("官禄",),
        ("KB/健康情绪学业.md §五"), ("decadal", "year", "month"), "partial"),
    _ev("exam", "career", "考试", "考试/文书考核；化科主功名文书，昌曲为文星。",
        ("官禄", "父母", "福德"), ("官禄",),
        ("KB/健康情绪学业.md §五", "RC-xu3-ch1-09"), ("year", "month"), "partial"),
    _ev("enrollment", "career", "升学", "升学/录取功名；官禄看学业考运，化科主科名，合看落宫与来因。",
        ("官禄", "父母", "迁移"), ("官禄",),
        ("KB/健康情绪学业.md §五", "RC-xu3-ch1-09"), ("decadal", "year"), "partial",
        "功名不能只看单颗化科；录取结果为结构垂象，不作应期定论。"),
    _ev("major_direction", "career", "专业方向", "兴趣与专业取向；命宫+官禄+福德取象。",
        ("命宫", "官禄", "福德"), ("官禄",),
        ("KB/04_星曜本义.md"), ("natal", "decadal"), "blocked"),
    _ev("study_environment", "career", "环境变化", "学习环境/学校变动；迁移与官禄交易。",
        ("迁移", "官禄"), ("迁移",),
        ("KB/财运事业.md §一"), ("year", "month"), "partial"),

    # ---- 事业 ----
    _ev("employment", "career", "就业", "进入工作；命官交易，官化忌入命主有工作，命化忌入官宜上班。",
        ("官禄", "命宫"), ("官禄",),
        ("KB/财运事业.md §二", "RC-xu2-ch7-04"), ("decadal", "year"), "partial"),
    _ev("post_assignment", "career", "任职", "职位/岗位落定；官禄宫飞化与权科象。",
        ("官禄", "命宫", "财帛"), ("官禄",),
        ("KB/财运事业.md §二"), ("year",), "partial"),
    _ev("promotion", "career", "升迁", "晋升掌权；断升迁首重化权，官禄化权主权力地位增加。",
        ("官禄", "命宫"), ("官禄",),
        ("KB/财运事业.md §四附", "RC-xu3-ch1-08", "RC-vA04-05"), ("year", "month"), "partial",
        "仅到结构与象层；升迁的流年月日触发细则仍缺，不作具体应期定论。"),
    _ev("career_change", "career", "转行", "行业/路线变动；官禄忌冲或权忌组主动荡。",
        ("官禄", "迁移"), ("官禄",),
        ("KB/财运事业.md §三"), ("decadal", "year"), "partial"),
    _ev("startup", "career", "创业", "创业求财；命财交易，财帛忌入命/田为用归体。",
        ("财帛", "命宫", "官禄"), ("财帛",),
        ("KB/财运事业.md §二/四"), ("decadal", "year"), "partial"),
    _ev("cooperation", "children", "合作", "合伙成败；子女为合伙之用、仆役为合伙之体。",
        ("子女", "仆役"), ("子女",),
        ("KB/子女人际合伙.md §二", "RC-xu3-ch2-16"), ("decadal", "year"), "partial"),

    # ---- 财务 ----
    _ev("income", "wealth", "收入", "进财；禄为来龙（行业来源），忌为去脉（支出方向）。",
        ("财帛", "命宫", "田宅"), ("财帛",),
        ("KB/财运事业.md §四", "RC-xu3-ch2-13"), ("year", "month"), "partial"),
    _ev("expense", "wealth", "支出", "支出/消耗；忌入六外为失，忌入六内分得失与承受。",
        ("财帛", "田宅"), ("财帛",),
        ("KB/财运事业.md §二/三"), ("year", "month"), "partial"),
    _ev("asset", "wealth", "资产", "田宅库藏；财帛忌入田宅主得库财。",
        ("田宅", "财帛"), ("田宅",),
        ("KB/财运事业.md §三", "RC-xu3-ch2-04"), ("decadal", "year"), "partial"),
    _ev("transaction", "wealth", "交易", "买卖/资金往来；财帛与田宅、福德交易。",
        ("财帛", "田宅", "福德"), ("财帛",),
        ("KB/财运事业.md"), ("month", "day"), "partial"),
    _ev("finance_change", "wealth", "财务变化", "财务起伏；禄忌/权忌双象主波动。",
        ("财帛", "福德"), ("财帛",),
        ("KB/02_四化象义.md §二"), ("year", "month"), "partial"),

    # ---- 迁移 ----
    _ev("travel", "travel", "出行", "外出/旅行；命迁线定有无，迁移看机遇贵人。",
        ("迁移", "命宫"), ("迁移",),
        ("KB/健康情绪学业.md §三"), ("month", "day", "hour"), "partial"),
    _ev("relocation", "home", "搬迁", "搬家/居处变动；田宅与迁移、疾厄交易。",
        ("田宅", "迁移", "疾厄"), ("田宅",),
        ("RC-xu3-ch6-15"), ("year", "month"), "partial"),
    _ev("study_abroad", "travel", "留学", "异地求学；迁移+官禄交易。",
        ("迁移", "官禄"), ("迁移",),
        ("KB/财运事业.md"), ("decadal", "year"), "blocked",
        "公开规则不足；仅见太阳巨门在迁移会昌曲主外语/涉外事务（LOC-SKILL zhengyan.md），非留学逐条断法，不据此断留学。"),
    _ev("distant_development", "travel", "异地发展", "长期在外发展；命迁线与大运迁移垂象。",
        ("迁移", "命宫", "官禄"), ("迁移",),
        ("KB/财运事业.md §一"), ("decadal", "year"), "partial"),

    # ---- 家庭 ----
    _ev("parents_relation", "elders", "父母", "父母缘分与关系；父母宫为体，疾厄为对宫。",
        ("父母", "疾厄"), ("父母",),
        ("KB/01_宫位与体用.md §三"), ("natal", "decadal"), "partial"),
    _ev("sibling_relation", "siblings", "兄弟姐妹", "手足缘分厚薄；兄弟与仆役二七同道。",
        ("兄弟", "仆役"), ("兄弟",),
        ("KB/子女人际合伙.md §三"), ("natal", "decadal"), "partial"),
    _ev("family_change", "home", "家庭关系变化", "家宅/家庭结构变化；田宅交易命福迁。",
        ("田宅", "命宫", "福德"), ("田宅",),
        ("KB/财运事业.md"), ("year", "month"), "partial"),

    # ---- 人际 ----
    _ev("friend", "friends", "朋友", "同辈朋友往来；仆役宫为外缘。",
        ("仆役", "兄弟", "迁移"), ("仆役",),
        ("KB/子女人际合伙.md §一"), ("decadal", "year"), "partial"),
    _ev("partner_relation", "friends", "合作伙伴", "合作关系；仆役为合伙之体、子女为用。",
        ("仆役", "子女"), ("仆役",),
        ("KB/子女人际合伙.md §二", "RC-xu3-ch2-16"), ("year",), "partial"),
    _ev("interpersonal_conflict", "friends", "人际矛盾", "人际摩擦是非；忌入六亲宫主管束口角是非。",
        ("仆役", "兄弟"), ("仆役",),
        ("KB/03_飞宫理则.md §三", "RC-xu2-ch3-10"), ("year", "month"), "partial"),
    _ev("help_relation", "friends", "帮助关系", "贵人助力；化科主贵人，魁钺为辅。",
        ("仆役", "父母", "福德"), ("仆役",),
        ("KB/02_四化象义.md §一"), ("year",), "partial"),

    # ---- 田宅 ----
    _ev("property", "home", "房产", "购置/持有房产；田宅为体，兄弟疾厄为用。",
        ("田宅", "兄弟", "疾厄"), ("田宅",),
        ("RC-xu3-ch6-15"), ("decadal", "year"), "partial"),
    _ev("living_environment", "home", "居住环境", "居处环境；田宅宫星曜与迁移对照。",
        ("田宅", "迁移"), ("田宅",),
        ("KB/04_星曜本义.md"), ("natal", "decadal"), "partial"),
    _ev("family_asset", "home", "家庭资产", "家产库藏；田宅与财帛同途异路（五十同途）。",
        ("田宅", "财帛"), ("田宅",),
        ("KB/01_宫位与体用.md §六"), ("decadal", "year"), "partial"),

    # ---- 身心 / 健康（传统符号层） ----
    _ev("body_mind_state", "health", "身心状态", "体质/情绪压力的符号结构；命福疾交易。",
        ("疾厄", "命宫", "福德"), ("疾厄",),
        ("KB/健康情绪学业.md §一/二"), ("decadal", "year", "month"), "partial",
        "传统符号结构，不作现代医学诊断；具体病症以正规医疗为准。"),
    _ev("symptom_tendency", "health", "体质症状取象", "以疾厄宫主星与生年/自化星取传统身体系统倾向；命福疾合参。",
        ("疾厄", "命宫", "福德"), ("疾厄",),
        ("KB/健康情绪学业.md §四", "RC-xu3-ch4-11"), ("natal", "decadal", "year"), "partial",
        "星曜身体取象为传统象征，对应系统不等于确诊部位或病种。"),
    _ev("longevity_risk", "health", "寿元/重大劫数", "奴疾田交易、福德禄出科出、福太厚等传统重大风险结构。",
        ("仆役", "疾厄", "田宅", "福德"), ("疾厄",),
        ("KB/健康情绪学业.md §一附", "RC-xu3-ch4-02", "RC-xu3-ch4-15", "RC-xu3-ch5-17"),
        ("decadal", "year", "month"), "partial",
        "传统符号风险层；只呈现结构层级与组合，不推定死亡年月、不下寿尽断语。"),
    _ev("injury_accident", "health", "交通/外伤", "命迁定有无、疾厄判类型、子女为意外宫的传统外伤结构。",
        ("命宫", "迁移", "疾厄", "子女"), ("迁移",),
        ("KB/健康情绪学业.md §三", "RC-xu3-ch4-06"), ("decadal", "year", "month"), "partial",
        "传统外伤/出行谨慎提示，不预测事故或伤残。"),

    # ---- 个人发展 ----
    _ev("interest", "self", "兴趣", "兴趣取向；命宫+福德取象。",
        ("命宫", "福德"), ("命宫",),
        ("KB/04_星曜本义.md"), ("natal",), "blocked", "取象细则不足。"),
    _ev("goal", "self", "目标", "人生目标与方向；命宫主轴。",
        ("命宫", "官禄", "福德"), ("命宫",),
        ("KB/01_宫位与体用.md"), ("natal",), "blocked"),
    _ev("lifestyle", "spirit", "生活方式", "享福与生活态度；福德宫。",
        ("福德", "命宫"), ("福德",),
        ("KB/健康情绪学业.md §二"), ("natal", "decadal"), "partial"),
    _ev("personal_choice", "self", "个人选择", "个人抉择取向；命宫为主太极。",
        ("命宫", "福德"), ("命宫",),
        ("KB/01_宫位与体用.md"), ("natal", "decadal"), "blocked"),
)

EVENT_BY_ID = {e.event_id: e for e in EVENTS}

# 一级专题 → 二级事件（用户给定分类骨架）
TOPIC_TREE: dict[str, dict] = {}
for e in EVENTS:
    node = TOPIC_TREE.setdefault(e.topic_id, {"topic": TOPIC_BY_ID[e.topic_id].label, "events": []})
    node["events"].append({"event_id": e.event_id, "label": e.label, "status": e.status})


def describe_event(event_id: str, *, topic_id: str | None = None) -> dict:
    if event_id not in EVENT_BY_ID:
        raise ValueError(f"未知事件类型：{event_id!r}")
    e = EVENT_BY_ID[event_id]
    if topic_id is not None and e.topic_id != topic_id:
        raise ValueError("事件与专题不匹配")
    return {
        "event_id": e.event_id, "topic_id": e.topic_id, "label": e.label,
        "definition": e.definition, "primary_palaces": list(e.primary_palaces),
        "required_palaces": list(e.required_palaces), "rule_refs": list(e.rule_refs),
        "supported_precision": list(e.supported_precision), "status": e.status, "note": e.note,
    }


def list_events(topic_id: str | None = None) -> list[dict]:
    out = [describe_event(e.event_id) for e in EVENTS]
    if topic_id:
        out = [e for e in out if e["topic_id"] == topic_id]
    return out


def list_topic_tree() -> list[dict]:
    return [{"topic_id": k, **v} for k, v in TOPIC_TREE.items()]
