//! Zero-allocation compact bitmask & index primitives for the 6-layer Rust engine.

use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[repr(transparent)]
pub struct PalaceIdx(pub u8); // 0..12: 命宫..父母

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[repr(transparent)]
pub struct Stem(pub u8); // 0..10: 甲..癸

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[repr(transparent)]
pub struct Branch(pub u8); // 0..12: 子..亥

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[repr(transparent)]
pub struct StarId(pub u8); // 0..38

#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
#[repr(transparent)]
pub struct StarMask(pub u64);

impl StarMask {
    #[inline(always)]
    pub const fn empty() -> Self {
        Self(0)
    }
    #[inline(always)]
    pub const fn with(self, star: u8) -> Self {
        Self(self.0 | (1u64 << (star as u64)))
    }
    #[inline(always)]
    pub const fn has(self, star: u8) -> bool {
        (self.0 & (1u64 << (star as u64))) != 0
    }
    #[inline(always)]
    pub const fn intersects(self, other: Self) -> bool {
        (self.0 & other.0) != 0
    }
    #[inline(always)]
    pub const fn union(self, other: Self) -> Self {
        Self(self.0 | other.0)
    }
    #[inline(always)]
    pub const fn count(self) -> u32 {
        self.0.count_ones()
    }
}

/// Packs 4 transformed StarIds (Lu, Quan, Ke, Ji) into a single 32-bit word.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
#[repr(transparent)]
pub struct MutagenPack(pub u32);

impl MutagenPack {
    #[inline(always)]
    pub const fn new(lu: u8, quan: u8, ke: u8, ji: u8) -> Self {
        Self((lu as u32) | ((quan as u32) << 8) | ((ke as u32) << 16) | ((ji as u32) << 24))
    }
    #[inline(always)]
    pub const fn get(self, hua: usize) -> u8 {
        ((self.0 >> (hua * 8)) & 0xFF) as u8
    }
}

pub const STEMS: [&str; 10] = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"];
pub const BRANCHES: [&str; 12] = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"];
pub const HUA_NAMES: [&str; 4] = ["禄", "权", "科", "忌"];
pub const PALACE_NAMES: [&str; 12] = [
    "命宫", "兄弟", "夫妻", "子女", "财帛", "疾厄",
    "迁移", "仆役", "官禄", "田宅", "福德", "父母",
];
pub const SHICHEN_NAMES: [&str; 12] = [
    "子时(00-01/23-24)", "丑时(01-03)", "寅时(03-05)", "卯时(05-07)",
    "辰时(07-09)", "巳时(09-11)", "午时(11-13)", "未时(13-15)",
    "申时(15-17)", "酉时(17-19)", "戌时(19-21)", "亥时(21-23)",
];

// Star IDs (0..13 = 14 Major Stars; 14..27 = 14 Core Aux/Sha; 28..37 = Yearly Romance/Legal/Noble)
pub const STAR_ZIWEI: u8 = 0;
pub const STAR_TIANJI: u8 = 1;
pub const STAR_TAIYANG: u8 = 2;
pub const STAR_WUQU: u8 = 3;
pub const STAR_TIANTONG: u8 = 4;
pub const STAR_LIANZHEN: u8 = 5;
pub const STAR_TIANFU: u8 = 6;
pub const STAR_TAIYIN: u8 = 7;
pub const STAR_TANLANG: u8 = 8;
pub const STAR_JUMEN: u8 = 9;
pub const STAR_TIANXIANG: u8 = 10;
pub const STAR_TIANLIANG: u8 = 11;
pub const STAR_QISHA: u8 = 12;
pub const STAR_POJUN: u8 = 13;

pub const STAR_ZUOFU: u8 = 14;
pub const STAR_YOUBI: u8 = 15;
pub const STAR_WENCHANG: u8 = 16;
pub const STAR_WENQU: u8 = 17;
pub const STAR_TIANKUI: u8 = 18;
pub const STAR_TIANYUE: u8 = 19;
pub const STAR_LUCUN: u8 = 20;
pub const STAR_TIANMA: u8 = 21;
pub const STAR_QINGYANG: u8 = 22;
pub const STAR_TUOLUO: u8 = 23;
pub const STAR_HUOXING: u8 = 24;
pub const STAR_LINGXING: u8 = 25;
pub const STAR_DIKONG: u8 = 26;
pub const STAR_DIJIE: u8 = 27;

pub const STAR_HONGLUAN: u8 = 28;
pub const STAR_TIANXI: u8 = 29;
pub const STAR_TIANXING: u8 = 30;
pub const STAR_TIANYAO: u8 = 31;
pub const STAR_HUAGAI: u8 = 32;
pub const STAR_XIANCHI: u8 = 33;
pub const STAR_GUCHEN: u8 = 34;
pub const STAR_GUASU: u8 = 35;
pub const STAR_TIANGUAN: u8 = 36;
pub const STAR_TIANFU_YR: u8 = 37;

pub const STAR_COUNT: usize = 38;

pub const STAR_NAMES: [&str; STAR_COUNT] = [
    "紫微", "天机", "太阳", "武曲", "天同", "廉贞", "天府",
    "太阴", "贪狼", "巨门", "天相", "天梁", "七杀", "破军",
    "左辅", "右弼", "文昌", "文曲", "天魁", "天钺", "禄存", "天马",
    "擎羊", "陀罗", "火星", "铃星", "地空", "地劫",
    "红鸾", "天喜", "天刑", "天姚", "华盖", "咸池", "孤辰", "寡宿", "天官", "天福",
];

pub const MASK_MAJORS: StarMask = StarMask((1u64 << 14) - 1);
pub const MASK_SHA_HARD: StarMask = StarMask(
    (1u64 << STAR_QINGYANG) | (1u64 << STAR_TUOLUO) | (1u64 << STAR_HUOXING) | (1u64 << STAR_LINGXING)
);
pub const MASK_SHA_KONG: StarMask = StarMask((1u64 << STAR_DIKONG) | (1u64 << STAR_DIJIE));
pub const MASK_SHA_ALL: StarMask = StarMask(MASK_SHA_HARD.0 | MASK_SHA_KONG.0);
pub const MASK_AUSP_SIX: StarMask = StarMask(
    (1u64 << STAR_ZUOFU) | (1u64 << STAR_YOUBI) | (1u64 << STAR_WENCHANG)
    | (1u64 << STAR_WENQU) | (1u64 << STAR_TIANKUI) | (1u64 << STAR_TIANYUE)
);
pub const MASK_PEACH: StarMask = StarMask(
    (1u64 << STAR_HONGLUAN) | (1u64 << STAR_TIANXI) | (1u64 << STAR_TIANYAO)
    | (1u64 << STAR_XIANCHI) | (1u64 << STAR_TANLANG) | (1u64 << STAR_LIANZHEN)
);

/// Liang-Pai / Tongxing 10-Stem Four-Transformations Table: [Lu, Quan, Ke, Ji]
pub const SIHUA_TONGXING: [[u8; 4]; 10] = [
    [STAR_LIANZHEN, STAR_POJUN, STAR_WUQU, STAR_TAIYANG],      // 甲
    [STAR_TIANJI, STAR_TIANLIANG, STAR_ZIWEI, STAR_TAIYIN],    // 乙
    [STAR_TIANTONG, STAR_TIANJI, STAR_WENCHANG, STAR_LIANZHEN],// 丙
    [STAR_TAIYIN, STAR_TIANTONG, STAR_TIANJI, STAR_JUMEN],     // 丁
    [STAR_TANLANG, STAR_TAIYIN, STAR_YOUBI, STAR_TIANJI],      // 戊
    [STAR_WUQU, STAR_TANLANG, STAR_TIANLIANG, STAR_WENQU],     // 己
    [STAR_TAIYANG, STAR_WUQU, STAR_TAIYIN, STAR_TIANTONG],     // 庚
    [STAR_JUMEN, STAR_TAIYANG, STAR_WENQU, STAR_WENCHANG],     // 辛
    [STAR_TIANLIANG, STAR_ZIWEI, STAR_ZUOFU, STAR_WUQU],       // 壬
    [STAR_POJUN, STAR_JUMEN, STAR_TAIYIN, STAR_TANLANG],       // 癸
];

/// Wu-Hu-Dun (五虎遁): Tiger Palace (寅) starting stem index for birth year stem 0..9
pub const WUHU_TIGER_STEM: [u8; 10] = [2, 4, 6, 8, 0, 2, 4, 6, 8, 0];

/// Lu-Cun (禄存) branch index for stem 0..9: 甲寅(2), 乙卯(3), 丙戊巳(5), 丁己午(6), 庚申(8), 辛酉(9), 壬亥(11), 癸子(0)
pub const LUCUN_BRANCH: [u8; 10] = [2, 3, 5, 6, 5, 6, 8, 9, 11, 0];

/// Kui-Yue (天魁, 天钺) branch indices for stem 0..9
pub const KUI_YUE_BRANCH: [[u8; 2]; 10] = [
    [1, 7],  // 甲: 丑未
    [0, 8],  // 乙: 子申
    [11, 9], // 丙: 亥酉
    [11, 9], // 丁: 亥酉
    [1, 7],  // 戊: 丑未
    [0, 8],  // 己: 子申
    [1, 7],  // 庚: 丑未
    [6, 2],  // 辛: 午寅
    [3, 5],  // 壬: 卯巳
    [3, 5],  // 癸: 卯巳
];

/// Dynamic Wen-Chang / Wen-Qu by stem (流昌/流曲): 甲巳酉, 乙午申, 丙戊申午, 丁己酉巳, 庚亥卯, 辛子寅, 壬寅子, 癸卯亥
pub const LIU_CHANG_QU_BRANCH: [[u8; 2]; 10] = [
    [5, 9], [6, 8], [8, 6], [9, 5], [8, 6],
    [9, 5], [11, 3], [0, 2], [2, 0], [3, 11],
];

/// Dynamic Yearly 12 Minor Deities — Sui-Qian 12 (岁前十二神, starting at anchor branch clockwise)
pub const SUI_QIAN_12: [&str; 12] = [
    "岁建", "晦气", "丧门", "贯索", "官符", "小耗",
    "岁破", "龙德", "白虎", "天德", "吊客", "病符",
];

/// Dynamic Yearly 12 Minor Deities — Jiang-Qian 12 (将前十二神, starting at Three-Harmony Peak clockwise)
pub const JIANG_QIAN_12: [&str; 12] = [
    "将星", "攀鞍", "岁驿", "息神", "华盖", "劫煞",
    "灾煞", "天煞", "指背", "咸池", "月煞", "亡神",
];

/// Bo-Shi 12 (博士十二神)
pub const BOSHI_12: [&str; 12] = [
    "博士", "力士", "青龙", "小耗", "将军", "奏书",
    "飞廉", "喜神", "病符", "大耗", "伏兵", "官府",
];

/// Jian-Chu 12 Day-Officers (建除十二值星)
pub const JIANCHU_12: [&str; 12] = [
    "建", "除", "满", "平", "定", "执", "破", "危", "成", "收", "开", "闭",
];

/// Auspiciousness delta for Jian-Chu 12 Day-Officers: 成(8), 开(10), 定(4), 满(2), 除(1) are auspicious; 破(6), 危(7), 闭(11), 平(3) caution.
pub const JIANCHU_SCORE_DELTA: [i16; 12] = [
    2,   // 建: 利出行上任，忌开仓动土
    6,   // 除: 除旧布新、求医治病吉
    7,   // 满: 丰收圆满、进财置产吉
    -3,  // 平: 平常守旧
    8,   // 定: 契约订盟、领证成家大吉
    3,   // 执: 执守执行
    -12, // 破: 日值月破、大事勿用（唯利拆旧止损手术）
    -7,  // 危: 高危防险、慎远行登高
    11,  // 成: 成就圆满、开业签约嫁娶入宅第一大吉星
    5,   // 收: 收获回款、纳财锁库吉
    10,  // 开: 开张拓展、求职交友上任大吉
    -6,  // 闭: 闭塞收敛、忌开业求医远行
];

#[inline(always)]
pub const fn shift_branch(b: u8, delta: i32) -> u8 {
    (((b as i32 + delta) % 12 + 12) % 12) as u8
}

#[inline(always)]
pub const fn opposite_branch(b: u8) -> u8 {
    (b + 6) % 12
}

#[inline(always)]
pub const fn yin_idx(b: u8) -> usize {
    (b as usize + 10) % 12
}

#[inline(always)]
pub const fn from_yin(idx: i32) -> u8 {
    (((idx % 12 + 12) % 12 + 2) % 12) as u8
}

#[inline(always)]
pub const fn jiang_xing_start(branch: u8) -> u8 {
    // 申子辰->子(0), 巳酉丑->酉(9), 寅午戌->午(6), 亥卯未->卯(3)
    const STARTS: [u8; 4] = [0, 9, 6, 3];
    STARTS[(branch % 4) as usize]
}

#[inline(always)]
pub const fn tianma_branch(branch: u8) -> u8 {
    // 申子辰->寅(2), 巳酉丑->亥(11), 寅午戌->申(8), 亥卯未->巳(5)
    const MA: [u8; 4] = [2, 11, 8, 5];
    MA[(branch % 4) as usize]
}

#[inline(always)]
pub const fn is_branch_clash(a: u8, b: u8) -> bool {
    ((a as i8 - b as i8).unsigned_abs()) == 6
}

#[inline(always)]
pub const fn is_branch_liuhe(a: u8, b: u8) -> bool {
    (a + b) % 12 == 1
}

#[inline(always)]
pub const fn is_branch_sanhe(a: u8, b: u8) -> bool {
    let d = (a + 12 - b) % 12;
    d == 4 || d == 8
}

#[inline(always)]
pub const fn is_branch_hai(a: u8, b: u8) -> bool {
    (a + b) % 12 == 7
}

#[inline(always)]
pub const fn is_branch_xing(a: u8, b: u8) -> bool {
    matches!(
        (a, b),
        (2, 5) | (5, 8) | (8, 2) | (5, 2) | (8, 5) | (2, 8) // 寅巳申三刑
        | (1, 10) | (10, 7) | (7, 1) | (10, 1) | (7, 10) | (1, 7) // 丑戌未三刑
        | (0, 3) | (3, 0) // 子卯刑
        | (4, 4) | (6, 6) | (9, 9) | (11, 11) // 辰午酉亥自刑
    )
}

/// Sixty-Jiazi Na-Yin Five-Elements Bureau (2=水二局, 3=木三局, 4=金四局, 5=土五局, 6=火六局)
pub fn nayin_ju(stem: u8, branch: u8) -> u8 {
    // Compute 0..59 Jiazi index from (stem, branch)
    let mut idx = 0usize;
    for k in 0..60 {
        if (k % 10) as u8 == stem && (k % 12) as u8 == branch {
            idx = k;
            break;
        }
    }
    // 30 Na-Yin pairs (each pair = 2 consecutive Jiazi):
    // 0:海中金(4), 1:炉中火(6), 2:大林木(3), 3:路旁土(5), 4:剑锋金(4),
    // 5:山头火(6), 6:涧下水(2), 7:城头土(5), 8:白蜡金(4), 9:杨柳木(3),
    // 10:泉中水(2), 11:屋上土(5), 12:霹雳火(6), 13:松柏木(3), 14:长流水(2),
    // 15:砂中金(4), 16:山下火(6), 17:平地木(3), 18:壁上土(5), 19:金箔金(4),
    // 20:覆灯火(6), 21:天河水(2), 22:大驿土(5), 23:钗钏金(4), 24:桑柘木(3),
    // 25:大溪水(2), 26:沙中土(5), 27:天上火(6), 28:石榴木(3), 29:大海水(2)
    const PAIR_JU: [u8; 30] = [
        4, 6, 3, 5, 4, 6, 2, 5, 4, 3,
        2, 5, 6, 3, 2, 4, 6, 3, 5, 4,
        6, 2, 5, 4, 3, 2, 5, 6, 3, 2,
    ];
    PAIR_JU[idx / 2]
}

pub fn ju_name(ju: u8) -> &'static str {
    match ju {
        2 => "水二局",
        3 => "木三局",
        4 => "金四局",
        5 => "土五局",
        6 => "火六局",
        _ => "土五局",
    }
}

pub fn star_name_to_id(name: &str) -> Option<u8> {
    STAR_NAMES.iter().position(|&s| s == name).map(|i| i as u8)
}

pub fn branch_name_to_id(name: &str) -> Option<u8> {
    BRANCHES.iter().position(|&b| b == name).map(|i| i as u8)
}

pub fn stem_name_to_id(name: &str) -> Option<u8> {
    STEMS.iter().position(|&s| s == name).map(|i| i as u8)
}

pub fn palace_name_to_id(name: &str) -> Option<u8> {
    let norm = match name {
        "命宮" | "命" => "命宫",
        "事業" | "事业" | "官祿" => "官禄",
        "交友" | "僕役" | "奴仆" => "仆役",
        "財帛" => "财帛",
        "遷移" => "迁移",
        "福德宮" => "福德",
        "田宅宮" => "田宅",
        "父母宮" | "相貌" => "父母",
        "夫妻宮" => "夫妻",
        "兄弟宮" => "兄弟",
        "子女宮" => "子女",
        "疾厄宮" => "疾厄",
        other => other,
    };
    PALACE_NAMES.iter().position(|&p| p == norm).map(|i| i as u8)
}

/// Brightness table indexed by [star_id (0..20)][yin_idx (0..12)] matching ziwei_e/constants.py
pub fn star_brightness(star_id: u8, branch: u8) -> &'static str {
    let yi = yin_idx(branch);
    match star_id {
        STAR_ZIWEI => ["旺", "旺", "得", "旺", "庙", "庙", "旺", "旺", "得", "旺", "平", "庙"][yi],
        STAR_TIANJI => ["得", "旺", "利", "平", "庙", "陷", "得", "旺", "利", "平", "庙", "陷"][yi],
        STAR_TAIYANG => ["旺", "庙", "旺", "旺", "旺", "得", "得", "平", "不", "陷", "陷", "不"][yi],
        STAR_WUQU => ["得", "利", "庙", "平", "旺", "庙", "得", "利", "庙", "平", "旺", "庙"][yi],
        STAR_TIANTONG => ["利", "平", "平", "庙", "陷", "不", "旺", "平", "平", "庙", "旺", "不"][yi],
        STAR_LIANZHEN => ["庙", "平", "利", "陷", "平", "利", "庙", "平", "利", "陷", "平", "利"][yi],
        STAR_TIANFU => ["庙", "得", "庙", "得", "旺", "庙", "得", "旺", "庙", "得", "庙", "庙"][yi],
        STAR_TAIYIN => ["旺", "陷", "陷", "陷", "不", "不", "利", "旺", "旺", "庙", "庙", "庙"][yi],
        STAR_TANLANG => ["平", "利", "庙", "陷", "旺", "庙", "平", "利", "庙", "陷", "旺", "庙"][yi],
        STAR_JUMEN => ["庙", "庙", "陷", "旺", "旺", "不", "庙", "庙", "陷", "旺", "旺", "不"][yi],
        STAR_TIANXIANG => ["庙", "陷", "得", "得", "庙", "得", "庙", "陷", "得", "得", "庙", "庙"][yi],
        STAR_TIANLIANG => ["庙", "庙", "庙", "陷", "庙", "旺", "陷", "得", "庙", "陷", "庙", "旺"][yi],
        STAR_QISHA => ["庙", "旺", "庙", "平", "旺", "庙", "庙", "旺", "庙", "平", "旺", "庙"][yi],
        STAR_POJUN => ["得", "陷", "旺", "平", "庙", "旺", "得", "陷", "旺", "平", "庙", "旺"][yi],
        STAR_WENCHANG => ["陷", "利", "得", "庙", "陷", "利", "得", "庙", "陷", "利", "得", "庙"][yi],
        STAR_WENQU => ["平", "旺", "得", "庙", "陷", "旺", "得", "庙", "陷", "旺", "得", "庙"][yi],
        STAR_HUOXING | STAR_LINGXING => ["庙", "利", "陷", "得", "庙", "利", "陷", "得", "庙", "利", "陷", "得"][yi],
        STAR_QINGYANG => ["", "陷", "庙", "", "陷", "庙", "", "陷", "庙", "", "陷", "庙"][yi],
        STAR_TUOLUO => ["陷", "", "庙", "陷", "", "庙", "陷", "", "庙", "陷", "", "庙"][yi],
        _ => "",
    }
}
