//! Embedded SQLite WAL Archive (`storage.rs`):
//! Persists compiled `FullLifeScriptArchive` JSON + raw binary `31,046 × CompactDaySlot` table
//! so saved profiles reload in `< 3 ms` and arbitrary single-day + 12-hour queries across 85 years resolve in `< 0.5 ms`.

use rusqlite::{params, Connection, OptionalExtension};
use serde::{Deserialize, Serialize};
use std::mem::size_of;

use crate::chart::CompactChart;
use crate::embedded_kb::{extract_clean_624_clause, lookup_624_lossless};
use crate::matrix_sweep::*;
use crate::types::*;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HourSlotDetail {
    pub shichen: String,
    pub hourly_soul_branch: String,
    pub overlaps_natal_palace: String,
    pub stem_flight: String,
    pub score: i8,
    pub verdict: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ArbitraryDayDetail {
    pub date: String,
    pub lunar: String,
    pub age: u8,
    pub day_ganzhi: String,
    pub jianchu_officer: String,
    pub decadal_branch: String,
    pub annual_branch: String,
    pub monthly_branch: String,
    pub daily_soul_branch: String,
    pub overlaps_natal_palace: String,
    pub sui_qian_deity: String,
    pub jiang_qian_deity: String,
    pub scores: [i8; 6],
    pub triggers: Vec<String>,
    pub causal_explanation: String,
    pub hours_12: Vec<HourSlotDetail>,
}

pub fn encode_days_blob(days: &[CompactDaySlot]) -> Vec<u8> {
    let byte_len = days.len() * size_of::<CompactDaySlot>();
    let mut buf = Vec::with_capacity(byte_len);
    unsafe {
        let ptr = days.as_ptr() as *const u8;
        buf.extend_from_slice(std::slice::from_raw_parts(ptr, byte_len));
    }
    buf
}

pub fn decode_days_blob(blob: &[u8]) -> Vec<CompactDaySlot> {
    let elem = size_of::<CompactDaySlot>();
    if elem == 0 || blob.len() % elem != 0 {
        return Vec::new();
    }
    let count = blob.len() / elem;
    let mut out: Vec<CompactDaySlot> = Vec::with_capacity(count);
    unsafe {
        std::ptr::copy_nonoverlapping(blob.as_ptr(), out.as_mut_ptr() as *mut u8, blob.len());
        out.set_len(count);
    }
    out
}

pub fn expand_day_detail(chart: &CompactChart, slot: &CompactDaySlot) -> ArbitraryDayDetail {
    let sb = slot.day_soul_b;
    let natal_role = chart.branch_role[sb as usize];
    let natal_p = PALACE_NAMES[natal_role as usize];
    let d_stem_s = STEMS[chart.branch_stem[sb as usize] as usize];
    let lu_s = STAR_NAMES[chart.palace_fly_star[sb as usize][0] as usize];
    let lu_p = PALACE_NAMES[chart.branch_role[chart.palace_fly_target[sb as usize][0] as usize] as usize];
    let ji_s = STAR_NAMES[chart.palace_fly_star[sb as usize][3] as usize];
    let ji_p = PALACE_NAMES[chart.branch_role[chart.palace_fly_target[sb as usize][3] as usize] as usize];

    let sq = SUI_QIAN_12[((sb + 12 - slot.ann_b) % 12) as usize];
    let jq = JIANG_QIAN_12[((sb + 12 - jiang_xing_start(slot.ann_b)) % 12) as usize];
    let jc = JIANCHU_12[slot.jianchu as usize];
    let gz = format!("{}{}", STEMS[slot.day_stem as usize], BRANCHES[slot.day_b as usize]);
    let trigs = decode_trigger_labels(slot.trigger_mask);

    let sym_lu = extract_clean_624_clause(&lookup_624_lossless("flight", natal_p, lu_p, "禄"));
    let natal_p_cn = natal_p.replace("仆役", "交友");
    let lu_p_cn = lu_p.replace("仆役", "交友");
    let ji_p_cn = ji_p.replace("仆役", "交友");
    let causal = format!(
        "【六层叠盘直断】大限踏{} ⊕ 流年踏{} ⊕ 流月踏{} ⊕ 流日命坐【{}（叠本命{natal_p_cn}）】。流日以原盘{d_stem_s}干飞【{lu_s}禄→本{lu_p_cn}】、飞【{ji_s}忌→本{ji_p_cn}】；流日值岁前【{sq}】、将前【{jq}】，干支{gz}配建除【{jc}】星。核心象义：{sym_lu}。",
        BRANCHES[slot.dec_b as usize],
        BRANCHES[slot.ann_b as usize],
        BRANCHES[slot.mon_b as usize],
        BRANCHES[sb as usize],
    );

    let b_ji = chart.birth_mutagen_branch[3];
    let cai_b = chart.role_branch[4];
    let fu_b = chart.role_branch[2];
    let mut hours_12 = Vec::with_capacity(12);
    for h_idx in 0..12u8 {
        let hb = (sb + h_idx) % 12;
        let h_natal = PALACE_NAMES[chart.branch_role[hb as usize] as usize].replace("仆役", "交友");
        let h_stem = STEMS[chart.branch_stem[hb as usize] as usize];
        let h_lu_s = STAR_NAMES[chart.palace_fly_star[hb as usize][0] as usize];
        let h_lu_tb = chart.palace_fly_target[hb as usize][0];
        let h_lu_p = PALACE_NAMES[chart.branch_role[h_lu_tb as usize] as usize].replace("仆役", "交友");
        let h_lu_layer = PALACE_NAMES[((hb + 12 - h_lu_tb) % 12) as usize].replace("仆役", "交友");

        let h_ji_s = STAR_NAMES[chart.palace_fly_star[hb as usize][3] as usize];
        let h_ji_tb = chart.palace_fly_target[hb as usize][3];
        let h_ji_p = PALACE_NAMES[chart.branch_role[h_ji_tb as usize] as usize].replace("仆役", "交友");
        let h_ji_layer = PALACE_NAMES[((hb + 12 - h_ji_tb) % 12) as usize].replace("仆役", "交友");

        let h_fu_b = shift_branch(hb, -2);
        let h_cai_b = shift_branch(hb, -4);
        let is_daytime = (4..=9).contains(&h_idx); // 辰(07-09)..酉(17-19) 白昼正常办公/办证时段
        let sc = slot.hour_scores[h_idx as usize];

        let v = if !is_daytime && h_idx != 10 {
            if h_ji_tb == h_fu_b || h_ji_tb == b_ji || h_ji_tb == sb || sc <= -12 {
                "夜间避忌时段（忌熬夜夜驾·流忌冲犯）"
            } else {
                "夜间休养时段（非办公办证时辰·宜安寝蓄锐）"
            }
        } else if h_ji_tb == sb || h_ji_tb == opposite_branch(sb) || sc <= -18 {
            "白昼避忌凶时·宜静守缓办"
        } else if h_ji_tb == fu_b || h_ji_tb == h_fu_b {
            "常规公务时段（流忌入夫妻线·忌婚嫁领证约谈）"
        } else if h_ji_tb == cai_b || h_ji_tb == h_cai_b {
            "局部利职权推进（流忌入财帛线·忌大额动财签约）"
        } else if is_daytime && sc >= 20 && h_ji_tb != b_ji {
            "白昼上吉时·宜签约办证推进"
        } else {
            "白昼平稳常规时段"
        };
        hours_12.push(HourSlotDetail {
            shichen: SHICHEN_NAMES[h_idx as usize].to_string(),
            hourly_soul_branch: BRANCHES[hb as usize].to_string(),
            overlaps_natal_palace: h_natal,
            stem_flight: format!("{h_stem}干：{h_lu_s}禄→本{h_lu_p}(流{h_lu_layer}) / {h_ji_s}忌→本{h_ji_p}(流{h_ji_layer})"),
            score: sc,
            verdict: v.to_string(),
        });
    }

    ArbitraryDayDetail {
        date: format_ymd(slot.solar_ymd),
        lunar: format_lunar_ymd(slot.lunar_ymd, slot.is_leap_lunar),
        age: slot.age,
        day_ganzhi: gz,
        jianchu_officer: format!("{jc}日"),
        decadal_branch: BRANCHES[slot.dec_b as usize].to_string(),
        annual_branch: BRANCHES[slot.ann_b as usize].to_string(),
        monthly_branch: BRANCHES[slot.mon_b as usize].to_string(),
        daily_soul_branch: BRANCHES[sb as usize].to_string(),
        overlaps_natal_palace: natal_p.to_string(),
        sui_qian_deity: sq.to_string(),
        jiang_qian_deity: jq.to_string(),
        scores: slot.scores,
        triggers: trigs,
        causal_explanation: causal,
        hours_12,
    }
}

pub struct RustArchiveStore {
    conn: Connection,
}

impl RustArchiveStore {
    pub fn open(db_path: &str) -> Result<Self, String> {
        let conn = if db_path.is_empty() || db_path == ":memory:" {
            Connection::open_in_memory().map_err(|e| e.to_string())?
        } else {
            Connection::open(db_path).map_err(|e| e.to_string())?
        };
        conn.execute_batch(
            "PRAGMA journal_mode=WAL;
             PRAGMA synchronous=NORMAL;
             CREATE TABLE IF NOT EXISTS full_life_archives (
                 cache_key TEXT PRIMARY KEY,
                 birth_json TEXT NOT NULL,
                 profile_json TEXT NOT NULL,
                 days_blob BLOB NOT NULL,
                 created_ms INTEGER NOT NULL
             );",
        )
        .map_err(|e| e.to_string())?;
        Ok(Self { conn })
    }

    pub fn get_profile_json(&self, cache_key: &str) -> Result<Option<String>, String> {
        self.conn
            .query_row(
                "SELECT profile_json FROM full_life_archives WHERE cache_key = ?1",
                params![cache_key],
                |row| row.get(0),
            )
            .optional()
            .map_err(|e| e.to_string())
    }

    pub fn get_days_blob(&self, cache_key: &str) -> Result<Option<Vec<u8>>, String> {
        self.conn
            .query_row(
                "SELECT days_blob FROM full_life_archives WHERE cache_key = ?1",
                params![cache_key],
                |row| row.get(0),
            )
            .optional()
            .map_err(|e| e.to_string())
    }

    pub fn put_archive(
        &self,
        cache_key: &str,
        birth_json: &str,
        profile_json: &str,
        days: &[CompactDaySlot],
    ) -> Result<(), String> {
        let blob = encode_days_blob(days);
        let now_ms = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|d| d.as_millis() as i64)
            .unwrap_or(0);
        self.conn
            .execute(
                "INSERT OR REPLACE INTO full_life_archives (cache_key, birth_json, profile_json, days_blob, created_ms)
                 VALUES (?1, ?2, ?3, ?4, ?5)",
                params![cache_key, birth_json, profile_json, blob, now_ms],
            )
            .map_err(|e| e.to_string())?;
        Ok(())
    }
}
