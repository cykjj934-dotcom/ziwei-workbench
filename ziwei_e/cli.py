"""命令行接口：chart / fly / patterns / scan / rules / selfcheck。"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime

from . import constants as C
from .chart import chart_from_datetime, Chart
from .feixing import FlyingGraph
from .pipeline import Pipeline, PipelineConfig
from .calendar import SHICHEN
from .scan import scan
from . import rules as rules_mod


def _dt(s: str) -> datetime:
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise argparse.ArgumentTypeError(f"无法解析时间: {s}")


def _date(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def _add_birth_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--date", required=True, type=_dt, help="出生公历 YYYY-MM-DD[ HH:MM]")
    p.add_argument("--gender", default="男", choices=["男", "女"])
    p.add_argument("--school", default="tongxing", choices=list(C.SCHOOLS))
    p.add_argument("--lon", type=float, default=None, help="出生地经度（东经正）")
    p.add_argument("--true-solar", action="store_true", help="启用真太阳时校正")
    p.add_argument("--day-boundary", default="zi23", choices=["zi23", "zi00"])
    p.add_argument("--year-divide", default="lunar", choices=["lunar", "lichun"])
    p.add_argument("--no-fix-leap", action="store_true", help="关闭闰月前后半月修正")
    p.add_argument("--soul-star-method", default="auto", choices=PipelineConfig.VALID["soul_star_method"])
    for field in ("liunian_divide", "liuri_method", "monthly_method", "self_hua_mode",
                  "natal_convention", "rule_family", "compatibility_policy"):
        p.add_argument("--" + field.replace("_", "-"), choices=PipelineConfig.VALID[field],
                       default=PipelineConfig.VALID[field][0])
    p.add_argument("--sihua-overrides", type=json.loads, default={})
    p.add_argument("--allow-cross-star-pursuit", action="store_true")
    p.add_argument("--dir-basis", default="branch", choices=["branch", "stem"], help="大限顺逆阴阳基准")


def _chart(ns) -> Chart:
    return chart_from_datetime(
        ns.date, ns.gender, school=ns.school, longitude=ns.lon,
        true_solar=ns.true_solar, day_boundary=ns.day_boundary,
        year_divide=ns.year_divide, fix_leap=not ns.no_fix_leap,
        gender_direction_basis=ns.dir_basis, soul_star_method=ns.soul_star_method,
        sihua_overrides=ns.sihua_overrides, natal_convention=ns.natal_convention)


def _cfg(ns, chart):
    return PipelineConfig.from_chart(chart, liunian_divide=ns.liunian_divide,
                                     liuri_method=ns.liuri_method, monthly_method=ns.monthly_method,
                                     self_hua_mode=ns.self_hua_mode, rule_family=ns.rule_family,
                                     compatibility_policy=ns.compatibility_policy,
                                     zhui_lu_same_star=not ns.allow_cross_star_pursuit)


def cmd_chart(ns) -> None:
    c = _chart(ns)
    print(json.dumps(c.to_dict(), ensure_ascii=False, indent=2))


def cmd_fly(ns) -> None:
    c = _chart(ns)
    fg = FlyingGraph(c)
    # 解析宫位：宫职名或地支
    if ns.palace in c.palaces:
        branch = ns.palace
    else:
        branch = c.branch_by_name(ns.palace)
    if ns.mode == "zhuan_ji":
        tr = fg.zhuan_ji(branch, ns.first_hua, ns.depth)
    elif ns.mode == "zhui_ji":
        tr = fg.zhui_ji(branch, ns.depth)
    elif ns.mode == "zhui_lu":
        tr = fg.zhui_lu(branch, ns.depth, same_star=not ns.allow_cross_star_pursuit)
    else:
        tr = fg.du_zhuan_ji(branch, 2 if ns.depth is None else ns.depth)
    out = {"palace": c.palaces[branch].name, "branch": branch, "school": c.school,
           "trace": tr.to_dict()}
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_patterns(ns) -> None:
    c = _chart(ns)
    engine = Pipeline(c, _cfg(ns, c))
    ref = _dt(ns.ref).date() if ns.ref else ns.date.date()
    dec = engine.layer_facts(ref)[0]
    fg = engine.fg
    print(json.dumps({"decadal": dec.ganzhi, "decadal_soul": dec.soul,
                      "patterns": fg.patterns(dec.soul), "principles": fg.principle_checks(dec.soul)},
                     ensure_ascii=False, indent=2))


def cmd_scan(ns) -> None:
    c = _chart(ns)
    res = scan(c, ns.start, ns.end, cfg=_cfg(ns, c))
    if ns.json:
        print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(res.text(limit=ns.limit))
        print("\n=== 汇总 ===")
        print(json.dumps(res.summary, ensure_ascii=False, indent=2))


def cmd_graph(ns) -> None:
    c = _chart(ns)
    print(json.dumps(FlyingGraph(c).export_graph(), ensure_ascii=False, indent=2))


def cmd_serve(ns) -> None:
    from .api import serve
    options = {"root": ns.workspace} if ns.workspace else {}
    serve(host=ns.host, port=ns.port, open_browser=ns.open, **options)


def cmd_timeline(ns) -> None:
    from .fullscan import FullScan
    chart = _chart(ns)
    scan = FullScan(chart, ns.start, ns.end, cfg=_cfg(ns, chart))
    if ns.out:
        result = scan.save_hours(ns.out) if ns.hourly else scan.stream_save(ns.out)
    else:
        if ns.hourly:
            raise SystemExit("--hourly 需要 --out")
        months = {}
        for row in scan.stream():
            m = months.setdefault(row.date[:7], {"days": 0, "matching": 0})
            m["days"] += 1
            m["matching"] += bool(row.echo)
        result = {"months": months}
    print(json.dumps(result, ensure_ascii=False, indent=2))


def cmd_explain(ns) -> None:
    from .fullscan import FullScan
    from datetime import timedelta
    c = _chart(ns)
    fs = FullScan(c, ns.target - timedelta(days=ns.window), ns.target + timedelta(days=ns.window), cfg=_cfg(ns, c)).build()
    if ns.slot == "日":
        rec = fs.get(ns.target.isoformat())
        rec["context"] = fs.context(ns.target.isoformat(), ns.window)
    else:
        from .temporal import context
        hourly = SHICHEN.index(ns.slot)
        rows = [fs.pipeline.execute(ns.target + timedelta(days=i), hourly).to_dict()
                for i in range(-ns.window, ns.window + 1)]
        rec = rows[ns.window]
        rec["context"] = {"links": context(rows, ns.window, ns.window)}
    from .narrative import build as build_narrative, render as render_narrative
    rec["narrative"] = build_narrative(c, rec)
    if ns.json:
        print(json.dumps(rec, ensure_ascii=False, indent=2))
    else:
        e = rec["explanation"]
        print(f"【{rec['date']}】{c.palaces[rec['layers']['流日']['soul']].name} · L{rec['max_level']} {e['level_note']}")
        print("为何成象：")
        for w in e["why"] or ["—"]:
            print("  · " + w)
        print("限制条件：")
        for w in e["limits"] or ["—"]:
            print("  · " + w)
        print("前置条件（大限/流年同宫）：", "；".join(e["preconditions"]) or "—")
        lk = rec["context"]["links"]
        print(f"前后应期日：前 {lk['echo_before'][-3:]} 后 {lk['echo_after'][:3]}")
        if ns.narrative:
            print("\n" + render_narrative(rec["narrative"]))


def cmd_topics(ns) -> None:
    from .topics import list_topics
    print(json.dumps({"topics": list_topics()}, ensure_ascii=False, indent=2))


def cmd_topic(ns) -> None:
    from .topic_engine import TopicEngine
    c = _chart(ns)
    cfg = _cfg(ns, c)
    eng = TopicEngine(c, cfg)
    if ns.target is None:
        out = eng.natal_summary(ns.topic)
    else:
        pl = Pipeline(c, cfg)
        slot = SHICHEN.index(ns.slot) if ns.slot != "日" else None
        rec = pl.execute(ns.target, slot).to_dict()
        out = eng.activate(ns.topic, rec)
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_rules(ns) -> None:
    print(json.dumps({"coverage": rules_mod.coverage_summary(),
                      "variants": rules_mod.sihua_variant_report(),
                      "problems": rules_mod.verify_registry()},
                     ensure_ascii=False, indent=2))


def cmd_selfcheck(ns) -> None:
    c = _chart(ns)
    fg = FlyingGraph(c)
    checks = []
    checks.append({"name": "48条宫干飞化", "ok": len(fg.all_flights()) == 48,
                   "detail": len(fg.all_flights())})
    # 确定性
    c2 = _chart(ns)
    checks.append({"name": "同输入同输出", "ok": c.to_dict() == c2.to_dict()})
    # 转化链终止
    tr = fg.zhui_ji(c.soul, 6)
    checks.append({"name": "追忌链可终止", "ok": bool(tr.termination),
                   "detail": tr.termination})
    # 规则注册表
    problems = rules_mod.verify_registry()
    checks.append({"name": "规则注册表路径可解析", "ok": not problems, "detail": problems})
    print(json.dumps({"checks": checks}, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ziwei", description="确定性紫微斗数飞星推演内核")
    sub = p.add_subparsers(dest="cmd", required=True)

    pc = sub.add_parser("chart", help="排盘并输出 JSON")
    _add_birth_args(pc)
    pc.set_defaults(func=cmd_chart)

    pf = sub.add_parser("fly", help="飞化链追踪")
    _add_birth_args(pf)
    pf.add_argument("--palace", required=True, help="宫职名（命宫/财帛…）或地支（子…）")
    pf.add_argument("--mode", default="zhuan_ji",
                    choices=["zhuan_ji", "zhui_ji", "zhui_lu", "du_zhuan_ji"])
    pf.add_argument("--first-hua", default="禄", choices=list(C.HUA))
    pf.add_argument("--depth", type=int, help="图查询续飞预算；二／三度转忌指定 2 或 3")
    pf.set_defaults(func=cmd_fly)

    pp = sub.add_parser("patterns", help="忌星棋谱与理则审计（按某日的大限）")
    _add_birth_args(pp)
    pp.add_argument("--ref", default=None, help="参照日期 YYYY-MM-DD（默认出生日）")
    pp.set_defaults(func=cmd_patterns)

    ps = sub.add_parser("scan", help="区间逐日推演")
    _add_birth_args(ps)
    ps.add_argument("--start", required=True, type=_date)
    ps.add_argument("--end", required=True, type=_date)
    ps.add_argument("--limit", type=int, default=None)
    ps.add_argument("--json", action="store_true")
    ps.set_defaults(func=cmd_scan)

    pe = sub.add_parser("explain", help="某日或时辰的规则、证明和前后关联")
    _add_birth_args(pe)
    pe.add_argument("--target", required=True, type=_date)
    pe.add_argument("--slot", choices=["日", *SHICHEN], default="日")
    pe.add_argument("--window", type=int, default=15)
    pe.add_argument("--json", action="store_true")
    pe.add_argument("--narrative", action="store_true", help="输出十段式完整推演")
    pe.set_defaults(func=cmd_explain)

    pt = sub.add_parser("timeline", help="80 年时间轴预计算（可导出 JSON）")
    _add_birth_args(pt)
    pt.add_argument("--start", required=True, type=_date)
    pt.add_argument("--end", required=True, type=_date)
    pt.add_argument("--hourly", action="store_true", help="导出完整时辰记录，需指定 --out")
    pt.add_argument("--out", default=None)
    pt.set_defaults(func=cmd_timeline)

    pg = sub.add_parser("graph", help="导出飞化有向图 JSON（可视化数据）")
    _add_birth_args(pg)
    pg.set_defaults(func=cmd_graph)

    pv = sub.add_parser("serve", help="启动本地 HTTP API")
    pv.add_argument("--host", default="127.0.0.1")
    pv.add_argument("--port", type=int, default=8765)
    pv.add_argument("--workspace", help="本机工作区目录")
    pv.add_argument("--open", action="store_true", help="打开工作台页面")
    pv.set_defaults(func=cmd_serve)

    pti = sub.add_parser("topics", help="列出全部主题透镜")
    pti.set_defaults(func=cmd_topics)

    pto = sub.add_parser("topic", help="单一主题本命符号核；可选某日/时辰增量激活")
    _add_birth_args(pto)
    pto.add_argument("--topic", required=True, help="主题编号（topics 命令可查）")
    pto.add_argument("--target", type=_date, default=None, help="槽位日期 YYYY-MM-DD")
    pto.add_argument("--slot", choices=["日", *SHICHEN], default="日")
    pto.set_defaults(func=cmd_topic)

    pr = sub.add_parser("rules", help="技法覆盖统计与注册表自检")
    pr.set_defaults(func=cmd_rules)

    psc = sub.add_parser("selfcheck", help="引擎不变量自检")
    _add_birth_args(psc)
    psc.set_defaults(func=cmd_selfcheck)

    # 梁派飞星确定性专家系统新增命令（与 UI / API / MCP 100% 同源）
    pex = sub.add_parser("expert", help="梁派飞星全盘穷尽推理与18模块命理直断报告")
    pex.add_argument("--year", type=int, required=True)
    pex.add_argument("--month", type=int, required=True)
    pex.add_argument("--day", type=int, required=True)
    pex.add_argument("--hour", type=int, default=12)
    pex.add_argument("--minute", type=int, default=0)
    pex.add_argument("--gender", default="男", choices=["男", "女"])
    pex.add_argument("--lunar", action="store_true", help="按农历年月日输入")
    pex.add_argument("--leap", action="store_true", help="农历闰月")
    pex.add_argument("--ref", default=None, help="运限推算日期 YYYY-MM-DD")
    pex.add_argument("--palace", default=None, help="仅输出指定单宫直断")
    pex.add_argument("--markdown", action="store_true", help="输出 Markdown 全书报告")
    pex.add_argument("--compact", action="store_true", help="输出与 MCP analyze 完全一致的紧凑摘要 JSON")
    pex.set_defaults(func=cmd_expert)

    pmcp = sub.add_parser("mcp", help="启动本地只读 MCP 服务器（STDIO 或回环 HTTP）")
    pmcp.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    pmcp.add_argument("--host", default="127.0.0.1")
    pmcp.add_argument("--port", type=int, default=8766)
    pmcp.add_argument("--token", default=None)
    pmcp.set_defaults(func=cmd_mcp)

    pval = sub.add_parser("validate", help="执行三级实证核验（Tier A / Tier B / Tier C）")
    pval.add_argument("--tier", choices=["a", "b", "c", "all"], default="all")
    pval.set_defaults(func=cmd_validate)

    palm = sub.add_parser("almanac", help="每日/每月/每年全息直断与八大断大事本地裁决器（含智能AI升级闸门）")
    palm.add_argument("--year", type=int, required=True)
    palm.add_argument("--month", type=int, required=True)
    palm.add_argument("--day", type=int, required=True)
    palm.add_argument("--hour", type=int, default=12)
    palm.add_argument("--minute", type=int, default=0)
    palm.add_argument("--gender", default="男", choices=["男", "女"])
    palm.add_argument("--lunar", action="store_true", help="按农历出生年月日输入")
    palm.add_argument("--leap", action="store_true", help="农历闰月")
    palm.add_argument("--mode", choices=["daily", "monthly", "annual", "major", "ai_gate"], default="daily")
    palm.add_argument("--date", default=None, help="目标公历日 YYYY-MM-DD 或 YYYY-MM")
    palm.add_argument("--target-year", type=int, default=None, help="目标流年 YYYY")
    palm.add_argument("--event", default="entrepreneurship", help="断大事类型（entrepreneurship/career_move/real_estate/marriage_decision/divorce_crisis/major_investment/health_surgery/lawsuit_dispute）")
    palm.set_defaults(func=cmd_almanac)

    pchr = sub.add_parser("chronicle", help="一生全传深度直断（一生感情正缘与双向桃花雷达 / 一生财富搞钱赛道与八大限流年流月全传）")
    pchr.add_argument("--year", type=int, required=True)
    pchr.add_argument("--month", type=int, required=True)
    pchr.add_argument("--day", type=int, required=True)
    pchr.add_argument("--hour", type=int, default=12)
    pchr.add_argument("--minute", type=int, default=0)
    pchr.add_argument("--gender", default="男", choices=["男", "女"])
    pchr.add_argument("--lunar", action="store_true", help="按农历出生年月日输入")
    pchr.add_argument("--leap", action="store_true", help="农历闰月")
    pchr.add_argument("--scope", choices=["life_chronicle", "love_chronicle", "wealth_chronicle"], default="life_chronicle")
    pchr.add_argument("--focus-year", type=int, default=None, help="重点流年/流月起始年份（默认今年）")
    pchr.set_defaults(func=cmd_chronicle)

    return p


def cmd_expert(ns) -> None:
    from .liang.service import ZiweiExpertService
    svc = ZiweiExpertService()
    req = {
        "calendar_mode": "lunar" if ns.lunar else "solar",
        "year": ns.year, "month": ns.month, "day": ns.day,
        "hour": ns.hour, "minute": ns.minute, "gender": ns.gender,
        "is_leap_month": ns.leap,
    }
    if ns.compact:
        out = svc.mcp_analyze(req, reference_datetime=ns.ref)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return
    bundle = svc.compute_bundle(req, reference_datetime=ns.ref)
    if ns.palace:
        p_res = svc.mcp_query(result_id=bundle["result_id"], scope="palace", target=ns.palace)
        print(json.dumps(p_res, ensure_ascii=False, indent=2))
    elif ns.markdown:
        print(bundle["report"]["markdown"])
    else:
        print(json.dumps(bundle, ensure_ascii=False, indent=2))


def cmd_mcp(ns) -> None:
    from .mcp_server import main as mcp_main
    argv = ["--transport", ns.transport, "--host", ns.host, "--port", str(ns.port)]
    if ns.token:
        argv += ["--token", ns.token]
    mcp_main(argv)


def cmd_validate(ns) -> None:
    from .liang.verifier import (
        run_all_three_validation_tiers,
        run_tier_a_chart_validation,
        run_tier_b_rule_validation,
        run_tier_c_historical_evaluation,
    )
    if ns.tier == "a":
        res = run_tier_a_chart_validation()
    elif ns.tier == "b":
        res = run_tier_b_rule_validation()
    elif ns.tier == "c":
        res = run_tier_c_historical_evaluation()
    else:
        res = run_all_three_validation_tiers()
    print(json.dumps(res, ensure_ascii=False, indent=2))


def cmd_almanac(ns) -> None:
    from .liang.service import ZiweiExpertService
    svc = ZiweiExpertService()
    req = {
        "calendar_mode": "lunar" if ns.lunar else "solar",
        "year": ns.year, "month": ns.month, "day": ns.day,
        "hour": ns.hour, "minute": ns.minute, "gender": ns.gender,
        "is_leap_month": ns.leap,
    }
    bundle = svc.compute_bundle(req, reference_datetime=ns.date)
    rid = bundle["result_id"]
    scope_map = {
        "daily": ("daily_briefing", ns.date or ""),
        "monthly": ("monthly_panorama", ns.date or ""),
        "annual": ("annual_panorama", str(ns.target_year or "")),
        "major": ("major_decision", ns.event),
        "ai_gate": ("ai_escalation", ns.event),
    }
    sc, tgt = scope_map[ns.mode]
    res = svc.mcp_query(result_id=rid, scope=sc, target=tgt, start_date=ns.date, year=ns.target_year)
    print(json.dumps(res, ensure_ascii=False, indent=2))


def cmd_chronicle(ns) -> None:
    from .liang.service import ZiweiExpertService
    svc = ZiweiExpertService()
    req = {
        "calendar_mode": "lunar" if ns.lunar else "solar",
        "year": ns.year, "month": ns.month, "day": ns.day,
        "hour": ns.hour, "minute": ns.minute, "gender": ns.gender,
        "is_leap_month": ns.leap,
    }
    bundle = svc.compute_bundle(req)
    res = svc.mcp_query(result_id=bundle["result_id"], scope=ns.scope, year=ns.focus_year)
    print(json.dumps(res, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    ns = build_parser().parse_args(argv)
    ns.func(ns)
    return 0


if __name__ == "__main__":
    sys.exit(main())
