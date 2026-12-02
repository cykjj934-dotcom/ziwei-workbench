//! Publication-Grade Master Book Exporter (`master_book.rs`):
//! Generates the complete categorized + chronological 《一生全传终极命书》 in both Markdown and standalone printable HTML.

use crate::FullLifeArchivePayload;

fn esc_html(s: &str) -> String {
    s.replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
        .replace('"', "&quot;")
}

pub fn render_master_book_markdown(archive: &FullLifeArchivePayload, natal_18_md: &str) -> String {
    let mut out = String::with_capacity(96_000);
    out.push_str("# 紫微飞星 · 一生全传终极因果命书（Rust 多核原生引擎精算版）\n\n");
    out.push_str(&format!(
        "- **推演规模**：`85年 · {}个流月 · {}个流日 · {}个流时`（零大模型幻觉 · 耗时 `{:.2} ms`）\n",
        archive.total_months, archive.total_days, archive.total_hours, archive.elapsed_ms
    ));
    out.push_str(&format!(
        "- **先天主轴**：{}年 · {}命 · 命坐{} · {} · 来因宫【{}({}) · {}】\n\n",
        archive.year_ganzhi,
        archive.gender,
        archive.soul_branch,
        archive.ju_name,
        archive.qintian.laiyin_palace,
        archive.qintian.laiyin_branch,
        archive.qintian.innate_category
    ));

    // Part I: Multi-School Core Synthesis
    out.push_str("---\n\n## 第一卷 · 多流派定数总纲（钦天来因自化 · 中州六十星系 · 四十五大格局破格检视）\n\n");
    out.push_str(&format!("- **来因因果总纲**：{} {}\n", archive.qintian.karmic_theme, archive.qintian.life_strategy));
    out.push_str(&format!("- **婚姻四化定态**：{}\n", archive.qintian.marriage_mutagen_mode));
    if !archive.qintian.school_boundary_note.is_empty() {
        out.push_str(&format!("- **{}**\n", archive.qintian.school_boundary_note));
    }
    if !archive.qintian.self_mutagen_locks.is_empty() {
        out.push_str("\n### 钦天离心↓ / 向心↑自化得失定数锁\n");
        for lk in &archive.qintian.self_mutagen_locks {
            out.push_str(&format!("- **【{} · {}】**（{}）：{}\n", lk.palace, lk.direction, lk.lock_type, lk.meaning));
        }
    }
    if !archive.classical_patterns.is_empty() {
        out.push_str("\n### 经典星格与破格检视（全书 / 骨髓赋 / 天纪 / 中州）\n");
        for p in &archive.classical_patterns {
            let brk_txt = if p.breaking_conditions.is_empty() {
                "成格纯粹无破".to_string()
            } else {
                format!("破格提示：{}", p.breaking_conditions.join("；"))
            };
            out.push_str(&format!(
                "- **【{} · {}】**（{} · {}）：{} —— {}\n",
                p.school_badge, p.name, p.citation, brk_txt, p.matched_conditions.join("，"), p.strategic_verdict
            ));
        }
    }

    // Part II: Six Master Categories Causal Scripts
    out.push_str("\n---\n\n## 第二卷 · 一生六大分类深度因果剧本（起因 → 逐月经过 → 终局应期流日流时）\n\n");
    for cat in &archive.category_scripts {
        out.push_str(&format!("### {}\n\n", cat.category_title));
        out.push_str(&format!("> **先天底盘**：{}\n\n", cat.innate_overview));
        for arc in &cat.arcs {
            out.push_str(&format!("#### {} `{}`（{} · {}）\n", arc.title, arc.tier, arc.time_span, arc.arc_id));
            out.push_str(&format!(
                "- **① 起因（缘起与伏笔 · {}）**：{}\n",
                arc.origin.year_month, arc.origin.narrative
            ));
            out.push_str("- **② 经过与转折（逐月演化轨迹）**：\n");
            for st in &arc.progression {
                out.push_str(&format!(
                    "  - `{}`（{} · {} · `{}`）：{}\n",
                    st.month_label, st.solar_range, st.monthly_branch, st.flight_formula, st.narrative
                ));
            }
            out.push_str(&format!(
                "- **③ 结果与应期落槌（{} · 农历{} · {} · {}）**：{}\n",
                arc.outcome.climax_solar_date,
                arc.outcome.climax_lunar_date,
                arc.outcome.climax_ganzhi_officer,
                arc.outcome.climax_shichen,
                arc.outcome.final_verdict
            ));
            out.push_str(&format!(
                "- **行动清单**：{}\n",
                arc.outcome.action_checklist.join("；")
            ));
            let pf = &arc.nine_step_proof;
            out.push_str(&format!(
                "- **九步硬核证据链**：①主题：{} → ②{} → ③{} → ④{} → ⑤{} → ⑥{} → ⑦{} → ⑧{} → ⑨定论。\n\n",
                pf.step1_topic, pf.step2_ti_yong_palaces, pf.step3_stars, pf.step4_mutagen_sources,
                pf.step5_chain_path, pf.step6_termination, pf.step7_ausp_inausp_mix, pf.step8_temporal_resonance
            ));
        }
    }

    // Part III: 85-Year Chronicle & 8 Major Life Decisions Matrix
    out.push_str("---\n\n## 第三卷 · 八十五年人生K线编年史与八大断大事全周期裁决表\n\n");
    out.push_str("| 公历年 | 干支 | 虚岁 | 大限/流命 | 总运 | 财运 | 事业 | 感情 | 疾厄 | 创业/升迁/买房/成婚 | 年度里程碑标记 |\n");
    out.push_str("| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |\n");
    for y in &archive.years {
        out.push_str(&format!(
            "| {} | {} | {}岁 | {}/{}({}) | {:+} | {:+} | {:+} | {:+} | {:+} | `{}/{}/{}/{}` | {} |\n",
            y.year, y.ganzhi, y.age, y.decadal_branch, y.annual_branch, y.overlaps_natal_palace,
            y.scores[0], y.scores[1], y.scores[2], y.scores[3], y.scores[4],
            y.major_decision_grades[0], y.major_decision_grades[1], y.major_decision_grades[2], y.major_decision_grades[3],
            if y.milestone_flags.is_empty() { "—".to_string() } else { y.milestone_flags.join("、") }
        ));
    }

    // Part IV: Lifelong Singularity Ledger
    out.push_str("\n---\n\n## 第四卷 · 一生重大奇点应期日历（大吉成事日 & 高危黑天鹅防险日）\n\n");
    for s in archive.singularities.iter().take(80) {
        out.push_str(&format!(
            "- **{}（农历{} · {}岁 · {} · {}）**：{} ｜ 黄金吉时：`{}` ｜ 避忌时辰：`{}`\n",
            s.date, s.lunar, s.age, s.day_ganzhi, s.jianchu_officer, s.headline, s.best_shichen, s.caution_shichen
        ));
    }

    // Part V: Lossless 18 Natal Modules
    if !natal_18_md.is_empty() {
        out.push_str("\n---\n\n## 第五卷 · 梁派飞星本命十八模块全书原典详批（100% 无损全文）\n\n");
        out.push_str(natal_18_md);
    }

    out
}

pub fn render_master_book_html(archive: &FullLifeArchivePayload, natal_18_md: &str) -> String {
    let md = render_master_book_markdown(archive, natal_18_md);
    format!(
        "<!doctype html><html lang=\"zh-Hans\"><head><meta charset=\"utf-8\">\
         <title>紫微飞星 · 一生全传终极因果命书</title>\
         <style>\
         body{{font-family:'PingFang SC','Songti SC',serif;max-width:1040px;margin:28px auto;padding:0 24px;background:#fcf9f2;color:#26211c;line-height:1.75;}}\
         h1{{color:#8b1e1e;border-bottom:2px solid #8b1e1e;padding-bottom:10px;}}\
         pre{{white-space:pre-wrap;word-wrap:break-word;font-family:inherit;font-size:14.5px;background:#fffdf8;padding:24px;border:1px solid #d6cbb8;border-radius:8px;}}\
         @media print{{body{{background:#fff;margin:0;}} pre{{border:none;padding:0;}}}}\
         </style></head><body>\
         <h1>紫微飞星 · 一生全传终极因果命书（可打印典藏版）</h1>\
         <pre>{}</pre></body></html>",
        esc_html(&md)
    )
}
