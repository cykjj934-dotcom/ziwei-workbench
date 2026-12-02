"""关键命理推理逻辑变异测试（Mutation Kill Verification，Section 16）：
验证测试集能够精准猎杀同星追禄违例、自化忌出误计、两头见忌对宫互冲例外、路径重叠双计、以及同星/异星禄忌极性变异。
"""
from __future__ import annotations

from ziwei_e.chart import chart_from_lunar, chart_from_palace_grid
from ziwei_e.liang.inference import LiangInferenceEngine


def test_kill_mutant_same_star_lu_quan_and_rival_quan():
    """变异猎杀 #1：248001 案例中必须严格只计同星追禄追权（3禄3权），且交友化权必须被分离识别为棋逢敌手。"""
    raw_248 = {
        "命宫": "甲申(七杀)", "父母": "乙酉(天同,文曲)", "福德": "丙戌(武曲)",
        "田宅": "丁亥(太阳)", "官禄": "戊子(破军)", "仆役": "己丑(天机)",
        "迁移": "戊寅(紫微,天府)", "疾厄": "己卯(太阴)", "财帛": "庚辰(贪狼)",
        "子女": "辛巳(巨门,文昌)", "夫妻": "壬午(廉贞,天相)", "兄弟": "癸未(天梁)",
    }
    grid = {k: {"stem_branch": v[:2], "stars": v[3:-1].split(",")} for k, v in raw_248.items()}
    ch = chart_from_palace_grid(birth_year_stem="乙", palace_grid=grid, fixture_id="MUT-248001")
    eng = LiangInferenceEngine(ch)
    lc = eng.solve_lu_chain("palace:官禄", allowed_palaces={"命宫", "疾厄", "福德", "田宅", "官禄", "财帛", "父母"})
    # 若变异为计入交友权入内局，则 quan_count 会变成 4；若变异为漏计起始宫同星权，则 quan_count 会变成 2
    assert lc["lu_count"] == 3
    assert lc["quan_count"] == 3
    assert len(lc["rival_quans"]) == 1
    assert lc["rival_quans"][0]["quan_edge"]["source_palace"] == "仆役"
    assert lc["rival_quans"][0]["rule_id"] == "LR-018"


def test_kill_mutant_single_use_stem_xor_path_overlap():
    """变异猎杀 #2：路径重叠法则（hot_234680 技巧 #3/#6/#7）：同一活跃宫干不得既作 +1 忌源又作 +0 转忌桥。"""
    chain01_grid = {
        "命宫": {"stem_branch": "壬申", "stars": ["七杀"]},
        "兄弟": {"stem_branch": "辛未", "stars": ["天梁"]},
        "夫妻": {"stem_branch": "庚午", "stars": ["廉贞", "天相"]},
        "子女": {"stem_branch": "己巳", "stars": ["巨门"]},
        "财帛": {"stem_branch": "戊辰", "stars": ["贪狼"]},
        "疾厄": {"stem_branch": "丁卯", "stars": ["太阴"]},
        "迁移": {"stem_branch": "丙寅", "stars": ["紫微", "天府"]},
        "仆役": {"stem_branch": "丁丑", "stars": ["天机"]},
        "官禄": {"stem_branch": "丙子", "stars": ["破军"]},
        "田宅": {"stem_branch": "乙亥", "stars": ["太阳"]},
        "福德": {"stem_branch": "甲戌", "stars": ["武曲"]},
        "父母": {"stem_branch": "癸酉", "stars": ["天同"]},
    }
    ch = chart_from_palace_grid(birth_year_stem="甲", palace_grid=chain01_grid, fixture_id="MUT-CHAIN01")
    eng = LiangInferenceEngine(ch)
    fp = eng.solve_topic_ji_fixed_point(["田宅"], ["命宫", "福德", "迁移"])
    # 若缺失单干互斥 XOR 约束，福德甲太阳忌入田宅既作 +1 根又作转忌桥，会错误膨胀为 5 忌！
    assert [s["ji_count"] for s in fp["structures"]] == [4]
    assert "福德" in fp["overlapped_transport_palaces"]


def test_kill_mutant_self_ji_zero_bonus_and_mutual_opposite_ji_exception():
    """变异猎杀 #3：单边自化忌出 +0 立即终止 vs 对宫互化忌出构成两头见忌例外计入（CHAIN-03 = 6忌）。"""
    # P59 官禄壬武曲自化忌：单线转忌链走到官禄自化忌必须 +0 终止，绝不可凭空 +1
    ch_p59 = chart_from_lunar(1977, 3, 29, 12, 0, "男")
    eng_p59 = LiangInferenceEngine(ch_p59)
    jc_guan = eng_p59.solve_single_ji_chain("palace:官禄")
    assert jc_guan["ji_count"] == 0
    assert jc_guan["termination"] == "SELF_JI_OUT"

    # CHAIN-03 夫妻乙文曲忌↔官禄己文曲忌对宫互冲：必须触发 LR-032 例外合成 6 忌
    chain03_grid = {
        "命宫": {"stem_branch": "乙卯", "stars": []},
        "兄弟": {"stem_branch": "甲寅", "stars": ["廉贞"]},
        "夫妻": {"stem_branch": "乙丑", "stars": ["文昌", "文曲"]},
        "子女": {"stem_branch": "甲子", "stars": ["七杀"]},
        "财帛": {"stem_branch": "癸亥", "stars": ["天梁"]},
        "疾厄": {"stem_branch": "壬戌", "stars": ["紫微", "天相"]},
        "迁移": {"stem_branch": "辛酉", "stars": ["天机", "巨门"]},
        "仆役": {"stem_branch": "庚申", "stars": ["贪狼"]},
        "官禄": {"stem_branch": "己未", "stars": ["太阳", "太阴"]},
        "田宅": {"stem_branch": "戊午", "stars": ["武曲", "天府"]},
        "福德": {"stem_branch": "丁巳", "stars": ["天同"]},
        "父母": {"stem_branch": "丙辰", "stars": ["破军"]},
    }
    ch_c3 = chart_from_palace_grid(birth_year_stem="戊", palace_grid=chain03_grid, fixture_id="MUT-CHAIN03")
    fp_c3 = LiangInferenceEngine(ch_c3).solve_topic_ji_fixed_point(["田宅"], ["命宫", "福德", "迁移"])
    assert [s["ji_count"] for s in fp_c3["structures"]] == [6]
    assert "夫事线" in fp_c3["structures"][0]["two_ends_axes"]


def test_kill_mutant_same_star_vs_diff_star_lu_ji_polarity():
    """变异猎杀 #4：同星禄忌必须断为双忌（double_ji），异星同宫禄忌必须断为两存不抵消（coexist_both）。"""
    ch_p59 = chart_from_lunar(1977, 3, 29, 12, 0, "男")
    m_p59 = LiangInferenceEngine(ch_p59).analyze_mixed_and_trines()
    assert any(x["palace"] == "疾厄" and x["star"] == "天机" and x["verdict"] == "double_ji" for x in m_p59["same_star_lu_ji"])

    grid_self = {
        "命宫": {"stem_branch": "壬辰", "stars": ["贪狼"]},
        "父母": {"stem_branch": "癸巳", "stars": ["巨门", "文昌"]},
        "福德": {"stem_branch": "甲午", "stars": ["廉贞", "天相"]},
        "田宅": {"stem_branch": "乙未", "stars": ["天梁"]},
        "官禄": {"stem_branch": "丙申", "stars": ["七杀"]},
        "仆役": {"stem_branch": "丁酉", "stars": ["天同", "文曲"]},
        "迁移": {"stem_branch": "戊戌", "stars": ["武曲"]},
        "疾厄": {"stem_branch": "己亥", "stars": ["太阳"]},
        "财帛": {"stem_branch": "庚子", "stars": ["破军"]},
        "子女": {"stem_branch": "辛丑", "stars": ["天机"]},
        "夫妻": {"stem_branch": "庚寅", "stars": ["紫微", "天府"]},
        "兄弟": {"stem_branch": "辛卯", "stars": ["太阴"]},
    }
    ch_self = chart_from_palace_grid(birth_year_stem="辛", birth_year_branch="卯", palace_grid=grid_self, fixture_id="MUT-SELF")
    m_self = LiangInferenceEngine(ch_self).analyze_mixed_and_trines()
    assert any(
        x["palace"] == "父母" and x["lu_star"] == "巨门" and x["ji_star"] == "文昌" and x["rule_id"] == "LR-039"
        for x in m_self["diff_star_lu_ji"]
    )
