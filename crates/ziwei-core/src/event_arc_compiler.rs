//! Causal Event-Arc State Machine (`event_arc_compiler.rs`):
//! Clusters continuous multi-month / multi-day flying-star & dynamic-deity activations across the 85-year
//! timeline into 6 Master Categories of Deep Causal Story Arcs (`一生六大分类深度因果剧本`), with:
//!   ① 起因 (Origin Month/Day & Karmic Seed)
//!   ② 经过与转折 (Month-by-Month Escalation, Friction & Turning Points)
//!   ③ 结果与应期落槌 (Definitive Outcome + Exact Gregorian/Lunar Date & Two-Hour Period `流时`)
//!   ④ 九步硬核证据链 (`论事主题 → 体用宫 → 星曜 → 四化来源 → 串联路径 → 终止条件 → 吉凶组合 → 时间契应 → 最终断语`)

use serde::{Deserialize, Serialize};

use crate::chart::CompactChart;
use crate::embedded_kb::{extract_clean_624_clause, lookup_624_lossless};
use crate::matrix_sweep::*;
use crate::solver::{trace_ji_xor_tube_at, NatalSolvedGraph, NineStepProof};
use crate::types::*;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ArcOriginStage {
    pub year_month: String,
    pub seed_day_window: String,
    pub trigger_mechanism: String,
    pub narrative: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ArcProgressionStep {
    pub month_label: String,
    pub solar_range: String,
    pub monthly_branch: String,
    pub flight_formula: String,
    pub narrative: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ArcOutcomeStage {
    pub climax_solar_date: String,
    pub climax_lunar_date: String,
    pub climax_ganzhi_officer: String,
    pub climax_shichen: String,
    pub final_verdict: String,
    pub action_checklist: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CausalEventArc {
    pub arc_id: String,
    pub category: String,
    pub category_title: String,
    pub title: String,
    pub tier: String, // "S级大吉主线" | "A级进取机遇" | "B级转折磨合" | "高危防险预警"
    pub polarity: String, // "auspicious" | "caution" | "mixed"
    pub start_age: u8,
    pub end_age: u8,
    pub time_span: String,
    pub origin: ArcOriginStage,
    pub progression: Vec<ArcProgressionStep>,
    pub outcome: ArcOutcomeStage,
    pub nine_step_proof: NineStepProof,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MasterCategoryScript {
    pub category_id: String,
    pub category_title: String,
    pub innate_overview: String,
    pub core_principles: Vec<String>,
    pub arcs: Vec<CausalEventArc>,
}

#[derive(Clone, Copy)]
struct CategorySpec {
    id: &'static str,
    title: &'static str,
    score_axis: usize, // 1=wealth, 2=career, 3=romance, 4=health, 5=legal, 0=overall/residence
    ti_palace: u8,
    yong_palace_a: u8,
    yong_palace_b: u8,
    min_age: u8,
}

const SIX_CATEGORIES: [CategorySpec; 6] = [
    CategorySpec { id: "romance", title: "一、婚恋正缘与情感纠葛全传", score_axis: 3, ti_palace: 2, yong_palace_a: 10, yong_palace_b: 7, min_age: 17 },
    CategorySpec { id: "wealth", title: "二、财富搞钱与资产锁库全传", score_axis: 1, ti_palace: 4, yong_palace_a: 9, yong_palace_b: 1, min_age: 19 },
    CategorySpec { id: "career", title: "三、事业官禄、创业与学业考运全传", score_axis: 2, ti_palace: 8, yong_palace_a: 11, yong_palace_b: 0, min_age: 12 },
    CategorySpec { id: "health", title: "四、疾厄健康、脏腑病灶与灾煞防险全传", score_axis: 4, ti_palace: 5, yong_palace_a: 11, yong_palace_b: 6, min_age: 6 },
    CategorySpec { id: "relatives_legal", title: "五、六亲家族、人际贵人与官非诉讼全传", score_axis: 5, ti_palace: 11, yong_palace_a: 7, yong_palace_b: 1, min_age: 10 },
    CategorySpec { id: "residence", title: "六、家宅迁徙、买房置业与阳宅风水全传", score_axis: 1, ti_palace: 9, yong_palace_a: 6, yong_palace_b: 3, min_age: 16 },
];

fn find_day_slot<'a>(days: &'a [CompactDaySlot], ymd: u32) -> &'a CompactDaySlot {
    days.binary_search_by_key(&ymd, |d| d.solar_ymd)
        .map(|i| &days[i])
        .unwrap_or(&days[0])
}

/// Finds the exact day inside `[start_ymd ..= end_ymd]` maximizing or minimizing the target category axis,
/// vetoing days whose daily mutagen clashes the category's core palace when selecting auspicious peaks!
fn find_climax_day_in_window<'a>(
    chart: &CompactChart,
    days: &'a [CompactDaySlot],
    start_ymd: u32,
    end_ymd: u32,
    axis: usize,
    ti_palace: u8,
    is_positive: bool,
) -> &'a CompactDaySlot {
    let start_idx = match days.binary_search_by_key(&start_ymd, |d| d.solar_ymd) {
        Ok(i) | Err(i) => i.min(days.len().saturating_sub(1)),
    };
    let ti_b = chart.role_branch[ti_palace as usize];
    let b_ji = chart.birth_mutagen_branch[3];
    let day_eval = |d: &CompactDaySlot| -> i32 {
        let mut v = d.scores[axis] as i32
            + if is_positive {
                JIANCHU_SCORE_DELTA[d.jianchu as usize] as i32
            } else {
                -(JIANCHU_SCORE_DELTA[d.jianchu as usize] as i32)
            };
        if is_positive {
            let d_ji_t = chart.palace_fly_target[d.day_soul_b as usize][3];
            let ann_ti_b = shift_branch(d.ann_b, -(ti_palace as i32));
            if d_ji_t == ti_b || d_ji_t == ann_ti_b || d_ji_t == b_ji {
                v -= 42;
            }
        }
        v
    };

    let mut best = &days[start_idx];
    let mut best_v = day_eval(best);
    for d in &days[start_idx..] {
        if d.solar_ymd > end_ymd {
            break;
        }
        let cur_v = day_eval(d);
        if (is_positive && cur_v > best_v) || (!is_positive && cur_v < best_v) {
            best = d;
            best_v = cur_v;
        }
    }
    best
}

fn parse_ymd_str(s: &str) -> u32 {
    let parts: Vec<&str> = s.split('-').collect();
    if parts.len() == 3 {
        let y: u32 = parts[0].parse().unwrap_or(2026);
        let m: u32 = parts[1].parse().unwrap_or(1);
        let d: u32 = parts[2].parse().unwrap_or(1);
        y * 10000 + m * 100 + d
    } else {
        20260101
    }
}

fn build_arc_for_window(
    chart: &CompactChart,
    solved: &NatalSolvedGraph,
    matrix: &FullMatrixResult,
    spec: &CategorySpec,
    seq_no: usize,
    m_slice: &[MonthSummaryRow],
    is_positive: bool,
) -> CausalEventArc {
    let m_first = &m_slice[0];
    let m_last = &m_slice[m_slice.len() - 1];
    let first_day = find_day_slot(&matrix.days, parse_ymd_str(&m_first.start_solar));
    let last_day = find_day_slot(&matrix.days, parse_ymd_str(&m_last.end_solar));

    let start_ymd = parse_ymd_str(&m_first.start_solar);
    let end_ymd = parse_ymd_str(&m_last.end_solar);
    let climax_d = find_climax_day_in_window(chart, &matrix.days, start_ymd, end_ymd, spec.score_axis, spec.ti_palace, is_positive);

    let ti_b = chart.role_branch[spec.ti_palace as usize];
    let yong_a_b = chart.role_branch[spec.yong_palace_a as usize];
    let yong_b_b = chart.role_branch[spec.yong_palace_b as usize];

    let ti_sys = &solved.star_systems[spec.ti_palace as usize];
    let dec_b = climax_d.dec_b;
    let ann_b = climax_d.ann_b;
    let mon_b = climax_d.mon_b;
    let dec_pal_cn = PALACE_NAMES[chart.branch_role[dec_b as usize] as usize].replace("仆役", "交友");

    let ann_stem_s = STEMS[chart.branch_stem[ann_b as usize] as usize];
    let ann_lu_star = STAR_NAMES[chart.palace_fly_star[ann_b as usize][0] as usize];
    let ann_lu_pal = PALACE_NAMES[chart.branch_role[chart.palace_fly_target[ann_b as usize][0] as usize] as usize].replace("仆役", "交友");
    let ann_qu_star = STAR_NAMES[chart.palace_fly_star[ann_b as usize][1] as usize];
    let _ann_qu_pal = PALACE_NAMES[chart.branch_role[chart.palace_fly_target[ann_b as usize][1] as usize] as usize];
    let ann_ji_star = STAR_NAMES[chart.palace_fly_star[ann_b as usize][3] as usize];
    let ann_ji_pal = PALACE_NAMES[chart.branch_role[chart.palace_fly_target[ann_b as usize][3] as usize] as usize].replace("仆役", "交友");

    let sq_deity = SUI_QIAN_12[((ti_b + 12 - ann_b) % 12) as usize];
    let jq_deity = JIANG_QIAN_12[((ti_b + 12 - jiang_xing_start(ann_b)) % 12) as usize];

    // 1. Construct Category-Specific Concrete Title, Origin, Progression, and Outcome!
    let spouse_term = if chart.is_male { "女方/妻子" } else { "男方/丈夫" };
    let age_span_str = if first_day.age == last_day.age {
        format!("{}岁", first_day.age)
    } else {
        format!("{}–{}岁", first_day.age, last_day.age)
    };
    let time_span_str = format!("{} ~ {}", &m_first.start_solar[..7], &m_last.end_solar[..7]);

    let clean_first_clause = |s: &str| -> String { extract_clean_624_clause(s) };

    // 专项择吉/避忌时辰筛选器：严格按主题体用过滤，剔除「流时化忌入流时夫妻/本命体宫/生年忌」之冲突时辰，且吉事优先取白昼办公/行事时辰(07:00-19:00)
    let chosen_hour: u8 = if is_positive {
        let b_ji = chart.birth_mutagen_branch[3];
        let mut best_idx = 5u8; // 巳时默认
        let mut best_val = i32::MIN;
        for pass in 0..2 {
            for h_idx in 0..12u8 {
                let is_daytime = (4..=9).contains(&h_idx); // 辰(07-09)..酉(17-19)
                if pass == 0 && !is_daytime {
                    continue;
                }
                let hb = (climax_d.day_soul_b + h_idx) % 12;
                let h_ti_b = shift_branch(hb, -(spec.ti_palace as i32)); // 流时对应体宫（如流时夫妻宫）
                let h_lu_t = chart.palace_fly_target[hb as usize][0];
                let h_qu_t = chart.palace_fly_target[hb as usize][1];
                let h_ke_t = chart.palace_fly_target[hb as usize][2];
                let h_ji_t = chart.palace_fly_target[hb as usize][3];

                // 一票否决：流时命宫飞忌入流时体宫(如流时夫妻)、本命体宫、流日命宫或引爆生年忌宫
                if pass == 0
                    && (h_ji_t == h_ti_b
                        || h_ji_t == ti_b
                        || h_ji_t == climax_d.day_soul_b
                        || h_ji_t == b_ji)
                {
                    continue;
                }

                let mut sc = climax_d.hour_scores[h_idx as usize] as i32;
                if h_lu_t == ti_b || h_lu_t == h_ti_b || h_lu_t == yong_a_b || h_lu_t == chart.soul_branch {
                    sc += 24;
                }
                if h_qu_t == ti_b || h_qu_t == yong_a_b || h_qu_t == chart.soul_branch {
                    sc += 14;
                }
                if h_ke_t == ti_b || h_ke_t == h_ti_b || h_ke_t == chart.soul_branch || h_ke_t == climax_d.day_soul_b {
                    sc += 18;
                }
                if h_ji_t == h_ti_b || h_ji_t == ti_b || h_ji_t == b_ji {
                    sc -= 40;
                }
                if sc > best_val {
                    best_val = sc;
                    best_idx = h_idx;
                }
            }
            if best_val > i32::MIN / 2 {
                break;
            }
        }
        best_idx
    } else {
        climax_d.worst_hour
    };
    let chosen_shichen_name = SHICHEN_NAMES[chosen_hour as usize];

    let (title, tier, pol_str, origin_mech, origin_narr, final_verdict, actions) = match (spec.id, is_positive) {
        ("romance", true) => {
            let age = climax_d.age;
            let clause_624 = clean_first_clause(&lookup_624_lossless("flight", "夫妻", &ann_lu_pal, "禄"));
            let (t, tier_s, o_narr, f_verd, acts) = if age <= 23 {
                (
                    format!("【{age_span_str} · 青春双向心动热恋】"),
                    "A级桃花机遇",
                    format!(
                        "{}（农历{}年{}月）流月踏{}宫引动夫妻桃花禄（{}）：在校园求学或同辈圈结识具「{}」特质的{spouse_term}，两情相悦迅速走近。",
                        &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month, m_first.monthly_branch, clause_624, ti_sys.spouse_romance
                    ),
                    format!(
                        "直断：高共振窗口落于公历 {}（农历{} · 当日择吉参考 {}），双向桃花互化升温，利表白确认恋爱关系；早年未满晚婚年限，切忌早婚冲动。",
                        format_ymd(climax_d.solar_ymd), format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar), chosen_shichen_name
                    ),
                    vec![
                        format!("{} 主动社交破冰，表白约会择吉参考 {} 【{}】", &m_first.start_solar[..7], format_ymd(climax_d.solar_ymd), chosen_shichen_name),
                        "青春恋情以学业共同成长为主，严守27岁前不仓促领证铁律".to_string(),
                    ],
                )
            } else if age <= 38 {
                (
                    format!("【{age_span_str} · 正缘锁定与谈婚论嫁成家】"),
                    "S级正缘主线",
                    format!(
                        "{}（农历{}年{}月）流年{}干飞{ann_lu_star}禄入{ann_lu_pal}、流月踏{}宫（{}）：经职场协作或亲友知根知底引荐，遇三观契合之正缘{spouse_term}。",
                        &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month, ann_stem_s, m_first.monthly_branch, clause_624
                    ),
                    format!(
                        "直断：正缘成家高共振日为公历 {}（农历{} · 【{}】日 · 白昼择吉参考 {}，已剔除流时忌冲流夫之凶时），四层命宫同频共振，最利见父母、订婚或择吉领证。",
                        format_ymd(climax_d.solar_ymd), format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar), JIANCHU_12[climax_d.jianchu as usize], chosen_shichen_name
                    ),
                    vec![
                        format!("见家长、订婚或领证择吉时段 {} 【{}】（依白昼民政办证作息取用）", format_ymd(climax_d.solar_ymd), chosen_shichen_name),
                        "婚后财务共管置产锁库，给足伴侣体面与情绪尊重".to_string(),
                    ],
                )
            } else if age <= 55 {
                (
                    format!("【{age_span_str} · 夫妻齐心旺家（已婚升温 / 未婚良缘）】"),
                    "A级家室和合",
                    format!(
                        "{}（农历{}年{}月）流年吉化拱照夫妻福德轴：伴侣事业得力或家庭添喜，夫妻默契回暖（单身/离异者此期亦现稳重良缘）。",
                        &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month
                    ),
                    format!(
                        "直断：公历 {}（农历{} · 择吉参考 {}）家室和合圆满，利夫妻联手置产、家庭远途旅行或纪念庆典。",
                        format_ymd(climax_d.solar_ymd), format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar), chosen_shichen_name
                    ),
                    vec!["已婚者借吉运共商家庭资产升级，严拒婚外烂桃花干扰清誉".to_string()],
                )
            } else {
                (
                    format!("【{age_span_str} · 晚年伉俪相伴与家门喜庆】"),
                    "A级晚福和睦",
                    format!(
                        "{}（农历{}年{}月）夫妻福德吉星拱照：晚年伴侣相互扶持体贴，或逢晚辈婚嫁添丁之喜。",
                        &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month
                    ),
                    format!(
                        "直断：公历 {}（农历{}）前后家庭温馨融洽，老伴康健知心，安享天伦晚福。",
                        format_ymd(climax_d.solar_ymd), format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar)
                    ),
                    vec!["与伴侣结伴康养清游，少操晚辈琐事之心".to_string()],
                )
            };
            let mech = format!("来因【{}】牵夫妻【{}】，流月踏{}宫叠岁前【{sq_deity}】", solved.qintian.laiyin_palace, ti_sys.system_name, m_first.monthly_branch);
            (t, tier_s, "auspicious", mech, o_narr, f_verd, acts)
        }
        ("romance", false) => {
            let age = climax_d.age;
            let t = if age <= 24 {
                format!("【{age_span_str} · {dec_pal_cn}限早恋异地拉扯与冷战磨砺关】")
            } else if age <= 36 {
                format!("【{age_span_str} · 婚前/新婚现实磨合与{ann_ji_star}忌口角关】")
            } else if age <= 54 {
                format!("【{age_span_str} · {dec_pal_cn}限忙碌疏离与外缘定力关】")
            } else {
                format!("【{age_span_str} · 晚景伴侣康养劳心与情绪体谅关】")
            };
            let mech = format!("流年{}干飞{ann_ji_star}忌冲夫妻轴，叠岁前【{sq_deity}】", ann_stem_s);
            let o_narr = if age >= 55 {
                format!("{}（农历{}年{}月）流月踏{}宫引动夫妻疾厄忌线：老伴身体易有微恙劳心，或因生活琐事固执拌嘴。", &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month, m_first.monthly_branch)
            } else {
                format!("{}（农历{}年{}月）流月踏{}宫引动夫妻忌星连通管：因聚少离多、财务家务分歧或外界桃花干扰，陷入赌气冷战。", &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month, m_first.monthly_branch)
            };
            let f_verd = if age >= 55 {
                format!(
                    "直断：公历 {}（农历{} · 避忌 {}）重点照护伴侣体检作息，多顺少争即保平安。",
                    format_ymd(climax_d.solar_ymd), format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar), SHICHEN_NAMES[climax_d.worst_hour as usize]
                )
            } else {
                format!(
                    "直断：冲突爆点在公历 {}（农历{} · 【{}】日 · 避忌 {}）——硬顶必致断联分手或婚约危机；提前冷处理让步、异地小别缓冲即破凶。",
                    format_ymd(climax_d.solar_ymd), format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar), JIANCHU_12[climax_d.jianchu as usize], SHICHEN_NAMES[climax_d.worst_hour as usize]
                )
            };
            let acts = vec![
                format!("{} 前后绝不在气头上提分手离婚，严防烂桃花越界", format_ymd(climax_d.solar_ymd)),
            ];
            (t, "高危防险预警", "caution", mech, o_narr, f_verd, acts)
        }
        ("wealth", true) => {
            let age = climax_d.age;
            let t = if age <= 25 {
                format!("【{age_span_str} · 首桶金入账与专业薪资跃升】")
            } else if age <= 35 {
                format!("【{age_span_str} · {dec_pal_cn}限{ann_lu_star}禄引爆与首轮置产锁库】")
            } else if age <= 55 {
                format!("【{age_span_str} · {dec_pal_cn}限掌权扩盘与资产跃阶】")
            } else {
                format!("【{age_span_str} · 晚年票息红利与稳健收成】")
            };
            let mech = format!("财帛【{}】得流年{}干{ann_lu_star}禄/{ann_qu_star}权催旺", ti_sys.system_name, ann_stem_s);
            let o_narr = format!(
                "{}（农历{}年{}月）流月踏{}宫引动先天 {} 禄财链：核心业务放量、高薪晋级或优质变现订单落地。",
                &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month, m_first.monthly_branch, solved.birth_lu_chain.lu_count
            );
            let f_verd = format!(
                "直断：大笔回款/分红/资产入库高共振日为公历 {}（农历{} · 【{}】日 · 择吉参考 {}），净资产跃升，到账务即锁入硬资产！",
                format_ymd(climax_d.solar_ymd), format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar), JIANCHU_12[climax_d.jianchu as usize], chosen_shichen_name
            );
            let acts = vec![
                format!("大额签约收款择吉参考 {} 【{}】，回款60%立即转不动产或稳健专户锁库", format_ymd(climax_d.solar_ymd), chosen_shichen_name),
            ];
            (t, "S级进财主线", "auspicious", mech, o_narr, f_verd, acts)
        }
        ("wealth", false) => {
            let age = climax_d.age;
            let t = if age <= 28 {
                format!("【{age_span_str} · 早年冲动消费与熟人借贷防漏关】")
            } else if age <= 45 {
                format!("【{age_span_str} · {dec_pal_cn}限{ann_ji_star}忌防合伙担保耗库关】")
            } else if age <= 60 {
                format!("【{age_span_str} · 中年重资产周转与防高息诱饵关】")
            } else {
                format!("【{age_span_str} · 晚年守财锁库与防替晚辈背债关】")
            };
            let mech = format!("流年{ann_ji_star}忌落{ann_ji_pal}叠岁前【{sq_deity}】冲财兄线");
            let o_narr = format!(
                "{}（农历{}年{}月）禄随忌走暗漏开启：防熟人拉拢合伙、高息理财诱饵或亲友借钱作保。",
                &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month
            );
            let f_verd = format!(
                "直断：破财雷点在公历 {}（农历{} · 【{}】日 · 避忌 {}）——凡平股合伙、签字担保、加杠杆投机必损；提前锁死现金流一毛不外借即可无损过关！",
                format_ymd(climax_d.solar_ymd), format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar), JIANCHU_12[climax_d.jianchu as usize], SHICHEN_NAMES[climax_d.worst_hour as usize]
            );
            let acts = vec![
                format!("{} 前后严守『不平股合伙、不担保、不借钱、不加杠杆』四铁律", format_ymd(climax_d.solar_ymd)),
            ];
            (t, "高危破财预警", "caution", mech, o_narr, f_verd, acts)
        }
        ("career", true) => {
            let age = climax_d.age;
            let t = if age <= 23 {
                format!("【{age_span_str} · 考学升学夺魁与证照通关】")
            } else if age <= 35 {
                format!("【{age_span_str} · {dec_pal_cn}限专业崭露头角与职级晋升】")
            } else if age <= 56 {
                format!("【{age_span_str} · {dec_pal_cn}限掌印统御与事业巅峰立功】")
            } else {
                format!("【{age_span_str} · 行业顾问声望与资历受尊】")
            };
            let mech = format!("官禄【{}】会父母文书，流年{}干{ann_qu_star}权赋能", ti_sys.system_name, ann_stem_s);
            let o_narr = if age <= 23 {
                format!("{}（农历{}年{}月）文昌天钺科名引动：升学大考、名校选拔或核心资格认证进入冲刺收成窗口。", &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month)
            } else {
                format!("{}（农历{}年{}月）贵人提拔、实权岗位竞聘或核心新业务正式交棒掌印。", &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month)
            };
            let f_verd = format!(
                "直断：金榜录取/晋升发文/项目签发高共振日在公历 {}（农历{} · 【{}】日 · 择吉参考 {}），职权名望跃上新台阶。",
                format_ymd(climax_d.solar_ymd), format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar), JIANCHU_12[climax_d.jianchu as usize], chosen_shichen_name
            );
            let acts = vec![
                format!("重要考试答辩、述职签约择吉参考 {} 【{}】", format_ymd(climax_d.solar_ymd), chosen_shichen_name),
            ];
            (t, "S级功名主线", "auspicious", mech, o_narr, f_verd, acts)
        }
        ("career", false) => {
            let age = climax_d.age;
            let t = if age <= 24 {
                format!("【{age_span_str} · 学业考场分心与选科压力磨合关】")
            } else if age <= 42 {
                format!("【{age_span_str} · {dec_pal_cn}限架构重组与{ann_ji_star}忌文书防背锅关】")
            } else if age <= 58 {
                format!("【{age_span_str} · 高位权责博弈与团队换血稳守关】")
            } else {
                format!("【{age_span_str} · 退居二线交棒与功成身退缓冲期】")
            };
            let mech = format!("流年{ann_ji_star}忌冲官父线，岁前值【{sq_deity}】");
            let o_narr = format!(
                "{}（农历{}年{}月）上级架构调整、指标施压或同僚推诿浮现，忌冲动裸辞。",
                &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month
            );
            let f_verd = format!(
                "直断：职场暗礁峰值在公历 {}（农历{} · 避忌 {}）——公文审批、合同签约留存书面凭证，不替人背锅、稳守即安。",
                format_ymd(climax_d.solar_ymd), format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar), SHICHEN_NAMES[climax_d.worst_hour as usize]
            );
            let acts = vec!["严禁冲忌月裸辞，所有权责交接留痕双签".to_string()];
            (t, "B级职场防御", "caution", mech, o_narr, f_verd, acts)
        }
        ("health", false) => {
            let age = climax_d.age;
            let t = if age <= 22 {
                format!("【{age_span_str} · 熬夜免疫波动与运动外伤防擦关】")
            } else if age <= 36 {
                format!("【{age_span_str} · {dec_pal_cn}限脾胃神经透支与夜驾防险关】")
            } else if age <= 55 {
                format!("【{age_span_str} · 中年代谢心血管筛查与{sq_deity}防伤关】")
            } else {
                format!("【{age_span_str} · 老年慢病精养与防跌倒寒凉关】")
            };
            let mech = format!("疾厄【{}】逢流年{ann_ji_star}忌叠岁前【{sq_deity}】", ti_sys.system_name);
            let o_narr = format!(
                "{}（农历{}年{}月）劳心熬夜引动先天弱点（{}）发出预警。",
                &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month, ti_sys.health_organ
            );
            let f_verd = format!(
                "直断：防病防伤关键日在公历 {}（农历{} · 【{}】日 · 避忌 {}）——禁疲劳夜驾涉险，提前做专项体检/抽血洁牙即可主动应象破煞。",
                format_ymd(climax_d.solar_ymd), format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar), JIANCHU_12[climax_d.jianchu as usize], SHICHEN_NAMES[climax_d.worst_hour as usize]
            );
            let acts = vec![
                format!("围绕【{}】提前体检筛查，{} 前后忌夜驾熬夜", ti_sys.health_organ, format_ymd(climax_d.solar_ymd)),
            ];
            (t, "高危健康预警", "caution", mech, o_narr, f_verd, acts)
        }
        ("health", true) => {
            let age = climax_d.age;
            let t = if age <= 35 {
                format!("【{age_span_str} · 气血充沛与体能筑基顺境】")
            } else if age <= 60 {
                format!("【{age_span_str} · 良医对症调养与精力回升期】")
            } else {
                format!("【{age_span_str} · 晚岁神清气朗与寿元康泰期】")
            };
            let mech = format!("疾厄福德得流年{ann_lu_star}禄护持");
            let o_narr = format!("{}（农历{}年{}月）起睡眠气血回升，旧疾得对症良方调养。", &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month);
            let f_verd = format!("直断：公历 {}（农历{}）体能状态充沛，利固化规律养生锻炼。", format_ymd(climax_d.solar_ymd), format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar));
            let acts = vec!["坚持规律作息与有氧训练厚植体魄".to_string()];
            (t, "A级康养顺境", "auspicious", mech, o_narr, f_verd, acts)
        }
        ("relatives_legal", true) => {
            let age = climax_d.age;
            let t = if age <= 25 {
                format!("【{age_span_str} · 师长名宿伯乐提携与升学文书顺通关】")
            } else if age <= 45 {
                format!("【{age_span_str} · {dec_pal_cn}限权威机构背书与核心人脉破圈】")
            } else if age <= 62 {
                format!("【{age_span_str} · 政商贵人盟友襄助与重要资质获批】")
            } else {
                format!("【{age_span_str} · 家族晚辈孝顺添喜与宗亲和乐】")
            };
            let mech = format!("父母交友逢{ann_lu_star}禄拱照");
            let o_narr = format!("{}（农历{}年{}月）长辈名师、机构权威或优质客户主动伸手相助。", &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month);
            let f_verd = format!(
                "直断：贵人签约或重要资质批复高共振日在公历 {}（农历{} · 择吉参考 {}）。",
                format_ymd(climax_d.solar_ymd), format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar), chosen_shichen_name
            );
            let acts = vec![format!("于 {} 【{}】前后主动拜会贵人或递交申报", format_ymd(climax_d.solar_ymd), chosen_shichen_name)];
            (t, "A级贵人机遇", "auspicious", mech, o_narr, f_verd, acts)
        }
        ("relatives_legal", false) => {
            let age = climax_d.age;
            let t = if age <= 26 {
                format!("【{age_span_str} · 人际口舌是非与租约证件防疏漏关】")
            } else if age <= 48 {
                format!("【{age_span_str} · {dec_pal_cn}限{sq_deity}合同严审与防同侪违约关】")
            } else {
                format!("【{age_span_str} · 长辈尊亲健康照护与法务契约清厘关】")
            };
            let mech = format!("父母交友逢流年{ann_ji_star}忌叠【{sq_deity}】");
            let o_narr = format!("{}（农历{}年{}月）防合同条款陷阱、罚单官非或父母长辈健康劳心。", &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month);
            let f_verd = format!(
                "直断：法务口舌临界点在公历 {}（农历{} · 避忌 {}）——严审一切签约违约条款，关照父母体检即化险为夷。",
                format_ymd(climax_d.solar_ymd), format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar), SHICHEN_NAMES[climax_d.worst_hour as usize]
            );
            let acts = vec!["印鉴合同严审违约责任，不替亲友签担保".to_string()];
            (t, "高危官非预警", "caution", mech, o_narr, f_verd, acts)
        }
        ("residence", true) => {
            let age = climax_d.age;
            let t = if age <= 24 {
                format!("【{age_span_str} · 异地求学外迁与独立新居安顿】")
            } else if age <= 38 {
                format!("【{age_span_str} · {dec_pal_cn}限首套核心不动产购置与入宅旺库】")
            } else if age <= 58 {
                format!("【{age_span_str} · {dec_pal_cn}限改善换房扩库与办公风水升级】")
            } else {
                format!("【{age_span_str} · 晚年福宅安居与家产稳固传承】")
            };
            let mech = format!("田宅【{}】受{ann_lu_star}禄/{ann_qu_star}权吉化", ti_sys.system_name);
            let o_narr = if age <= 24 {
                format!("{}（农历{}年{}月）驿马禄动：升学外迁或首处独立居所顺利落定。", &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month)
            } else if age <= 58 {
                format!("{}（农历{}年{}月）田宅财库禄权齐会：看房选址、购置核心地段不动产或新居装修启动。", &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month)
            } else {
                format!("{}（农历{}年{}月）田宅安泰聚气：适老化焕新居所或不动产收租稳健。", &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month)
            };
            let f_verd = format!(
                "直断：过户签约/乔迁入宅高共振日在公历 {}（农历{} · 【{}】日 · 择吉参考 {}），旺宅聚财锁库！",
                format_ymd(climax_d.solar_ymd), format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar), JIANCHU_12[climax_d.jianchu as usize], chosen_shichen_name
            );
            let acts = vec![format!("签约过户入宅择吉参考 {} 【{}】", format_ymd(climax_d.solar_ymd), chosen_shichen_name)];
            (t, "S级置产旺宅", "auspicious", mech, o_narr, f_verd, acts)
        }
        _ => {
            let age = climax_d.age;
            let t = if age <= 30 {
                format!("【{age_span_str} · 异地奔波换租与居所变动期】")
            } else if age <= 55 {
                format!("【{age_span_str} · {dec_pal_cn}限场地腾挪与家宅水电修缮应象期】")
            } else {
                format!("【{age_span_str} · 居室适老翻新与管线维护防耗期】")
            };
            let mech = format!("田宅迁移逢流年{ann_ji_star}忌冲动");
            let o_narr = format!("{}（农历{}年{}月）租约场地变动、管线漏水修缮或差旅奔波。", &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month);
            let f_verd = format!(
                "直断：变动节点在公历 {}（农历{}）——主动检修水电门窗、清理旧物即可应掉田宅耗象。",
                format_ymd(climax_d.solar_ymd), format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar)
            );
            let acts = vec!["核验产权管线，忌月破日盲目大拆大改".to_string()];
            (t, "B级家宅变动", "mixed", mech, o_narr, f_verd, acts)
        }
    };

    // 2. Build Month-by-Month Progression Steps (up to 5 key turning-point months across the arc)
    let mut prog_steps = Vec::new();
    let step_stride = (m_slice.len() / 4).max(1);
    for (idx, mr) in m_slice.iter().enumerate() {
        if idx != 0 && idx != m_slice.len() - 1 && (idx % step_stride != 0) && prog_steps.len() >= 4 {
            continue;
        }
        let mb_idx = branch_name_to_id(&mr.monthly_branch).unwrap_or(0);
        let m_stem = STEMS[chart.branch_stem[mb_idx as usize] as usize];
        let m_lu_s = STAR_NAMES[chart.palace_fly_star[mb_idx as usize][0] as usize];
        let m_lu_p = PALACE_NAMES[chart.branch_role[chart.palace_fly_target[mb_idx as usize][0] as usize] as usize];
        let m_ji_s = STAR_NAMES[chart.palace_fly_star[mb_idx as usize][3] as usize];
        let m_ji_p = PALACE_NAMES[chart.branch_role[chart.palace_fly_target[mb_idx as usize][3] as usize] as usize];
        let m_sc = mr.scores[spec.score_axis];

        let phase_tag = if idx == 0 {
            "【起势伏笔月】"
        } else if idx == m_slice.len() - 1 {
            "【收官定局月】"
        } else if m_sc >= 15 {
            "【加速升温月】"
        } else if m_sc <= -12 {
            "【阻力博弈月】"
        } else {
            "【蓄力推进月】"
        };

        prog_steps.push(ArcProgressionStep {
            month_label: format!("农历{}年{}{}月", mr.lunar_year, if mr.is_leap { "闰" } else { "" }, mr.lunar_month),
            solar_range: format!("{} ~ {}", mr.start_solar, mr.end_solar),
            monthly_branch: format!("{}(叠本{})", mr.monthly_branch, mr.overlaps_natal_palace),
            flight_formula: format!("{m_stem}干飞{m_lu_s}禄→{m_lu_p} / 飞{m_ji_s}忌→{m_ji_p}"),
            narrative: format!(
                "{phase_tag} 气机分 {:+}：{}（{}）。",
                m_sc,
                clean_first_clause(&lookup_624_lossless("flight", &mr.overlaps_natal_palace, if is_positive { m_lu_p } else { m_ji_p }, if is_positive { "禄" } else { "忌" })),
                if m_sc >= 10 {
                    "助力顺畅，宜果断推进"
                } else {
                    "见忌拉锯，宜稳守化分歧"
                }
            ),
        });
    }

    // 3. Build Mandatory 9-Step Explicit Proof (`论事主题 → 体用宫 → 星曜 → 四化来源 → 串联路径 → 终止条件 → 吉凶组合 → 时间契应 → 最终断语`)
    let ti_lu_chain = &solved.palace_lu_chains[ti_b as usize];
    let ti_ji_tube = trace_ji_xor_tube_at(chart, ti_b, 0x0FFF);
    let stop_str = match ti_lu_chain.stop_code {
        1 => format!("落{}宫逢↓离心自化忌出截断收束（LR-024）", BRANCHES[ti_lu_chain.final_branch as usize]),
        2 => format!("于{}宫形成强连通闭环（SCC）", BRANCHES[ti_lu_chain.final_branch as usize]),
        _ => format!("禄转忌至{}宫无同星追禄自然落定（LR-015）", BRANCHES[ti_lu_chain.final_branch as usize]),
    };
    let proof = NineStepProof {
        step1_topic: format!("{} · {}", spec.title, title),
        step2_ti_yong_palaces: format!(
            "体宫：【{}({}宫)】；主用宫：【{}({}宫) · {}({}宫)】；来因宫：【{}({}宫)】",
            PALACE_NAMES[spec.ti_palace as usize], BRANCHES[ti_b as usize],
            PALACE_NAMES[spec.yong_palace_a as usize], BRANCHES[yong_a_b as usize],
            PALACE_NAMES[spec.yong_palace_b as usize], BRANCHES[yong_b_b as usize],
            solved.qintian.laiyin_palace, solved.qintian.laiyin_branch
        ),
        step3_stars: format!(
            "主星系：【{}】；流年岁前神煞：【{sq_deity}】；将前神煞：【{jq_deity}】",
            ti_sys.system_name
        ),
        step4_mutagen_sources: format!(
            "生年{}干（{}禄/{}忌） ⊕ 大限{}干 ⊕ 流年{}干（{ann_lu_star}禄→{ann_lu_pal}，{ann_ji_star}忌→{ann_ji_pal}）",
            STEMS[chart.year_stem as usize],
            STAR_NAMES[chart.birth_mutagen_star[0] as usize],
            STAR_NAMES[chart.birth_mutagen_star[3] as usize],
            STEMS[chart.branch_stem[dec_b as usize] as usize],
            ann_stem_s
        ),
        step5_chain_path: format!(
            "吉链自{}起同星追禄串 {} 禄 {} 权；凶链：{}",
            PALACE_NAMES[spec.ti_palace as usize], ti_lu_chain.lu_count, ti_lu_chain.quan_count, ti_ji_tube.path_summary
        ),
        step6_termination: format!("{stop_str}；单干互斥不动点收敛"),
        step7_ausp_inausp_mix: format!(
            "先天兴旺度 {:.2} vs 脆弱度 {:.2}；当期轴向净分 {:+}（触发标志：{}）",
            solved.branch_prosperity[ti_b as usize],
            solved.branch_vulnerability[ti_b as usize],
            climax_d.scores[spec.score_axis],
            {
                let lbs = decode_trigger_labels(climax_d.trigger_mask);
                if lbs.is_empty() { "常态流转共振".to_string() } else { lbs.join("、") }
            }
        ),
        step8_temporal_resonance: format!(
            "大限踏{} ⊕ 流年踏{} ⊕ 流月踏{} ⊕ 应期流日 {}（农历{} · 日干支{}{} · 建除【{}】 · {}）",
            BRANCHES[dec_b as usize],
            BRANCHES[ann_b as usize],
            BRANCHES[mon_b as usize],
            format_ymd(climax_d.solar_ymd),
            format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar),
            STEMS[climax_d.day_stem as usize],
            BRANCHES[climax_d.day_b as usize],
            JIANCHU_12[climax_d.jianchu as usize],
            chosen_shichen_name
        ),
        step9_final_verdict: final_verdict.clone(),
    };

    CausalEventArc {
        arc_id: format!("ARC-{}-{:02}", spec.id.to_uppercase(), seq_no),
        category: spec.id.to_string(),
        category_title: spec.title.to_string(),
        title,
        tier: tier.to_string(),
        polarity: pol_str.to_string(),
        start_age: first_day.age,
        end_age: last_day.age,
        time_span: time_span_str,
        origin: ArcOriginStage {
            year_month: format!("{}（农历{}年{}月）", &m_first.start_solar[..7], m_first.lunar_year, m_first.lunar_month),
            seed_day_window: format!("{} ~ {}", m_first.start_solar, m_first.end_solar),
            trigger_mechanism: origin_mech,
            narrative: origin_narr,
        },
        progression: prog_steps,
        outcome: ArcOutcomeStage {
            climax_solar_date: format_ymd(climax_d.solar_ymd),
            climax_lunar_date: format_lunar_ymd(climax_d.lunar_ymd, climax_d.is_leap_lunar),
            climax_ganzhi_officer: format!(
                "{}{}日 · 建除【{}】星",
                STEMS[climax_d.day_stem as usize],
                BRANCHES[climax_d.day_b as usize],
                JIANCHU_12[climax_d.jianchu as usize]
            ),
            climax_shichen: if is_positive {
                format!("{chosen_shichen_name}（择吉参考）")
            } else {
                format!("{chosen_shichen_name}（避忌时段）")
            },
            final_verdict,
            action_checklist: actions,
        },
        nine_step_proof: proof,
    }
}

/// Compiles all 6 Master Category Causal Scripts across the entire 85-year life!
pub fn compile_six_category_scripts(
    chart: &CompactChart,
    solved: &NatalSolvedGraph,
    matrix: &FullMatrixResult,
) -> Vec<MasterCategoryScript> {
    let mut scripts = Vec::with_capacity(6);

    for spec in &SIX_CATEGORIES {
        let ti_sys = &solved.star_systems[spec.ti_palace as usize];
        let ti_b = chart.role_branch[spec.ti_palace as usize];
        let ti_lu = &solved.palace_lu_chains[ti_b as usize];

        let overview = match spec.id {
            "romance" => format!(
                "夫妻宫坐【{}{} · {}】，{}。先天夫妻禄链串 {} 禄 {} 权，来因在【{}】——感情主轴遵循『先历心性磨合、晚婚双向锁正缘』之定数。",
                STEMS[chart.branch_stem[ti_b as usize] as usize], BRANCHES[ti_b as usize],
                ti_sys.system_name, solved.qintian.marriage_mutagen_mode,
                ti_lu.lu_count, ti_lu.quan_count, solved.qintian.laiyin_palace
            ),
            "wealth" => format!(
                "财帛宫坐【{}{} · {}】（{}）。生年大动脉串 {} 禄 {} 权，来因【{}】——主业现金流与不动产锁库双轮驱动。",
                STEMS[chart.branch_stem[ti_b as usize] as usize], BRANCHES[ti_b as usize],
                ti_sys.system_name, ti_sys.career_wealth,
                solved.birth_lu_chain.lu_count, solved.birth_lu_chain.quan_count, solved.qintian.laiyin_palace
            ),
            "career" => format!(
                "官禄宫坐【{}{} · {}】（{}）。事业宫禄链串 {} 禄 {} 权，兼具专业纵深与掌权统御梯队。",
                STEMS[chart.branch_stem[ti_b as usize] as usize], BRANCHES[ti_b as usize],
                ti_sys.system_name, ti_sys.career_wealth, ti_lu.lu_count, ti_lu.quan_count
            ),
            "health" => format!(
                "疾厄宫坐【{}{} · {}】，先天重点关注脏腑：【{}】。逢白虎、病符、羊刃叠忌之弧段务作预防性体检化煞。",
                STEMS[chart.branch_stem[ti_b as usize] as usize], BRANCHES[ti_b as usize],
                ti_sys.system_name, ti_sys.health_organ
            ),
            "relatives_legal" => format!(
                "父母文书位坐【{}】、交友众生位坐【{}】。一生贵人提携与契约法务边界并重，遇岁前官符叠忌之弧段严审文书。",
                solved.star_systems[11].system_name, solved.star_systems[7].system_name
            ),
            _ => format!(
                "田宅财库位坐【{}{} · {}】，对宫子女驿马交涉。一生历经求学外迁、立业安居、换房扩库三大空间跃迁周期。",
                STEMS[chart.branch_stem[ti_b as usize] as usize], BRANCHES[ti_b as usize],
                ti_sys.system_name
            ),
        };

        // Partition the 85-year life into 6 natural life bands so arcs cover youth -> prime -> senior,
        // penalizing repeated annual Earthly Branches across bands so arcs reflect authentic Decade transitions rather than 12-year loops!
        let age_bands: [(u8, u8); 6] = [(15, 24), (25, 34), (35, 44), (45, 54), (55, 67), (68, 84)];
        let mut raw_windows: Vec<(usize, usize, bool, i32)> = Vec::new();
        let mut used_pos_ann: Vec<String> = Vec::new();
        let mut used_neg_ann: Vec<String> = Vec::new();
        let tian_b = chart.role_branch[9];
        let qian_b = chart.role_branch[6];
        let zi_b = chart.role_branch[3];

        let eval_month_for_cat = |m: &MonthSummaryRow| -> i32 {
            if spec.id == "residence" {
                // Dedicated Residence/Relocation score (`田宅 + 迁移 + 子女 + 置产奇点`) — completely independent of pure cashflow `wealth`!
                let mb = branch_name_to_id(&m.monthly_branch).unwrap_or(0);
                let ab = branch_name_to_id(&m.annual_branch).unwrap_or(0);
                let m_lu_t = chart.palace_fly_target[mb as usize][0];
                let m_ji_t = chart.palace_fly_target[mb as usize][3];
                let a_lu_t = chart.palace_fly_target[ab as usize][0];
                let a_ji_t = chart.palace_fly_target[ab as usize][3];
                let mut r_v = (m.scores[0] as i32) / 2 + (m.scores[1] as i32) / 3;
                if (m.trigger_mask & TRIG_REAL_ESTATE_VAULT) != 0 { r_v += 24; }
                if ab == tian_b || ab == zi_b || a_lu_t == tian_b || a_lu_t == qian_b { r_v += 18; }
                if mb == tian_b || mb == qian_b || m_lu_t == tian_b { r_v += 14; }
                if a_ji_t == tian_b || a_ji_t == zi_b || a_ji_t == qian_b { r_v -= 22; }
                if m_ji_t == tian_b || m_ji_t == qian_b { r_v -= 16; }
                r_v
            } else {
                m.scores[spec.score_axis] as i32
            }
        };

        for &(b_lo, b_hi) in &age_bands {
            if b_hi < spec.min_age {
                continue;
            }
            let eff_lo = b_lo.max(spec.min_age);
            let band_indices: Vec<usize> = matrix
                .months
                .iter()
                .enumerate()
                .filter_map(|(mi, mr)| {
                    let age = (mr.lunar_year - chart.birth_lunar_year + 1).max(1) as u8;
                    if age >= eff_lo && age <= b_hi {
                        Some(mi)
                    } else {
                        None
                    }
                })
                .collect();
            if band_indices.len() < 4 {
                continue;
            }

            let mut best_pos = (0usize, 0usize, i32::MIN);
            let mut best_neg = (0usize, 0usize, i32::MAX);

            for win_pos in band_indices.windows(4) {
                let s_i = win_pos[0];
                let e_i = win_pos[3] + 1;
                let mut sum: i32 = matrix.months[s_i..e_i].iter().map(&eval_month_for_cat).sum();
                let ab_str = &matrix.months[s_i + 1].annual_branch;
                let repeat_cnt = used_pos_ann.iter().filter(|&x| x == ab_str).count() as i32;
                sum -= repeat_cnt * 45;
                if sum > best_pos.2 {
                    best_pos = (s_i, e_i, sum);
                }
            }

            for win_neg in band_indices.windows(3) {
                let s_i = win_neg[0];
                let e_i = win_neg[2] + 1;
                let mut sum: i32 = matrix.months[s_i..e_i].iter().map(&eval_month_for_cat).sum();
                let ab_str = &matrix.months[s_i + 1].annual_branch;
                let repeat_cnt = used_neg_ann.iter().filter(|&x| x == ab_str).count() as i32;
                sum += repeat_cnt * 42;
                if sum < best_neg.2 {
                    best_neg = (s_i, e_i, sum);
                }
            }

            if best_pos.2 >= 24 || (spec.id != "health" && best_pos.1 > best_pos.0 && best_pos.2 >= 12) {
                used_pos_ann.push(matrix.months[best_pos.0 + 1].annual_branch.clone());
                raw_windows.push((best_pos.0, best_pos.1, true, best_pos.2));
            }
            if best_neg.2 <= -18 || (spec.id == "health" && best_neg.1 > best_neg.0) {
                if best_neg.1 <= best_pos.0 || best_neg.0 >= best_pos.1 || best_pos.2 < 12 {
                    used_neg_ann.push(matrix.months[best_neg.0 + 1].annual_branch.clone());
                    raw_windows.push((best_neg.0, best_neg.1, false, best_neg.2.abs()));
                }
            }
        }

        raw_windows.sort_by_key(|w| w.0);
        let mut arcs = Vec::with_capacity(raw_windows.len());
        for (idx, &(s_i, e_i, is_pos, _)) in raw_windows.iter().enumerate() {
            arcs.push(build_arc_for_window(
                chart,
                solved,
                matrix,
                spec,
                idx + 1,
                &matrix.months[s_i..e_i],
                is_pos,
            ));
        }

        scripts.push(MasterCategoryScript {
            category_id: spec.id.to_string(),
            category_title: spec.title.to_string(),
            innate_overview: overview,
            core_principles: vec![
                format!("钦天来因定象：{}", solved.qintian.karmic_theme),
                format!("中州六十星系：{} — {}", ti_sys.system_name, ti_sys.event_imagery),
                "每段因果弧均严格锚定【起端流月伏笔 → 逐月中继演化 → 终局流日建除与十二时辰落槌】".to_string(),
            ],
            arcs,
        });
    }

    scripts
}
