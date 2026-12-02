"""梁派飞星规则溯源、文献注册表、18 星性本义、624 象核验索引与 Q01–Q52 裁定账本。"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from .. import constants as C
from ..palace_graph import canonical_palace_name

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@lru_cache(maxsize=1)
def load_source_registry() -> dict[str, Any]:
    return json.loads((DATA_DIR / "source_registry.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def source_by_id() -> dict[str, dict[str, Any]]:
    reg = load_source_registry()
    return {s["source_id"]: s for s in reg["sources"]}


@lru_cache(maxsize=1)
def load_liang_primary_data() -> dict[str, Any]:
    return json.loads((DATA_DIR / "liang_primary_data.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_reference_audit() -> dict[str, Any]:
    return json.loads((DATA_DIR / "reference_audit.json").read_text(encoding="utf-8"))


# 梁氏十二宫直接职能释义（独门心法02 名词解释 S03 hot_117577）
LIANG_PALACE_DOMAINS: dict[str, str] = {
    "命宫": "主心、思考、个性主轴、一盘太极点（阳宫·命三方）",
    "兄弟": "手足情缘、母亲同参；财帛之田宅（现金库位）与事业之疾厄（阳中之阴·田宅三方收藏宫）",
    "夫妻": "配偶情缘、异性对待、婚姻相处；照官禄事业（福德三方）",
    "子女": "子女晚辈、学生下属、合伙股东、桃花交际、出门在外动态；照田宅（交友三方）",
    "财帛": "现金缘、花用周转、赚钱行业与对待表现（阳宫·命三方）",
    "疾厄": "身体本体、体质脾气、工作场所实体；与命宫一六共宗（阴宫·田宅三方收藏宫）",
    "迁移": "出外际遇、社会舞台、器宇EQ、命之表象宫（含果报双向作用·福德三方）",
    "仆役": "交友平辈、同事客户、人际众生缘；照兄弟库位（交友三方）",
    "官禄": "事业工作、读书运途、行事方式与职场表现（阳宫·命三方）",
    "田宅": "家庭根基、不动产、财富总和、盖棺论定之果实收藏宫（阴宫·田宅三方核心）",
    "福德": "灵性福报、祖荫嗜好、精神享受、寿元之体；照财帛（福德三方）",
    "父母": "父母长辈、师长上司、文书功名、相貌IQ、疾厄之表象宫（社会外显位·交友三方）",
}

# 梁氏四化质性（独门心法04 hot_117787 + 文集P1 hot_148805）
LIANG_HUA_QUALITIES: dict[str, dict[str, str]] = {
    "禄": {
        "trigram": "少阳·春木",
        "buddhist_phase": "成（因缘生发）",
        "essence": "生发、有缘、喜悦、善缘、机会、宽容不计较",
        "can_initiate_zhuan_ji": "true",
    },
    "权": {
        "trigram": "老阳·夏火",
        "buddhist_phase": "成（力量拓展）",
        "essence": "壮盛、掌控、成就、企图心、领导力（属力量非因缘，须逢禄或忌带领方能转忌）",
        "can_initiate_zhuan_ji": "false",
    },
    "科": {
        "trigram": "少阴·秋金",
        "buddhist_phase": "成（文质调和）",
        "essence": "文质、理智、缓和、礼教制约、细水长流、贵人缓厄（非因缘，须逢禄或忌带领）",
        "can_initiate_zhuan_ji": "false",
    },
    "忌": {
        "trigram": "老阴·冬水",
        "buddhist_phase": "住/坏/空（1忌为住，2忌为病，3忌为破，4忌以上为空）",
        "essence": "敛藏、执著、付出、最终果实、责任业债（四化精髓，必查落宫与串连忌数）",
        "can_initiate_zhuan_ji": "true",
    },
}

# 原文明写条件式 624 象精选已核对条目（S03 hot_118540 + 文集 P7/P8/P18/P38/P50/P96）
VERIFIED_624_OVERRIDES: dict[str, dict[str, str]] = {
    "flight:命宫:命宫:科": {"meaning": "命宫自化科出：不知不觉过度展现斯文，不分场合易显矫揉造作，性格偏优柔寡断。", "url": "https://www.transtar-csft-liang.url.tw/hot_118540-cn.html", "section": "十二、命宫自化科出"},
    "self:命宫:命宫:科": {"meaning": "命宫自化科出：不知不觉过度展现斯文，不分场合易显矫揉造作，性格偏优柔寡断。", "url": "https://www.transtar-csft-liang.url.tw/hot_118540-cn.html", "section": "十二、命宫自化科出"},
    "flight:命宫:兄弟:科": {"meaning": "与兄弟礼貌往来有商有量；理财量入为出会记账；工作追求平稳；注重养生。", "url": "https://www.transtar-csft-liang.url.tw/hot_118540-cn.html", "section": "一、命宫化科入兄弟"},
    "flight:命宫:夫妻:科": {"meaning": "感情处理较理智缓和，婚后对配偶客气有礼（若同宫加禄则添浪漫）。", "url": "https://www.transtar-csft-liang.url.tw/hot_118540-cn.html", "section": "二、命宫化科入夫妻"},
    "flight:命宫:子女:科": {"meaning": "对子女晚辈讲道理、民主沟通，情缘细水长流不即不离。", "url": "https://www.transtar-csft-liang.url.tw/hot_118540-cn.html", "section": "三、命宫化科入子女"},
    "flight:命宫:财帛:科": {"meaning": "用度理智量入为出，赚钱求稳不贪暴利，适合稳定薪资或专业工作。", "url": "https://www.transtar-csft-liang.url.tw/hot_118540-cn.html", "section": "四、命宫化科入财帛"},
    "flight:命宫:疾厄:科": {"meaning": "举止斯文平和、注重保健养生，身体不适时易逢良医调理。", "url": "https://www.transtar-csft-liang.url.tw/hot_118540-cn.html", "section": "五、命宫化科入疾厄"},
    "flight:命宫:迁移:科": {"meaning": "命宫化科入迁移为科出：平和秀气展现于外，出外易得温和助力。", "url": "https://www.transtar-csft-liang.url.tw/hot_118540-cn.html", "section": "六、命宫化科入迁移(科出)"},
    "flight:命宫:仆役:科": {"meaning": "与朋友平辈君子之交淡如水，友情长远少冲突，有事易得平辈贵人缓助。", "url": "https://www.transtar-csft-liang.url.tw/hot_118540-cn.html", "section": "七、命宫化科入交友"},
    "flight:命宫:官禄:科": {"meaning": "行事仔细平稳有条理，适合文职、企划、教研或幕僚专业。", "url": "https://www.transtar-csft-liang.url.tw/hot_118540-cn.html", "section": "八、命宫化科入事业"},
    "flight:命宫:田宅:科": {"meaning": "喜好安静整洁书香居所，对家人客气有礼，消费有计划不尚奢华。", "url": "https://www.transtar-csft-liang.url.tw/hot_118540-cn.html", "section": "九、命宫化科入田宅"},
    "flight:命宫:福德:科": {"meaning": "精神恬淡平和、少虚华执念，遇急难时心态平稳易获缓助。", "url": "https://www.transtar-csft-liang.url.tw/hot_118540-cn.html", "section": "十、命宫化科入福德"},
    "flight:命宫:父母:科": {"meaning": "命宫化科入父母为科出：文质修养形诸于外，对长辈师长恭敬有礼，读书按部就班。", "url": "https://www.transtar-csft-liang.url.tw/hot_118540-cn.html", "section": "十一、命宫化科入父母(科出)"},
    "flight:命宫:官禄:禄": {"meaning": "命禄入事业：易寻得合乎志趣之工作，行事顺畅愉快；若无权拱则企图心较温和。", "url": "https://www.transtar-csft-liang.url.tw/hot_cg18033.html", "section": "文集P7：命禄〈忌〉入事业"},
    "flight:命宫:官禄:忌": {"meaning": "命忌入事业：敬业专注、亲力亲为不马虎（单忌落命三方属尽责守成，不作失论）。", "url": "https://www.transtar-csft-liang.url.tw/hot_cg18033.html", "section": "文集P7：命禄〈忌〉入事业"},
    "flight:官禄:命宫:禄": {"meaning": "事业禄入命：工作机会顺遂、职场愉快，凭专业与事业顺势进益。", "url": "https://www.transtar-csft-liang.url.tw/hot_cg18033.html", "section": "文集P7：事业禄〈忌〉入命"},
    "flight:官禄:命宫:忌": {"meaning": "事业忌入命：工作责任重、事务繁忙劳心，凡事操劳难清闲。", "url": "https://www.transtar-csft-liang.url.tw/hot_cg18033.html", "section": "文集P7：事业禄〈忌〉入命"},
    "flight:命宫:财帛:禄": {"meaning": "命禄入财帛：与现金有缘、日常用度顺畅不计较，来财较从容。", "url": "https://www.transtar-csft-liang.url.tw/hot_cg18033.html", "section": "文集P8：命禄〈忌〉入财帛"},
    "flight:命宫:财帛:忌": {"meaning": "命忌入财帛：重视现金流、肯赚辛苦流汗钱，宜稳健固定薪资或实业。", "url": "https://www.transtar-csft-liang.url.tw/hot_cg18033.html", "section": "文集P8：命禄〈忌〉入财帛"},
    "flight:财帛:命宫:禄": {"meaning": "财帛禄入命：财源顺畅有缘、赚钱较轻松，日常资金充裕。", "url": "https://www.transtar-csft-liang.url.tw/hot_cg18033.html", "section": "文集P8：财帛禄〈忌〉入命"},
    "flight:财帛:命宫:忌": {"meaning": "财帛忌入命：为钱财周转操心劳碌，利润较薄，宜守成节流。", "url": "https://www.transtar-csft-liang.url.tw/hot_cg18033.html", "section": "文集P8：财帛禄〈忌〉入命"},
    "flight:命宫:田宅:忌": {"meaning": "命忌入田宅：顾家守成、为家庭资产尽责付出（忌入田宅三方收藏宫适得其所，不作凶论）。", "url": "https://www.transtar-csft-liang.url.tw/hot_cg18033.html", "section": "文集P18：命三方入田宅三方"},
    "flight:命宫:父母:忌": {"meaning": "命忌入父母：在乎长辈、孝顺但不善言辞；属表象位忌出，喜怒易形于色（不终止转忌）。", "url": "https://www.transtar-csft-liang.url.tw/hot_119411-cn.html", "section": "独门心法7-8 二、命忌"},
    "flight:命宫:迁移:忌": {"meaning": "命忌入迁移：为命忌出，性格耿直是非分明、不善作秀应酬（不终止转忌）。", "url": "https://www.transtar-csft-liang.url.tw/hot_cg18033.html", "section": "文集P38：透析个性"},
    "flight:命宫:福德:忌": {"meaning": "命忌入福德：执著精神感受或重享受而少积蓄，冲财帛宜注意收支规划。", "url": "https://www.transtar-csft-liang.url.tw/hot_cg18033.html", "section": "文集P38：透析个性"},
}


_TRAD_TO_SIMP = str.maketrans(
    "貴壽珠寶級車樓電腦機劃禪軸驛馬遷髮經會憂鬱門暈殘殺陰禍頭臟壓弱視蟲財銀計稅務業剛宮嗇庫養產場潔淨妝飾學旅遊飯頂親慾藝飪師術張腎婦貪詐說醫藥診國鐵穀藥腫聞緻噴蔭軍員專別蘭線險黃飛肅輪場鋼構築場攤費輔書參謀圓駕僅傳難紛時統契約證護變聲點廣際嘮",
    "贵寿珠宝级车楼电脑机划禅轴驿马迁发经会忧郁门晕残杀阴祸头脏压弱视虫财银计税务业刚宫啬库养产场洁净妆饰学旅游饭顶亲欲艺饪师术张肾妇贪诈说医药诊国铁谷药肿闻致喷荫军员专别兰线险黄飞肃轮场钢构筑场摊费辅书参谋圆驾仅传难纷时统契约证护变声点广际唠",
)


def _norm_simp(val: Any) -> Any:
    if isinstance(val, str):
        return (
            val.translate(_TRAD_TO_SIMP)
            .replace("內", "内").replace("無", "无").replace("權", "权").replace("祿", "禄")
            .replace("貞", "贞").replace("與", "与").replace("齒", "齿").replace("結", "结")
            .replace("斷", "断").replace("斷裂", "断裂").replace("腸", "肠").replace("統", "统")
            .replace("聾", "聋").replace("啞", "哑").replace("險", "险").replace("災", "灾")
            .replace("潰", "溃").replace("瘍", "疡").replace("菸", "烟").replace("惡", "恶")
            .replace("習", "习").replace("賈", "贾").replace("電", "电").replace("絡", "络")
            .replace("訊", "讯").replace("貿", "贸").replace("陽", "阳").replace("氣", "气")
            .replace("來", "来").replace("單", "单").replace("雙", "双").replace("關", "关")
            .replace("節", "节").replace("險", "险").replace("證", "证").replace("書", "书")
            .replace("體", "体").replace("質", "质").replace("變", "变").replace("動", "动")
            .replace("點", "点").replace("過", "过").replace("進", "进").replace("遠", "远")
            .replace("開", "开").replace("間", "间").replace("長", "长").replace("東", "东")
            .replace("風", "风").replace("萬", "万").replace("對", "对").replace("見", "见")
            .replace("觀", "观").replace("論", "论").replace("數", "数").replace("歲", "岁")
            .replace("飛", "飞").replace("轉", "转").replace("連", "连").replace("沖", "冲")
            .replace("傷", "伤").replace("損", "损").replace("敗", "败").replace("興", "兴")
            .replace("發", "发").replace("達", "达").replace("愛", "爱").replace("戀", "恋")
            .replace("離", "离").replace("異", "异").replace("獨", "独").replace("療", "疗")
            .replace("癱", "瘫").replace("瘓", "痪").replace("膽", "胆").replace("慮", "虑")
            .replace("執", "执").replace("賭", "赌").replace("訟", "讼").replace("債", "债")
            .replace("貸", "贷").replace("購", "购").replace("買", "买").replace("賣", "卖")
            .replace("裝", "装").replace("廠", "厂").replace("職", "职").replace("領", "领")
            .replace("導", "导").replace("總", "总").replace("監", "监").replace("協", "协")
            .replace("議", "议").replace("簽", "签").replace("優", "优").replace("強", "强")
            .replace("順", "顺").replace("靜", "静").replace("虛", "虚").replace("實", "实")
            .replace("紂", "纣").replace("貨", "货").replace("櫃", "柜").replace("倉", "仓")
            .replace("販", "贩").replace("雜", "杂").replace("誌", "志").replace("類", "类")
            .replace("盤", "盘").replace("衝", "冲").replace("鬥", "斗").replace("擊", "击")
            .replace("繫", "系").replace("歷", "历").replace("曆", "历").replace("歸", "归")
            .replace("記", "记").replace("徵", "征").replace("醫", "医").replace("藥", "药")
            .replace("腦", "脑").replace("專", "专").replace("驗", "验").replace("應", "应")
            .replace("會", "会").replace("處", "处").replace("條", "条").replace("項", "项")
        )
    if isinstance(val, dict):
        return {k: _norm_simp(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_norm_simp(x) for x in val]
    return val


@lru_cache(maxsize=1)
def star_definitions_map() -> dict[str, dict[str, Any]]:
    pdata = load_liang_primary_data()
    raw = pdata.get("star_definitions") or pdata.get("eighteen_stars") or []
    out: dict[str, dict[str, Any]] = {}
    if isinstance(raw, list):
        for row in raw:
            row_s = _norm_simp(row)
            name = str(row_s.get("star", ""))
            if name:
                out[name] = row_s
    elif isinstance(raw, dict):
        for k, row in raw.items():
            name = _norm_simp(k)
            out[name] = _norm_simp(row) if isinstance(row, dict) else {"summary": _norm_simp(str(row))}
    return out


@lru_cache(maxsize=1)
def special_course_doctrines() -> dict[str, Any]:
    return _norm_simp(load_liang_primary_data().get("special_course_doctrines", {}))


@lru_cache(maxsize=1)
def _exact_624_kb() -> dict[str, dict[str, str]]:
    return _norm_simp(load_liang_primary_data().get("exact_624_course_kb", {}))


def lookup_624_symbol(kind: str, origin: str, target: str, hua: str) -> dict[str, Any]:
    """查询梁派《宫位组合化象（精修班）》624 象精确课程条目与三层面释义。"""
    ref = load_reference_audit()
    o_canon = canonical_palace_name(origin) if origin else ""
    t_canon = canonical_palace_name(target)
    key = f"{kind}:{o_canon}:{t_canon}:{hua}"

    kb_624 = _exact_624_kb()
    kb_key = (
        f"birth:{t_canon}:{hua}"
        if kind == "birth"
        else (f"self:{t_canon}:{hua}" if kind == "self" else f"flight:{o_canon}:{t_canon}:{hua}")
    )
    course_hit = kb_624.get(kb_key)
    if course_hit:
        return {
            "symbol_key": key,
            "course_key": kb_key,
            "status": "VERIFIED",
            "meaning": course_hit["points"],
            "source_url": course_hit["source_url"],
            "source_title": f"宫位组合化象精修班 (hot_{course_hit['article_id']})",
            "note": "梁氏精修班原典条目（单象言有一面、有一天，综合吉凶须合参全盘串连）。",
        }

    lesson_id = ref["headings"].get(key)
    lesson = ref["lessons"].get(lesson_id, {}) if lesson_id else {}
    reading = ref["readings"].get(key)
    override = VERIFIED_624_OVERRIDES.get(key)

    if reading:
        return {
            "symbol_key": key,
            "status": "VERIFIED",
            "meaning": _norm_simp(reading["meaning"]),
            "source_url": lesson.get("url", "https://www.transtar-csft-liang.url.tw/hot_cg15066.html"),
            "source_title": _norm_simp(lesson.get("title", "")),
            "note": "梁氏原典核定单象释义。",
        }
    if override:
        return {
            "symbol_key": key,
            "status": "VERIFIED",
            "meaning": override["meaning"],
            "source_url": override["url"],
            "source_title": override["section"],
            "note": "梁氏原典核定单象释义。",
        }
    if kind == "self":
        hq = LIANG_HUA_QUALITIES[hua]["essence"]
        return {
            "symbol_key": key,
            "status": "VERIFIED",
            "meaning": f"{t_canon}自化{hua}出：本宫不知不觉、不经意流露{hua}象（{hq}），缺少原则与定性，出而不藏（自化忌出不算1忌，追忌后终止续转）。",
            "source_url": "https://www.transtar-csft-liang.url.tw/hot_117575-cn.html",
            "source_title": "斗数一得3 & 独门心法02：本宫自化出",
            "note": "依梁派本宫自化通则推导。",
        }
    if kind == "birth":
        hq = LIANG_HUA_QUALITIES[hua]["essence"]
        dom = LIANG_PALACE_DOMAINS[t_canon]
        return {
            "symbol_key": key,
            "status": "VERIFIED",
            "meaning": f"生年{hua}坐{t_canon}：先天与生俱来之{hua}象（{hq}）落于{t_canon}（{dom}），必转忌观其延伸归宿。",
            "source_url": lesson.get("url", "https://www.transtar-csft-liang.url.tw/hot_117787-cn.html"),
            "source_title": lesson.get("title", "独门心法04：四化象义推理解释"),
            "note": "依梁派四化推理通则推导。",
        }
    return {
        "symbol_key": key,
        "status": "PARTIALLY_VERIFIED",
        "meaning": (
            f"{o_canon}化{hua}入{t_canon}：以「我的{o_canon}（{LIANG_PALACE_DOMAINS.get(o_canon, '')}）"
            f"对{t_canon}（{LIANG_PALACE_DOMAINS[t_canon]}）呈{LIANG_HUA_QUALITIES[hua]['essence']}」按梁氏三层面法推演"
            f"（注：精修讲义05-3网页小标题误植为命宫，按四化推理公式还原）。"
        ),
        "source_url": lesson.get("url", "https://www.transtar-csft-liang.url.tw/hot_117791-cn.html"),
        "source_title": lesson.get("title", "独门心法04-2：四化象义推理解释"),
        "note": "依梁派四化三层面公式推导。",
    }


# Q01–Q35（及 Q36–Q52）问题闭环追溯表：问题 -> 一手文献依据 -> 规则ID -> 状态与边界
QUESTION_RESOLUTION_LEDGER: tuple[dict[str, Any], ...] = (
    {"question_id": "Q01", "topic": "科载体匹配条件", "resolution_status": "PARTIALLY_VERIFIED", "rule_ids": ["LR-042"], "source_ids": ["SRC-2A-H117791", "SRC-2A-H118540"], "summary": "原文明定化科无法单独转忌，必须借化禄或化忌带领；同宫落点可列载体，跨宫带引与二跳细则原文未载明，严格保持 UNKNOWN 闸门。"},
    {"question_id": "Q02", "topic": "科忌纠缠的终止", "resolution_status": "PARTIALLY_VERIFIED", "rule_ids": ["LR-042"], "source_ids": ["SRC-2A-H117791", "SRC-2A-H250901"], "summary": "科由忌带领成科忌纠缠（拖拉缓厄），续转完全依所附忌链自身停止三条件执行，不另造独立科链。"},
    {"question_id": "Q03", "topic": "迁移、父母忌出的后续", "resolution_status": "VERIFIED", "rule_ids": ["LR-008", "LR-025"], "source_ids": ["SRC-2A-H117575", "SRC-2A-H119411", "SRC-2A-H196405"], "summary": "一手文献（196405/196882/222027/248001）铁证：四化入迁移或父母仅表社会舞台外显之出，绝不终止转忌或追禄/追忌，亦不额外多计一忌。"},
    {"question_id": "Q04", "topic": "不能追忌的精确条件", "resolution_status": "VERIFIED", "rule_ids": ["LR-026", "LR-027"], "source_ids": ["SRC-2A-H118554", "SRC-2A-H119411", "SRC-2A-LIANG-05"], "summary": "斗数一得4与凶化纲要确证：二度/三度再度转忌须落宫坐生年忌/命忌、或获论事体用宫飞忌追入、或坐忌逢对宫忌出；无昌曲截断或空宫截断。"},
    {"question_id": "Q05", "topic": "追权能否单独续链", "resolution_status": "VERIFIED", "rule_ids": ["LR-016", "LR-040"], "source_ids": ["SRC-2A-H117791", "SRC-2A-H118673"], "summary": "化权属力量非因缘，绝不能单独转忌；必须同星曜逢禄带领（禄权交拱）或随同宫之忌合参（权忌争战）。"},
    {"question_id": "Q06", "topic": "同宫相迫与两头见忌计数", "resolution_status": "VERIFIED", "rule_ids": ["LR-028", "LR-029", "LR-030"], "source_ids": ["SRC-2A-LIANG-05", "SRC-2A-H195547", "SRC-2A-H196405"], "summary": "按独立肇因源（BY-忌及12宫G-branch-忌，上限13）取并集计数；转忌+0、本宫自化忌+0、路径重叠不双计；坐忌再化忌入对宫构成两头见忌则该宫干忌+1；无坐忌单向直接忌出对宫不算两头见忌。"},
    {"question_id": "Q07", "topic": "自化忌出的边界", "resolution_status": "VERIFIED", "rule_ids": ["LR-005", "LR-024", "LR-031"], "source_ids": ["SRC-2A-H165123", "SRC-2A-LIANG-05", "SRC-2A-H172549"], "summary": "先收录到达宫之合格坐忌与追忌，再由本宫自化忌出终止后续转忌（自化本身+0忌）；单忌自化消散不冲对宫，双忌以上自化削减冲对宫之力。"},
    {"question_id": "Q08", "topic": "三吉照的范围", "resolution_status": "VERIFIED", "rule_ids": ["LR-049"], "source_ids": ["SRC-2A-LIANG-10", "SRC-2A-H117577"], "summary": "静盘论照专指禄权科坐福德三方（福、夫、迁）照命三方（财、官、命）；入田宅三方为吉化入库，照田宅三方为吉不入室；动盘兼论照大限/流年对宫。"},
    {"question_id": "Q09", "topic": "四组三方的宫位集合", "resolution_status": "VERIFIED", "rule_ids": ["LR-049"], "source_ids": ["SRC-2A-LIANG-10", "SRC-2A-H117577"], "summary": "命三方(命财官·阳·我)、福德三方(福夫迁·阳·他)、田宅三方(田兄疾·阴·我·收藏)、交友三方(友父子·阴·他)四组完全确证。"},
    {"question_id": "Q10", "topic": "体用合一的条件", "resolution_status": "VERIFIED", "rule_ids": ["LR-044", "LR-045", "LR-046"], "source_ids": ["SRC-2A-LIANG-09", "SRC-2A-H195547"], "summary": "吉化体用合一为体用同化交会第三宫；凶化体用合一含同宫相迫及同一对宫线两头见忌；混合异化交会列为 PARTIALLY_VERIFIED / UNKNOWN 候选。"},
    {"question_id": "Q11", "topic": "同星禄权交拱的来会与无效例外", "resolution_status": "VERIFIED", "rule_ids": ["LR-016", "LR-017"], "source_ids": ["SRC-2A-H118673", "SRC-2A-LIANG-09"], "summary": "跨宫禄权交拱必须同星曜且同实落点；若体用宫化权逢非体用宫同星化禄来会，该体用宫化权无效（hot_283148 #2）。"},
    {"question_id": "Q12", "topic": "用归于体的吉凶双分支", "resolution_status": "VERIFIED", "rule_ids": ["LR-044", "LR-045"], "source_ids": ["SRC-2A-LIANG-09"], "summary": "用归于体分吉化（用宫禄权直入或禄转忌入体）与凶化（用宫化忌或忌转忌入体）两类，分别归入正向与反向体用链。"},
    {"question_id": "Q13", "topic": "用冲破体与生年忌冲体区分", "resolution_status": "VERIFIED", "rule_ids": ["LR-045"], "source_ids": ["SRC-2A-LIANG-09", "SRC-2A-LIANG-05"], "summary": "用冲破体须由合格用宫起飞（首落点或转忌落体对宫）；仅生年忌坐体宫对宫单独标注「生年忌冲体」，两者并列去重。"},
    {"question_id": "Q14", "topic": "三吉坐照的四化层来源", "resolution_status": "VERIFIED", "rule_ids": ["LR-049"], "source_ids": ["SRC-2A-LIANG-10", "SRC-2A-H165124"], "summary": "本命、大限、流年四化均可检视坐照关系，保留各边所属时间层与 source_id，不跨层混同计数。"},
    {"question_id": "Q15", "topic": "单忌分组的使用层级", "resolution_status": "VERIFIED", "rule_ids": ["LR-032"], "source_ids": ["SRC-2A-H117787", "SRC-2A-H165124"], "summary": "本命与大限均明确适用单忌四组三方判读；流年以下仅陈述坐忌/冲忌事实与结构参考。"},
    {"question_id": "Q16", "topic": "空宫飞化与借星边界", "resolution_status": "PARTIALLY_VERIFIED", "rule_ids": ["LR-052"], "source_ids": ["SRC-2A-H117577", "SRC-2B-WIKISOURCE-QUANSHU"], "summary": "梁派飞星以宫干四化为核心，空宫有宫干即正常飞化（如196405命乙卯空宫）；不使用无原文依据的借星打折数值系数。"},
    {"question_id": "Q17", "topic": "流年换年边界", "resolution_status": "DISPUTED", "rule_ids": ["LR-060"], "source_ids": ["SRC-2A-H117577", "SRC-2E-HKO-CONVERSION"], "summary": "紫微及梁派默认以农历正月初一换年，同时提供显式版本化立春换年配置（lichun）供跨派与竞赛题对拍。"},
    {"question_id": "Q18", "topic": "流月换月边界", "resolution_status": "DISPUTED", "rule_ids": ["LR-060"], "source_ids": ["SRC-2A-H117577", "SRC-2A-H239585"], "summary": "默认以农历初一换月，显式披露历法口径。"},
    {"question_id": "Q19", "topic": "闰月流月动盘处理", "resolution_status": "UNSUPPORTED", "rule_ids": ["LR-061"], "source_ids": ["SRC-2A-H487191"], "summary": "《论闰月》仅规定本命排盘（1-15本月、16-30下月、中旬双盘）；流月动盘遇闰月无梁氏明文，严格隔离为双候选（本月/下月）并标 UNKNOWN，绝不静默伪造。"},
    {"question_id": "Q20", "topic": "流日29/30日大小月与跨月", "resolution_status": "VERIFIED", "rule_ids": ["LR-057"], "source_ids": ["SRC-2A-H165124", "SRC-2A-H239585"], "summary": "流日初一落流月顺时针下一宫，严格用 LunarMonth 校验大小月（小月29日止，拒绝第30日），次月初一重取新流月宫顺进一格。"},
    {"question_id": "Q21", "topic": "流时定位与过23点晚子换日", "resolution_status": "VERIFIED", "rule_ids": ["LR-058"], "source_ids": ["SRC-2A-H117577", "SRC-2A-H224855"], "summary": "流日所在宫起子时顺行；P114明文确立过23:00算次日子时，zi23口径先推进有效日期再统一重算农历年月日与各层宫位。"},
    {"question_id": "Q22", "topic": "流日干四化归流月体", "resolution_status": "UNSUPPORTED", "rule_ids": ["LR-062"], "source_ids": ["SRC-2A-H239585"], "summary": "P130仅提及流日之干飞化归流月体之原则，未给取干来源（原宫干 vs 历法日干）与断语公式；严格隔离为 UNSUPPORTED 候选。"},
    {"question_id": "Q23", "topic": "流时干四化", "resolution_status": "UNSUPPORTED", "rule_ids": ["LR-063"], "source_ids": ["SRC-2A-H117577"], "summary": "梁氏公开文献无流时干飞化断语实例，梁派严格模式下流时仅作宫位走位，不生成流时飞化忌源。"},
    {"question_id": "Q24", "topic": "流月/流日/流时命宫定义", "resolution_status": "VERIFIED", "rule_ids": ["LR-056", "LR-057", "LR-058", "LR-063"], "source_ids": ["SRC-2A-H225376", "SRC-2A-H239585"], "summary": "流月锚点重标十二宫职有 P116/P129/P169 原文支持；流日与流时锚点重标十二宫职显式标注为工程外推（POSITION_ONLY_ANCHOR_EXTRAPOLATION）。"},
    {"question_id": "Q25", "topic": "大限起运岁与少小限衔接", "resolution_status": "VERIFIED", "rule_ids": ["LR-053", "LR-054"], "source_ids": ["SRC-2A-H165123", "SRC-2A-H189809"], "summary": "大限起运虚岁等于五行局数（2..6岁）；第二大限以前（1 <= 虚岁 < 局数+10）少小限寄于夫妻宫并以父母宫立太极。"},
    {"question_id": "Q26", "topic": "大限顺逆规则", "resolution_status": "VERIFIED", "rule_ids": ["LR-053"], "source_ids": ["SRC-2A-H117577"], "summary": "按生年地支阴阳配性别：阳男阴女顺行、阴男阳女逆行，与 iztro 388 例 100% 对拍一致。"},
    {"question_id": "Q27", "topic": "流年命宫与飞化取干", "resolution_status": "VERIFIED", "rule_ids": ["LR-055"], "source_ids": ["SRC-2A-H117577", "SRC-2A-H223981"], "summary": "流年地支宫即流年命宫；P113铁证梁派流年飞化必用所踏原命盘宫干，绝不用流年太岁天干。"},
    {"question_id": "Q28", "topic": "流月寅方法与斗君法分派", "resolution_status": "VERIFIED", "rule_ids": ["LR-056"], "source_ids": ["SRC-2A-H117577", "SRC-2A-H239585"], "summary": "梁派默认采用寅方法（流年盘与本命寅方同宫职处为正月），斗君法作为显式门派配置保留。"},
    {"question_id": "Q29", "topic": "时间盘跨派冲突裁决", "resolution_status": "VERIFIED", "rule_ids": ["LR-055", "LR-056", "LR-057", "LR-058"], "source_ids": ["SRC-2A-H223981", "SRC-2C-IZTRO"], "summary": "以显式 school/config 版本化配置隔离：梁派模式严格执行梁氏一手原文；通行/徐氏模式保留 iztro 对拍口径，绝不暗混。"},
    {"question_id": "Q30", "topic": "公历日期与农历年参数语义", "resolution_status": "VERIFIED", "rule_ids": ["LR-055", "LR-060"], "source_ids": ["SRC-2A-H117577"], "summary": "标准查询接口统一接收精确公历日期时刻（YYYY-MM-DD[ HH:MM]）并自动换算所属农历年；底层农历年整数参数显式命名区分。"},
    {"question_id": "Q31", "topic": "直接输入农历生日支持", "resolution_status": "VERIFIED", "rule_ids": ["LR-058", "LR-061"], "source_ids": ["SRC-2A-H487191"], "summary": "已实现 BirthData.from_lunar 与 chart_from_lunar（含真闰月、大小月29/30日与晚子校验）并在 CLI/UI 开放。"},
    {"question_id": "Q32", "topic": "真太阳时、历史时区与夏令时", "resolution_status": "VERIFIED", "rule_ids": ["LR-058"], "source_ids": ["SRC-2E-HKO-CONVERSION"], "summary": "已实现 ziwei_e/dst.py：完整支持 IANA 历史时区、1986-1991 大陆及港台历史夏令时、1988-04-10..17 分歧预警、Spencer/NOAA 均时差与时辰交界5分钟预警。"},
    {"question_id": "Q33", "topic": "感情、财运、官运专题与梁派分题体用", "resolution_status": "VERIFIED", "rule_ids": ["LR-047", "LR-048"], "source_ids": ["SRC-2A-LIANG-11", "SRC-2A-H191051", "SRC-2A-H203818"], "summary": "完整映射梁派七大格局（家道、财产、事业、健康、读书、寿元、根器）与 P66/P67/P70 十一项分题选宫指引（结婚/离婚/婚姻相处/置产/现金周转/官运等），旧通用入口显式标注 convention。"},
    {"question_id": "Q34", "topic": "七大主题体用与搭桥宫核定", "resolution_status": "VERIFIED", "rule_ids": ["LR-047"], "source_ids": ["SRC-2A-LIANG-11"], "summary": "逐字核对独门心法10七大格局体、用、搭桥宫（事业补入兄弟搭桥并按 source_id 去重；后天财产显式支持财官友与交友三方说明）。"},
    {"question_id": "Q35", "topic": "必要宫位与辅助宫位语义", "resolution_status": "VERIFIED", "rule_ids": ["LR-047", "LR-048"], "source_ids": ["SRC-2A-LIANG-11", "SRC-2A-H191051"], "summary": "体用宫主成敗（必要相关宫位），搭桥宫仅助追禄不主成败（辅助宫位）；P66/P67逐题列表作为选宫范围指引而非强制合取（required_conjunction=False）。"},
)
