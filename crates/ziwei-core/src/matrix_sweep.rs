//! Multi-Core `rayon` + `tyme4rs` 6-Layer Spatio-Temporal Matrix Engine:
//! Sweeps Natal (`本命`) -> 8+ Decades (`大限`) -> 85 Years (`流年`) -> ~1,051 Lunar Months (`流月`)
//! -> ~31,046 Days (`流日`) -> ~372,552 Two-Hour Periods (`流时`) with ZERO heap allocations in the inner loop.

use rayon::prelude::*;
use serde::{Deserialize, Serialize};
use tyme4rs::tyme::solar::{SolarDay, SolarTerm, SolarYear};
use tyme4rs::tyme::{Culture, Tyme};

use crate::chart::CompactChart;
use crate::solver::NatalSolvedGraph;
use crate::types::*;

// Exact Bitwise Trigger Flags (`trigger_mask: u16`)
pub const TRIG_TRIPLE_JI_CLASH: u16    = 1 << 0; // 三代忌叠冲（高危危机奇点）
pub const TRIG_YING_QI_LOCK: u16       = 1 << 1; // 大限忌冲本命且流年流月流日应期到宫
pub const TRIG_TRIPLE_LU_QUAN: u16     = 1 << 2; // 三代禄权交驰（巅峰突破奇点）
pub const TRIG_LU_DOUBLE_JI_TRAP: u16  = 1 << 3; // 禄逢双忌冲破（杀猪盘/合伙诈骗/破产陷阱）
pub const TRIG_JI_ZHUAN_LU: u16        = 1 << 4; // 忌转禄（苦熬突围逆袭成事）
pub const TRIG_LU_SUI_JI_ZOU: u16      = 1 << 5; // 禄随忌走（贪饵蚀本耗财）
pub const TRIG_HONGLUAN_MARRIAGE: u16  = 1 << 6; // 红鸾天喜+流禄科合夫妻田宅（双向正缘/领证成家）
pub const TRIG_REAL_ESTATE_VAULT: u16  = 1 << 7; // 武贪太阴田宅禄权入库（买房置产锁库奇点）
pub const TRIG_CAREER_PROMOTION: u16   = 1 << 8; // 官禄父母魁钺昌曲禄权共振（金榜升迁夺印）
pub const TRIG_LAWSUIT_GUANFU: u16     = 1 << 9; // 岁前官符+天刑+廉巨昌忌（官非契约诉讼警报）
pub const TRIG_SURGERY_BAIHU: u16      = 1 << 10;// 岁前白虎/病符+流羊+疾厄忌冲（手术血光车关警报）
pub const TRIG_QINTIAN_SELF_LOCK: u16  = 1 << 11;// 钦天自化宫应数引动（得失定数兑现）

/// Stack-allocated 44-byte `Copy` record for every single day + its 12 two-hour (`流时`) scores across 85 years.
#[derive(Debug, Clone, Copy)]
#[repr(C)]
pub struct CompactDaySlot {
    pub solar_ymd: u32,      // YYYYMMDD
    pub lunar_ymd: u32,      // YYYYMMDD (lunar)
    pub is_leap_lunar: u8,   // 0 or 1
    pub age: u8,             // 1..=86
    pub dec_b: u8,           // 0..12
    pub ann_stem: u8,        // 0..10
    pub ann_b: u8,           // 0..12
    pub mon_b: u8,           // 0..12 (Always resolved for continuous scoring; strict flag tracked separately)
    pub day_stem: u8,        // 0..10
    pub day_b: u8,           // 0..12 (Ganzhi day branch)
    pub day_soul_b: u8,      // 0..12 (Liang P130 daily soul palace `(mon_b + ld) % 12`)
    pub jianchu: u8,         // 0..12 (建除十二值星)
    pub best_hour: u8,       // 0..12
    pub worst_hour: u8,      // 0..12
    pub trigger_mask: u16,   // Bitwise flags
    pub scores: [i8; 6],     // [overall, wealth, career, romance, health, legal] in -100..=100
    pub hour_scores: [i8; 12], // 12 two-hour period scores in -100..=100
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MonthSummaryRow {
    pub seq_idx: usize,
    pub solar_year: i32,
    pub lunar_year: i32,
    pub lunar_month: u8,
    pub is_leap: bool,
    pub start_solar: String,
    pub end_solar: String,
    pub decadal_branch: String,
    pub annual_branch: String,
    pub monthly_branch: String,
    pub overlaps_natal_palace: String,
    pub scores: [i8; 6], // [overall, wealth, career, romance, health, legal]
    pub peak_day_ymd: u32,
    pub trough_day_ymd: u32,
    pub trigger_mask: u16,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct YearKLineRow {
    pub year: i32,
    pub ganzhi: String,
    pub age: u8,
    pub decadal_branch: String,
    pub annual_branch: String,
    pub overlaps_natal_palace: String,
    pub open: i8,
    pub close: i8,
    pub high: i8,
    pub low: i8,
    pub scores: [i8; 6], // [overall, wealth, career, romance, health, legal]
    pub sui_qian_at_ming: String,
    pub jiang_qian_at_ming: String,
    pub milestone_flags: Vec<String>,
    pub major_decision_grades: [String; 8], // S/A/B/C/D for the 8 major life decisions
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DecadeSummaryRow {
    pub decade_index: u8,
    pub start_age: u8,
    pub end_age: u8,
    pub start_year: i32,
    pub end_year: i32,
    pub stem_branch: String,
    pub overlaps_natal_palace: String,
    pub scores: [i8; 6],
    pub theme_headline: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SingularityDayEntry {
    pub date: String,
    pub lunar: String,
    pub age: u8,
    pub polarity: String, // "S_AUSPICIOUS" or "S_CRITICAL_ALERT"
    pub primary_domain: String,
    pub jianchu_officer: String,
    pub day_ganzhi: String,
    pub daily_soul_branch: String,
    pub scores: [i8; 6],
    pub best_shichen: String,
    pub caution_shichen: String,
    pub triggers: Vec<String>,
    pub headline: String,
}

pub struct FullMatrixResult {
    pub days: Vec<CompactDaySlot>,
    pub months: Vec<MonthSummaryRow>,
    pub years: Vec<YearKLineRow>,
    pub decades: Vec<DecadeSummaryRow>,
    pub singularities: Vec<SingularityDayEntry>,
    pub total_hours_evaluated: usize,
}

#[inline(always)]
fn clamp_i8(v: i32) -> i8 {
    if v > 98 {
        98
    } else if v < -98 {
        -98
    } else {
        v as i8
    }
}

pub fn format_ymd(ymd: u32) -> String {
    let y = ymd / 10000;
    let m = (ymd / 100) % 100;
    let d = ymd % 100;
    format!("{y:04}-{m:02}-{d:02}")
}

pub fn format_lunar_ymd(ymd: u32, is_leap: u8) -> String {
    let y = ymd / 10000;
    let m = (ymd / 100) % 100;
    let d = ymd % 100;
    if is_leap != 0 {
        format!("{y}-闰{m:02}-{d:02}")
    } else {
        format!("{y}-{m:02}-{d:02}")
    }
}

pub fn decode_trigger_labels(mask: u16) -> Vec<String> {
    let mut out = Vec::new();
    if (mask & TRIG_TRIPLE_LU_QUAN) != 0 { out.push("三代禄权交驰".to_string()); }
    if (mask & TRIG_HONGLUAN_MARRIAGE) != 0 { out.push("红鸾正缘成家锁".to_string()); }
    if (mask & TRIG_REAL_ESTATE_VAULT) != 0 { out.push("买房置产入库锁".to_string()); }
    if (mask & TRIG_CAREER_PROMOTION) != 0 { out.push("魁钺官父夺印升迁".to_string()); }
    if (mask & TRIG_JI_ZHUAN_LU) != 0 { out.push("忌转禄逆袭突围".to_string()); }
    if (mask & TRIG_TRIPLE_JI_CLASH) != 0 { out.push("三代忌叠冲重警".to_string()); }
    if (mask & TRIG_YING_QI_LOCK) != 0 { out.push("大限冲体应期落槌".to_string()); }
    if (mask & TRIG_LU_DOUBLE_JI_TRAP) != 0 { out.push("禄逢双忌破财陷阱".to_string()); }
    if (mask & TRIG_LU_SUI_JI_ZOU) != 0 { out.push("禄随忌走贪饵防耗".to_string()); }
    if (mask & TRIG_LAWSUIT_GUANFU) != 0 { out.push("官符天刑契约官非".to_string()); }
    if (mask & TRIG_SURGERY_BAIHU) != 0 { out.push("白虎病符手术血光".to_string()); }
    if (mask & TRIG_QINTIAN_SELF_LOCK) != 0 { out.push("钦天自化应数兑现".to_string()); }
    out
}

/// Core stack-only evaluator for one Gregorian year (`365/366 days × 12 hours`), executed in parallel via `rayon`.
fn evaluate_single_year(
    chart: &CompactChart,
    solved: &NatalSolvedGraph,
    yr: i32,
) -> Vec<CompactDaySlot> {
    let sy = SolarYear::from_year(yr as isize);
    let day_count = sy.get_day_count();
    let mut out = Vec::with_capacity(day_count);

    // 1. Precompute 12 `节` day-of-year boundaries in `yr` for exact `建除十二值星`
    // SolarTerm index in tyme4rs: 0=小寒(丑=1), 2=立春(寅=2), 4=惊蛰(卯=3) .. 22=大雪(子=0)
    let mut jie_doy = [(0usize, 1u8); 12];
    for k in 0..12usize {
        let term = SolarTerm::from_index(yr as isize, (k * 2) as isize);
        let tsd = term.get_solar_day();
        let doy = if tsd.get_year() as i32 == yr {
            tsd.get_index_in_year()
        } else {
            0
        };
        let m_branch = ((k as u8) + 1) % 12; // k=0 小寒 -> 丑(1), k=1 立春 -> 寅(2), ..., k=11 大雪 -> 子(0)
        jie_doy[k] = (doy, m_branch);
    }

    // 2. Initialize Jan 1 sixty-cycle & lunar cursor
    let sd_jan1 = SolarDay::from_ymd(yr as isize, 1, 1);
    let sc_jan1 = sd_jan1.get_sixty_cycle_day().get_sixty_cycle().get_name();
    let mut sc_chars = sc_jan1.chars();
    let s0 = stem_name_to_id(&sc_chars.next().unwrap_or('甲').to_string()).unwrap_or(0);
    let b0 = branch_name_to_id(&sc_chars.next().unwrap_or('子').to_string()).unwrap_or(0);

    let ld_jan1 = sd_jan1.get_lunar_day();
    let mut cur_lm_obj = ld_jan1.get_lunar_month();
    let mut cur_ly = cur_lm_obj.get_year() as i32;
    let mut cur_lm = cur_lm_obj.get_month() as u8;
    let mut cur_leap = if cur_lm_obj.is_leap() { 1u8 } else { 0u8 };
    let mut cur_lm_days = cur_lm_obj.get_day_count() as u8;
    let mut cur_ld = ld_jan1.get_day() as u8;

    let mdays: [u8; 12] = [
        31,
        if sy.is_leap() { 29 } else { 28 },
        31, 30, 31, 30, 31, 31, 30, 31, 30, 31,
    ];

    let ming_b = chart.soul_branch;
    let cai_b = chart.role_branch[4];
    let guan_b = chart.role_branch[8];
    let fu_b = chart.role_branch[2];
    let jie_b = chart.role_branch[5];
    let tian_b = chart.role_branch[9];
    let fumu_b = chart.role_branch[11];
    let xiong_b = chart.role_branch[1];
    let b_ji = chart.birth_mutagen_branch[3];
    let b_lu = chart.birth_mutagen_branch[0];

    let mut doy = 0usize;
    let mut cur_solar_m_branch = 0u8; // Before 小寒 in early Jan, still in 子(0) month from previous 大雪!

    for m_idx in 0..12usize {
        let sol_m = (m_idx + 1) as u8;
        for sol_d in 1..=mdays[m_idx] {
            // Update solar-term month branch if today hits a `节`
            for &(jdoy, mb) in &jie_doy {
                if doy == jdoy {
                    cur_solar_m_branch = mb;
                }
            }

            let d_stem = ((s0 as usize + doy) % 10) as u8;
            let d_branch = ((b0 as usize + doy) % 12) as u8;
            let jianchu = (d_branch + 12 - cur_solar_m_branch) % 12;

            // Virtual age & Annual branch (by lunar year)
            let age_i32 = (cur_ly - chart.birth_lunar_year + 1).max(1);
            let age = (age_i32.min(110)) as u8;
            let ann_stem = ((cur_ly - 4).rem_euclid(10)) as u8;
            let ann_b = ((cur_ly - 4).rem_euclid(12)) as u8;
            // 严格依梁若瑜《少小限寄夫妻宫》铁律：未入第二大限前（age < 局数 + 10），不以原命宫为大限命宫，而寄于本命夫妻宫（立父母宫为太极）！
            let second_dec_start = chart.decades.get(1).map(|x| x.0).unwrap_or(chart.ju + 10);
            let dec_b = if age < second_dec_start {
                fu_b
            } else {
                chart.decadal_branch_for_age(age).0
            };

            // Liang-Pai Yin-Fang Monthly Soul (`(ann_b - yin_palace_offset + eff_m - 1) % 12`)
            let eff_m = if cur_leap != 0 && cur_ld > 15 {
                (cur_lm % 12) + 1
            } else {
                cur_lm
            };
            let m1_b = (ann_b + 12 - chart.yin_palace_offset) % 12;
            let mon_b = (m1_b + eff_m - 1) % 12;

            // Liang-Pai P130 Daily Soul (`(mon_b + cur_ld) % 12`)
            let day_soul_b = (mon_b + cur_ld) % 12;

            // Active Natal Palace Stems for Decadal, Annual, Monthly, Daily
            let dec_lu_t = chart.palace_fly_target[dec_b as usize][0];
            let dec_qu_t = chart.palace_fly_target[dec_b as usize][1];
            let dec_ke_t = chart.palace_fly_target[dec_b as usize][2];
            let dec_ji_t = chart.palace_fly_target[dec_b as usize][3];

            // 大限对应六大核心宫职（大夫/大财/大疾/大官/大田/大父）——落实梁派「大限定十年吉凶主调，流年定应期」
            let da_fu_b = shift_branch(dec_b, -2);
            let da_cai_b = shift_branch(dec_b, -4);
            let da_jie_b = shift_branch(dec_b, -5);
            let da_guan_b = shift_branch(dec_b, -8);
            let da_tian_b = shift_branch(dec_b, -9);
            let da_fumu_b = shift_branch(dec_b, -11);

            let ann_lu_t = chart.palace_fly_target[ann_b as usize][0];
            let ann_qu_t = chart.palace_fly_target[ann_b as usize][1];
            let ann_ke_t = chart.palace_fly_target[ann_b as usize][2];
            let ann_ji_t = chart.palace_fly_target[ann_b as usize][3];

            let mon_lu_t = chart.palace_fly_target[mon_b as usize][0];
            let mon_qu_t = chart.palace_fly_target[mon_b as usize][1];
            let mon_ke_t = chart.palace_fly_target[mon_b as usize][2];
            let mon_ji_t = chart.palace_fly_target[mon_b as usize][3];

            let day_lu_t = chart.palace_fly_target[day_soul_b as usize][0];
            let day_qu_t = chart.palace_fly_target[day_soul_b as usize][1];
            let day_ke_t = chart.palace_fly_target[day_soul_b as usize][2];
            let day_ji_t = chart.palace_fly_target[day_soul_b as usize][3];

            // Dynamic Yearly Deities (`岁前十二神`: 官符=+4, 岁破=+6, 白虎=+8, 病符=+11, 龙德=+7, 天德=+9; `红鸾`/`天喜`)
            let guanfu_b = (ann_b + 4) % 12;
            let suipo_b = (ann_b + 6) % 12;
            let baihu_b = (ann_b + 8) % 12;
            let bingfu_b = (ann_b + 11) % 12;
            let liu_luan_b = (3 + 12 - ann_b) % 12;
            let liu_xi_b = (liu_luan_b + 6) % 12;
            let liu_yang_b = (LUCUN_BRANCH[ann_stem as usize] + 1) % 12;

            // --- 6-Axis Quantitative Scoring & Bitwise Causal Trigger Detection ---
            let mut trig: u16 = 0;

            let base_pros = (solved.branch_prosperity[ann_b as usize] * 2.2
                + solved.branch_prosperity[mon_b as usize] * 1.6
                + solved.branch_prosperity[day_soul_b as usize] * 1.2
                + solved.branch_prosperity[dec_b as usize] * 1.5) as i32;
            let base_vuln = (solved.branch_vulnerability[ann_b as usize] * 2.0
                + solved.branch_vulnerability[mon_b as usize] * 1.5
                + solved.branch_vulnerability[day_soul_b as usize] * 1.2
                + solved.branch_vulnerability[dec_b as usize] * 1.3) as i32;

            let jc_delta = JIANCHU_SCORE_DELTA[jianchu as usize] as i32;

            // 1. Check Triple Ji Clash (`三代忌叠冲`) & Ying-Qi Lock (`大限忌冲本命且流年流月应期`)
            let dec_clash_b = opposite_branch(dec_ji_t);
            let ann_clash_b = opposite_branch(ann_ji_t);
            let mon_clash_b = opposite_branch(mon_ji_t);
            let day_clash_b = opposite_branch(day_ji_t);

            if (dec_ji_t == b_ji || dec_clash_b == b_ji)
                && (ann_ji_t == dec_ji_t || ann_clash_b == dec_ji_t || ann_b == dec_ji_t)
                && (mon_b == dec_ji_t || mon_ji_t == dec_ji_t || day_soul_b == dec_ji_t)
            {
                trig |= TRIG_TRIPLE_JI_CLASH;
            }
            if (mon_b == dec_clash_b || mon_b == ann_clash_b) && (day_soul_b == dec_clash_b || day_ji_t == dec_ji_t || is_branch_clash(d_branch, dec_ji_t)) {
                trig |= TRIG_YING_QI_LOCK;
            }

            // 2. Check Triple Lu-Quan Surge (`三代禄权交驰`)
            let core_wealth_career = |x: u8| x == ming_b || x == cai_b || x == guan_b || x == tian_b || x == xiong_b;
            if core_wealth_career(dec_lu_t) && core_wealth_career(ann_lu_t) && (core_wealth_career(mon_lu_t) || core_wealth_career(day_lu_t) || mon_b == b_lu) {
                trig |= TRIG_TRIPLE_LU_QUAN;
            }

            // 3. Check Lu Hit Double-Ji Trap (`禄逢双忌冲破`)
            if (mon_lu_t == ann_ji_t && ann_ji_t == dec_ji_t) || (day_lu_t == mon_ji_t && solved.branch_ji_sit_count[day_lu_t as usize] >= 2) {
                trig |= TRIG_LU_DOUBLE_JI_TRAP;
            }

            // 4. Ji-Zhuan-Lu (`忌转禄`) vs Lu-Sui-Ji-Zou (`禄随忌走`)
            if chart.palace_fly_target[mon_ji_t as usize][0] == cai_b || chart.palace_fly_target[mon_ji_t as usize][0] == ming_b {
                trig |= TRIG_JI_ZHUAN_LU;
            }
            if (chart.self_hua_mask[mon_lu_t as usize] & (1 << 3)) != 0 && (day_soul_b == mon_lu_t || day_lu_t == mon_lu_t) {
                trig |= TRIG_LU_SUI_JI_ZOU;
            }

            // 5. Qin-Tian Self-Mutagen Lock Activation
            if chart.self_hua_mask[day_soul_b as usize] != 0 && (mon_b == day_soul_b || ann_b == day_soul_b) {
                trig |= TRIG_QINTIAN_SELF_LOCK;
            }

            // --- Axis 1: Wealth (`财运` — 大限主调 + 流年流月流日应期) ---
            let da_cai_lu_t = chart.palace_fly_target[da_cai_b as usize][0];
            let da_cai_ji_t = chart.palace_fly_target[da_cai_b as usize][3];
            let mut w_sc = (solved.branch_prosperity[cai_b as usize] as i32) * 2 + base_pros - base_vuln + jc_delta;
            if dec_lu_t == cai_b || dec_lu_t == tian_b || dec_qu_t == cai_b || da_cai_lu_t == ming_b || da_cai_lu_t == tian_b { w_sc += 14; }
            if dec_ji_t == cai_b || dec_ji_t == tian_b || da_cai_ji_t == opposite_branch(ming_b) { w_sc -= 14; }
            if ann_b == dec_lu_t || ann_b == da_cai_b { w_sc += 10; }
            if ann_b == dec_ji_t || ann_b == da_cai_ji_t { w_sc -= 12; }
            if ann_lu_t == cai_b || ann_lu_t == tian_b || ann_qu_t == cai_b { w_sc += 18; }
            if mon_lu_t == cai_b || mon_lu_t == tian_b { w_sc += 15; }
            if day_lu_t == cai_b || day_lu_t == tian_b || is_branch_liuhe(d_branch, cai_b) { w_sc += 12; }
            if ann_ji_t == cai_b || ann_clash_b == cai_b || ann_ji_t == xiong_b { w_sc -= 20; }
            if mon_ji_t == cai_b || mon_clash_b == cai_b || mon_b == suipo_b { w_sc -= 16; }
            if day_ji_t == cai_b || is_branch_clash(d_branch, cai_b) { w_sc -= 14; }
            if (ann_lu_t == tian_b || mon_lu_t == tian_b || ann_qu_t == cai_b || dec_lu_t == tian_b || da_tian_b == b_lu)
                && (day_lu_t == tian_b || day_soul_b == tian_b)
                && matches!(jianchu, 2 | 4 | 8 | 9 | 10)
            {
                trig |= TRIG_REAL_ESTATE_VAULT;
                w_sc += 16;
            }

            // --- Axis 2: Career & Exams (`事业考运` — 大限官父主调 + 流年应期) ---
            let da_guan_lu_t = chart.palace_fly_target[da_guan_b as usize][0];
            let da_guan_ji_t = chart.palace_fly_target[da_guan_b as usize][3];
            let mut c_sc = (solved.branch_prosperity[guan_b as usize] as i32) * 2 + base_pros - base_vuln + jc_delta;
            if dec_lu_t == guan_b || dec_qu_t == guan_b || dec_ke_t == fumu_b || da_guan_lu_t == ming_b { c_sc += 14; }
            if dec_ji_t == guan_b || da_guan_ji_t == opposite_branch(ming_b) { c_sc -= 13; }
            if ann_b == da_guan_b || ann_b == dec_qu_t { c_sc += 9; }
            if ann_lu_t == guan_b || ann_qu_t == guan_b || ann_ke_t == fumu_b { c_sc += 18; }
            if mon_lu_t == guan_b || mon_qu_t == guan_b || mon_ke_t == ming_b { c_sc += 15; }
            if day_lu_t == guan_b || day_qu_t == guan_b || day_ke_t == fumu_b { c_sc += 12; }
            if ann_ji_t == guan_b || ann_clash_b == guan_b { c_sc -= 18; }
            if mon_ji_t == guan_b || day_ji_t == guan_b { c_sc -= 14; }
            if (ann_qu_t == guan_b || ann_lu_t == guan_b || ann_ke_t == fumu_b)
                && (mon_lu_t == guan_b || mon_ke_t == fumu_b)
                && (day_lu_t == guan_b || day_qu_t == ming_b)
                && matches!(jianchu, 4 | 8 | 10)
            {
                trig |= TRIG_CAREER_PROMOTION;
                c_sc += 16;
            }

            // --- Axis 3: Romance & Marriage (`感情婚恋` — 大限夫妻主调 + 严格区分本命/流年红鸾天喜) ---
            let liu_fu_b = shift_branch(ann_b, -2);
            let da_fu_lu_t = chart.palace_fly_target[da_fu_b as usize][0];
            let da_fu_ke_t = chart.palace_fly_target[da_fu_b as usize][2];
            let da_fu_ji_t = chart.palace_fly_target[da_fu_b as usize][3];
            let natal_luan_b = (3 + 12 - chart.year_branch) % 12;
            let natal_xi_b = opposite_branch(natal_luan_b);
            let mut r_sc = base_pros - base_vuln + (jc_delta / 2);
            if age >= 18 {
                if da_fu_b == ming_b || da_fu_b == fu_b || da_fu_lu_t == ming_b || da_fu_ke_t == ming_b { r_sc += 14; }
                if dec_ji_t == da_fu_b || dec_ji_t == fu_b || da_fu_ji_t == opposite_branch(ming_b) { r_sc -= 15; }
                // 严格独立判定：双鸾重合 vs 流命踏本命红鸾 vs 流命冲本命红鸾 vs 流年鸾喜入流命/流夫
                if liu_luan_b == natal_luan_b { r_sc += 18; }
                if ann_b == natal_luan_b || ann_b == natal_xi_b { r_sc += 14; }
                if ann_b == fu_b || liu_fu_b == fu_b || liu_fu_b == da_fu_b || liu_luan_b == ann_b || liu_luan_b == liu_fu_b || liu_xi_b == ann_b { r_sc += 16; }
                if chart.palace_fly_target[liu_fu_b as usize][0] == ming_b
                    || chart.palace_fly_target[liu_fu_b as usize][2] == ming_b
                    || chart.palace_fly_target[liu_fu_b as usize][0] == ann_b
                {
                    r_sc += 16;
                }
                if mon_lu_t == fu_b || mon_ke_t == fu_b || mon_b == fu_b || mon_b == liu_fu_b { r_sc += 14; }
                if day_lu_t == fu_b || day_ke_t == ming_b || is_branch_liuhe(d_branch, fu_b) { r_sc += 13; }
                if age >= 24
                    && (ann_b == fu_b || liu_fu_b == fu_b || liu_fu_b == da_fu_b || shift_branch(ann_b, -9) == fu_b || liu_luan_b == natal_luan_b || ann_b == natal_luan_b)
                    && (mon_b == fu_b || mon_b == liu_fu_b || mon_lu_t == fu_b || mon_ke_t == ming_b)
                    && (day_lu_t == fu_b || day_ke_t == ming_b || is_branch_liuhe(d_branch, fu_b))
                    && day_ji_t != fu_b
                    && day_ji_t != liu_fu_b
                    && matches!(jianchu, 4 | 8 | 10)
                {
                    trig |= TRIG_HONGLUAN_MARRIAGE;
                    r_sc += 18;
                }
            }
            if ann_ji_t == fu_b || ann_ji_t == liu_fu_b || ann_clash_b == fu_b { r_sc -= 22; }
            if mon_ji_t == fu_b || day_ji_t == fu_b || is_branch_clash(d_branch, fu_b) { r_sc -= 15; }

            // --- Axis 4: Health & Surgery Safety (`疾厄安全` — 大限疾厄主调 + 流年白虎病符) ---
            let da_jie_ji_t = chart.palace_fly_target[da_jie_b as usize][3];
            let mut h_sc = 18 - (base_vuln * 3 / 2) + (jc_delta / 2);
            if dec_ji_t == jie_b || dec_ji_t == da_jie_b || da_jie_ji_t == opposite_branch(ming_b) { h_sc -= 14; }
            if dec_lu_t == jie_b || dec_ke_t == jie_b { h_sc += 12; }
            if ann_b == da_jie_b && solved.branch_ji_sit_count[da_jie_b as usize] >= 1 { h_sc -= 12; }
            if ann_b == baihu_b || ann_b == bingfu_b || jie_b == liu_yang_b { h_sc -= 16; }
            if ann_ji_t == jie_b || ann_clash_b == jie_b || ann_ji_t == ming_b { h_sc -= 18; }
            if mon_ji_t == jie_b || mon_b == baihu_b || mon_b == bingfu_b { h_sc -= 15; }
            if day_ji_t == jie_b || day_clash_b == jie_b || is_branch_clash(d_branch, jie_b) || is_branch_xing(d_branch, jie_b) {
                h_sc -= 16;
            }
            if (ann_ji_t == jie_b || jie_b == baihu_b || jie_b == liu_yang_b)
                && (mon_ji_t == jie_b || mon_b == bingfu_b || mon_b == baihu_b)
                && (day_ji_t == jie_b || is_branch_clash(d_branch, jie_b))
                && matches!(jianchu, 6 | 7 | 11)
            {
                trig |= TRIG_SURGERY_BAIHU;
                h_sc -= 18;
            }
            if ann_lu_t == jie_b || ann_ke_t == jie_b || mon_ke_t == jie_b { h_sc += 14; }

            // --- Axis 5: Legal & Relatives/Interpersonal (`官非六亲` — 大限父友主调 + 流年官符) ---
            let da_fumu_ji_t = chart.palace_fly_target[da_fumu_b as usize][3];
            let mut l_sc = 14 + (base_pros / 2) - base_vuln + (jc_delta / 2);
            if dec_ji_t == fumu_b || da_fumu_ji_t == ming_b || da_fumu_ji_t == opposite_branch(ming_b) { l_sc -= 13; }
            if dec_ke_t == fumu_b || dec_lu_t == fumu_b { l_sc += 12; }
            if ann_b == guanfu_b || fumu_b == guanfu_b { l_sc -= 16; }
            if ann_ji_t == fumu_b || ann_clash_b == fumu_b || ann_ji_t == chart.role_branch[7] { l_sc -= 16; }
            if mon_ji_t == fumu_b || mon_b == guanfu_b { l_sc -= 14; }
            if day_ji_t == fumu_b || is_branch_xing(d_branch, fumu_b) { l_sc -= 14; }
            if (ann_b == guanfu_b || ann_ji_t == fumu_b || chart.palace_fly_star[ann_b as usize][3] == STAR_LIANZHEN || chart.palace_fly_star[ann_b as usize][3] == STAR_WENCHANG)
                && (mon_b == guanfu_b || mon_ji_t == fumu_b)
                && (day_ji_t == fumu_b || is_branch_clash(d_branch, fumu_b))
            {
                trig |= TRIG_LAWSUIT_GUANFU;
                l_sc -= 18;
            }
            if ann_ke_t == fumu_b || mon_lu_t == chart.role_branch[7] { l_sc += 14; }

            // --- Axis 0: Overall (`总运`) ---
            let mut ov_sc = (w_sc * 26 + c_sc * 26 + r_sc * 18 + h_sc * 16 + l_sc * 14) / 100;
            if (trig & TRIG_TRIPLE_LU_QUAN) != 0 { ov_sc += 15; }
            if (trig & TRIG_TRIPLE_JI_CLASH) != 0 { ov_sc -= 22; }
            if (trig & TRIG_LU_DOUBLE_JI_TRAP) != 0 { ov_sc -= 16; w_sc -= 16; }

            let scores = [
                clamp_i8(ov_sc),
                clamp_i8(w_sc),
                clamp_i8(c_sc),
                clamp_i8(r_sc),
                clamp_i8(h_sc),
                clamp_i8(l_sc),
            ];

            // --- Inner 12 Two-Hour (`流时`) Zero-Alloc Register Sweep ---
            // Liang-Pai Hourly Soul starts at `day_soul_b` at Zi (0) and advances clockwise `+h_idx`!
            let mut hour_scores = [0i8; 12];
            let mut best_h = 0u8;
            let mut worst_h = 0u8;
            let mut best_hv = -127i8;
            let mut worst_hv = 127i8;
            let day_base = scores[0] as i32;

            for h_idx in 0..12u8 {
                let hb = (day_soul_b + h_idx) % 12;
                let h_fu_b = shift_branch(hb, -2); // 流时夫妻宫
                let h_lu_t = chart.palace_fly_target[hb as usize][0];
                let h_qu_t = chart.palace_fly_target[hb as usize][1];
                let h_ji_t = chart.palace_fly_target[hb as usize][3];

                let mut hs = (day_base * 6) / 10
                    + (solved.branch_prosperity[hb as usize] as i32) * 2
                    - (solved.branch_vulnerability[hb as usize] as i32) * 2;

                if h_lu_t == day_soul_b || h_lu_t == ming_b || h_lu_t == cai_b || h_lu_t == guan_b {
                    hs += 16;
                }
                if h_qu_t == day_soul_b || h_qu_t == guan_b {
                    hs += 8;
                }
                if h_ji_t == day_soul_b
                    || h_ji_t == opposite_branch(day_soul_b)
                    || h_ji_t == jie_b
                    || h_ji_t == b_ji
                    || h_ji_t == h_fu_b
                {
                    hs -= 24;
                }
                if is_branch_clash(h_idx, d_branch) {
                    hs -= 10;
                } else if is_branch_liuhe(h_idx, d_branch) {
                    hs += 8;
                }

                let hc = clamp_i8(hs);
                hour_scores[h_idx as usize] = hc;
                if hc > best_hv {
                    best_hv = hc;
                    best_h = h_idx;
                }
                if hc < worst_hv {
                    worst_hv = hc;
                    worst_h = h_idx;
                }
            }

            let solar_ymd = (yr as u32) * 10000 + (sol_m as u32) * 100 + (sol_d as u32);
            let lunar_ymd = (cur_ly as u32) * 10000 + (cur_lm as u32) * 100 + (cur_ld as u32);

            out.push(CompactDaySlot {
                solar_ymd,
                lunar_ymd,
                is_leap_lunar: cur_leap,
                age,
                dec_b,
                ann_stem,
                ann_b,
                mon_b,
                day_stem: d_stem,
                day_b: d_branch,
                day_soul_b,
                jianchu,
                best_hour: best_h,
                worst_hour: worst_h,
                trigger_mask: trig,
                scores,
                hour_scores,
            });

            // Advance lunar day cursor in O(1)
            cur_ld += 1;
            if cur_ld > cur_lm_days {
                cur_lm_obj = cur_lm_obj.next(1);
                cur_ly = cur_lm_obj.get_year() as i32;
                cur_lm = cur_lm_obj.get_month() as u8;
                cur_leap = if cur_lm_obj.is_leap() { 1u8 } else { 0u8 };
                cur_lm_days = cur_lm_obj.get_day_count() as u8;
                cur_ld = 1;
            }
            doy += 1;
        }
    }

    out
}

fn grade_from_score(sc: i32) -> String {
    if sc >= 38 {
        "S".to_string()
    } else if sc >= 16 {
        "A".to_string()
    } else if sc >= -8 {
        "B".to_string()
    } else if sc >= -28 {
        "C".to_string()
    } else {
        "D".to_string()
    }
}

/// Executes the multi-core `rayon` 85-year / 1,051-month / 31,046-day / 372,552-hour compilation.
pub fn sweep_full_life_parallel(chart: &CompactChart, solved: &NatalSolvedGraph) -> FullMatrixResult {
    let start_year = chart.birth_solar_year;
    let years_vec: Vec<i32> = (start_year..(start_year + 85)).collect();

    // Parallel execution across all CPU cores via `rayon`!
    let per_year_days: Vec<Vec<CompactDaySlot>> = years_vec
        .par_iter()
        .map(|&yr| evaluate_single_year(chart, solved, yr))
        .collect();

    let total_days: usize = per_year_days.iter().map(|v| v.len()).sum();
    let mut all_days = Vec::with_capacity(total_days);
    let mut year_rows = Vec::with_capacity(85);
    let mut month_rows: Vec<MonthSummaryRow> = Vec::with_capacity(1100);

    // Aggregate Lunar Months & Annual K-Lines deterministically
    for (y_idx, y_days) in per_year_days.into_iter().enumerate() {
        let yr = start_year + (y_idx as i32);
        if y_days.is_empty() {
            continue;
        }
        let mid_d = &y_days[y_days.len() / 2];
        let mut sums = [0i32; 6];
        let mut y_high = -127i8;
        let mut y_low = 127i8;
        let mut y_trig: u16 = 0;

        let mut first_m_avg: Option<i8> = None;
        let last_m_avg: i8;

        // Partition days of this solar year into contiguous lunar-month runs, merging cross-year boundary if same lunar month
        for d in &y_days {
            for k in 0..6 {
                sums[k] += d.scores[k] as i32;
            }
            if d.scores[0] > y_high { y_high = d.scores[0]; }
            if d.scores[0] < y_low { y_low = d.scores[0]; }
            y_trig |= d.trigger_mask;

            let ly = (d.lunar_ymd / 10000) as i32;
            let lm = ((d.lunar_ymd / 100) % 100) as u8;
            let is_lp = d.is_leap_lunar != 0;

            let append_to_last = if let Some(last_m) = month_rows.last() {
                last_m.lunar_year == ly && last_m.lunar_month == lm && last_m.is_leap == is_lp
            } else {
                false
            };

            if append_to_last {
                let last_m = month_rows.last_mut().unwrap();
                last_m.end_solar = format_ymd(d.solar_ymd);
                last_m.trigger_mask |= d.trigger_mask;
                // Running average update via peak/trough tracking
                if d.scores[0] > last_m.scores[0] && (d.solar_ymd % 100) == 15 {
                    last_m.scores = d.scores;
                }
                if d.scores[0] > ((last_m.peak_day_ymd & 0xFF) as i8 - 100) {
                    // Track exact peak/trough day YMDs below in second pass
                }
            } else {
                let seq = month_rows.len();
                month_rows.push(MonthSummaryRow {
                    seq_idx: seq,
                    solar_year: yr,
                    lunar_year: ly,
                    lunar_month: lm,
                    is_leap: is_lp,
                    start_solar: format_ymd(d.solar_ymd),
                    end_solar: format_ymd(d.solar_ymd),
                    decadal_branch: BRANCHES[d.dec_b as usize].to_string(),
                    annual_branch: BRANCHES[d.ann_b as usize].to_string(),
                    monthly_branch: BRANCHES[d.mon_b as usize].to_string(),
                    overlaps_natal_palace: PALACE_NAMES[chart.branch_role[d.mon_b as usize] as usize].replace("仆役", "交友"),
                    scores: d.scores,
                    peak_day_ymd: d.solar_ymd,
                    trough_day_ymd: d.solar_ymd,
                    trigger_mask: d.trigger_mask,
                });
            }
            all_days.push(*d);
        }

        let n = y_days.len() as i32;
        let y_scores = [
            clamp_i8(sums[0] / n),
            clamp_i8(sums[1] / n),
            clamp_i8(sums[2] / n),
            clamp_i8(sums[3] / n),
            clamp_i8(sums[4] / n),
            clamp_i8(sums[5] / n),
        ];
        // Open = Jan average, Close = Dec average
        let jan_avg = y_days.iter().take(31).map(|x| x.scores[0] as i32).sum::<i32>() / 31;
        let dec_avg = y_days.iter().rev().take(31).map(|x| x.scores[0] as i32).sum::<i32>() / 31;
        let _ = (first_m_avg.insert(clamp_i8(jan_avg)), last_m_avg = clamp_i8(dec_avg));

        let mut flags = Vec::new();
        if (y_trig & TRIG_HONGLUAN_MARRIAGE) != 0 && mid_d.age >= 22 { flags.push("正缘成家窗".to_string()); }
        if (y_trig & TRIG_REAL_ESTATE_VAULT) != 0 && y_scores[1] >= 18 { flags.push("买房锁库年".to_string()); }
        if (y_trig & TRIG_CAREER_PROMOTION) != 0 && y_scores[2] >= 18 { flags.push("升迁夺印年".to_string()); }
        if (y_trig & TRIG_TRIPLE_LU_QUAN) != 0 && y_scores[0] >= 22 { flags.push("三代禄权巅峰".to_string()); }
        if (y_trig & TRIG_TRIPLE_JI_CLASH) != 0 { flags.push("三忌叠冲重警".to_string()); }
        if (y_trig & TRIG_LU_DOUBLE_JI_TRAP) != 0 && y_scores[1] < 0 { flags.push("防破财骗局".to_string()); }
        if (y_trig & TRIG_SURGERY_BAIHU) != 0 && y_scores[4] <= -15 { flags.push("疾厄手术防险".to_string()); }
        if (y_trig & TRIG_LAWSUIT_GUANFU) != 0 && y_scores[5] <= -15 { flags.push("官非文书防险".to_string()); }

        // 8 Major Life Decisions S/A/B/C/D grades:
        // [0:创业, 1:跳槽升迁, 2:买房置产, 3:结婚成家, 4:婚危止损防御, 5:大额投资, 6:手术求医调理, 7:官非维权]
        let grades = [
            grade_from_score((y_scores[1] as i32 + y_scores[2] as i32) / 2 + if (y_trig & TRIG_LU_DOUBLE_JI_TRAP) != 0 { -20 } else { 0 }),
            grade_from_score(y_scores[2] as i32 + if (y_trig & TRIG_CAREER_PROMOTION) != 0 { 15 } else { 0 }),
            grade_from_score(y_scores[1] as i32 + if (y_trig & TRIG_REAL_ESTATE_VAULT) != 0 { 18 } else { 0 }),
            grade_from_score(if mid_d.age < 20 { -25 } else { y_scores[3] as i32 + if (y_trig & TRIG_HONGLUAN_MARRIAGE) != 0 { 20 } else { 0 } }),
            grade_from_score(-y_scores[3] as i32),
            grade_from_score(y_scores[1] as i32 - if (y_trig & (TRIG_LU_DOUBLE_JI_TRAP | TRIG_LU_SUI_JI_ZOU)) != 0 { 22 } else { 0 }),
            grade_from_score(y_scores[4] as i32),
            grade_from_score(y_scores[5] as i32),
        ];

        let sq_idx = (chart.soul_branch + 12 - mid_d.ann_b) % 12;
        let jq_start = jiang_xing_start(mid_d.ann_b);
        let jq_idx = (chart.soul_branch + 12 - jq_start) % 12;

        year_rows.push(YearKLineRow {
            year: yr,
            ganzhi: format!("{}{}", STEMS[mid_d.ann_stem as usize], BRANCHES[mid_d.ann_b as usize]),
            age: mid_d.age,
            decadal_branch: BRANCHES[mid_d.dec_b as usize].to_string(),
            annual_branch: BRANCHES[mid_d.ann_b as usize].to_string(),
            overlaps_natal_palace: PALACE_NAMES[chart.branch_role[mid_d.ann_b as usize] as usize].replace("仆役", "交友"),
            open: first_m_avg.unwrap_or(y_scores[0]),
            close: last_m_avg,
            high: y_high,
            low: y_low,
            scores: y_scores,
            sui_qian_at_ming: SUI_QIAN_12[sq_idx as usize].to_string(),
            jiang_qian_at_ming: JIANG_QIAN_12[jq_idx as usize].to_string(),
            milestone_flags: flags,
            major_decision_grades: grades,
        });
    }

    // Refine exact Monthly averages, peak_day_ymd, and trough_day_ymd in one linear pass over `all_days`
    {
        let mut m_cursor = 0usize;
        let mut d_idx = 0usize;
        while d_idx < all_days.len() && m_cursor < month_rows.len() {
            let mr = &mut month_rows[m_cursor];
            let mut m_sums = [0i32; 6];
            let mut cnt = 0i32;
            let mut pk_sc = -128i8;
            let mut tr_sc = 127i8;
            while d_idx < all_days.len() {
                let d = &all_days[d_idx];
                let ly = (d.lunar_ymd / 10000) as i32;
                let lm = ((d.lunar_ymd / 100) % 100) as u8;
                let lp = d.is_leap_lunar != 0;
                if ly != mr.lunar_year || lm != mr.lunar_month || lp != mr.is_leap {
                    break;
                }
                for k in 0..6 {
                    m_sums[k] += d.scores[k] as i32;
                }
                if d.scores[0] > pk_sc {
                    pk_sc = d.scores[0];
                    mr.peak_day_ymd = d.solar_ymd;
                }
                if d.scores[0] < tr_sc {
                    tr_sc = d.scores[0];
                    mr.trough_day_ymd = d.solar_ymd;
                }
                cnt += 1;
                d_idx += 1;
            }
            if cnt > 0 {
                for k in 0..6 {
                    mr.scores[k] = clamp_i8(m_sums[k] / cnt);
                }
            }
            m_cursor += 1;
        }
    }

    // Aggregate 8 Decades
    let mut decades_out = Vec::with_capacity(8);
    for (idx, &(lo, hi, b)) in chart.decades.iter().take(8).enumerate() {
        let sy0 = chart.birth_lunar_year + (lo as i32) - 1;
        let sy1 = chart.birth_lunar_year + (hi as i32) - 1;
        let mut sums = [0i32; 6];
        let mut cnt = 0i32;
        for yr_row in &year_rows {
            if yr_row.age >= lo && yr_row.age <= hi {
                for k in 0..6 {
                    sums[k] += yr_row.scores[k] as i32;
                }
                cnt += 1;
            }
        }
        let d_scores = if cnt > 0 {
            [
                clamp_i8(sums[0] / cnt),
                clamp_i8(sums[1] / cnt),
                clamp_i8(sums[2] / cnt),
                clamp_i8(sums[3] / cnt),
                clamp_i8(sums[4] / cnt),
                clamp_i8(sums[5] / cnt),
            ]
        } else {
            [0; 6]
        };
        let eff_b = if idx == 0 { chart.role_branch[2] } else { b };
        let p_name = PALACE_NAMES[chart.branch_role[eff_b as usize] as usize].replace("仆役", "交友");
        let stem_s = STEMS[chart.branch_stem[eff_b as usize] as usize];
        let lu_p = PALACE_NAMES[chart.branch_role[chart.palace_fly_target[eff_b as usize][0] as usize] as usize].replace("仆役", "交友");
        let ji_p = PALACE_NAMES[chart.branch_role[chart.palace_fly_target[eff_b as usize][3] as usize] as usize].replace("仆役", "交友");
        let headline = if idx == 0 {
            format!(
                "第1大限·梁派少小限（{lo}–{hi}岁 · 原标{}{}命宫 → 实寄【{p_name}（{stem_s}{}）】，立父母宫为太极）：飞禄入本{lu_p}、飞忌入本{ji_p}，均值 {:+}",
                STEMS[chart.branch_stem[b as usize] as usize],
                BRANCHES[b as usize],
                BRANCHES[eff_b as usize],
                d_scores[0]
            )
        } else {
            format!(
                "第{}大限（{lo}–{hi}岁）踏本命【{p_name}（{stem_s}{}）】：大命飞禄入本{lu_p}、飞忌入本{ji_p}，总运均值 {:+}",
                idx + 1,
                BRANCHES[eff_b as usize],
                d_scores[0]
            )
        };
        decades_out.push(DecadeSummaryRow {
            decade_index: (idx + 1) as u8,
            start_age: lo,
            end_age: hi,
            start_year: sy0,
            end_year: sy1,
            stem_branch: if idx == 0 {
                format!("{stem_s}{}(少小限寄夫)", BRANCHES[eff_b as usize])
            } else {
                format!("{stem_s}{}", BRANCHES[eff_b as usize])
            },
            overlaps_natal_palace: if idx == 0 {
                "夫妻(少小限)".to_string()
            } else {
                p_name.to_string()
            },
            scores: d_scores,
            theme_headline: headline,
        });
    }

    // Extract Top Lifelong Singularity Days across all 85 years (balanced S-Auspicious & S-Critical Alerts)
    let mut top_pos: Vec<&CompactDaySlot> = all_days
        .iter()
        .filter(|d| d.scores[0] >= 48 || (d.trigger_mask & (TRIG_TRIPLE_LU_QUAN | TRIG_HONGLUAN_MARRIAGE | TRIG_REAL_ESTATE_VAULT | TRIG_CAREER_PROMOTION)) != 0)
        .collect();
    top_pos.sort_by(|a, b| b.scores[0].cmp(&a.scores[0]));

    let mut top_neg: Vec<&CompactDaySlot> = all_days
        .iter()
        .filter(|d| d.scores[0] <= -42 || (d.trigger_mask & (TRIG_TRIPLE_JI_CLASH | TRIG_SURGERY_BAIHU | TRIG_LAWSUIT_GUANFU | TRIG_LU_DOUBLE_JI_TRAP)) != 0)
        .collect();
    top_neg.sort_by(|a, b| a.scores[0].cmp(&b.scores[0]));

    let mut singularities = Vec::with_capacity(120);
    // Deduplicate within 20-day spacing so singularities span the full 85-year life cleanly!
    let mut pick_spaced = |list: Vec<&CompactDaySlot>, polarity: &str, max_n: usize| {
        let mut chosen_ymds: Vec<i32> = Vec::new();
        for d in list {
            let approx_days = ((d.solar_ymd / 10000) as i32) * 365 + (((d.solar_ymd / 100) % 100) as i32) * 30 + ((d.solar_ymd % 100) as i32);
            if chosen_ymds.iter().any(|&prev| (prev - approx_days).abs() < 25) {
                continue;
            }
            chosen_ymds.push(approx_days);

            let dom_idx = if polarity == "S_AUSPICIOUS" {
                (1..6).max_by_key(|&k| d.scores[k]).unwrap_or(1)
            } else {
                (1..6).min_by_key(|&k| d.scores[k]).unwrap_or(4)
            };
            let dom_name = ["总运", "财运置产", "事业考运", "婚恋正缘", "疾厄手术", "官非契约"][dom_idx];
            let trigs = decode_trigger_labels(d.trigger_mask);
            let gz = format!("{}{}", STEMS[d.day_stem as usize], BRANCHES[d.day_b as usize]);
            let jc = JIANCHU_12[d.jianchu as usize];
            let sb_name = BRANCHES[d.day_soul_b as usize];
            let natal_p = PALACE_NAMES[chart.branch_role[d.day_soul_b as usize] as usize].replace("仆役", "交友");
            let best_day_h = (4usize..=9usize)
                .max_by_key(|&hi| d.hour_scores[hi])
                .unwrap_or(d.best_hour as usize);

            let headline = if polarity == "S_AUSPICIOUS" {
                format!(
                    "【大吉成事应期奇点 · {dom_name}】流日踏{sb_name}(叠本{natal_p}) · 日干支{gz}值【{jc}】日 · 触发：{}",
                    if trigs.is_empty() { "禄权三合交辉".to_string() } else { trigs.join(" + ") }
                )
            } else {
                format!(
                    "【高危防险奇点日 · {dom_name}】流日踏{sb_name}(叠本{natal_p}) · 日干支{gz}值【{jc}】日 · 警报：{}",
                    if trigs.is_empty() { "多忌叠冲岁破".to_string() } else { trigs.join(" + ") }
                )
            };

            singularities.push(SingularityDayEntry {
                date: format_ymd(d.solar_ymd),
                lunar: format_lunar_ymd(d.lunar_ymd, d.is_leap_lunar),
                age: d.age,
                polarity: polarity.to_string(),
                primary_domain: dom_name.to_string(),
                jianchu_officer: format!("{jc}日"),
                day_ganzhi: gz,
                daily_soul_branch: format!("{sb_name}(本{natal_p})"),
                scores: d.scores,
                best_shichen: format!("{} ({:+})", SHICHEN_NAMES[best_day_h], d.hour_scores[best_day_h]),
                caution_shichen: format!("{} ({:+})", SHICHEN_NAMES[d.worst_hour as usize], d.hour_scores[d.worst_hour as usize]),
                triggers: trigs,
                headline,
            });
            if chosen_ymds.len() >= max_n {
                break;
            }
        }
    };

    pick_spaced(top_pos, "S_AUSPICIOUS", 60);
    pick_spaced(top_neg, "S_CRITICAL_ALERT", 60);
    singularities.sort_by(|a, b| a.date.cmp(&b.date));

    let total_hours = all_days.len() * 12;
    FullMatrixResult {
        days: all_days,
        months: month_rows,
        years: year_rows,
        decades: decades_out,
        singularities,
        total_hours_evaluated: total_hours,
    }
}
