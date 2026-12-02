"""事件识别：把自然语言问题（或给定事件提示）保守映射到 ontology 二级事件。

纪律：
- 只做归类，不做应期判断；归类依据是问题文本关键词与事件标签，不代表规则已证实。
- 命中不到关键词返回 None（unknown），不得为凑事件而自由联想。
- 提示的事件编号若不属于所给主题，按不一致处理并返回 None，不跨主题硬配。
- blocked 事件可被识别归类，但编排器会按边界短路，不输出结论。
"""
from __future__ import annotations

from . import ontology

# 关键词 → 二级事件编号；与 tools/import_fate_bench.py 共用本表（导入自本模块）
EVENT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "dating_start": ("第一个对象", "第一個對象", "第一段感情", "第一任", "初恋", "初戀", "第一次交往",
                     "开始交往", "開始交往", "脱单", "脫單", "谈恋爱", "談戀愛", "谈对象", "确认关系", "確定關係"),
    "relationship_establishment": ("结婚", "結婚", "成婚", "婚嫁", "娶妻", "嫁人", "婚期"),
    "relationship_change": ("离婚", "離婚", "分手", "離開", "分居", "感情破裂", "變心"),
    "meet": ("认识", "認識", "相識", "邂逅", "初識"),
    "contact": ("接触", "接觸", "往來", "交往", "拍拖"),
    "affinity": ("好感", "姻緣", "緣分", "緣份", "桃花"),
    "interaction": ("相處", "摩擦", "爭吵", "对待", "對待"),
    "exam": ("考试", "考試", "升學考", "證照", "考证", "考證", "执照", "執照", "高考", "會考"),
    "enrollment": ("升学", "升學", "入學", "錄取"),
    "study_state": ("读书", "讀書", "學業", "学历", "學歷", "成绩", "成績", "專心", "畢業", "毕业"),
    "study_environment": ("转学", "轉學", "换学校", "換學校", "环境变化", "環境變化"),
    "employment": ("就业", "就業", "找工作", "入職", "上班", "投身社會", "投身社会"),
    "post_assignment": ("任职", "任職", "就職", "派任"),
    "promotion": ("升迁", "升遷", "晉升", "升官", "提拔"),
    "career_change": ("转行", "轉行", "換工作", "跳槽", "改行", "辭職", "辞职", "失業", "失业", "失去工作"),
    "startup": ("创业", "創業", "開店", "開公司"),
    "income": ("收入", "進財", "得財", "賺錢", "赚钱", "財運", "财运", "財富", "财富", "金錢", "金钱", "獲財", "获财"),
    "expense": ("破耗", "支出", "花錢", "損財", "破財", "破财", "欠債", "欠债", "呃錢", "被骗", "被騙"),
    "asset": ("置產", "买房", "買房", "買屋", "房產", "房产", "不動產"),
    "transaction": ("交易", "買賣", "买卖", "成交", "簽約", "签约"),
    "finance_change": ("财务波动", "財務波動", "财务起伏", "財務起伏", "资金紧张", "資金緊張", "经济压力", "經濟壓力"),
    "cooperation": ("合伙", "合夥", "合股", "搭檔"),
    "friend": ("朋友", "同儕", "同輩"),
    "partner_relation": ("合作伙伴", "合作夥伴", "搭档关系", "搭檔關係"),
    "interpersonal_conflict": ("是非", "口角", "糾紛", "小人", "矛盾"),
    "help_relation": ("貴人", "贵人", "助力", "提拔"),
    "sibling_relation": ("兄弟", "姊妹", "姐妹", "手足", "弟弟", "妹妹"),
    "parents_relation": ("父母", "父親", "父亲", "母親", "母亲", "長輩", "父", "母"),
    "relocation": ("搬家", "遷居", "遷移", "迁移", "移居"),
    "family_change": ("家庭变故", "家庭變故", "家宅变动", "家宅變動", "家里变化", "家裡變化"),
    "property": ("買屋", "購屋", "置產", "房產", "买房"),
    "living_environment": ("居住环境", "居住環境", "居家环境", "居家環境"),
    "family_asset": ("家产", "家產", "祖产", "祖產"),
    "travel": ("出國", "出国", "出境", "旅行", "出差", "遠行", "远行"),
    "study_abroad": ("留学", "留學", "出国读书", "出國讀書"),
    "distant_development": ("外地發展", "离乡", "離鄉", "遠赴", "远赴", "外地工作"),
    "body_mind_state": ("身心", "情绪", "情緒", "压力", "壓力", "体质", "體質", "精神状态", "精神狀態"),
    "symptom_tendency": ("生病", "疾病", "身體", "身体", "不舒服", "症狀", "症状", "毛病", "病痛"),
    "longevity_risk": ("寿元", "壽元", "寿命", "壽命", "劫数", "劫數", "大限風險", "寿数", "壽數"),
    "injury_accident": ("外伤", "外傷", "车祸", "車禍", "交通意外", "血光", "受伤", "受傷", "骨折"),
    "lifestyle": ("生活方式", "享福", "福分", "生活态度", "生活態度"),
}


def _topic_event_ids(topic_id: str) -> dict[str, dict]:
    return {e["event_id"]: e for e in ontology.list_events(topic_id)}


def resolve_event(topic_id: str, text: str = "", hint: str | None = None
                  ) -> dict:
    """返回 {event_id, matched_by, status}；无法归类时 event_id 为 None。"""
    topic_events = _topic_event_ids(topic_id)
    if not topic_events:
        return {"event_id": None, "matched_by": "none", "note": f"主题 {topic_id!r} 无二级事件"}

    if hint:
        if hint in topic_events:
            ev = topic_events[hint]
            return {"event_id": hint, "matched_by": "hint", "status": ev["status"]}
        return {"event_id": None, "matched_by": "none",
                "note": f"事件 {hint!r} 不属于主题 {topic_id!r}"}

    q = (text or "").strip()
    if not q:
        return {"event_id": None, "matched_by": "none", "note": "无问题文本可归类"}

    # 1) 关键词命中（限定主题内合法事件）
    for event_id, kws in EVENT_KEYWORDS.items():
        if event_id in topic_events and any(k in q for k in kws):
            return {"event_id": event_id, "matched_by": "keyword",
                    "status": topic_events[event_id]["status"]}
    # 2) 事件标签字面命中（保守兜底）
    for event_id, ev in topic_events.items():
        if ev["label"] and ev["label"] in q:
            return {"event_id": event_id, "matched_by": "label",
                    "status": ev["status"]}
    return {"event_id": None, "matched_by": "none",
            "note": "问题文本未命中本主题任何二级事件关键词"}
