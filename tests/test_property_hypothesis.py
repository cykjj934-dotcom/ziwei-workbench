"""基于 Hypothesis 的属性测试与蜕变不变量测试（Section 16：几何群结构、五虎遁、不动点上界、SCC 划分与证明完备性）。"""
from __future__ import annotations

from datetime import datetime
from hypothesis import given, settings, strategies as st

from ziwei_e import constants as C
from ziwei_e.calendar import BirthData
from ziwei_e.chart import build_chart
from ziwei_e.liang.inference import LiangInferenceEngine
from ziwei_e.liang.verifier import verify_chart_and_proofs
from ziwei_e.palace_graph import derived_palace_name, resolve_derived_target, sanfang_sizheng_branches


def test_static_dihedral_palace_algebra_invariants():
    """静态验证十二地支群对宫对合性、三方对称性与 12x12 立太极双射。"""
    for b in C.BRANCHES:
        sfsz = sanfang_sizheng_branches(b)
        opp = sfsz["opposite"]
        assert sanfang_sizheng_branches(opp)["opposite"] == b
        assert opp != b
        assert len(set(sfsz["all"])) == 4
        assert b in sfsz["all"] and opp in sfsz["all"]

    for base in C.PALACE_NAMES:
        mapped = {resolve_derived_target(base, rel) for rel in C.PALACE_NAMES}
        assert mapped == set(C.PALACE_NAMES)
        for tgt in C.PALACE_NAMES:
            rel = derived_palace_name(base, tgt)
            assert resolve_derived_target(base, rel) == tgt


@settings(max_examples=30, deadline=None)
@given(
    year=st.integers(min_value=1905, max_value=2095),
    month=st.integers(min_value=1, max_value=12),
    day=st.integers(min_value=1, max_value=28),
    hour=st.integers(min_value=0, max_value=23),
    gender=st.sampled_from(["男", "女"]),
)
def test_property_chart_inference_and_backward_proofs(year: int, month: int, day: int, hour: int, gender: str):
    bd = BirthData(datetime(year, month, day, hour, 15), gender=gender)
    ch = build_chart(bd)
    eng = LiangInferenceEngine(ch)
    res = eng.run_all()

    # 1. 12 宫职与 12 地支严格双射
    assert set(ch.palaces.keys()) == set(C.BRANCHES)
    assert {p.name for p in ch.palaces.values()} == set(C.PALACE_NAMES)

    # 2. 生年 4 化 + 十二宫干 48 化 = 严格 52 条有向飞化边
    assert len(res["edges"]) == 52
    birth_edges = [e for e in res["edges"] if e["origin_kind"] == "birth"]
    pal_edges = [e for e in res["edges"] if e["origin_kind"] == "palace"]
    assert len(birth_edges) == 4
    assert len(pal_edges) == 48

    # 3. 任意起点追禄链与转忌链严格有界收敛（0..13 步；若起始即逢自化出则 +0 终止）
    for lc in res["lu_chains"].values():
        assert 0 <= lc["lu_count"] <= 13
        assert 0 <= lc["quan_count"] <= 13
    for jc in res["ji_chains"].values():
        assert 0 <= jc["ji_count"] <= 13

    # 4. Tarjan 强连通分量构成 12 地支的精确不交划分
    sccs = res["topology"]["ji_sccs"]
    flat = [b for comp in sccs for b in comp]
    assert len(flat) == 12 and set(flat) == set(C.BRANCHES)

    # 5. 蜕变幂等性与独立后向证明树 100% 通过
    res_again = eng.run_all()
    assert res["conclusions"] == res_again["conclusions"]

    ver = verify_chart_and_proofs(ch, res)
    assert ver["ok"] is True
    assert ver["backward_proof_failures"] == []
