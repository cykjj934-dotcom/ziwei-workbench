"""针对 2008-12-05 未时男盘七项深度审计与全局举一反三自查的不变量回归测试。"""
from __future__ import annotations

import re

from ziwei_e.liang.service import ZiweiExpertService
from ziwei_e.rust_bridge import ZiweiRustEngine


TRAD_RE = re.compile(
    r"[盤衝鬥貴雙親車禍業財產祿權醫藥腦經書學國際電氣機體陰陽宮門關線歲實證驗應會對變轉專論飛雜記處條項臟鬱內無貞與齒結斷腸統險災菸惡習單節質動點過進遠開間長東風萬見觀數連沖傷損敗興發達愛戀離異獨療膽慮執賭訟債貸購買賣裝廠職領導總監協議簽優強順靜虛貨櫃倉販誌類]"
)


def test_2008_seven_audit_points_and_systemic_invariants(tmp_path):
    svc = ZiweiExpertService(tmp_path / "audit_check.sqlite3")
    rust_eng = ZiweiRustEngine()

    req = {
        "name": "审计核验",
        "gender": "男",
        "calendar_mode": "solar",
        "year": 2008,
        "month": 12,
        "day": 5,
        "hour": 14,
        "minute": 0,
    }
    bundle = svc.compute_bundle(req, reference_datetime="2026-12-02T14:00:00")
    snap_2037 = svc.compute_bundle(req, reference_datetime="2037-05-26T02:00:00")["temporal"]
    rust = rust_eng.compile_full_life(req)
    day_2037 = rust_eng.query_day(req, "2037-05-26")
    mb = rust_eng.export_master_book(req, natal_18_md=bundle["report"]["markdown"], fmt="markdown", db_path="")

    assert snap_2037["positions"]["decadal"]["soul_branch"] == "未"
    assert snap_2037["positions"]["annual"]["soul_branch"] == "巳"
    assert snap_2037["positions"]["monthly"]["soul_branch"] == "巳"
    assert snap_2037["positions"]["daily"]["soul_branch"] == "巳"
    assert snap_2037["positions"]["hourly"]["soul_branch"] == "午"

    inf = bundle["inference"]

    # 1. 健康「二忌为病」：必须透明给出体用有效2忌（疾厄甲太阳忌→子女 + 命宫丁巨门忌→子女）及剔除说明，且严禁虚高判为四禄上格
    hlth = inf["topics"]["health"]
    assert hlth["inauspicious"]["max_ji_count"] == 2
    assert hlth["auspicious"]["strict_ti_yong_max_lu"] == 2
    assert "四禄昌盛成格" not in hlth["pattern_grade"]
    assert "疾厄(甲太阳忌→子女)" in hlth["inauspicious"]["valid_ji_detail"]
    assert "命宫(丁巨门忌→子女)" in hlth["inauspicious"]["valid_ji_detail"]
    assert "夫妻(乙太阴忌→疾厄：非本主题用宫不计)" in hlth["inauspicious"]["rejected_ji_detail"]

    # 2. 大限岁数与梁派少小限寄夫妻宫：30岁(2037)在己未福德大限(25-34)，第1大限(5-14)实寄乙卯夫妻宫
    d1 = rust["decades"][0]
    d3 = rust["decades"][2]
    d4 = rust["decades"][3]
    assert d1["start_age"] == 5 and d1["end_age"] == 14 and "夫妻" in d1["overlaps_natal_palace"]
    assert d3["start_age"] == 25 and d3["end_age"] == 34 and d3["stem_branch"] == "己未" and d3["overlaps_natal_palace"] == "福德"
    assert d4["start_age"] == 35 and d4["end_age"] == 44 and d4["stem_branch"] == "庚申" and d4["overlaps_natal_palace"] == "田宅"

    # 3. 格局边界：火铃三合会贪（兼含火星与铃星，判为次格而非同宫守命上格）、双禄会命结构（一坐命一朝拱而非财官迁双禄朝垣）、紫杀不污染权数
    rs_pats = {p["code"]: p for p in rust["classical_patterns"]}
    assert "AST-HUOLING-SANHE" in rs_pats
    assert rs_pats["AST-HUOLING-SANHE"]["is_broken"] is True
    assert any("火星" in c for c in rs_pats["AST-HUOLING-SANHE"]["matched_conditions"])
    assert any("铃星" in c for c in rs_pats["AST-HUOLING-SANHE"]["matched_conditions"])
    assert "双禄会命结构" in rs_pats["AST-SLCY"]["name"]

    # 4. 生年禄链 vs 事业核心体用禄数 & 命宫禄链 2禄3权 完整路径
    assert inf["lu_chains"]["birth"]["lu_count"] == 4 and inf["lu_chains"]["birth"]["quan_count"] == 4
    assert inf["lu_chains"]["palace:命宫"]["lu_count"] == 2 and inf["lu_chains"]["palace:命宫"]["quan_count"] == 3
    assert "第1站【疾厄(甲子)·太阴】" in inf["lu_chains"]["palace:命宫"]["human_path"]
    assert "第2站【子女(甲寅)·太阳】" in inf["lu_chains"]["palace:命宫"]["human_path"]
    car = inf["topics"]["career"]
    assert car["auspicious"]["strict_ti_yong_max_lu"] == 2 and car["auspicious"]["max_lu_chain"] == 4
    assert "四禄昌盛成格" not in car["pattern_grade"]

    # 5. 钦天自化组合象（兄弟权忌交战、子女来禄去忌、财帛生年禄逢向心权禄）与财富体用忌边界
    locks = rust["qintian"]["self_mutagen_locks"]
    assert len(locks) == 9
    assert any(lk["palace"] == "兄弟" and "权忌交战" in lk["lock_type"] for lk in locks)
    assert any(lk["palace"] == "子女" and "来禄去忌" in lk["lock_type"] for lk in locks)
    assert any(lk["palace"] == "财帛" and "生年禄逢↑向心" in lk["lock_type"] and "财帛宫主现金缘" not in lk["meaning"] for lk in locks)
    wea = inf["topics"]["wealth"]
    assert "生年天机忌(→兄弟)" in wea["inauspicious"]["rejected_ji_detail"]
    assert "生年天机忌" not in wea["inauspicious"]["valid_ji_detail"]

    # 6. 红鸾三态严格区分（2029冲本命红鸾、2032双鸾重合于卯、2035踏本命红鸾）
    radar_by_yr = {r["year"]: r for r in bundle["chronicle"]["love_chronicle"]["annual_love_radar"]}
    assert any("对冲本命红鸾【卯】" in s for s in radar_by_yr[2029]["marriage_signals"])
    assert any("双鸾重合于【卯】" in s for s in radar_by_yr[2032]["marriage_signals"])
    assert any("流命踏本命红鸾【卯】" in s for s in radar_by_yr[2035]["marriage_signals"])

    # 7. 2037-05-26 丑时反向验算：流命/流月/流日叠巳、丑时踏午且戊天机忌入流夫妻，丑时/辰时绝不可判为宜办证吉时！
    assert day_2037["decadal_branch"] == "未"
    assert day_2037["annual_branch"] == "巳"
    assert day_2037["monthly_branch"] == "巳"
    assert day_2037["daily_soul_branch"] == "巳"
    chou = day_2037["hours_12"][1]
    chen = day_2037["hours_12"][4]
    assert chou["hourly_soul_branch"] == "午"
    assert "天机忌→本兄弟(流夫妻)" in chou["stem_flight"]
    assert "夜间避忌" in chou["verdict"]
    assert "忌婚嫁领证" in chen["verdict"]

    # 8. 举一反三：财运与家宅剧本不得同岁克隆，且全量输出零繁体残留、零英文枚举污染
    cat_map = {c["category_id"]: c for c in rust["category_scripts"]}
    w_dates = [a["outcome"]["climax_solar_date"] for a in cat_map["wealth"]["arcs"]]
    r_dates = [a["outcome"]["climax_solar_date"] for a in cat_map["residence"]["arcs"]]
    assert w_dates != r_dates
    assert TRAD_RE.findall(bundle["report"]["markdown"]) == []
    assert TRAD_RE.findall(str(rust)) == []
    assert TRAD_RE.findall(mb["content"]) == []


def test_counter_audit_40_items_invariants(tmp_path):
    import copy
    import pytest
    from ziwei_e.api import Workbench
    from ziwei_e.liang.service import parse_chart_request
    from ziwei_e.liang.temporal import TemporalConfig
    from ziwei_e.liang.verifier import verify_chart_and_proofs

    wb = Workbench(tmp_path / "wb")
    svc = wb.expert
    rust_eng = ZiweiRustEngine()

    # Guard against positional db_path="markdown" creating stray SQLite files
    with pytest.raises(ValueError, match="db_path"):
        rust_eng.export_master_book({"year": 2008, "month": 12, "day": 5, "hour": 14, "gender": "男"}, "", "markdown", "markdown")

    req_m = {"calendar_mode": "solar", "year": 2008, "month": 12, "day": 5, "hour": 14, "minute": 0, "gender": "男"}
    req_f = {"calendar_mode": "solar", "year": 2008, "month": 12, "day": 5, "hour": 14, "minute": 0, "gender": "女"}

    bm = svc.compute_bundle(req_m, reference_datetime="2026-12-02T14:00:00")
    bf = svc.compute_bundle(req_f, reference_datetime="2026-12-02T14:00:00")

    # F1: 跨性别绝不碰撞 conclusion_id
    ids_m = {c["conclusion_id"] for c in bm["inference"]["conclusions"]}
    ids_f = {c["conclusion_id"] for c in bf["inference"]["conclusions"]}
    assert len(ids_m) == 86 and len(ids_f) == 86
    assert ids_m.isdisjoint(ids_f)

    # A1 + C5: LR-084 默认 NOT_APPLICABLE，开启 twin_mode 时按性别与有无兄姐四路精确分派
    lr84_default = next(c for c in bm["inference"]["conclusions"] if c["rule_id"] == "LR-084")
    assert lr84_default["state"] == "NOT_APPLICABLE"
    expected_four = [
        ({"gender": "男", "twin_mode": "younger", "has_older_same_sex_sibling": False}, "兄弟"),
        ({"gender": "男", "twin_mode": "younger", "has_older_same_sex_sibling": True}, "夫妻"),
        ({"gender": "女", "twin_mode": "younger", "has_older_same_sex_sibling": False}, "父母"),
        ({"gender": "女", "twin_mode": "younger", "has_older_same_sex_sibling": True}, "福德"),
    ]
    for extra, exp_pal in expected_four:
        bt = svc.compute_bundle({**req_m, **extra}, reference_datetime="2026-12-02")
        c84 = next(c for c in bt["inference"]["conclusions"] if c["rule_id"] == "LR-084")
        assert c84["state"] == "SUPPORTED"
        assert c84["supporting_facts"][0]["second_twin_palace"] == exp_pal

    # A10: 移除钦天术语「反背」
    c65 = next(c for c in bm["inference"]["conclusions"] if c["rule_id"] == "LR-065")
    assert "反背" not in c65["rule_title"] and "反背" not in c65["text"]

    # A4: P132 命例仅列太阳、巨门、廉贞（无太阴），且无 Python 列表括号串与未格式化模板占位符残留
    from ziwei_e.liang.verifier import run_tier_b_rule_validation
    p132_case = next(c for c in run_tier_b_rule_validation()["cases"] if c["case_id"] == "LIANG-CASE-P131-P132")
    b132 = svc.compute_bundle(p132_case["chart_request"], reference_datetime="2026-12-02")
    c74 = next(c for c in b132["inference"]["conclusions"] if c["rule_id"] == "LR-074")
    assert c74["state"] == "SUPPORTED"
    assert "太阴" not in c74["text"]
    assert "太阳、巨门、廉贞" in c74["text"]
    assert "['" not in bm["report"]["markdown"]
    assert all("{detail}" not in c["text"] and "{palace}" not in c["text"] for c in bm["inference"]["conclusions"])

    # C1 + C2: mcp_analyze 轮询均衡抽取（事业断语不被吞没）+ 飞化边与引证数分离
    mcp_m = svc.mcp_analyze(req_m, reference_datetime="2026-12-02")
    assert mcp_m["total_graph_edges"] == 52
    assert 0 < mcp_m["referenced_evidence_count"] <= 52
    if bm["inference"]["special_formulas"]["career_and_entrepreneurship"]:
        career_codes = {v["code"] for v in bm["inference"]["special_formulas"]["career_and_entrepreneurship"]}
        assert any(sv.split(":")[0] in career_codes for sv in mcp_m["special_verdicts"])

    # C8: fold 参数纳入 canon_params 与缓存键
    b_fold0 = svc.compute_bundle({**req_m, "fold": 0}, reference_datetime="2026-12-02")
    b_fold1 = svc.compute_bundle({**req_m, "fold": 1}, reference_datetime="2026-12-02")
    assert b_fold0["canon_params"]["fold"] == 0 and b_fold1["canon_params"]["fold"] == 1
    assert b_fold0["result_id"] != b_fold1["result_id"]

    # C7 + D1 + D2 + D3: 顶层 liuri_method 生效、tradition 与 zhi 严格区分、改参考日动态回写结论文本
    r_liang = wb.handle_expert("/expert/analyze", {"chart": req_m, "reference_datetime": "2026-12-02", "liuri_method": "liang_from_month"})
    r_trad = wb.handle_expert("/expert/analyze", {"chart": req_m, "reference_datetime": "2026-12-02", "liuri_method": "tradition"})
    r_iztro = wb.handle_expert("/expert/analyze", {"chart": req_m, "reference_datetime": "2026-12-02", "liuri_method": "iztro_from_month"})
    r_zhi = wb.handle_expert("/expert/analyze", {"chart": req_m, "reference_datetime": "2026-12-02", "liuri_method": "zhi"})
    assert r_liang["result_id"] != r_zhi["result_id"]
    assert r_liang["temporal_snapshot"]["daily_branch"] == r_trad["temporal_snapshot"]["daily_branch"]
    assert r_liang["temporal_snapshot"]["daily_branch"] != r_iztro["temporal_snapshot"]["daily_branch"]
    with pytest.raises(ValueError):
        TemporalConfig(liuri_method="invalid_mode")

    b_2037 = svc.compute_bundle(req_m, reference_datetime="2037-05-26T02:00:00")
    c55_2026 = next(c for c in bm["inference"]["conclusions"] if c["rule_id"] == "LR-055")
    c55_2037 = next(c for c in b_2037["inference"]["conclusions"] if c["rule_id"] == "LR-055")
    assert c55_2026["text"] != c55_2037["text"]

    # D4: 负向证明校验（篡改悬空证据编号必返回 ok=False）
    ch_obj, _ = parse_chart_request(req_m)
    tampered = copy.deepcopy(bm["inference"])
    tampered["conclusions"][0]["evidence_ids"] = ["ev:deadbeef00000000"]
    v_bad = verify_chart_and_proofs(ch_obj, tampered)
    assert v_bad["ok"] is False
