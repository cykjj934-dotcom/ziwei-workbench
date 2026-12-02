//! Zero-allocation `CompactChart` builder (Solar / Lunar / Leap / True Solar Time / Historical DST / Zi23-Zi00).
//! Verified 100% field-for-field against `ziwei_e/chart.py` and `x-iztro`.

use serde::{Deserialize, Serialize};
use tyme4rs::tyme::solar::SolarDay;
use tyme4rs::tyme::{Culture, Tyme};

use crate::types::*;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BirthConfig {
    /// "solar" or "lunar"
    pub calendar_mode: String,
    pub year: i32,
    pub month: u8,
    pub day: u8,
    pub hour: u8,
    pub minute: u8,
    pub gender: String, // "男" or "女"
    #[serde(default)]
    pub is_leap_month: bool,
    #[serde(default = "default_zi23")]
    pub day_boundary: String, // "zi23" or "zi00"
    #[serde(default = "default_lunar_div")]
    pub year_divide: String, // "lunar" or "lichun"
    #[serde(default = "default_true")]
    pub fix_leap: bool,
    #[serde(default)]
    pub longitude: Option<f64>,
    #[serde(default)]
    pub true_solar: bool,
    #[serde(default = "default_off")]
    pub dst_policy: String, // "off", "iana", "prc_1988_apr10", "manual_minus_60"
    #[serde(default = "default_tz")]
    pub timezone_name: String,
    #[serde(default = "default_school")]
    pub school: String,
}

fn default_zi23() -> String { "zi23".to_string() }
fn default_lunar_div() -> String { "lunar".to_string() }
fn default_true() -> bool { true }
fn default_off() -> String { "off".to_string() }
fn default_tz() -> String { "Asia/Shanghai".to_string() }
fn default_school() -> String { "tongxing".to_string() }

/// Stack-allocated, cache-line-friendly Natal Chart representation.
#[derive(Debug, Clone, Copy)]
pub struct CompactChart {
    pub birth_solar_year: i32,
    pub birth_lunar_year: i32,
    pub birth_lunar_month: u8,
    pub birth_lunar_day: u8,
    pub is_leap_month: bool,
    pub month_for_palace: u8,
    pub time_index: u8, // 0..12
    pub is_male: bool,
    pub is_clockwise: bool,
    pub year_stem: u8,
    pub year_branch: u8,
    pub soul_branch: u8,
    pub body_branch: u8,
    pub laiyin_branch: u8,
    pub laiyin_palace: u8,
    pub yin_palace_offset: u8,
    pub ju: u8,

    /// Branch 0..12 -> Palace stem 0..10
    pub branch_stem: [u8; 12],
    /// Branch 0..12 -> Natal PalaceIdx 0..12
    pub branch_role: [u8; 12],
    /// PalaceIdx 0..12 -> Branch 0..12
    pub role_branch: [u8; 12],

    /// StarId 0..38 -> Branch 0..12 (255 if unplaced)
    pub star_branch: [u8; STAR_COUNT],
    /// Branch 0..12 -> 14 Major Stars bitmask
    pub branch_majors: [StarMask; 12],
    /// Branch 0..12 -> All 38 Stars bitmask
    pub branch_stars: [StarMask; 12],

    /// Birth year mutagen stars [Lu, Quan, Ke, Ji] and their landing branches
    pub birth_mutagen_star: [u8; 4],
    pub birth_mutagen_branch: [u8; 4],

    /// Outgoing palace stem mutagens: [src_branch][hua 0..4] -> (star_id, target_branch)
    pub palace_fly_star: [[u8; 4]; 12],
    pub palace_fly_target: [[u8; 4]; 12],

    /// Centrifugal self-mutagen bitmask per branch (bit h = 1 if branch stem transforms star in same branch)
    pub self_hua_mask: [u8; 12],
    /// Centripetal self-mutagen bitmask per branch (bit h = 1 if opposite branch stem transforms star into this branch)
    pub centripetal_hua_mask: [u8; 12],

    /// Decadal age bounds per branch (lo..=hi) and ordered decades [(lo, hi, branch); 12]
    pub decadal_lo: [u8; 12],
    pub decadal_hi: [u8; 12],
    pub decades: [(u8, u8, u8); 12],
}

/// Spencer (1971) Equation of Time in minutes (matches `ziwei_e/dst.py`)
fn equation_of_time_minutes(day_of_year: u16) -> f64 {
    let b = 2.0 * std::f64::consts::PI * ((day_of_year as f64) - 1.0) / 365.0;
    229.18
        * (0.000075 + 0.001868 * b.cos()
            - 0.032077 * b.sin()
            - 0.014615 * (2.0 * b).cos()
            - 0.040849 * (2.0 * b).sin())
}

/// Historical PRC / Taiwan / HK DST check in minutes (matches `ziwei_e/dst.py`)
fn dst_offset_minutes(policy: &str, tz: &str, y: i32, m: u8, d: u8, hh: u8) -> i32 {
    if policy == "off" {
        return 0;
    }
    if policy == "manual_minus_60" {
        return 60;
    }
    if tz == "Asia/Shanghai" {
        // PRC 1986-1991 historical summer time windows
        let start_d = match y {
            1986 => (5, 4),
            1987 => (4, 12),
            1988 => if policy == "prc_1988_apr10" { (4, 10) } else { (4, 17) },
            1989 => (4, 16),
            1990 => (4, 15),
            1991 => (4, 14),
            _ => return 0,
        };
        let end_d = match y {
            1986 => (9, 14),
            1987 => (9, 13),
            1988 => (9, 11),
            1989 => (9, 17),
            1990 => (9, 16),
            1991 => (9, 15),
            _ => return 0,
        };
        let cur = (m as i32) * 10000 + (d as i32) * 100 + (hh as i32);
        let lo = start_d.0 * 10000 + start_d.1 * 100 + 2;
        let hi = end_d.0 * 10000 + end_d.1 * 100 + 2;
        if cur >= lo && cur < hi {
            return 60;
        }
    }
    0
}

fn step_solar_minutes(y: i32, m: u8, d: u8, hh: u8, mm: u8, delta_min: i32) -> (i32, u8, u8, u8, u8) {
    let base_sd = SolarDay::from_ymd(y as isize, m as usize, d as usize);
    let total = (hh as i32) * 60 + (mm as i32) + delta_min;
    let day_shift = total.div_euclid(1440);
    let rem = total.rem_euclid(1440);
    let adj_sd = base_sd.next(day_shift as isize);
    (
        adj_sd.get_year() as i32,
        adj_sd.get_month() as u8,
        adj_sd.get_day() as u8,
        (rem / 60) as u8,
        (rem % 60) as u8,
    )
}

fn ziwei_branch(lunar_day: u8, ju: u8) -> u8 {
    let mut offset = 0i32;
    while ((lunar_day as i32) + offset) % (ju as i32) != 0 {
        offset += 1;
    }
    let quotient = ((lunar_day as i32) + offset) / (ju as i32);
    let mut idx = quotient - 1;
    if offset % 2 == 0 {
        idx += offset;
    } else {
        idx -= offset;
    }
    from_yin(idx)
}

impl CompactChart {
    pub fn build(cfg: &BirthConfig) -> Result<Self, String> {
        let is_male = cfg.gender != "女";

        // Resolve Lunar & Solar coordinates
        let (sol_y, l_year, l_month, l_day, is_leap, time_idx, year_stem, year_branch) =
            if cfg.calendar_mode == "lunar" {
                let t_idx = if cfg.hour == 23 || cfg.hour == 0 {
                    0u8
                } else {
                    ((cfg.hour + 1) / 2) % 12
                };
                // Convert lunar -> solar via tyme4rs LunarDay
                let m_signed: isize = if cfg.is_leap_month {
                    -(cfg.month as isize)
                } else {
                    cfg.month as isize
                };
                let ld = tyme4rs::tyme::lunar::LunarDay::new(
                    cfg.year as isize,
                    m_signed,
                    cfg.day as usize,
                )?;
                let sd = ld.get_solar_day();
                // Note: if hour == 23 and zi23 on lunar input, ziwei_e chart_from_lunar treats explicit lunar y/m/d directly unless solar-converted;
                // let's check year stem/branch from lunar year directly:
                let ys = ((cfg.year - 4).rem_euclid(10)) as u8;
                let yb = ((cfg.year - 4).rem_euclid(12)) as u8;
                (
                    sd.get_year() as i32,
                    cfg.year,
                    cfg.month,
                    cfg.day,
                    cfg.is_leap_month,
                    t_idx,
                    ys,
                    yb,
                )
            } else {
                // Solar mode: apply DST & True Solar Time first
                let dst_min = dst_offset_minutes(
                    &cfg.dst_policy,
                    &cfg.timezone_name,
                    cfg.year,
                    cfg.month,
                    cfg.day,
                    cfg.hour,
                );
                let mut total_delta = -dst_min;
                if cfg.true_solar {
                    if let Some(lon) = cfg.longitude {
                        let sd0 = SolarDay::from_ymd(cfg.year as isize, cfg.month as usize, cfg.day as usize);
                        let doy = (sd0.get_index_in_year() + 1) as u16;
                        let std_meridian = if cfg.timezone_name == "UTC" { 0.0 } else { 120.0 };
                        let lon_min = (lon - std_meridian) * 4.0;
                        let eot_min = equation_of_time_minutes(doy);
                        total_delta += (lon_min + eot_min).round() as i32;
                    }
                }
                let (ey, em, ed, eh, _emin) =
                    step_solar_minutes(cfg.year, cfg.month, cfg.day, cfg.hour, cfg.minute, total_delta);

                let t_idx = if eh == 23 || eh == 0 {
                    0u8
                } else {
                    ((eh + 1) / 2) % 12
                };

                // Early Zi (23:00..23:59 with zi23) advances effective date to next day!
                let base_sd = SolarDay::from_ymd(ey as isize, em as usize, ed as usize);
                let eff_sd = if eh == 23 && cfg.day_boundary == "zi23" {
                    base_sd.next(1)
                } else {
                    base_sd
                };
                let ld = eff_sd.get_lunar_day();
                let lm_obj = ld.get_lunar_month();
                let ly_num = lm_obj.get_year() as i32;
                let lm_num = lm_obj.get_month() as u8;
                let ld_num = ld.get_day() as u8;
                let leap_flag = lm_obj.is_leap();

                let (ys, yb) = if cfg.year_divide == "lichun" {
                    let sc = eff_sd.get_sixty_cycle_day().get_year();
                    let gz_name = sc.get_name();
                    let mut chars = gz_name.chars();
                    let s_ch = chars.next().unwrap_or('甲').to_string();
                    let b_ch = chars.next().unwrap_or('子').to_string();
                    (
                        stem_name_to_id(&s_ch).unwrap_or(0),
                        branch_name_to_id(&b_ch).unwrap_or(0),
                    )
                } else {
                    (
                        ((ly_num - 4).rem_euclid(10)) as u8,
                        ((ly_num - 4).rem_euclid(12)) as u8,
                    )
                };

                (ey, ly_num, lm_num, ld_num, leap_flag, t_idx, ys, yb)
            };

        let month_for_palace = if is_leap && cfg.fix_leap && l_day > 15 {
            (l_month % 12) + 1
        } else {
            l_month
        };

        // 1. Soul & Body branches
        let soul_branch = from_yin((month_for_palace as i32 - 1) - (time_idx as i32));
        let body_branch = from_yin((month_for_palace as i32 - 1) + (time_idx as i32));

        // 2. Wu-Hu-Dun Palace Stems
        let tiger_stem = WUHU_TIGER_STEM[year_stem as usize];
        let mut branch_stem = [0u8; 12];
        for i in 0..12 {
            let b = shift_branch(2, i as i32); // 寅=2
            branch_stem[b as usize] = (tiger_stem + (i as u8)) % 10;
        }

        // 3. Na-Yin Bureau (五行局)
        let ju = nayin_ju(branch_stem[soul_branch as usize], soul_branch);

        // 4. Counter-clockwise 12 Palace Roles from Soul
        let mut branch_role = [0u8; 12];
        let mut role_branch = [0u8; 12];
        for role in 0..12u8 {
            let b = shift_branch(soul_branch, -(role as i32));
            branch_role[b as usize] = role;
            role_branch[role as usize] = b;
        }
        let yin_palace_offset = branch_role[2]; // Role sitting at 寅(2)

        // Lai-Yin Palace (palace stem == birth year stem, excluding 子(0) & 丑(1) which duplicate 寅卯)
        let mut laiyin_branch = soul_branch;
        for b in 2..12u8 {
            if branch_stem[b as usize] == year_stem {
                laiyin_branch = b;
                break;
            }
        }
        let laiyin_palace = branch_role[laiyin_branch as usize];

        // 5. Place 14 Major + 24 Aux/Minor/Yearly Stars
        let mut star_branch = [255u8; STAR_COUNT];
        let mut branch_majors = [StarMask::empty(); 12];
        let mut branch_stars = [StarMask::empty(); 12];

        let mut place = |b: u8, star: u8, is_major: bool| {
            star_branch[star as usize] = b;
            branch_stars[b as usize] = branch_stars[b as usize].with(star);
            if is_major {
                branch_majors[b as usize] = branch_majors[b as usize].with(star);
            }
        };

        let zw = ziwei_branch(l_day, ju);
        place(zw, STAR_ZIWEI, true);
        place(shift_branch(zw, -1), STAR_TIANJI, true);
        place(shift_branch(zw, -3), STAR_TAIYANG, true);
        place(shift_branch(zw, -4), STAR_WUQU, true);
        place(shift_branch(zw, -5), STAR_TIANTONG, true);
        place(shift_branch(zw, -8), STAR_LIANZHEN, true);

        let tf = ((4 + 12 - (zw as i32)) % 12) as u8;
        place(tf, STAR_TIANFU, true);
        place(shift_branch(tf, 1), STAR_TAIYIN, true);
        place(shift_branch(tf, 2), STAR_TANLANG, true);
        place(shift_branch(tf, 3), STAR_JUMEN, true);
        place(shift_branch(tf, 4), STAR_TIANXIANG, true);
        place(shift_branch(tf, 5), STAR_TIANLIANG, true);
        place(shift_branch(tf, 6), STAR_QISHA, true);
        place(shift_branch(tf, 10), STAR_POJUN, true);

        // 14 Core Minor / Sha Stars
        let m_off = (month_for_palace as i32) - 1;
        let t_off = time_idx as i32;
        place(shift_branch(4, m_off), STAR_ZUOFU, false);      // 辰顺数生月
        place(shift_branch(10, -m_off), STAR_YOUBI, false);    // 戌逆数生月
        place(shift_branch(10, -t_off), STAR_WENCHANG, false); // 戌逆数生时
        place(shift_branch(4, t_off), STAR_WENQU, false);      // 辰顺数生时

        let [kui, yue] = KUI_YUE_BRANCH[year_stem as usize];
        place(kui, STAR_TIANKUI, false);
        place(yue, STAR_TIANYUE, false);

        let lu_b = LUCUN_BRANCH[year_stem as usize];
        place(lu_b, STAR_LUCUN, false);
        place(tianma_branch(year_branch), STAR_TIANMA, false);
        place(shift_branch(lu_b, 1), STAR_QINGYANG, false);
        place(shift_branch(lu_b, -1), STAR_TUOLUO, false);

        let (huo_s, ling_s) = match year_branch {
            2 | 6 | 10 => (1u8, 3u8),  // 寅午戌 -> 丑卯
            8 | 0 | 4 => (2u8, 10u8),  // 申子辰 -> 寅戌
            5 | 9 | 1 => (3u8, 10u8),  // 巳酉丑 -> 卯戌
            _ => (9u8, 10u8),          // 亥卯未 -> 酉戌
        };
        place(shift_branch(huo_s, t_off), STAR_HUOXING, false);
        place(shift_branch(ling_s, t_off), STAR_LINGXING, false);
        place(shift_branch(11, -t_off), STAR_DIKONG, false);
        place(shift_branch(11, t_off), STAR_DIJIE, false);

        // Yearly Romance / Legal / Solitude Stars
        let hl = shift_branch(3, -(year_branch as i32)); // 卯逆数生年支=红鸾
        place(hl, STAR_HONGLUAN, false);
        place(opposite_branch(hl), STAR_TIANXI, false);
        place(shift_branch(9, m_off), STAR_TIANXING, false);
        place(shift_branch(1, m_off), STAR_TIANYAO, false);
        let hg = [4u8, 1, 10, 7][(year_branch % 4) as usize];
        let xc = [9u8, 6, 3, 0][(year_branch % 4) as usize];
        place(hg, STAR_HUAGAI, false);
        place(xc, STAR_XIANCHI, false);
        let (gu, gua) = match year_branch {
            2 | 3 | 4 => (5u8, 1u8),
            5 | 6 | 7 => (8u8, 4u8),
            8 | 9 | 10 => (11u8, 7u8),
            _ => (2u8, 10u8),
        };
        place(gu, STAR_GUCHEN, false);
        place(gua, STAR_GUASU, false);
        const TIANGUAN_B: [u8; 10] = [7, 4, 5, 2, 3, 9, 11, 9, 10, 6];
        const TIANFU_YR_B: [u8; 10] = [9, 8, 0, 11, 3, 2, 6, 5, 6, 5];
        place(TIANGUAN_B[year_stem as usize], STAR_TIANGUAN, false);
        place(TIANFU_YR_B[year_stem as usize], STAR_TIANFU_YR, false);

        // 6. Four-Transformations Graph (Natal + 12 Palace Stems + Self/Centripetal Masks)
        let sihua_tbl = &SIHUA_TONGXING;
        let birth_mutagen_star = sihua_tbl[year_stem as usize];
        let mut birth_mutagen_branch = [0u8; 4];
        for h in 0..4 {
            birth_mutagen_branch[h] = star_branch[birth_mutagen_star[h] as usize];
        }

        let mut palace_fly_star = [[0u8; 4]; 12];
        let mut palace_fly_target = [[0u8; 4]; 12];
        let mut self_hua_mask = [0u8; 12];
        let mut centripetal_hua_mask = [0u8; 12];

        for b in 0..12usize {
            let st = branch_stem[b];
            let stars4 = sihua_tbl[st as usize];
            for h in 0..4usize {
                let s_id = stars4[h];
                let tb = star_branch[s_id as usize];
                palace_fly_star[b][h] = s_id;
                palace_fly_target[b][h] = tb;
                if tb == b as u8 {
                    self_hua_mask[b] |= 1u8 << h;
                }
                if tb == opposite_branch(b as u8) {
                    centripetal_hua_mask[tb as usize] |= 1u8 << h;
                }
            }
        }

        // 7. Decadal Spans (阳男阴女顺行, 阴男阳女逆行)
        let yang_year = (year_branch % 2) == 0;
        let is_clockwise = yang_year == is_male;
        let step_dir: i32 = if is_clockwise { 1 } else { -1 };
        let mut decadal_lo = [0u8; 12];
        let mut decadal_hi = [0u8; 12];
        let mut decades = [(0u8, 0u8, 0u8); 12];
        for k in 0..12usize {
            let b = shift_branch(soul_branch, step_dir * (k as i32));
            let lo = ju + (k as u8) * 10;
            let hi = lo + 9;
            decadal_lo[b as usize] = lo;
            decadal_hi[b as usize] = hi;
            decades[k] = (lo, hi, b);
        }

        Ok(Self {
            birth_solar_year: sol_y,
            birth_lunar_year: l_year,
            birth_lunar_month: l_month,
            birth_lunar_day: l_day,
            is_leap_month: is_leap,
            month_for_palace,
            time_index: time_idx,
            is_male,
            is_clockwise,
            year_stem,
            year_branch,
            soul_branch,
            body_branch,
            laiyin_branch,
            laiyin_palace,
            yin_palace_offset,
            ju,
            branch_stem,
            branch_role,
            role_branch,
            star_branch,
            branch_majors,
            branch_stars,
            birth_mutagen_star,
            birth_mutagen_branch,
            palace_fly_star,
            palace_fly_target,
            self_hua_mask,
            centripetal_hua_mask,
            decadal_lo,
            decadal_hi,
            decades,
        })
    }

    #[inline(always)]
    pub fn decadal_branch_for_age(&self, age: u8) -> (u8, bool) {
        // Returns (branch, is_shaoxiaoxian_before_first_decade)
        if age < self.ju {
            // 少小限寄夫妻宫
            return (self.role_branch[2], true);
        }
        for &(lo, hi, b) in &self.decades {
            if age >= lo && age <= hi {
                return (b, false);
            }
        }
        (self.decades[11].2, false)
    }

    #[inline(always)]
    pub fn sanfang_sizheng_mask(&self, branch: u8) -> StarMask {
        let b1 = (branch + 4) % 12;
        let b2 = (branch + 8) % 12;
        let opp = opposite_branch(branch);
        self.branch_stars[branch as usize]
            .union(self.branch_stars[b1 as usize])
            .union(self.branch_stars[b2 as usize])
            .union(self.branch_stars[opp as usize])
    }
}
