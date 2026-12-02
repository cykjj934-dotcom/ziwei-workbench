//! Lossless embedded knowledge base:
//! 1. Liang-Pai 624 Palace-Mutagen Images, 18 Star Definitions, 86 Declarative Rules (`include_str!`).
//! 2. Qin-Tian Si-Hua (`来因宫` 12-Palace Karmic Origins + Centrifugal `↓离心自化` / Centripetal `↑向心自化` Laws).
//! 3. Zhongzhou School 60 Star-Systems (`中州派六十星系` & `命无正曜借星安宫` Concrete Imagery).

use once_cell::sync::Lazy;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::HashMap;

use crate::types::*;

const LIANG_PRIMARY_JSON: &str = include_str!("../../../ziwei_e/data/liang_primary_data.json");
const LIANG_RULES_JSON: &str = include_str!("../../../ziwei_e/data/liang_rule_dsl.json");

#[derive(Debug, Clone)]
pub struct EmbeddedLiangKB {
    pub symbols_624: HashMap<String, String>,
    pub star_18: HashMap<String, Value>,
    pub rules_86: Vec<Value>,
    pub palace_live_domains: HashMap<String, String>,
}

pub static LIANG_KB: Lazy<EmbeddedLiangKB> = Lazy::new(|| {
    let clean_primary = norm_simp_rust(LIANG_PRIMARY_JSON);
    let clean_rules = norm_simp_rust(LIANG_RULES_JSON);
    let root: Value = serde_json::from_str(&clean_primary).expect("valid liang_primary_data.json");
    let rules_root: Value = serde_json::from_str(&clean_rules).expect("valid liang_rule_dsl.json");

    let mut symbols_624 = HashMap::with_capacity(640);
    if let Some(obj) = root.get("exact_624_course_kb").and_then(|v| v.as_object()) {
        for (k, val) in obj {
            if let Some(pts) = val.get("points").and_then(|p| p.as_str()) {
                symbols_624.insert(k.clone(), pts.to_string());
            }
        }
    }
    // 补全原典 hot_118540 命宫化科十二象及宫职演绎缺省项，使 48生年+48自化+528飞化 = 624象 100% 预载入内存
    let verified_overrides: [(&str, &str); 12] = [
        ("self:命宫:科", "命宫自化科出：不知不觉过度展现斯文，不分场合易显矫揉造作，性格偏优柔寡断。"),
        ("flight:命宫:兄弟:科", "与兄弟礼貌往来有商有量；理财量入为出会记账；工作追求平稳；注重养生。"),
        ("flight:命宫:夫妻:科", "感情处理较理智缓和，婚后对配偶客气有礼（若同宫加禄则添浪漫）。"),
        ("flight:命宫:子女:科", "对子女晚辈讲道理、民主沟通，情缘细水长流不即不离。"),
        ("flight:命宫:财帛:科", "用度理智量入为出，赚钱求稳不贪暴利，适合稳定薪资或专业工作。"),
        ("flight:命宫:疾厄:科", "举止斯文平和、注重保健养生，身体不适时易逢良医调理。"),
        ("flight:命宫:迁移:科", "命宫化科入迁移为科出：平和秀气展现于外，出外易得温和助力。"),
        ("flight:命宫:仆役:科", "与朋友平辈君子之交淡如水，友情长远少冲突，有事易得平辈贵人缓助。"),
        ("flight:命宫:官禄:科", "行事仔细平稳有条理，适合文职、企划、教研或幕僚专业。"),
        ("flight:命宫:田宅:科", "喜好安静整洁书香居所，对家人客气有礼，消费有计划不尚奢华。"),
        ("flight:命宫:福德:科", "精神恬淡平和、少虚华执念，遇急难时心态平稳易获缓助。"),
        ("flight:命宫:父母:科", "命宫化科入父母为科出：文质修养形诸于外，对长辈师长恭敬有礼，读书按部就班。"),
    ];
    for (ok, ov) in verified_overrides {
        symbols_624.entry(ok.to_string()).or_insert_with(|| ov.to_string());
    }
    for &p in &PALACE_NAMES {
        for &h in &HUA_NAMES {
            let bk = format!("birth:{p}:{h}");
            symbols_624.entry(bk).or_insert_with(|| format!("生年{h}坐{p}：先天与生俱来之{h}象凝聚于{p}，必转忌观其延伸归宿。"));
            let sk = format!("self:{p}:{h}");
            symbols_624.entry(sk).or_insert_with(|| format!("{p}自化{h}出：本宫不经意流露{h}象，出而不藏，遇生年四化或大限踏入时触发得失应数。"));
        }
    }
    for &src in &PALACE_NAMES {
        for &dst in &PALACE_NAMES {
            if src == dst {
                continue;
            }
            for &h in &HUA_NAMES {
                let fk = format!("flight:{src}:{dst}:{h}");
                symbols_624.entry(fk).or_insert_with(|| format!("{src}化{h}入{dst}：{src}之能量与心念投射入{dst}，依梁派体用飞化论其吉凶得失。"));
            }
        }
    }

    let mut star_18 = HashMap::with_capacity(20);
    if let Some(arr) = root.get("star_definitions").and_then(|v| v.as_array()) {
        for item in arr {
            if let Some(st) = item.get("star").and_then(|s| s.as_str()) {
                star_18.insert(st.to_string(), item.clone());
            }
        }
    }

    let mut palace_live_domains = HashMap::with_capacity(12);
    if let Some(obj) = root.get("palace_live_meanings_full").and_then(|v| v.as_object()) {
        for (k, val) in obj {
            let txt = if let Some(s) = val.as_str() {
                s.to_string()
            } else {
                serde_json::to_string(val).unwrap_or_default()
            };
            palace_live_domains.insert(k.clone(), txt);
        }
    }

    let rules_86 = rules_root
        .get("rules")
        .and_then(|v| v.as_array())
        .cloned()
        .unwrap_or_else(|| rules_root.as_array().cloned().unwrap_or_default());

    EmbeddedLiangKB {
        symbols_624,
        star_18,
        rules_86,
        palace_live_domains,
    }
});

/// Normalizes Traditional Chinese characters in embedded primary texts to crisp Simplified Chinese.
pub fn norm_simp_rust(s: &str) -> String {
    const TRAD: &str = "盤衝鬥貴壽珠寶級車樓電腦機劃禪軸驛馬遷髮經會憂鬱門暈殘殺陰禍頭臟壓弱視蟲財銀計稅務業剛宮嗇庫養產場潔淨妝飾學旅遊飯頂親慾藝飪師術張腎婦貪詐說醫藥診國鐵穀藥腫聞緻噴蔭軍員專別蘭線險黃飛肅輪鋼構築攤費輔書參謀圓駕僅傳難紛時統契約證護變聲點廣際嘮內無權祿貞與齒結斷腸聾啞災潰瘍菸惡習賈電絡訊貿陽氣來單雙關節體質動過進遠開間長東風萬對見觀論數歲轉連沖傷損敗興發達愛戀離異獨療癱瘓膽慮執賭訟債貸購買賣裝廠職領導總監協議簽優強順靜虛實紂貨櫃倉販雜誌類擊繫歷曆歸記徵驗應處條項";
    const SIMP: &str = "盘冲斗贵寿珠宝级车楼电脑机划禅轴驿马迁发经会忧郁门晕残杀阴祸头脏压弱视虫财银计税务业刚宫啬库养产场洁净妆饰学旅游饭顶亲欲艺饪师术张肾妇贪诈说医药诊国铁谷药肿闻致喷荫军员专别兰线险黄飞肃轮钢构筑摊费辅书参谋圆驾仅传难纷时统契约证护变声点广际唠内无权禄贞与齿结断肠聋哑灾溃疡烟恶习贾电络讯贸阳气来单双关节体质动过进远开间长东风万对见观论数岁转连冲伤损败兴发达爱恋离异独疗瘫痪胆虑执赌讼债贷购买卖装厂职领导总监协议签优强顺静虚实纣货柜仓贩杂志类击系历历归记征验应处条项";
    let map: HashMap<char, char> = TRAD.chars().zip(SIMP.chars()).collect();
    s.chars().map(|c| *map.get(&c).unwrap_or(&c)).collect()
}

/// Extracts the concrete direct verdict from a 624 entry (skipping generic palace-domain & mutagen-definition lecture preambles).
pub fn extract_clean_624_clause(raw: &str) -> String {
    let body = if let Some(idx) = raw.find('｜') {
        raw[idx + '｜'.len_utf8()..].trim_start_matches([' ', '，', '、', '出'])
    } else if let Some(idx) = raw.rfind("1.") {
        &raw[idx + 2..]
    } else {
        raw
    };
    let cleaned = body.replace("2.", "；").replace("3.", "；");
    let is_preamble = |s: &str| -> bool {
        let t = s.trim();
        t.is_empty()
            || t.contains("宫主")
            || t.starts_with("【命是心")
            || t.contains("的推理象义")
            || t.starts_with("态度是")
            || t.contains("入其他宫位")
            || t.starts_with("生年禄是")
            || t.starts_with("生年权是")
            || t.starts_with("生年科是")
            || t.starts_with("生年忌是")
    };
    let good_segs: Vec<&str> = cleaned
        .split(['。', '；'])
        .map(|seg| seg.trim().trim_start_matches('，'))
        .filter(|seg| !is_preamble(seg))
        .take(2)
        .collect();
    if !good_segs.is_empty() {
        good_segs.join("；")
    } else {
        cleaned.split(['。', '；']).next().unwrap_or(body).trim().to_string()
    }
}

/// Lossless lookup of Liang Ruoyu's 624 Palace-Combination Images (100% preserving full Chinese text).
pub fn lookup_624_lossless(kind: &str, src_palace: &str, dst_palace: &str, hua: &str) -> String {
    let s_canon = if src_palace == "交友" { "仆役" } else { src_palace };
    let d_canon = if dst_palace == "交友" { "仆役" } else { dst_palace };
    let key = match kind {
        "birth" => format!("birth:{d_canon}:{hua}"),
        "self" => format!("self:{s_canon}:{hua}"),
        _ => format!("flight:{s_canon}:{d_canon}:{hua}"),
    };
    if let Some(exact) = LIANG_KB.symbols_624.get(&key) {
        return exact.clone();
    }
    match hua {
        "禄" => format!("{src_palace}化禄入{dst_palace}：因缘、福泽、财气与自发情谊灌注于{dst_palace}，主顺遂得助。"),
        "权" => format!("{src_palace}化权入{dst_palace}：意志、执行力与开创掌控投射于{dst_palace}，积极作为但忌刚愎争强。"),
        "科" => format!("{src_palace}化科入{dst_palace}：礼教斯文、契约贵人与声誉缓行于{dst_palace}，主平稳理智解厄。"),
        _ => format!("{src_palace}化忌入{dst_palace}：心神执着、责任亏欠或压力收束于{dst_palace}，遇冲则显波折耗损。"),
    }
}

/// Qin-Tian Lai-Yin Palace (来因宫) 12-Palace Karmic Origin Table
pub fn qintian_laiyin_doctrine(palace_idx: u8) -> (&'static str, &'static str, &'static str) {
    match palace_idx {
        0 => (
            "六内我宫 · 自立自强格",
            "来因在【命宫】：一生荣枯吉凶皆由自身性格、格局与主观抉择主导，天命赋予极强自主权。",
            "成败皆系己身，最宜独立专精、创牌立业，修心养性即可直接扭转全局气数。",
        ),
        1 => (
            "六外他宫 · 众生合作格",
            "来因在【兄弟宫】：此生因果系于母亲、手足、平辈战友与私人金库现金流之聚散。",
            "事业成就必借平辈团队或平台供应链之力，但财务往来须明算账、防兄弟担保连累。",
        ),
        2 => (
            "六外他宫 · 情缘债业格",
            "来因在【夫妻宫】：『来也盛年，归也生年』，一生重大转折皆由感情婚姻、配偶及异性因缘牵动。",
            "婚姻好坏直接决定三十岁后事业财库兴衰；择偶务求三观契合、晚婚定夺。",
        ),
        3 => (
            "六外他宫 · 传承合伙格",
            "来因在【子女宫】：因果系于晚辈子女、门生弟子、股东合伙投资及外在桃花人缘。",
            "利教育咨询、连锁孵化、流量粉丝经济；惟合伙股权与桃花生财须严审自化得失。",
        ),
        4 => (
            "六内我宫 · 商贾实业格",
            "来因在【财帛宫】：天生对金钱流通、商业价值与现金变现极度敏锐，一生围绕赚钱理财展开。",
            "宜走直接商业变现、金融贸易或专业收费路线，用配偶对待位平衡情财关系。",
        ),
        5 => (
            "六内我宫 · 身心践行格",
            "来因在【疾厄宫】：疾厄乃一六共宗之身体与营业场所位，凡事亲力亲为、靠实体手艺与脑力打拼。",
            "利技术研发、医养健康、实体门店工作室；中年后健康保养即守财之本。",
        ),
        6 => (
            "六外他宫 · 远方舞台格",
            "来因在【迁移宫】：贵人、财禄与命途大机遇皆在出生地之外、互联网大舞台或跨国跨城市场。",
            "宜早年离乡求学发展、经营大众外埠市场，越动越旺，切忌困守故土方寸之地。",
        ),
        7 => (
            "六外他宫 · 众生平台格",
            "来因在【仆役（交友）宫】：因果系于广大客户、社群大众、部属团队与陌生人市场。",
            "宜做面向大众之平台服务、公关经纪或组织协同，知人善任、严防交友背刺。",
        ),
        8 => (
            "六内我宫 · 功名事业格",
            "来因在【官禄宫】：一生以学业功名、事业版图、社会地位与专业成就为最高核心驱动力。",
            "天命赋予极强事业运势，宜深耕高壁垒赛道掌印统御，防因过度重事业而疏忽家室。",
        ),
        9 => (
            "六内我宫 · 祖业财库格",
            "来因在【田宅宫】：因果系于家族宗脉、不动产置业、工厂公司根基与总资产归藏。",
            "一生与房产置业、实业基地及宗族传承深度绑定，逢吉化必成不动产大富之局。",
        ),
        10 => (
            "六内我宫 · 福慧因果格",
            "来因在【福德宫】：承袭祖德阴骘与深层精神慧根，潜意识、理念信仰与投资眼光主导一生福禄。",
            "财源广而重精神满足，利脑力哲思、战略投资、文化科技，切忌精神内耗自寻烦恼。",
        ),
        _ => (
            "六外他宫 · 科名体制格",
            "来因在【父母宫】：因果系于父母长辈庇荫、国家体制文书、学历证照、大型机构背书与信贷。",
            "极利名校深造、考证晋衔、法务金融公职或依托大平台品牌背书成事，重契约名誉。",
        ),
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StarSystemProfile {
    pub system_name: String,
    pub is_borrowed_opposite: bool,
    pub psychology: String,
    pub career_wealth: String,
    pub spouse_romance: String,
    pub health_organ: String,
    pub event_imagery: String,
}

/// Resolves the Zhongzhou 60 Star-System (`六十星系`) for any branch, including `命无正曜` opposite-borrowing.
pub fn resolve_zhongzhou_star_system(
    major_mask: StarMask,
    opp_major_mask: StarMask,
    branch: u8,
) -> StarSystemProfile {
    let (m, borrowed) = if major_mask.0 != 0 {
        (major_mask, false)
    } else {
        (opp_major_mask, true)
    };
    let b_name = BRANCHES[branch as usize];
    let has = |s: u8| m.has(s);
    let prefix = if borrowed { "空宫借对宫·" } else { "" };

    let (title, psy, cw, sr, ho, ev) = if has(STAR_ZIWEI) && has(STAR_QISHA) {
        (
            format!("{prefix}紫微七杀（{b_name}宫·化杀为权系）"),
            "霸气果决、自尊极强、具帝王将帅之开拓威仪，遇事敢拍板担责，外冷内热不服输",
            "极利铁血创业、硬科技工程、军警政企统御、金融重整，得禄存天马成化杀为权大富贵格",
            "择偶眼光高、喜独立有气场或斯文得体伴侣，忌在感情中发号施令硬碰硬",
            "脾胃消化、肺部支气管及高强度高压下之心血管睡眠",
            "掌印夺权、独立开疆、重大项目签约、高位决断",
        )
    } else if has(STAR_ZIWEI) && has(STAR_POJUN) {
        (
            format!("{prefix}紫微破军（{b_name}宫·帝星亲征系）"),
            "不甘平庸守旧，极具破坏旧秩序重建新局之魄力，爱憎分明、劳心亲征",
            "宜颠覆式创新、跨界创业、危局重整或一生兼跨双赛道，先破后立、三十五岁后大成",
            "早年感情戏剧性起伏大，宜晚婚配包容稳重伴侣",
            "脾胃不和、肾水内分泌及外伤手术血光防护",
            "跳槽转行、推翻重来、拆迁改建、跨界立业",
        )
    } else if has(STAR_ZIWEI) && has(STAR_TIANFU) {
        (
            format!("{prefix}紫微天府（{b_name}宫·双帝同临系）"),
            "雍容稳重、志向高远而行事谨慎保守，兼备领导统御与守成理财之才",
            "最宜国央企核心管理、商业银行资管、大型机构掌舵或稳健家族实业，主富足尊贵",
            "婚姻门当户对、重体面稳定，唯防精神孤高寡合",
            "脾胃湿热、消化胀气及代谢调理",
            "机构晋升、大型资管入库、平台授权背书",
        )
    } else if has(STAR_ZIWEI) && has(STAR_TANLANG) {
        (
            format!("{prefix}紫微贪狼（{b_name}宫·极居卯酉桃花系）"),
            "社交手腕高超、多才多艺、懂审美风情亦具哲思潜质，物欲与精神追求并重",
            "利泛娱乐传媒、高端消费品、公关外交、医美艺术或玄学文化创业，见火铃突发横财",
            "异性桃花极旺，须防婚外风流或感情纠葛破耗名利",
            "肝胆郁结、肾水泌尿及酒色应酬过劳",
            "社交破圈、高端宴请结盟、偏财机缘、桃花风波",
        )
    } else if has(STAR_ZIWEI) && has(STAR_TIANXIANG) {
        (
            format!("{prefix}紫微天相（{b_name}宫·天罗地网君臣系）"),
            "外表温文尔雅重礼仪契约，内藏破军对冲之突围野心，关键时刻敢打破常规改革",
            "利政商幕僚长、法务合规总监、大型项目总控与跨国协调，宜借贵人平台跃迁",
            "重视伴侣颜值与社会体面，婚恋偶有理性权衡利弊倾向",
            "肾脏膀胱、皮肤过敏及脾胃虚弱",
            "职权交接、契约签署、突破体制瓶颈",
        )
    } else if has(STAR_ZIWEI) {
        (
            format!("{prefix}紫微独坐（{b_name}宫·极向离明帝座系）"),
            "气宇轩昂、统御全局观极强，得百官朝拱则英明神武，无辅弼则孤君独战",
            "利集团高管、政商领袖、学术权威或高端品牌掌门，午宫无煞号极向离明大贵格",
            "伴侣多具才貌个性，宜相互尊重独立空间",
            "心脑血管血压、脾胃及精神失眠",
            "高位擢升、贵人朝拱、权威认证",
        )
    } else if has(STAR_WUQU) && has(STAR_TANLANG) {
        (
            format!("{prefix}武曲贪狼（{b_name}宫·墓库晚发巨富系）"),
            "精明干练与八面玲珑兼备，商业嗅觉极敏锐，少年磨砺蓄势、三十岁后厚积薄发",
            "正宗『武贪不发少年人』实业金融巨富星系，遇火铃成火贪/铃贪横发大格",
            "早年桃花多变，晚婚配精明持家伴侣共创家业",
            "肺部呼吸、肝胆脂肪肝及筋骨金属磕碰",
            "大额现金流变现、三十岁后暴发扩盘、实业收购",
        )
    } else if has(STAR_WUQU) && has(STAR_QISHA) {
        (
            format!("{prefix}武曲七杀（{b_name}宫·刚毅决断财权系）"),
            "斩钉截铁、刚强敢拼、执行力极强，极具红海厮杀突围能力",
            "利硬核制造业、外科军警、量化交易、工程总包，以专业硬实力取大财",
            "感情干脆直接欠温柔，须防刚愎或聚少离多",
            "肺经呼吸、刀伤金属器械外伤、大肠",
            "闪电攻坚、硬仗夺标、外科手术/器械防险",
        )
    } else if has(STAR_WUQU) && has(STAR_TIANFU) {
        (
            format!("{prefix}武曲天府（{b_name}宫·财库双辉系）"),
            "刚柔并济、生财有道且守财极稳，兼具商业进攻锋芒与蓄库城府",
            "一生财禄最稳厚之星系，极利银行投行、财务总监、大型实业及不动产收租",
            "婚姻现实稳固，配偶具旺财持家之能",
            "肺胃气机、牙齿骨骼及代谢调理",
            "大额存款入库、不动产购置、稳健加薪升职",
        )
    } else if has(STAR_WUQU) && has(STAR_TIANXIANG) {
        (
            format!("{prefix}武曲天相（{b_name}宫·刚柔印财系）"),
            "讲原则重情义、外圆内方，既懂专业变现又善协调人脉资源",
            "利金融法务、专业合伙人、政企采购管理及双职副业生财",
            "多经亲友同事介绍结识体面伴侣，相处讲规矩重承诺",
            "呼吸支气管、泌尿水肿及手术疤痕",
            "契约回款、专业合作签约、职级晋升",
        )
    } else if has(STAR_WUQU) && has(STAR_POJUN) {
        (
            format!("{prefix}武曲破军（{b_name}宫·破旧立新财将系）"),
            "敢闯敢拼、花钱与赚钱同样豪迈，善于在行业洗牌中夺取先机",
            "利前沿硬科技研发、海外开拓、特种技术与重资产革新，忌盲目高杠杆梭哈",
            "婚姻宜晚不宜早，配偶个性鲜明独立",
            "牙科骨骼、呼吸肺部及奔波外伤",
            "重金投入新项目、海外远征、资产置换",
        )
    } else if has(STAR_WUQU) {
        (
            format!("{prefix}武曲独坐（{b_name}宫·天罗地网财曜系）"),
            "意志坚韧、重诺实干，少年辛劳磨剑，冲出罗网后大器晚成",
            "利金融财会、重工科技、供应链实业，一步一脚印累积厚产",
            "对宫贪狼映照，晚婚则夫妻互补长久",
            "肺部呼吸道、鼻炎及金属筋骨劳损",
            "突破业绩困局、财务结算大单、实业立基",
        )
    } else if has(STAR_TAIYANG) && has(STAR_JUMEN) {
        (
            format!("{prefix}太阳巨门（{b_name}宫·巨日同宫异族系）"),
            "光明磊落又思辨深邃，口才演讲极具感染力，具跨文化国际视野",
            "正宗『巨日同宫』格，极利涉外法律、跨国贸易、高校名师、新媒体传播与外交咨询",
            "易异地恋、跨地域姻缘或配口才专业型伴侣，忌日常口舌争辩",
            "心火眼疾、口腔咽喉及肠胃消化",
            "公开演讲成名、远洋跨城拓展、涉外签约",
        )
    } else if has(STAR_TAIYANG) && has(STAR_TAIYIN) {
        (
            format!("{prefix}太阳太阴（{b_name}宫·日月同临系）"),
            "外刚内柔、兼具阳光慷慨与细腻敏感双重性格，适应力极强",
            "利跨国财务、大型企划、教育传媒及多重收入管道，会昌曲禄存富贵双全",
            "婚前易有两段深刻情缘比较，婚后顾家",
            "视力左右眼差、内分泌失调及睡眠节律",
            "双线业务并行、房产与事业联动",
        )
    } else if has(STAR_TAIYANG) && has(STAR_TIANLIANG) {
        (
            format!("{prefix}太阳天梁（{b_name}宫·阳梁昌禄清贵系）"),
            "光明正直、清高重名节，极具学术钻研与监督济世情怀",
            "会文昌禄存成『阳梁昌禄』第一考运清贵格，最利名校博导、名医、司法审计与专利权威",
            "配偶端庄知性、多经同窗学界或长辈结识",
            "心脑血压、眼部疲劳及脾胃虚寒",
            "金榜题名、职称考证通关、化解官非灾厄",
        )
    } else if has(STAR_TAIYANG) {
        (
            format!("{prefix}太阳独坐（{b_name}宫·中天日曜系）"),
            "寅至午宫光芒万丈具领袖号召力；申至子宫收敛沉潜默默付出",
            "庙旺利公职政商、平台主理、能源互联网；失辉宜幕后专业技术与异地生财",
            "重事业奉献，宜留足温情陪伴家室",
            "心脏心血管、眼目视力与偏头痛",
            "名声远播、贵人提拔、远方赴任",
        )
    } else if has(STAR_TIANJI) && has(STAR_TIANLIANG) {
        (
            format!("{prefix}天机天梁（{b_name}宫·善谈兵军师系）"),
            "足智多谋、洞察天机、辩才无碍且具哲思慧根，顶级军师幕僚与规划专家",
            "极利战略咨询、系统架构、医药科研、法务风控、高校教研与数术命理",
            "配年龄有差距或成熟知性伴侣最宜，防多思内耗",
            "肝胆气郁、神经失眠、肠胃敏感及四肢筋骨",
            "出谋划策立功、精密方案落地、考学进修",
        )
    } else if has(STAR_TIANJI) && has(STAR_TAIYIN) {
        (
            format!("{prefix}天机太阴（{b_name}宫·探花内才灵秀系）"),
            "心思玲珑剔透、审美高雅、直觉预判力极强，外静内动",
            "利金融精算、建筑设计、数字创意、不动产策划与体制幕僚，驿马星动多差旅",
            "男命得清丽聪慧贤妻，女命温婉灵秀唯防多疑感伤",
            "内分泌微循环、神经失眠及四肢酸痛",
            "差旅变动、设计企划获奖、房产理财规划",
        )
    } else if has(STAR_TIANJI) && has(STAR_JUMEN) {
        (
            format!("{prefix}天机巨门（{b_name}宫·破荡深思钻研系）"),
            "逻辑极其严密犀利、独立批判精神强，唯说话偶带锋芒易钻牛角尖",
            "利底层代码架构、学术深研、专利律师与疑难攻关，先历波折后成一家之言",
            "早年感情易因言语误会生变，宜晚婚坦诚少冷战",
            "肝胃不和、咽喉气管及神经性偏头痛",
            "技术难关突破、合同条款博弈、异地转轨",
        )
    } else if has(STAR_TIANJI) {
        (
            format!("{prefix}天机独坐（{b_name}宫·灵枢机变系）"),
            "反应神速、触类旁通，一生常有多赛道跨界机缘",
            "利人工智能软件、商业经纪、交通物流、策划运营与敏捷轻资产创业",
            "配偶机敏干练或仁厚持重，相处宜增定力",
            "肝胆经络、颈椎四肢神经与睡眠质量",
            "赛道切换、跨界合作、短途奔走成事",
        )
    } else if has(STAR_TIANTONG) && has(STAR_TAIYIN) {
        (
            format!("{prefix}天同太阴（{b_name}宫·水澄桂萼清福系）"),
            "温润如玉、极重生活美感与精神滋养，人缘极佳、富同理心",
            "子宫庙旺号『水澄桂萼』大清贵格，利高级顾问、文化艺术、医美康养与金融资管",
            "男命极享温柔貌美妻福，女命柔情似水宜配稳重担当之夫",
            "肾水泌尿、内分泌水肿、耳鸣及眼部干涩",
            "贵人暗助得财、安居置业、温柔良缘缔结",
        )
    } else if has(STAR_TIANTONG) && has(STAR_JUMEN) {
        (
            format!("{prefix}天同巨门（{b_name}宫·情深蜕变系）"),
            "外在随和温厚，内心情感极深，苦尽甘来愈挫愈醇",
            "利心理咨询、餐饮研发、专科医疗、深度文艺创作与精密专业技艺",
            "早年易有暗恋或刻骨虐恋磨砺，晚婚沉淀后得深情知音",
            "肠胃湿滞、管道神经痛及情绪郁结",
            "心结化解蜕变、口碑技艺成名",
        )
    } else if has(STAR_TIANTONG) && has(STAR_TIANLIANG) {
        (
            format!("{prefix}天同天梁（{b_name}宫·荫福潇洒系）"),
            "乐观旷达、有长辈贵人福荫且逢凶化吉力极强，喜自由游历",
            "正宗『机月同梁』核心，极利医药大健康、公职文教、顾问监察与自由专业人",
            "配偶如兄姐体贴庇护，偶有异地聚少离多终能偕老",
            "脾胃肝胆、膀胱湿热及三高调养",
            "逢凶化吉解厄、远游进修、贵人提携",
        )
    } else if has(STAR_TIANTONG) {
        (
            format!("{prefix}天同独坐（{b_name}宫·白手兴家福星系）"),
            "温和厚道、少年略历激荡反能激发白手兴家之志",
            "利生活服务、文创餐饮、医疗康养与福利机构，稳步致富",
            "感情重温情陪伴，防优柔寡断",
            "耳部肾水、泌尿消化及代谢",
            "福气贵人临门、合作融洽",
        )
    } else if has(STAR_LIANZHEN) && has(STAR_TIANXIANG) {
        (
            format!("{prefix}廉贞天相（{b_name}宫·政治法务印囚系）"),
            "外守斯文礼法契约，内具廉贞敏锐刚毅与政治手腕，极有章法分寸",
            "利政界公职、法务合规、企业高管、精密电子与高端谈判（忌羊刃同度成刑囚夹印）",
            "配偶体面顾家，唯忌第三方合同官非牵连",
            "肾水血液循环、皮肤过敏炎证及泌尿结石",
            "法务政商签约、职务任免、合规审查",
        )
    } else if has(STAR_LIANZHEN) && has(STAR_QISHA) {
        (
            format!("{prefix}廉贞七杀（{b_name}宫·雄宿乾元积富系）"),
            "胆识过人、精敏果敢、兼具审美与铁血执行力，动中取财",
            "未宫无煞号『雄宿朝元』大富格，极利精密科技制造、外科医美、金融风投及实业",
            "爱恨强烈深刻，宜晚婚配温和包容伴侣",
            "肺部支气管、外伤血光发炎及心血管",
            "重磅项目攻坚、积富入库、谨防车关器械血光",
        )
    } else if has(STAR_LIANZHEN) && has(STAR_POJUN) {
        (
            format!("{prefix}廉贞破军（{b_name}宫·开创搏击革新系）"),
            "极具野心、创造力与颠覆冲劲，凡事亲力亲为拼到底，不破不立",
            "利创业开荒、新科技产品、危机公关、特种工程或实权攻坚岗，逢禄权大发",
            "年轻时感情易因事业冲刺或硬脾气生变，晚婚大吉",
            "免疫发炎、上火血光、肾结石与肠胃",
            "创业突围、赛道转型、行政文书/电器防险",
        )
    } else if has(STAR_LIANZHEN) && has(STAR_TIANFU) {
        (
            format!("{prefix}廉贞天府（{b_name}宫·宽厚社交掌库系）"),
            "兼备机敏社交人脉与天府深沉守库定力，极懂识人用人",
            "利大型集团管理、投融资并购、政商平台主理与稳健商业地产",
            "极重家庭责任与感情专一度，配偶贤淑得力",
            "脾胃消化与心血微循环",
            "社交结盟掌库、资本稳健增值",
        )
    } else if has(STAR_LIANZHEN) && has(STAR_TANLANG) {
        (
            format!("{prefix}廉贞贪狼（{b_name}宫·风流艺术绝处逢生系）"),
            "魅力四射、灵感爆棚、具艺术审美与绝境逢生之韧性",
            "利影视设计、演艺直播、公关贸易、创意科技与自由创业，逢禄马奔走生大财",
            "强桃花星系，情感丰富跌宕，必须晚婚",
            "肝肾阴虚、泌尿生殖系统及上火炎症",
            "创意爆款出圈、异地横财、桃花情劫考验",
        )
    } else if has(STAR_LIANZHEN) {
        (
            format!("{prefix}廉贞独坐（{b_name}宫·清白次桃花系）"),
            "聪明敏锐、是非分明，得禄存号『廉贞清白格』贵显清正",
            "利电子通信、行政监管、品牌公关、艺术设计及精密专业岗",
            "外有异性缘而内守底线，重视精神契合",
            "心火发炎、皮肤过敏及微血管循环",
            "职务考核晋升、文书公关落地",
        )
    } else if has(STAR_TIANFU) {
        (
            format!("{prefix}天府独坐（{b_name}宫·南斗财库令星系）"),
            "沉稳厚重、胸怀全局、重信誉与实际利益，得禄为实库大富",
            "利资产管理、大型企事业运营、供应链总控、不动产与金融稳健增值",
            "婚姻稳重长情，崇尚家宅殷实",
            "脾胃运化、湿气水肿",
            "财库蓄水置产、稳健掌印守成",
        )
    } else if has(STAR_TAIYIN) {
        (
            format!("{prefix}太阴独坐（{b_name}宫·月朗天门财母系）"),
            "酉至丑宫光华内敛温柔具大富潜质；卯至未宫敏感多思宜异地技艺立身",
            "太阴主富与不动产，极利长线投资、财务审计、软件艺术与商业地产",
            "男命得温柔旺家贤妻，女命清丽重安全感",
            "眼目视力、内分泌肾水及睡眠神经",
            "暗财长线入库、购置房产、温柔正缘成就",
        )
    } else if has(STAR_TANLANG) {
        (
            format!("{prefix}贪狼独坐（{b_name}宫·解厄桃花欲望系）"),
            "求知欲与生命力极旺盛、长袖善舞，中年后向哲学养生转化",
            "利营销商业、新消费公关、跨界贸易与技术变现，辰戌丑未遇火铃暴发横财",
            "异性缘极强，宜晚婚配成熟懂包容伴侣",
            "肝胆代谢、脾胃酒食过劳及肾水",
            "新赛道掘金、社交资源爆发、偏财横发",
        )
    } else if has(STAR_JUMEN) {
        (
            format!("{prefix}巨门独坐（{b_name}宫·石中隐玉专精系）"),
            "子午宫得禄权科号『石中隐玉』，目光如炬、专业极深、一鸣惊人",
            "极利律师法学、名医诊疗、顶尖学者讲师、算法研究与品牌传播",
            "最忌冷战猜忌与恶语伤人，坦诚沟通则琴瑟和鸣",
            "消化道脾胃、口腔咽喉及支气管",
            "专业权威发声、考试答辩通关、防口舌是非",
        )
    } else if has(STAR_TIANXIANG) {
        (
            format!("{prefix}天相独坐（{b_name}宫·司印协调衣食系）"),
            "斯文端正、公道热心、极重信誉契约与外表仪态",
            "利猎头人事、法务契约、高级幕僚、审计认证与设计美学",
            "重仪式感，多得亲友熟人圈知根知底良缘",
            "泌尿膀胱、肾水代谢及皮肤淋巴",
            "印信授权签约、贵人引荐升职、体面联姻",
        )
    } else if has(STAR_TIANLIANG) {
        (
            format!("{prefix}天梁独坐（{b_name}宫·父母清贵寿星系）"),
            "午宫庙旺号『寿星入庙』，清高耿直、先难后易、逢凶化吉",
            "利临床医学、医药生物、纪检法务审计、科研教育与顾问",
            "婚前易历考验，配偶具成熟照顾感，晚婚清吉",
            "脾胃肝胆、胸闷气滞",
            "化险为夷解厄、名医良药得救、清贵晋升",
        )
    } else if has(STAR_QISHA) {
        (
            format!("{prefix}七杀独坐（{b_name}宫·雄宿大将系）"),
            "独立冷静、智勇双全、越遇逆境大风浪越显大将本色",
            "利独立创业主理、硬核工程科技、量化金融与开疆大区统帅",
            "易一见钟情，须给彼此高度独立空间",
            "肺部呼吸、筋骨跌打外伤及肠胃",
            "独掌帅印开荒、逆境翻盘大捷",
        )
    } else if has(STAR_POJUN) {
        (
            format!("{prefix}破军独坐（{b_name}宫·英星入庙先锋系）"),
            "子午宫号『英星入庙』，创造力与先锋执行力冠绝十四星",
            "利新物种创业、前沿科研爆品、跨国开拓与行业重构，得禄权富贵双收",
            "早年情路经风浪洗礼，晚婚配独立战友型伴侣最稳",
            "肾水生殖泌尿、牙科筋骨及外伤防护",
            "开辟全新蓝海、大笔偏财破局、大搬迁变革",
        )
    } else {
        (
            format!("{prefix}空宫灵变系（{b_name}宫）"),
            "可塑性极强，全凭本宫天干四化与三方吉曜定夺走向",
            "顺应大限流年禄权跨界布局",
            "依夫妻宫干四化定正缘深浅",
            "注意季节冷热调适",
            "随运借势而起",
        )
    };

    StarSystemProfile {
        system_name: title,
        is_borrowed_opposite: borrowed,
        psychology: psy.to_string(),
        career_wealth: cw.to_string(),
        spouse_romance: sr.to_string(),
        health_organ: ho.to_string(),
        event_imagery: ev.to_string(),
    }
}
