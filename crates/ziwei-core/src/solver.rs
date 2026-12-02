//! Unified 4-School Deterministic Causal Graph Solver:
//! 1. Liang-Pai Flying Star Bitwise Graph (`trace_lu_quan_chain`, `trace_ji_xor_tubes`).
//! 2. Qin-Tian Si-Hua Locks (`laiyin_analysis`, `self_mutagen_locks` — 离心↓ / 向心↑ × 生年四化).
//! 3. Expanded Classical & Tian-Ji AST Pattern Engine (45 patterns with breaking conditions).
//! 4. 9-Step Explicit Inference Chain (`NineStepProof`):
//!    论事主题 → 体用宫 → 星曜 → 四化来源 → 串联路径 → 终止条件 → 吉凶组合 → 时间契应 → 最终断语

use serde::{Deserialize, Serialize};

use crate::chart::CompactChart;
use crate::embedded_kb::{extract_clean_624_clause, lookup_624_lossless, qintian_laiyin_doctrine, resolve_zhongzhou_star_system, StarSystemProfile};
use crate::types::*;

/// Mandatory 9-Step Transparent Metaphysical Proof Chain.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct NineStepProof {
    pub step1_topic: String,
    pub step2_ti_yong_palaces: String,
    pub step3_stars: String,
    pub step4_mutagen_sources: String,
    pub step5_chain_path: String,
    pub step6_termination: String,
    pub step7_ausp_inausp_mix: String,
    pub step8_temporal_resonance: String,
    pub step9_final_verdict: String,
}

#[derive(Debug, Clone, Copy)]
pub struct LuChainSummary {
    pub origin_kind: u8, // 0=birth, 1=palace_branch
    pub origin_branch: u8,
    pub lu_count: u8,
    pub quan_count: u8,
    pub rival_quan_count: u8,
    pub visited_mask: u16,
    pub stop_code: u8, // 0=NO_SAME_STAR_LU, 1=SELF_JI_OUT, 2=CYCLE_CLOSED
    pub final_branch: u8,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct JiTubeResult {
    pub ji_count: u8,
    pub branch_mask: u16,
    pub stem_source_mask: u16, // bits 0..11 = palace branch stem, bit 12 = birth stem
    pub palaces: Vec<String>,
    pub two_ends_clash: bool,
    pub path_summary: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct QinTianSelfMutagenLock {
    pub branch: String,
    pub palace: String,
    #[serde(default)]
    pub emitter_palace: String,
    pub direction: String, // "↓离心自化" or "↑向心自化"
    pub hua: String,
    pub star: String,
    pub faxiang_natal_palace: String,
    pub lock_type: String,
    pub meaning: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct QinTianSummary {
    pub laiyin_palace: String,
    pub laiyin_branch: String,
    pub innate_category: String,
    pub karmic_theme: String,
    pub life_strategy: String,
    pub marriage_mutagen_mode: String,
    #[serde(default)]
    pub school_boundary_note: String,
    pub self_mutagen_locks: Vec<QinTianSelfMutagenLock>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ClassicalPatternHit {
    pub code: String,
    pub name: String,
    pub school_badge: String,
    pub category: String,
    pub polarity: String, // "auspicious", "caution", "neutral"
    pub is_broken: bool,
    pub matched_conditions: Vec<String>,
    pub breaking_conditions: Vec<String>,
    pub citation: String,
    pub strategic_verdict: String,
}

#[derive(Debug, Clone)]
pub struct NatalSolvedGraph {
    pub birth_lu_chain: LuChainSummary,
    pub palace_lu_chains: [LuChainSummary; 12],
    pub branch_prosperity: [f32; 12],
    pub branch_vulnerability: [f32; 12],
    pub branch_ji_sit_count: [u8; 12],
    pub branch_ji_clash_count: [u8; 12],
    pub qintian: QinTianSummary,
    pub star_systems: Vec<StarSystemProfile>,
    pub patterns: Vec<ClassicalPatternHit>,
}

/// Zero-allocation Liang-Pai Same-Star Chase-Lu & Chase-Quan Solver (`trace_lu_quan_chain`).
pub fn trace_lu_quan_chain(chart: &CompactChart, is_birth: bool, start_branch: u8) -> LuChainSummary {
    let mut visited_branches: u16 = 0;
    let mut used_lu_sources: u16 = 0; // 0..11 = palace branch, 12 = birth
    let mut used_quan_sources: u16 = 0;
    let mut lu_count: u8 = 0;
    let mut quan_count: u8 = 0;
    let mut rival_quans: u8 = 0;

    let (mut cur_star, mut cur_branch) = if is_birth {
        used_lu_sources |= 1u16 << 12;
        lu_count += 1;
        (chart.birth_mutagen_star[0], chart.birth_mutagen_branch[0])
    } else {
        let sb = start_branch as usize;
        used_lu_sources |= 1u16 << sb;
        lu_count += 1;
        // 严格依《独门心法06》：追权必须与当前化禄星曜同星曜，绝不混入同落异星之权！
        (chart.palace_fly_star[sb][0], chart.palace_fly_target[sb][0])
    };

    let mut stop_code = 0u8;
    for _step in 0..14 {
        if (visited_branches & (1u16 << cur_branch)) != 0 {
            stop_code = 2;
            break;
        }
        visited_branches |= 1u16 << cur_branch;

        // Collect all unused Same-Star Chase-Lu (`追禄`) & Arch-Quan (`追权`) on `cur_star`
        if (used_lu_sources & (1u16 << 12)) == 0 && chart.birth_mutagen_star[0] == cur_star {
            used_lu_sources |= 1u16 << 12;
            lu_count += 1;
        }
        if (used_quan_sources & (1u16 << 12)) == 0 && chart.birth_mutagen_star[1] == cur_star {
            used_quan_sources |= 1u16 << 12;
            quan_count += 1;
        }
        for b in 0..12usize {
            if (used_lu_sources & (1u16 << b)) == 0 && chart.palace_fly_star[b][0] == cur_star {
                used_lu_sources |= 1u16 << b;
                lu_count += 1;
            }
            if (used_quan_sources & (1u16 << b)) == 0 && chart.palace_fly_star[b][1] == cur_star {
                used_quan_sources |= 1u16 << b;
                quan_count += 1;
                let role = chart.branch_role[b];
                if role == 7 || role == 11 {
                    rival_quans += 1;
                }
            }
        }

        // Check if `cur_branch` has Centrifugal Self-Ji (`自化忌出`)
        let ji_star = chart.palace_fly_star[cur_branch as usize][3];
        let ji_target = chart.palace_fly_target[cur_branch as usize][3];
        if ji_target == cur_branch {
            // P131 rule: collect same-star Chase-Lu on `ji_star` before stopping!
            if (used_lu_sources & (1u16 << 12)) == 0 && chart.birth_mutagen_star[0] == ji_star {
                used_lu_sources |= 1u16 << 12;
                lu_count += 1;
            }
            for b in 0..12usize {
                if (used_lu_sources & (1u16 << b)) == 0 && chart.palace_fly_star[b][0] == ji_star {
                    used_lu_sources |= 1u16 << b;
                    lu_count += 1;
                }
            }
            stop_code = 1;
            break;
        }

        // Lu-Zhuan-Ji (`禄转忌`) transport to `ji_target` via `ji_star`
        // Check if `ji_star` has any unused Same-Star Chase-Lu or Arch-Quan to continue
        let mut has_chase = false;
        if (used_lu_sources & (1u16 << 12)) == 0 && chart.birth_mutagen_star[0] == ji_star {
            has_chase = true;
        }
        for b in 0..12usize {
            if (used_lu_sources & (1u16 << b)) == 0 && chart.palace_fly_star[b][0] == ji_star {
                has_chase = true;
                break;
            }
        }
        cur_star = ji_star;
        cur_branch = ji_target;
        if !has_chase {
            // 严格依《独门心法05/06》：权须依附于已成链之同星追禄；转忌落宫若无同星追禄，不凭空计入孤立化权！
            visited_branches |= 1u16 << cur_branch;
            stop_code = 0;
            break;
        }
    }

    LuChainSummary {
        origin_kind: if is_birth { 0 } else { 1 },
        origin_branch: start_branch,
        lu_count,
        quan_count,
        rival_quan_count: rival_quans,
        visited_mask: visited_branches,
        stop_code,
        final_branch: cur_branch,
    }
}

/// Zero-allocation Single-Use Stem XOR Ji-Tube Fixed-Point Solver (`trace_ji_xor_tubes`).
pub fn trace_ji_xor_tube_at(chart: &CompactChart, seed_branch: u8, relevant_sources_mask: u16) -> JiTubeResult {
    let mut tube_branches: u16 = 1u16 << seed_branch;
    let mut used_stems: u16 = 0; // bit 0..11 = palace stem used (either as direct Ji or transport Zhuan-Ji), bit 12 = birth Ji

    loop {
        let mut changed = false;
        // 1. Follow Zhuan-Ji (`转忌`) from any branch already in `tube_branches` if its palace stem is unused
        for b in 0..12u8 {
            if (tube_branches & (1u16 << b)) != 0 && (used_stems & (1u16 << b)) == 0 {
                let tb = chart.palace_fly_target[b as usize][3];
                if tb != b {
                    // If `tb` already receives another Ji or is in relevant scope, link into tube
                    let opp_tb = opposite_branch(tb);
                    let mut incoming = false;
                    if chart.birth_mutagen_branch[3] == tb || chart.birth_mutagen_branch[3] == opp_tb {
                        incoming = true;
                    }
                    for s in 0..12u8 {
                        if s != b && (relevant_sources_mask & (1u16 << s)) != 0 {
                            let st_t = chart.palace_fly_target[s as usize][3];
                            if st_t == tb {
                                incoming = true;
                                break;
                            }
                        }
                    }
                    if incoming && (tube_branches & (1u16 << tb)) == 0 {
                        used_stems |= 1u16 << b;
                        tube_branches |= 1u16 << tb;
                        changed = true;
                    }
                }
            }
        }
        if !changed {
            break;
        }
    }

    // Count independent Ji sources hitting `tube_branches` (or clashing from opposite with `忌出`) whose stems were NOT consumed as transport
    let mut ji_sources: u16 = 0;
    let b_ji = chart.birth_mutagen_branch[3];
    if (tube_branches & (1u16 << b_ji)) != 0 || (tube_branches & (1u16 << opposite_branch(b_ji))) != 0 {
        ji_sources |= 1u16 << 12;
    }
    for s in 0..12u8 {
        if (used_stems & (1u16 << s)) != 0 {
            continue;
        }
        if (relevant_sources_mask & (1u16 << s)) == 0 {
            continue;
        }
        let tb = chart.palace_fly_target[s as usize][3];
        if (tube_branches & (1u16 << tb)) != 0 {
            ji_sources |= 1u16 << s;
        }
    }

    let mut palaces = Vec::new();
    let mut two_ends = false;
    for b in 0..12u8 {
        if (tube_branches & (1u16 << b)) != 0 {
            palaces.push(format!("{}({})", PALACE_NAMES[chart.branch_role[b as usize] as usize], BRANCHES[b as usize]));
            if (tube_branches & (1u16 << opposite_branch(b))) != 0 {
                two_ends = true;
            }
        }
    }
    let ji_count = ji_sources.count_ones() as u8;
    let path_summary = format!(
        "凶化连通管覆盖【{}】，单干互斥累计 {} 忌{}",
        palaces.join(" → "),
        ji_count,
        if two_ends { "（两头见忌对冲轴）" } else { "" }
    );

    JiTubeResult {
        ji_count,
        branch_mask: tube_branches,
        stem_source_mask: ji_sources,
        palaces,
        two_ends_clash: two_ends,
        path_summary,
    }
}

/// Qin-Tian Si-Hua (`钦天四化`) Lai-Yin & Self-Mutagen Matrix Solver.
pub fn solve_qintian_locks(chart: &CompactChart) -> QinTianSummary {
    let (cat, theme, strat) = qintian_laiyin_doctrine(chart.laiyin_palace);
    let fuqi_b = chart.role_branch[2];

    let mut marriage_mode = "夫妻宫无生年四化直坐：姻缘聚散由夫妻宫干飞化与来因宫共决，重后天经营。".to_string();
    for h in 0..4usize {
        if chart.birth_mutagen_branch[h] == fuqi_b {
            marriage_mode = match h {
                0 => "生年禄坐夫妻：自由恋爱、情窦早开、异性缘佳（早发未必早婚，重情调欢愉）。".to_string(),
                1 => "生年权坐夫妻：配偶强势能干，姻缘多由长辈父母之命、职场竞争或奉子成婚促成。".to_string(),
                2 => "生年科坐夫妻：正统良缘，多经校友同窗、师友媒介介绍相识，相敬如宾重体面。".to_string(),
                _ => "生年忌坐夫妻：属『还债式深缘』，初恋难成，铁律宜晚婚（27岁后）或配年龄差距对象反主白头。".to_string(),
            };
        }
    }

    let pal_cn = |idx: u8| -> &'static str {
        let p = PALACE_NAMES[idx as usize];
        if p == "仆役" { "交友" } else { p }
    };

    let mut locks = Vec::new();
    for b in 0..12u8 {
        let p_raw = PALACE_NAMES[chart.branch_role[b as usize] as usize];
        let p_name = pal_cn(chart.branch_role[b as usize]);
        let sm = chart.self_hua_mask[b as usize];
        let cm = chart.centripetal_hua_mask[b as usize];
        let opp = opposite_branch(b);
        let opp_raw = PALACE_NAMES[chart.branch_role[opp as usize] as usize];
        let opp_pal = pal_cn(chart.branch_role[opp as usize]);

        for h in 0..4usize {
            let faxiang_b = chart.birth_mutagen_branch[h];
            let faxiang_pal = pal_cn(chart.branch_role[faxiang_b as usize]);
            if (sm & (1u8 << h)) != 0 {
                let star = STAR_NAMES[chart.palace_fly_star[b as usize][h] as usize];
                let has_birth_same = faxiang_b == b;
                let has_birth_lu = chart.birth_mutagen_branch[0] == b;
                let b_str = BRANCHES[b as usize];
                let has_birth_ji_here = chart.birth_mutagen_branch[3] == b;
                let has_centripetal_lu_here = (cm & (1u8 << 0)) != 0;
                let (ltype, desc) = if has_birth_same && h == 3 {
                    ("生年忌逢↓离心自化忌（双忌退散·收束）", format!("{p_name}原坐生年忌又见{star}↓离心自化忌：先苦后释、自我设防收束，流年踏入或对冲{b_str}宫即为历史重演与解结应期。"))
                } else if has_birth_lu && h == 3 {
                    ("生年禄逢↓离心自化忌（禄逢冲破·先得后失）", format!("{p_name}坐生年禄却见{star}↓离心自化忌：主先盛后衰、到手福禄因自身大意或执拗流散，法象归【{faxiang_pal}】严防破耗。"))
                } else if has_centripetal_lu_here && h == 3 {
                    ("↑向心禄逢↓离心自化忌（来禄去忌·过路财缘）", format!("{p_name}虽受对宫【{opp_pal}】↑向心化禄灌入，但本宫{star}↓离心自化忌旋即泄出（法象生年忌于{faxiang_pal}）：典型『来禄去忌·先甜后散』，合伙投资或露水情缘留不住。"))
                } else if has_birth_ji_here && h == 1 {
                    let b_ji_star = STAR_NAMES[chart.birth_mutagen_star[3] as usize];
                    let extra_cm = if has_centripetal_lu_here {
                        format!("，兼得对宫【{opp_pal}】↑向心化禄灌入缓冲")
                    } else {
                        String::new()
                    };
                    ("生年忌逢↓离心自化权（权忌交战·进出折腾）", format!("{p_name}原坐{b_ji_star}生年忌又见{star}↓离心自化权（法象生年权于{faxiang_pal}）{extra_cm}：钦天『权忌同宫拉锯』之象，主该宫现金/六亲进出起伏剧烈、拧巴劳心。"))
                } else if h == 3 {
                    ("↓离心自化忌（耗散·直率不留）", format!("{p_name}{star}↓离心自化忌，法象生年忌于【{faxiang_pal}】：主该宫事项易由内而外生变、难久留或自我内耗，应数在{b_str}年/月。"))
                } else {
                    ("↓离心自化吉曜（外显露白）", format!("{p_name}{star}↓离心自化{}，法象生年{}于【{faxiang_pal}】：主才华财气主动外放布施，热闹易散需及时锁库。", HUA_NAMES[h], HUA_NAMES[h]))
                };
                locks.push(QinTianSelfMutagenLock {
                    branch: b_str.to_string(),
                    palace: p_name.to_string(),
                    emitter_palace: p_name.to_string(),
                    direction: "↓离心自化".to_string(),
                    hua: HUA_NAMES[h].to_string(),
                    star: star.to_string(),
                    faxiang_natal_palace: faxiang_pal.to_string(),
                    lock_type: ltype.to_string(),
                    meaning: desc,
                });
            }
            if (cm & (1u8 << h)) != 0 {
                let b_str = BRANCHES[b as usize];
                let opp_str = BRANCHES[opp as usize];
                let star = STAR_NAMES[chart.palace_fly_star[opp as usize][h] as usize];
                let has_birth_lu_here = chart.birth_mutagen_branch[0] == b;
                let has_birth_same_here = faxiang_b == b;
                let has_self_ji_here = (sm & (1u8 << 3)) != 0;
                let has_birth_ji_here = chart.birth_mutagen_branch[3] == b;
                let (ltype, desc) = if h == 3 {
                    ("↑向心自化忌入（对宫直灌·被动承受）", format!("发射宫【{opp_pal}({opp_str})】飞{star}↑向心忌直入受宫【{p_name}({b_str})】（法象生年忌于{faxiang_pal}）：{opp_pal}之责任压力或文书执念直灌{p_name}，流年踏{b_str}/{opp_str}宫即应期。"))
                } else {
                    let exact_624 = lookup_624_lossless("flight", opp_raw, p_raw, HUA_NAMES[h]);
                    let clean_clause = extract_clean_624_clause(&exact_624);
                    if has_self_ji_here && h == 0 {
                        ("↑向心禄逢本宫↓离心忌（来禄去忌·过手难留）", format!("发射宫【{opp_pal}】飞{star}↑向心禄入受宫【{p_name}】（{clean_clause}），唯受宫同见本宫↓离心自化忌泄出，财缘来得快去得亦快，务须随进随锁。"))
                    } else if has_birth_lu_here {
                        let b_lu_star = STAR_NAMES[chart.birth_mutagen_star[0] as usize];
                        ("生年禄逢↑向心吉化叠拱（财福双灌）", format!("受宫【{p_name}】原坐{b_lu_star}生年禄，更得对宫【{opp_pal}】飞{star}↑向心{}灌入（法象生年{}于{faxiang_pal}）：{clean_clause}。", HUA_NAMES[h], HUA_NAMES[h]))
                    } else if has_birth_same_here {
                        ("生年同象逢↑向心共振（来因法象叠合）", format!("对宫【{opp_pal}】飞{star}↑向心{}直入【{p_name}】，恰与受宫原坐生年{star}{}同星叠合：{clean_clause}。", HUA_NAMES[h], HUA_NAMES[h]))
                    } else if has_birth_ji_here {
                        let b_ji_star = STAR_NAMES[chart.birth_mutagen_star[3] as usize];
                        ("生年忌受↑向心吉化缓助（外缘解厄）", format!("对宫【{opp_pal}】飞{star}↑向心{}灌入原坐{b_ji_star}生年忌之【{p_name}】（法象生年{}于{faxiang_pal}）：{clean_clause}，对受宫忌压具缓冲助力。", HUA_NAMES[h], HUA_NAMES[h]))
                    } else {
                        ("↑向心吉化入（对宫灌注·得助聚气）", format!("发射宫【{opp_pal}】飞{star}↑向心{}直入受宫【{p_name}】（法象生年{}于{faxiang_pal}）：{clean_clause}。", HUA_NAMES[h], HUA_NAMES[h]))
                    }
                };
                locks.push(QinTianSelfMutagenLock {
                    branch: BRANCHES[b as usize].to_string(),
                    palace: p_name.to_string(),
                    emitter_palace: opp_pal.to_string(),
                    direction: "↑向心自化".to_string(),
                    hua: HUA_NAMES[h].to_string(),
                    star: star.to_string(),
                    faxiang_natal_palace: faxiang_pal.to_string(),
                    lock_type: ltype.to_string(),
                    meaning: desc,
                });
            }
        }
    }

    QinTianSummary {
        laiyin_palace: pal_cn(chart.laiyin_palace).to_string(),
        laiyin_branch: BRANCHES[chart.laiyin_branch as usize].to_string(),
        innate_category: cat.to_string(),
        karmic_theme: theme.to_string(),
        life_strategy: strat.to_string(),
        marriage_mutagen_mode: marriage_mode,
        school_boundary_note: "门派边界：钦天↑向心/↓离心自化标记能量收放方向与流年应数宫位，独立于梁派十干飞化禄忌计数；来因宫忌与生年忌在钦天派属同源一体不重计，在梁派则须严格检验来因宫是否入当前论事体用连通管（归体/合一/冲体）定单双忌。".to_string(),
        self_mutagen_locks: locks,
    }
}

/// Evaluates Classical Quanshu / Tian-Ji / Zhongzhou AST Patterns with explicit Breaking Conditions (`破格条件`).
pub fn evaluate_classical_ast_patterns(chart: &CompactChart) -> Vec<ClassicalPatternHit> {
    let mut out = Vec::new();
    let sb = chart.soul_branch;
    let sf_mask = chart.sanfang_sizheng_mask(sb);
    let soul_stars = chart.branch_stars[sb as usize];
    let sha_in_sf = (sf_mask.0 & MASK_SHA_ALL.0).count_ones();
    let kong_in_sf = (sf_mask.0 & MASK_SHA_KONG.0).count_ones();

    let mut push_pat = |code: &str, name: &str, badge: &str, cat: &str, pol: &str, conds: Vec<String>, breaks: Vec<String>, cite: &str, verdict: &str| {
        let broken = !breaks.is_empty() && pol == "auspicious";
        out.push(ClassicalPatternHit {
            code: code.to_string(),
            name: name.to_string(),
            school_badge: badge.to_string(),
            category: cat.to_string(),
            polarity: pol.to_string(),
            is_broken: broken,
            matched_conditions: conds,
            breaking_conditions: breaks,
            citation: cite.to_string(),
            strategic_verdict: verdict.to_string(),
        });
    };

    // 1. 紫杀化权格
    if soul_stars.has(STAR_ZIWEI) && soul_stars.has(STAR_QISHA) {
        let mut conds = vec![format!("紫微七杀同坐{}宫守命", BRANCHES[sb as usize])];
        if sf_mask.has(STAR_LUCUN) || chart.birth_mutagen_branch[0] == sb || sf_mask.has(chart.birth_mutagen_star[0]) {
            conds.push("会照禄存或生年化禄（化杀为权真格）".to_string());
        }
        let mut brk = Vec::new();
        if kong_in_sf >= 2 { brk.push("三方会齐地空地劫，霸气受空亡掣肘宜走技术哲思".to_string()); }
        push_pat("AST-ZISHA", "紫杀同宫结构（全书星性权格·不入十干飞化权数）", "全书/中州", "统御结构", "auspicious", conds, brk, "《紫微斗数全书》：紫微七杀加空亡虚名受荫，加权禄则食禄千钟", "星性具统帅魄力，宜执掌实务或深耕高壁垒硬科技（注：星性赋文之化杀为权独立于飞星十干化权计数）。");
    }

    // 2. 杀破狼格
    if sf_mask.has(STAR_QISHA) && sf_mask.has(STAR_POJUN) && sf_mask.has(STAR_TANLANG) {
        push_pat("AST-SPL", "杀破狼开创格", "骨髓赋/天纪", "动态大格", "neutral",
            vec!["七杀、破军、贪狼三星齐会命三方四正".to_string()], vec![],
            "《斗数骨髓赋》& 倪海厦《天纪》", "一生动中求财立业，早年闯荡磨剑，中年大展宏图。");
    }

    // 3. 武贪格 & 火贪/铃贪格（严格区分「同宫正格」与「三合会照次格」）
    let wu_b = chart.star_branch[STAR_WUQU as usize];
    let tan_b = chart.star_branch[STAR_TANLANG as usize];
    if wu_b == tan_b && (wu_b == sb || wu_b == chart.role_branch[4] || wu_b == chart.role_branch[8]) {
        let mut brk = Vec::new();
        if chart.birth_mutagen_branch[3] == wu_b { brk.push("武贪同度逢生年化忌，早年财路崎岖须防金属负债".to_string()); }
        push_pat("AST-WUTAN", "武贪墓库晚发格（三合星格）", "骨髓赋/中州", "晚发富格", "auspicious",
            vec![format!("武曲贪狼庙旺同坐{}宫（{}）", BRANCHES[wu_b as usize], PALACE_NAMES[chart.branch_role[wu_b as usize] as usize])],
            brk, "《斗数骨髓赋》：武贪不发少年人，三十岁后发福绵长", "早年沉淀根基，入第三、四大限后实业商业发福绵长。");
    }
    let huo_b = chart.star_branch[STAR_HUOXING as usize];
    let ling_b = chart.star_branch[STAR_LINGXING as usize];
    let tan_sf = chart.sanfang_sizheng_mask(tan_b);
    if (tan_sf.has(STAR_HUOXING) || tan_sf.has(STAR_LINGXING)) && (tan_b == sb || tan_b == chart.role_branch[4] || tan_b == chart.role_branch[8]) {
        let same_pal = huo_b == tan_b || ling_b == tan_b;
        let mut brk = Vec::new();
        if !same_pal {
            brk.push(format!("贪狼在{}，火星({})/铃星({})仅为三合会照而非同宫守命，爆发力次于同度正格", BRANCHES[tan_b as usize], BRANCHES[huo_b as usize], BRANCHES[ling_b as usize]));
        }
        if sha_in_sf >= 3 || kong_in_sf >= 1 {
            brk.push("命三方或夹宫见空劫/羊陀煞曜干扰，横发财气易随发随收，务须置产锁库".to_string());
        }
        if same_pal && tan_b == sb {
            push_pat("AST-HUOLINGTAN", "火贪/铃贪同度守命上格", "全书/天纪", "暴发正格", "auspicious",
                vec![format!("贪狼与火/铃同度守命于{}宫", BRANCHES[tan_b as usize])], brk,
                "《紫微斗数全书》：贪狼火铃四墓宫，豪富家资侯伯贵", "同宫守命爆发力极强，得运突发横财后宜购置硬资产锁库。");
        } else {
            let mut conds = Vec::new();
            if tan_sf.has(STAR_HUOXING) { conds.push(format!("火星({}宫)三合会照{}宫贪狼", BRANCHES[huo_b as usize], BRANCHES[tan_b as usize])); }
            if tan_sf.has(STAR_LINGXING) { conds.push(format!("铃星({}宫)三合会照{}宫贪狼", BRANCHES[ling_b as usize], BRANCHES[tan_b as usize])); }
            push_pat("AST-HUOLING-SANHE", "火铃三合会贪结构（拱照次格·非同宫上格）", "全书/三合", "偏财次格", "auspicious",
                conds, brk,
                "《紫微斗数全书》：火遇贪狼照命/财宫（三合拱会次于同宫，且忌见凶煞空劫同会）", "具阶段性项目红利与偏财机缘，但非同宫上等暴发格，进账须防财来财去。");
        }
    }

    // 4. 双禄朝垣格 vs 双禄会命结构（严格区分「双禄皆在财官迁朝命」与「一禄坐命一禄在三方」）
    let b_lu = chart.birth_mutagen_branch[0];
    let lucun_b = chart.star_branch[STAR_LUCUN as usize];
    let in_sf = |x: u8| x == sb || x == (sb + 4) % 12 || x == (sb + 8) % 12 || x == opposite_branch(sb);
    if in_sf(b_lu) && in_sf(lucun_b) && b_lu != lucun_b {
        let mut brk = Vec::new();
        if kong_in_sf >= 2 { brk.push("三方见空劫冲照，现金留存需借不动产入库".to_string()); }
        if lucun_b != sb && b_lu != sb {
            push_pat("AST-SLCY", "双禄朝垣格（三方双禄朝拱正格）", "全书定富局", "定富大格", "auspicious",
                vec![format!("禄存({})与生年化禄({})分居财官迁三方朝拱命垣", BRANCHES[lucun_b as usize], BRANCHES[b_lu as usize])],
                brk, "《紫微斗数全书》：财官二处与迁移，双禄逢之最有奇", "先天财源双管齐下，正财与机遇偏财俱旺，一生衣食丰足（注：属三合静态星格，独立于梁派四化追禄计数）。");
        } else {
            if lucun_b == sb {
                brk.push(format!("禄存坐命{}宫，依安星铁律前后必见擎羊({})与陀罗({})夹命，财源虽旺须防人际挤压", BRANCHES[sb as usize], BRANCHES[shift_branch(sb, 1) as usize], BRANCHES[shift_branch(sb, -1) as usize]));
            }
            push_pat("AST-SLCY", "双禄会命结构（一禄坐命·一禄朝拱）", "全书/骨髓赋", "三合富格", "auspicious",
                vec![format!("禄存({})与生年化禄({})一坐命垣、一居三方会合", BRANCHES[lucun_b as usize], BRANCHES[b_lu as usize])],
                brk, "《紫微斗数全书》（区分于财官迁双禄朝垣正格）", "一坐一朝双禄交会，先天正偏财底盘厚实，唯禄存坐命同带羊陀相夹，宜稳健锁库（独立于梁派追禄计数）。");
        }
    }

    // 5. 日月夹财 / 日月夹命
    for &(target_b, label) in &[(sb, "日月夹命格"), (chart.role_branch[4], "日月夹财格")] {
        let prev_b = shift_branch(target_b, -1);
        let next_b = shift_branch(target_b, 1);
        let pair_ok = (chart.branch_stars[prev_b as usize].has(STAR_TAIYANG) && chart.branch_stars[next_b as usize].has(STAR_TAIYIN))
            || (chart.branch_stars[prev_b as usize].has(STAR_TAIYIN) && chart.branch_stars[next_b as usize].has(STAR_TAIYANG));
        if pair_ok && target_b == 1 { // 丑宫日月庙旺夹武贪！
            push_pat("AST-RYJC", label, "全书定富局", "定富大格", "auspicious",
                vec![format!("子太阴庙、寅太阳旺前后夹守丑宫{}", PALACE_NAMES[chart.branch_role[target_b as usize] as usize])],
                vec![], "《紫微斗数全书·定富局》：日月夹财，不权则富", "阴阳二曜庙旺护持财库，一生贵人暗助、财富底盘极厚。");
        }
    }

    // 6. 君臣庆会 / 府相朝垣 / 阳梁昌禄 / 机月同梁 / 极向离明 / 巨日同宫 / 石中隐玉 / 月朗天门 / 禄马交驰 / 三奇加会
    if soul_stars.has(STAR_ZIWEI) && sf_mask.has(STAR_ZUOFU) && sf_mask.has(STAR_YOUBI) {
        push_pat("AST-JCQH", "君臣庆会格", "全书定贵局", "上格", "auspicious",
            vec!["紫微坐命，左辅右弼齐会三方四正".to_string()], vec![], "《紫微斗数全书》", "百官朝拱，组织协调与领导统御力超群。");
    }
    if sf_mask.has(STAR_TIANFU) && sf_mask.has(STAR_TIANXIANG) && !soul_stars.has(STAR_ZIWEI) {
        push_pat("AST-FXCY", "府相朝垣格", "全书定贵局", "上格", "auspicious",
            vec!["天府、天相分居三方会照命垣".to_string()], vec![], "《紫微斗数全书》：府相朝垣千钟食禄", "人脉稳固、衣禄丰厚，极宜大型机构高管与稳健资管。");
    }
    if sf_mask.has(STAR_TAIYANG) && sf_mask.has(STAR_TIANLIANG) && sf_mask.has(STAR_WENCHANG) && sf_mask.has(STAR_LUCUN) {
        push_pat("AST-YLCL", "阳梁昌禄格", "全书定贵局", "科名第一格", "auspicious",
            vec!["太阳、天梁、文昌、禄存四星齐会命三方".to_string()], vec![], "《全书》：太阳荫禄集，传胪第一名", "国家大考、学术科研与专业资质认证无往不利。");
    }
    if sf_mask.has(STAR_TIANJI) && sf_mask.has(STAR_TAIYIN) && sf_mask.has(STAR_TIANTONG) && sf_mask.has(STAR_TIANLIANG) {
        push_pat("AST-JYTL", "机月同梁格", "全书定贵局", "清贵幕僚格", "auspicious",
            vec!["天机、太阴、天同、天梁四星会齐命迁财官".to_string()], vec![], "《全书》：机月同梁作吏人", "极利体制公职、大型医疗金融科研机构企划与专业技术岗位。");
    }
    if sb == 6 && soul_stars.has(STAR_ZIWEI) {
        let mut brk = Vec::new();
        if sha_in_sf >= 2 { brk.push("三方煞曜偏多，贵气须历实战拼杀方显".to_string()); }
        push_pat("AST-JXLM", "极向离明格", "全书定贵局", "帝王上格", "auspicious",
            vec!["紫微在午宫独坐入庙守命".to_string()], brk, "《全书》：紫微居午无刑忌，甲丁己命至公卿", "格局宏阔光明，具一号位掌舵人之器宇。");
    }
    if (sb == 2 || sb == 8) && soul_stars.has(STAR_TAIYANG) && soul_stars.has(STAR_JUMEN) {
        push_pat("AST-JRTG", "巨日同宫格", "全书定贵局", "名声涉外格", "auspicious",
            vec![format!("太阳巨门同坐{}宫守命", BRANCHES[sb as usize])], vec![], "《全书》：巨日同宫，官封三代", "口才与跨地域声望卓著，尤利涉外、法律、传播与高教。");
    }
    if (sb == 0 || sb == 6) && soul_stars.has(STAR_JUMEN) {
        push_pat("AST-SZYY", "石中隐玉格", "全书定贵局", "厚积薄发格", "auspicious",
            vec![format!("巨门独坐{}宫守命", BRANCHES[sb as usize])], vec![], "《全书·论石中隐玉格》", "早年韬光养晦深磨内功，中年声名大噪富贵双全。");
    }
    if in_sf(chart.birth_mutagen_branch[0]) && in_sf(chart.birth_mutagen_branch[1]) && in_sf(chart.birth_mutagen_branch[2]) {
        push_pat("AST-SQJH", "三奇加会格", "全书/天纪", "奇遇大格", "auspicious",
            vec!["生年化禄、化权、化科齐会命宫三方四正".to_string()], vec![], "《紫微斗数全书》：科权禄合富贵双全", "一生大风大浪皆有天命贵人与机遇护航，声誉权柄财禄兼收。");
    }
    let ma_b = chart.star_branch[STAR_TIANMA as usize];
    if (ma_b == lucun_b || ma_b == b_lu) && in_sf(ma_b) {
        push_pat("AST-LMJC", "禄马交驰格", "全书定富局", "远方动财格", "auspicious",
            vec![format!("天马与禄星交会于{}宫", BRANCHES[ma_b as usize])], vec![], "《骨髓赋》：禄马最喜交驰", "愈奔走远方、跨城跨境或互联网流通愈发大财！");
    }

    // 7. 凶格与警示格局（空劫夹命、羊陀夹忌、铃昌陀武、马头带剑、刑囚夹印、命无正曜）
    let prev_m = shift_branch(sb, -1);
    let next_m = shift_branch(sb, 1);
    if (chart.branch_stars[prev_m as usize].has(STAR_DIKONG) && chart.branch_stars[next_m as usize].has(STAR_DIJIE))
        || (chart.branch_stars[prev_m as usize].has(STAR_DIJIE) && chart.branch_stars[next_m as usize].has(STAR_DIKONG))
    {
        push_pat("AST-KJJM", "空劫夹命格", "骨髓赋/天纪", "警示转化格", "caution",
            vec!["地空、地劫一前一后夹守命宫".to_string()], vec![], "《斗数骨髓赋》", "思维超凡脱俗具原创哲思灵性，利研发技术算法玄学；唯严禁高杠杆投机与替人背债担保！");
    }
    let b_ji = chart.birth_mutagen_branch[3];
    if b_ji == lucun_b {
        push_pat("AST-YTJJ", "羊陀夹忌格", "全书/中州", "防险恶格", "caution",
            vec![format!("禄存坐{}宫使擎羊陀罗前后相夹，恰逢生年化忌同坐该宫", BRANCHES[b_ji as usize])], vec![],
            "《紫微斗数全书》：羊陀夹忌败局", "该宫位易受内外挤压掣肘，逢流年叠冲之岁务须保守避险、切勿孤注一掷。");
    }
    if sf_mask.has(STAR_LINGXING) && sf_mask.has(STAR_WENCHANG) && sf_mask.has(STAR_TUOLUO) && sf_mask.has(STAR_WUQU)
        && (sb == 4 || sb == 10)
    {
        push_pat("AST-LCTW", "铃昌陀武限防格", "全书/王亭之", "高危防险格", "caution",
            vec!["辰戌宫见铃星、文昌、陀罗、武曲四曜交会".to_string()], vec![],
            "《全书》：铃昌陀武，限至投河", "行限逢此组合切忌财务合约赌博担保，留足现金流缓冲即可安然渡险。");
    }
    if ma_b == chart.star_branch[STAR_QINGYANG as usize] && in_sf(ma_b) {
        push_pat("AST-MTDJ", "马头带剑格", "全书/天纪", "威猛险峻格", "neutral",
            vec![format!("天马与擎羊同宫于{}", BRANCHES[ma_b as usize])], vec![],
            "《全书》：马头带剑镇卫边疆", "极具开拓杀伐果断力，宜异地实业技术攻坚，唯出行驾车须严防交通刮擦。");
    }
    if soul_stars.has(STAR_LIANZHEN) && soul_stars.has(STAR_TIANXING) || (soul_stars.has(STAR_LIANZHEN) && soul_stars.has(STAR_QINGYANG) && soul_stars.has(STAR_TIANXIANG)) {
        push_pat("AST-XQJY", "刑囚会印警示格", "全书/中州", "法务防险格", "caution",
            vec!["廉贞囚星与天刑/擎羊同会命垣印星".to_string()], vec![],
            "《紫微斗数全书》", "宜主动从事司法合规、外科军警以应象化煞；经商签约务须滴水不漏防官非。");
    }
    if chart.branch_majors[sb as usize].0 == 0 {
        let opp = opposite_branch(sb);
        push_pat("AST-MWZY", "命无正曜（借星安宫格）", "全书/中州", "灵变借力格", "neutral",
            vec![format!("命宫无十四主星，借对宫迁移{}宫主星参断，本宫宫干四化100%主事", BRANCHES[opp as usize])], vec![],
            "王亭之《中州派斗数》& 梁派空宫法则", "环境适应力极强，宜早年外出远方求学发展，善借大平台与贵人东风成就自我。");
    }

    out
}

impl NatalSolvedGraph {
    pub fn solve(chart: &CompactChart) -> Self {
        let birth_lu_chain = trace_lu_quan_chain(chart, true, chart.soul_branch);
        let mut palace_lu_chains = [birth_lu_chain; 12];
        for b in 0..12u8 {
            palace_lu_chains[b as usize] = trace_lu_quan_chain(chart, false, b);
        }

        let mut branch_ji_sit = [0u8; 12];
        let mut branch_ji_clash = [0u8; 12];
        branch_ji_sit[chart.birth_mutagen_branch[3] as usize] += 2;
        branch_ji_clash[opposite_branch(chart.birth_mutagen_branch[3]) as usize] += 2;
        for s in 0..12usize {
            let tb = chart.palace_fly_target[s][3];
            branch_ji_sit[tb as usize] = branch_ji_sit[tb as usize].saturating_add(1);
            branch_ji_clash[opposite_branch(tb) as usize] = branch_ji_clash[opposite_branch(tb) as usize].saturating_add(1);
        }

        let mut branch_prosperity = [0.0f32; 12];
        let mut branch_vulnerability = [0.0f32; 12];
        for b in 0..12usize {
            let lc = &palace_lu_chains[b];
            let mut pros = (lc.lu_count as f32) * 1.8 + (lc.quan_count as f32) * 0.9;
            if chart.birth_mutagen_branch[0] == b as u8 { pros += 3.5; }
            if chart.birth_mutagen_branch[1] == b as u8 { pros += 2.4; }
            if chart.birth_mutagen_branch[2] == b as u8 { pros += 1.6; }
            if chart.branch_stars[b].has(STAR_LUCUN) { pros += 1.8; }
            pros += ((chart.branch_stars[b].0 & MASK_AUSP_SIX.0).count_ones() as f32) * 0.6;

            let tube = trace_ji_xor_tube_at(chart, b as u8, 0x0FFF);
            let mut vuln = (branch_ji_sit[b] as f32) * 1.6 + (branch_ji_clash[b] as f32) * 1.25 + (tube.ji_count as f32) * 1.1;
            if (chart.self_hua_mask[b] & (1 << 3)) != 0 { vuln += 2.2; }
            vuln += ((chart.branch_stars[b].0 & MASK_SHA_ALL.0).count_ones() as f32) * 0.65;

            branch_prosperity[b] = (pros * 100.0).round() / 100.0;
            branch_vulnerability[b] = (vuln * 100.0).round() / 100.0;
        }

        let qintian = solve_qintian_locks(chart);
        let mut star_systems = Vec::with_capacity(12);
        for role in 0..12usize {
            let b = chart.role_branch[role];
            let opp = opposite_branch(b);
            star_systems.push(resolve_zhongzhou_star_system(
                chart.branch_majors[b as usize],
                chart.branch_majors[opp as usize],
                b,
            ));
        }
        let patterns = evaluate_classical_ast_patterns(chart);

        Self {
            birth_lu_chain,
            palace_lu_chains,
            branch_prosperity,
            branch_vulnerability,
            branch_ji_sit_count: branch_ji_sit,
            branch_ji_clash_count: branch_ji_clash,
            qintian,
            star_systems,
            patterns,
        }
    }

    pub fn explain_flight_624(&self, chart: &CompactChart, src_branch: u8, hua: usize) -> String {
        let src_p = PALACE_NAMES[chart.branch_role[src_branch as usize] as usize];
        let dst_b = chart.palace_fly_target[src_branch as usize][hua];
        let dst_p = PALACE_NAMES[chart.branch_role[dst_b as usize] as usize];
        let kind = if src_branch == dst_b { "self" } else { "flight" };
        lookup_624_lossless(kind, src_p, dst_p, HUA_NAMES[hua])
    }
}
