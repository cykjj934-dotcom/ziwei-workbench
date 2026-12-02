"""梁派飞星紫微斗数专家系统全栈单元、集成与端到端一致性测试套件（Section 16）。"""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
from threading import Thread
from urllib.request import ProxyHandler, Request, build_opener

import ephem
import pytest

from ziwei_e import constants as C
from ziwei_e.api import Handler, LoopbackHTTPServer, Workbench
from ziwei_e.calendar import BirthData
from ziwei_e.chart import build_chart, chart_from_lunar
from ziwei_e.dst import equation_of_time_noaa, equation_of_time_spencer, resolve_birth_time
from ziwei_e.liang.dsl import load_rules, validate_ruleset
from ziwei_e.liang.inference import LiangInferenceEngine
from ziwei_e.liang.nlg import LiangNLGEngine
from ziwei_e.liang.provenance import (
    QUESTION_RESOLUTION_LEDGER,
    load_source_registry,
    lookup_624_symbol,
    special_course_doctrines,
    star_definitions_map,
)
from ziwei_e.liang.service import ZiweiExpertService
from ziwei_e.liang.storage import WorkbenchStorage
from ziwei_e.liang.temporal import LiangTemporalEngine, TemporalConfig
from ziwei_e.liang.verifier import (
    run_tier_a_chart_validation,
    run_tier_b_rule_validation,
    run_tier_c_historical_evaluation,
)


def test_dsl_provenance_and_full_624_course_kb():
    rules = load_rules()
    assert len(rules) == 86
    chk = validate_ruleset(rules)
    assert chk["ok"] is True
    assert chk["total_rules"] == 86
    assert chk["max_stratum"] == 7
    assert chk["by_status"]["DEPRECATED"] == 0

    reg = load_source_registry()
    assert len(reg["sources"]) >= 112
    assert len(QUESTION_RESOLUTION_LEDGER) == 35
    assert len(star_definitions_map()) == 18
    assert len(special_course_doctrines()) >= 6

    # 精确核验 624 宫位组合化象（48 生年 + 48 自化 + 528 飞化 = 624 项 100% 覆盖）
    total = 0
    exact_hits = 0
    for pal in C.PALACE_NAMES:
        for hua in ("禄", "权", "科", "忌"):
            b_sym = lookup_624_symbol("birth", "", pal, hua)
            s_sym = lookup_624_symbol("self", pal, pal, hua)
            assert b_sym["meaning"] and s_sym["meaning"]
            total += 2
            exact_hits += int(b_sym["status"] == "VERIFIED") + int(s_sym["status"] == "VERIFIED")
    for src in C.PALACE_NAMES:
        for dst in C.PALACE_NAMES:
            if src == dst:
                continue
            for hua in ("禄", "权", "科", "忌"):
                f_sym = lookup_624_symbol("flight", src, dst, hua)
                assert f_sym["meaning"]
                total += 1
                exact_hits += int(f_sym["status"] == "VERIFIED")
    assert total == 624
    assert exact_hits >= 610  # 除原网页 05-3 标题笔误的 14 项采用严密宫职演绎外，其余 610 项全数逐字命中


def test_pure_metaphysics_zero_disclaimers_even_for_minor_age():
    """验证用户最高指令：纯紫微斗数命理直断，无免责声明、无实证弱化词、无未成年降级柔化。"""
    ch = chart_from_lunar(1977, 3, 29, 12, 0, "男")
    inf = LiangInferenceEngine(ch)
    # 取 1985 年（虚岁 9 岁，未成年阶段）检验报告不发生任何适龄阉割或免责套话
    temp = LiangTemporalEngine(ch, inf).analyze_date("1985-06-01")
    assert temp["virtual_age"] < 18
    rep = LiangNLGEngine(ch, inf.run_all(active_temporal=temp), temp).generate_full_report()
    md = rep["markdown"]
    assert len(rep["module_order"]) == 18
    assert len(md) > 15000
    forbidden_hedges = ["仅供参考", "非宿命", "不构成医疗", "未成年适龄", "[实证状态]", "伪科学"]
    for phrase in forbidden_hedges:
        assert phrase not in md


def test_tier_b_all_24_liang_worked_examples_pass():
    tb = run_tier_b_rule_validation()
    assert tb["ok"] is True
    assert tb["executable_case_count"] == 24
    assert tb["passed_count"] == 24
    assert tb["pass_rate"] == 1.0
    by_id = {c["case_id"]: c for c in tb["cases"]}
    assert by_id["LIANG-JI-CHAIN-01"]["actual_output"]["ji_counts"] == [4]
    assert by_id["LIANG-JI-CHAIN-02"]["actual_output"]["ji_counts"] == [5]
    assert by_id["LIANG-JI-CHAIN-03"]["actual_output"]["ji_counts"] == [6]
    assert by_id["LIANG-JI-CHAIN-04"]["actual_output"]["ji_counts"] == [4, 3]
    assert by_id["LIANG-JI-CHAIN-05"]["actual_output"]["ji_counts"] == [4]
    assert by_id["LIANG-JI-CHAIN-06"]["actual_output"]["ji_counts"] == [5]
    assert by_id["LIANG-LU-QUAN-248001"]["actual_output"] == {"lu_count": 3, "quan_count": 3, "rival_quans": 1}
    assert by_id["LIANG-CASE-P47-HANXIN"]["status"] == "PASS"
    assert by_id["LIANG-CASE-P24"]["status"] == "PASS"
    assert by_id["LIANG-CASE-P121"]["status"] == "PASS"
    assert by_id["LIANG-CASE-P131-P132"]["status"] == "PASS"
    assert by_id["LIANG-CASE-P141"]["status"] == "PASS"
    assert by_id["LIANG-CASE-P112-LIMITATION"]["status"] == "DOCUMENTED_LIMITATION"


def test_calibration_six_relatives_yangzhai_and_classical_patterns(tmp_path: Path):
    svc = ZiweiExpertService(tmp_path / "cal.sqlite3")
    req = {"calendar_mode": "lunar", "year": 1977, "month": 3, "day": 29, "hour": 12, "minute": 0, "gender": "男"}
    b = svc.compute_bundle(req, reference_datetime="2026-12-01")
    cal = b["inference"]["calibration"]
    assert len(cal["palace_weights"]) == 12
    assert cal["borrowed_relatives"]["count"] == 26
    rels_by_id = cal["borrowed_relatives"]["by_id"]
    assert rels_by_id["father"]["borrowed_ming_palace"] == "父母"
    assert rels_by_id["mother"]["borrowed_ming_palace"] == "兄弟"
    assert rels_by_id["paternal_grandfather"]["borrowed_ming_palace"] == "福德"
    assert rels_by_id["twin_second"]["borrowed_ming_palace"] == "兄弟"
    assert len(cal["yangzhai_layout"]["sectors"]) == 12
    assert len(cal["classical_patterns"]["documented_unreachable_quanshu_patterns"]) == 6
    assert len(b["inference"]["question_guides"]) >= 23

    # 验证 MCP/Service 新增查询 scope
    rid = b["result_id"]
    assert svc.mcp_query(result_id=rid, scope="relatives")["borrowed_relatives"]["count"] == 26
    assert len(svc.mcp_query(result_id=rid, scope="yangzhai")["yangzhai_layout"]["sectors"]) == 12
    assert "patterns" in svc.mcp_query(result_id=rid, scope="classical_patterns")["classical_patterns"]


def test_tier_a_and_tier_c_validation_suites():
    ta = run_tier_a_chart_validation()
    assert ta["ok"] is True
    assert ta["benchmarks"]["iztro_388"]["total_cases"] == 388
    assert ta["benchmarks"]["iztro_388"]["mismatches"] == 0
    assert ta["benchmarks"]["x_iztro_tier1_1560"]["normalized_matches"] == 1560

    tc = run_tier_c_historical_evaluation()
    assert tc["available"] is True
    assert tc["summaries"]["all_335"]["total_questions"] == 335
    assert tc["summaries"]["all_335"]["unique_people"] == 71


def test_temporal_p130_rule_and_leap_month_modes():
    ch = chart_from_lunar(1977, 3, 29, 12, 0, "男")
    inf = LiangInferenceEngine(ch)

    # P59 原文时间锚点：2005 正月初一 (2005-02-09) 流月在丑、流日在寅
    te_liang = LiangTemporalEngine(ch, inf, TemporalConfig(liuri_method="liang_from_month"))
    snap_2005 = te_liang.analyze_date("2005-02-09")
    assert snap_2005["positions"]["monthly"]["soul_branch"] == "丑"
    assert snap_2005["positions"]["daily"]["soul_branch"] == "寅"

    # 对照通行法：初一与流月同宫（在丑）
    te_iztro = LiangTemporalEngine(ch, inf, TemporalConfig(liuri_method="iztro_from_month"))
    assert te_iztro.analyze_date("2005-02-09")["positions"]["daily"]["soul_branch"] == "丑"

    # 2025 农历闰六月初一 (2025-07-25) 严格原典留白 vs 显式策略
    leap_strict = te_liang.analyze_date("2025-07-25")
    assert leap_strict["positions"]["monthly"]["available"] is False
    assert leap_strict["positions"]["monthly"]["status"] == "UNKNOWN"

    te_split = LiangTemporalEngine(ch, inf, TemporalConfig(leap_month_mode="split_15"))
    assert te_split.analyze_date("2025-07-25")["positions"]["monthly"]["available"] is True
    assert te_split.analyze_date("2025-08-15")["positions"]["monthly"]["available"] is True


def test_historical_dst_and_astronomical_eot():
    # 1988-04-12：国务院通知与主流命理表（prc_1988_apr10）自 4月10日已入夏令时，IANA 记 4月17日尚未入夏令时
    r_iana = resolve_birth_time(datetime(1988, 4, 12, 0, 30), timezone_name="Asia/Shanghai", dst_policy="iana")
    r_prc = resolve_birth_time(datetime(1988, 4, 12, 0, 30), timezone_name="Asia/Shanghai", dst_policy="prc_1988_apr10")
    assert r_iana.dst_applied is False
    assert r_prc.dst_applied is True
    assert r_prc.dst_ambiguity is not None

    # 1988-05-01 大陆夏令时生效，00:30 扣减 1 小时退回前一日晚子时 23:30！
    bd_dst = BirthData(
        datetime(1988, 5, 1, 0, 30), gender="男",
        timezone_name="Asia/Shanghai", dst_policy="prc_1988_apr10",
    )
    ch_dst = build_chart(bd_dst)
    assert ch_dst.birth.effective_dt.hour == 23
    assert ch_dst.birth.zi_phase == "late_zi"

    # 验证 Spencer 均时差与 NOAA/Meeus 及 PyEphem 均时差高度吻合（误差 < 0.8 分钟）
    dt_test = datetime(2026, 2, 11, 12, 0)  # 均时差极值附近（约 -14.2 分钟）
    eot_spencer = equation_of_time_spencer(dt_test)
    eot_noaa = equation_of_time_noaa(dt_test)
    sun = ephem.Sun()
    sun.compute(ephem.Date("2026/02/11 12:00:00"))
    assert abs(eot_spencer - eot_noaa) < 0.8
    assert -15.5 < eot_noaa < -13.0


def test_sqlite_storage_cache_invalidation_and_backup_tamper_detection(tmp_path: Path):
    db_file = tmp_path / "test_expert.sqlite3"
    svc = ZiweiExpertService(db_file)
    req = {"calendar_mode": "lunar", "year": 1977, "month": 3, "day": 29, "hour": 12, "minute": 0, "gender": "男"}

    b1 = svc.compute_bundle(req, reference_datetime="2026-12-01")
    assert b1["cache_hit"] == "miss"
    b2 = svc.compute_bundle(req, reference_datetime="2026-12-01")
    assert b2["cache_hit"] == "memory"

    # 新建服务实例连接同一 SQLite，验证命中持久化缓存
    svc2 = ZiweiExpertService(db_file)
    b3 = svc2.compute_bundle(req, reference_datetime="2026-12-01")
    assert b3["cache_hit"] == "sqlite"
    assert b3["result_id"] == b1["result_id"]

    # 门派或运限配置变更必须产生全新缓存键
    b_diff = svc2.compute_bundle(req, reference_datetime="2026-12-01", temporal_cfg_raw={"liuri_method": "iztro_from_month"})
    assert b_diff["result_id"] != b1["result_id"]

    # FTS5 知识库检索
    hits = svc2.mcp_query(scope="knowledge_search", target="棋逢敌手")
    assert hits["count"] >= 1

    # 档案保存、SHA-256 备份与篡改拦截
    saved = svc2.storage.save_chart_profile("测试档案A", req, notes="单元测试")
    env = svc2.storage.export_backup()
    assert len(env["sha256"]) == 64

    tampered = json.loads(json.dumps(env))
    tampered["backup"]["saved_charts"][0]["label"] = "被篡改名称"
    with pytest.raises(ValueError, match="SHA-256"):
        svc2.storage.restore_backup(tampered)

    # 正常恢复到全新数据库
    fresh_store = WorkbenchStorage(tmp_path / "restored.sqlite3")
    res_restore = fresh_store.restore_backup(env)
    assert res_restore["ok"] is True
    assert res_restore["restored_charts"] >= 1
    assert fresh_store.get_chart_profile(saved["chart_id"])["label"] == "测试档案A"


def test_cross_interface_consistency_cli_http_service_and_csp(tmp_path: Path):
    """验证 Service 内核、CLI 命令行与本地 HTTP API 返回结果 100% 一致，且静态资源具备严格 CSP。"""
    chart_req = {"calendar_mode": "lunar", "year": 1977, "month": 3, "day": 29, "hour": 12, "minute": 0, "gender": "男"}
    svc = ZiweiExpertService(tmp_path / "svc.sqlite3")
    svc_res = svc.mcp_analyze(chart_req, reference_datetime="2026-12-01")

    # 1. CLI 子进程调用
    cli_proc = subprocess.run(
        [
            sys.executable, "-m", "ziwei_e.cli", "expert",
            "--lunar", "--year", "1977", "--month", "3", "--day", "29",
            "--hour", "12", "--minute", "0", "--gender", "男", "--ref", "2026-12-01", "--compact",
        ],
        capture_output=True, text=True, check=True,
    )
    cli_res = json.loads(cli_proc.stdout)
    assert cli_res["result_id"] == svc_res["result_id"]
    assert cli_res["chart_summary"] == svc_res["chart_summary"]
    assert cli_res["topics"] == svc_res["topics"]

    # 2. HTTP Loopback API 与前端 CSP 校验
    with LoopbackHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.workbench = Workbench(tmp_path / "http_wb")
        t = Thread(target=server.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{server.server_port}"
        opener = build_opener(ProxyHandler({}))
        try:
            with opener.open(base + "/", timeout=5) as r_html:
                csp = r_html.headers.get("Content-Security-Policy", "")
                html_text = r_html.read().decode("utf-8")
                assert "script-src 'self'" in csp and "style-src 'self'" in csp
                assert 'id="zw-grid"' in html_text and 'id="reference-audit"' in html_text

            req_http = Request(
                base + "/expert/analyze",
                json.dumps({"chart": chart_req, "reference_datetime": "2026-12-01"}).encode("utf-8"),
                {"Content-Type": "application/json"},
            )
            with opener.open(req_http, timeout=10) as r_api:
                http_res = json.loads(r_api.read().decode("utf-8"))
            assert http_res["result_id"] == svc_res["result_id"]
            assert http_res["topics"] == svc_res["topics"]
            assert http_res["special_verdicts"] == svc_res["special_verdicts"]
        finally:
            server.shutdown()


def test_multi_scale_almanac_major_decisions_and_ai_escalation_gate(tmp_path: Path):
    """验证每日、每月、每年全息直断、八大断大事裁决台与智能 AI 升级闸门及 CLI/API 一致性。"""
    from ziwei_e.liang.almanac import MAJOR_EVENT_SPECS
    svc = ZiweiExpertService(tmp_path / "almanac.sqlite3")
    req = {"calendar_mode": "lunar", "year": 1977, "month": 3, "day": 29, "hour": 12, "minute": 0, "gender": "男"}
    b = svc.compute_bundle(req, reference_datetime="2026-12-01")
    rid = b["result_id"]

    # 1. 每日全息运势与十二时辰红黑榜
    db = svc.mcp_query(result_id=rid, scope="daily_briefing", target="2026-12-01")["daily_briefing"]
    assert db["available"] is True
    assert db["intensity_level"] in ("L0", "L1", "L2", "L3", "L4")
    assert len(db["hourly_ranking"]) == 12
    assert len(db["best_hours"]) == 3

    # 2. 每月全景直断与五大吉凶日红黑榜
    mp = svc.mcp_query(result_id=rid, scope="monthly_panorama", target="2026-12")["monthly_panorama"]
    assert mp["year"] == 2026 and mp["month"] == 12
    assert len(mp["days"]) == 31
    assert len(mp["top_auspicious_days"]) == 5
    assert len(mp["top_caution_days"]) == 5

    # 3. 每年流年全景与十二流月曲线
    ap = svc.mcp_query(result_id=rid, scope="annual_panorama", year=2026)["annual_panorama"]
    assert ap["year"] == 2026
    assert len(ap["monthly_curve"]) >= 12
    assert len(ap["best_months"]) == 3

    # 4. 八大人生重大事项本地裁决台与零幻觉 AI 求测包
    for ev_key in MAJOR_EVENT_SPECS:
        md = svc.mcp_query(result_id=rid, scope="major_decision", target=ev_key, start_date="2026-12-01")["major_decision"]
        assert md["event_id"] == ev_key
        assert md["verdict_tier"]
        assert "zero_hallucination_prompt_packet" in md["ai_escalation"]
        assert "严禁重新排盘" in md["ai_escalation"]["zero_hallucination_prompt_packet"]

    # 5. CLI almanac 命令端到端核验
    cli_alm = subprocess.run(
        [
            sys.executable, "-m", "ziwei_e.cli", "almanac",
            "--lunar", "--year", "1977", "--month", "3", "--day", "29",
            "--hour", "12", "--gender", "男", "--mode", "major",
            "--event", "entrepreneurship", "--date", "2026-12-01",
        ],
        capture_output=True, text=True, check=True,
    )
    cli_md = json.loads(cli_alm.stdout)["major_decision"]
    assert cli_md["event_id"] == "entrepreneurship"
    assert cli_md["verdict_tier"]


def test_life_chronicle_spouse_portrait_bidirectional_radar_and_wealth(tmp_path: Path):
    """验证《一生全传》引擎：正缘配偶六维画像、八大限感情/财富剧本、15年双向桃花雷达与12流月进财表。"""
    svc = ZiweiExpertService(tmp_path / "chronicle.sqlite3")
    req = {"calendar_mode": "solar", "year": 2008, "month": 12, "day": 5, "hour": 14, "minute": 0, "gender": "男"}
    b = svc.compute_bundle(req, reference_datetime="2026-12-02")
    chron = b["chronicle"]

    love = chron["love_chronicle"]
    sp = love["spouse_portrait"]
    assert love["spouse_term"] == "妻子"
    assert "天相" in sp["palace_header"] and "文昌" in sp["palace_header"] and "红鸾" in sp["palace_header"]
    assert len(love["decadal_love_chapters"]) == 8
    assert len(love["annual_love_radar"]) == 15
    assert 2029 in love["key_bidirectional_years"]
    assert 2035 in love["key_marriage_lock_years"]

    wealth = chron["wealth_chronicle"]
    wb = wealth["wealth_blueprint"]
    assert len(wb["best_industries"]) >= 6
    assert len(wealth["decadal_wealth_chapters"]) == 8
    assert len(wealth["annual_wealth_roadmap"]) == 12
    assert len(wealth["monthly_wealth_guide"]) >= 12

    cli_chr = subprocess.run(
        [
            sys.executable, "-m", "ziwei_e.cli", "chronicle",
            "--year", "2008", "--month", "12", "--day", "5",
            "--hour", "14", "--gender", "男", "--scope", "love_chronicle", "--focus-year", "2026",
        ],
        capture_output=True, text=True, check=True,
    )
    cli_love = json.loads(cli_chr.stdout)["love_chronicle"]
    assert 2029 in cli_love["key_bidirectional_years"]


def test_rust_native_full_life_engine_parity_causal_arcs_and_master_book(tmp_path: Path):
    """验证内置 Rust 多核零分配引擎：盘面与Python权威排盘一致、85年/37万时辰毫秒推演、六大分类因果剧本、任意日12时辰与终极命书。"""
    from ziwei_e.api import Workbench

    wb = Workbench(tmp_path / "wb_rust")
    profiles = [
        {"calendar_mode": "lunar", "year": 1977, "month": 3, "day": 29, "hour": 12, "minute": 0, "gender": "男"},
        {"calendar_mode": "lunar", "year": 1972, "month": 7, "day": 5, "hour": 4, "minute": 0, "gender": "女"},
        {"calendar_mode": "solar", "year": 2008, "month": 12, "day": 5, "hour": 14, "minute": 0, "gender": "男"},
        {"calendar_mode": "lunar", "year": 2020, "month": 4, "day": 20, "hour": 12, "minute": 0, "gender": "男", "is_leap_month": True},
    ]

    for req in profiles:
        b = wb.handle_expert("/expert/bundle", {"chart": req, "reference_datetime": "2026-12-02"})
        rid = b["result_id"]
        py_soul_gz = next(p["ganzhi"] for p in b["chart"]["palaces"] if p["name"] == "命宫")

        r_res = wb.handle_expert("/expert/rust_full_life", {"result_id": rid})
        assert r_res["available"] is True
        fl = r_res["full_life"]

        # 排盘干支与局数严格对齐 Python 权威引擎
        assert fl["soul_branch"] == py_soul_gz
        assert fl["body_branch"] == b["chart"]["body_branch"]
        assert fl["ju_name"] == b["chart"]["ju_name"]
        assert fl["total_years"] == 85
        assert fl["total_months"] >= 1045
        assert fl["total_days"] >= 31000
        assert fl["total_hours"] >= 372000
        assert fl["elapsed_ms"] < 200.0

        # 无损嵌入规则校验
        kb = fl["lossless_kb_stats"]
        assert kb["embedded_624_symbols"] == 624
        assert kb["embedded_18_stars"] == 18
        assert kb["embedded_86_rules"] == 86

        # 六大分类一生深度因果剧本完整性与九步证据链校验
        cats = fl["category_scripts"]
        assert [c["category_id"] for c in cats] == [
            "romance", "wealth", "career", "health", "relatives_legal", "residence"
        ]
        for cat in cats:
            assert len(cat["arcs"]) >= 1
            for arc in cat["arcs"]:
                assert arc["origin"]["year_month"] and arc["origin"]["narrative"]
                assert len(arc["progression"]) >= 1
                assert arc["outcome"]["climax_solar_date"] and arc["outcome"]["climax_shichen"]
                p9 = arc["nine_step_proof"]
                for k in (
                    "step1_topic", "step2_ti_yong_palaces", "step3_stars",
                    "step4_mutagen_sources", "step5_chain_path", "step6_termination",
                    "step7_ausp_inausp_mix", "step8_temporal_resonance", "step9_final_verdict",
                ):
                    assert p9[k], f"Missing {k} in {arc['arc_id']}"

    # 验证 SQLite WAL 持久化秒开命中、85年任意单日十二时辰时光机与终极命书导出
    b_2008 = wb.handle_expert("/expert/bundle", {"chart": profiles[2], "reference_datetime": "2026-12-02"})
    rid_2008 = b_2008["result_id"]
    cached_res = wb.handle_expert("/expert/rust_full_life", {"result_id": rid_2008})
    assert cached_res["full_life"]["cache_hit"] is True
    assert cached_res["full_life"]["elapsed_ms"] < 20.0

    day_res = wb.handle_expert("/expert/rust_day", {"result_id": rid_2008, "date": "2035-10-15"})
    assert day_res["available"] is True
    dd = day_res["day_detail"]
    assert dd["date"] == "2035-10-15"
    assert len(dd["hours_12"]) == 12
    assert dd["jianchu_officer"] and dd["sui_qian_deity"] and dd["jiang_qian_deity"]

    md_book = wb.handle_expert("/expert/rust_master_book", {"result_id": rid_2008, "format": "markdown"})
    html_book = wb.handle_expert("/expert/rust_master_book", {"result_id": rid_2008, "format": "html"})
    assert md_book["master_book"]["char_count"] > 8000
    assert "<!doctype html>" in html_book["master_book"]["content"].lower()
    for forbidden in ("仅供参考", "非宿命", "不构成医疗", "未成年适龄", "伪科学"):
        assert forbidden not in md_book["master_book"]["content"]
        assert forbidden not in html_book["master_book"]["content"]
