"""统一权威专家系统门面服务（UI / CLI / HTTP API / MCP Server 四端共用同一内核，Section 3, 12, 13, 14）。

保证：
1. 100% 跨端一致性：桌面 UI、命令行 CLI、本地 HTTP API 与 MCP Server 调用完全相同的确定性计算与缓存管线。
2. 双层确定性缓存：进程内有界字典（纳秒/微秒级宫位切换，P95 << 10ms）+ 本地 SQLite 压缩持久化缓存（跨会话复用，规则/配置变更自动失效）。
3. 极致省流渐进披露（Section 14）：先完成 100% 穷尽符号推理，再按稳定句柄（``res:...`` / ``conc:...`` / ``ev:...``）输出高密度摘要（约 1,000–2,500 tokens），完整保留冲突、未决项与全量底层证据访问入口。
"""
from __future__ import annotations

from collections import OrderedDict
from datetime import date as Date, datetime
from pathlib import Path
import time
from typing import Any

from .. import constants as C
from ..calendar import BirthData
from ..chart import Chart, build_chart, chart_from_lunar, chart_from_palace_grid
from .almanac import LiangAlmanacEngine, MAJOR_EVENT_SPECS
from .dsl import load_rules, rule_by_id, validate_ruleset
from .inference import LIANG_TOPIC_SPECS, QUESTION_SELECTION_GUIDES, LiangInferenceEngine
from .nlg import LiangNLGEngine
from .provenance import (
    QUESTION_RESOLUTION_LEDGER,
    load_source_registry,
    lookup_624_symbol,
    source_by_id,
    special_course_doctrines,
    star_definitions_map,
)
from .storage import WorkbenchStorage, compute_deterministic_cache_key
from .temporal import LiangTemporalEngine, TemporalConfig
from .verifier import (
    run_all_three_validation_tiers,
    run_tier_a_chart_validation,
    run_tier_b_rule_validation,
    run_tier_c_historical_evaluation,
    verify_chart_and_proofs,
)


def parse_chart_request(req: dict[str, Any]) -> tuple[Chart, dict[str, Any]]:
    """统一严格校验并解析排盘请求（支持公历 solar、直接农历 lunar、以及教学部分文字盘 grid 三种输入）。"""
    mode = str(
        req.get("calendar_mode")
        or req.get("mode")
        or ("grid" if "palace_grid" in req else ("lunar" if req.get("is_lunar") else "solar"))
    )
    gender = str(req.get("gender", "男"))
    if gender not in ("男", "女"):
        raise ValueError(f"性别必须为 '男' 或 '女'，收到: {gender!r}")

    school = str(req.get("school", "tongxing"))
    if school == "liang":
        school = "tongxing"
    if school not in C.SCHOOLS:
        raise ValueError(f"未知门派配置: {school!r}，可选 {sorted(C.SCHOOLS)}")

    day_boundary = str(req.get("day_boundary", "zi23"))
    year_divide = str(req.get("year_divide", "lunar"))
    leap_month_mode = req.get("leap_month_mode")
    fix_leap = bool(req.get("fix_leap", True))
    timezone_name = req.get("timezone_name")
    dst_policy = str(req.get("dst_policy", "off"))
    eot_method = str(req.get("eot_method", "spencer"))
    longitude = float(req["longitude"]) if req.get("longitude") not in (None, "") else None
    true_solar = bool(req.get("true_solar", False))
    sihua_overrides = req.get("sihua_overrides")
    fold = int(req.get("fold", 0))
    twin_mode = req.get("twin_mode")
    has_older_sib = bool(req.get("has_older_same_sex_sibling", False))
    twin_kind = str(req.get("twin_kind", "same_sex"))

    def _attach_meta(c: Chart, cp: dict[str, Any]) -> tuple[Chart, dict[str, Any]]:
        if twin_mode:
            c.meta["twin_mode"] = str(twin_mode)
            c.meta["has_older_same_sex_sibling"] = has_older_sib
            c.meta["twin_kind"] = twin_kind
            cp["twin_mode"] = str(twin_mode)
            cp["has_older_same_sex_sibling"] = has_older_sib
            cp["twin_kind"] = twin_kind
        return c, cp

    if mode == "grid":
        ystem = str(req["birth_year_stem"])
        ybranch = str(req.get("birth_year_branch", "子"))
        ch = chart_from_palace_grid(
            req["palace_grid"],
            birth_year_stem=ystem,
            birth_year_branch=ybranch,
            gender=gender,
            school=school,
            fixture_id=str(req.get("fixture_id", "")),
        )
        canon_params = {
            "mode": "grid", "birth_year_stem": ystem, "birth_year_branch": ybranch,
            "gender": gender, "school": school, "palace_grid": req["palace_grid"],
        }
        return _attach_meta(ch, canon_params)

    if mode == "lunar":
        ly = int(req["year"])
        lm = int(req["month"])
        ld = int(req["day"])
        hh = int(req.get("hour", 12))
        mm = int(req.get("minute", 0))
        is_leap = bool(req.get("is_leap_month", False))
        late_zi = bool(req.get("late_zi", hh == 23))
        if not (1901 <= ly <= 2099):
            raise ValueError("农历年份须在 1901..2099 范围内")
        ch = chart_from_lunar(
            ly, lm, ld, hh, mm, gender,
            is_leap_month=is_leap, late_zi=late_zi,
            longitude=longitude, true_solar=true_solar,
            day_boundary=day_boundary, year_divide=year_divide,
            fix_leap=fix_leap, leap_month_mode=leap_month_mode,
            timezone_name=timezone_name, dst_policy=dst_policy,
            eot_method=eot_method, school=school, sihua_overrides=sihua_overrides,
        )
        canon_params = {
            "mode": "lunar", "year": ly, "month": lm, "day": ld, "hour": hh, "minute": mm,
            "is_leap_month": is_leap, "late_zi": late_zi, "gender": gender, "school": school,
            "day_boundary": day_boundary, "year_divide": year_divide, "fix_leap": fix_leap,
            "leap_month_mode": leap_month_mode, "timezone_name": timezone_name,
            "dst_policy": dst_policy, "eot_method": eot_method, "fold": fold,
            "longitude": longitude, "true_solar": true_solar, "sihua_overrides": sihua_overrides,
        }
        return _attach_meta(ch, canon_params)

    # 公历模式：兼容 iso / datetime / year-month-day
    iso_str = req.get("datetime") or req.get("iso")
    if iso_str:
        s_raw = str(iso_str).strip().replace(" ", "T")
        if len(s_raw) == 10:
            s_raw += "T12:00:00"
        elif len(s_raw) == 16:
            s_raw += ":00"
        dt = datetime.fromisoformat(s_raw)
    else:
        dt = datetime(
            int(req["year"]), int(req["month"]), int(req["day"]),
            int(req.get("hour", 12)), int(req.get("minute", 0)),
        )
    if not (1901 <= dt.year <= 2099):
        raise ValueError("公历年份须在 1901..2099 范围内")

    bd = BirthData(
        dt, gender=gender, longitude=longitude, true_solar=true_solar,
        day_boundary=day_boundary, year_divide=year_divide, fix_leap=fix_leap,
        leap_month_mode=leap_month_mode, timezone_name=timezone_name,
        dst_policy=dst_policy, eot_method=eot_method, fold=fold,
    )
    ch = build_chart(bd, school=school, sihua_overrides=sihua_overrides)
    canon_params = {
        "mode": "solar", "iso": dt.strftime("%Y-%m-%dT%H:%M:%S"), "gender": gender, "school": school,
        "day_boundary": day_boundary, "year_divide": year_divide, "fix_leap": fix_leap,
        "leap_month_mode": leap_month_mode, "timezone_name": timezone_name,
        "dst_policy": dst_policy, "eot_method": eot_method, "fold": fold,
        "longitude": longitude, "true_solar": true_solar, "sihua_overrides": sihua_overrides,
    }
    return _attach_meta(ch, canon_params)


def parse_temporal_config(raw: dict[str, Any] | None) -> TemporalConfig:
    if not raw:
        return TemporalConfig()
    return TemporalConfig(
        liunian_divide=str(raw.get("liunian_divide", "lunar")),
        monthly_method=str(raw.get("monthly_method", "yinfang")),
        leap_month_mode=str(raw.get("leap_month_mode", "strict_liang_unsupported")),
        liuri_method=str(raw.get("liuri_method", "liang_from_month")),
        liushi_method=str(raw.get("liushi_method", "day_soul")),
        day_boundary=str(raw.get("day_boundary", "zi23")),
        temporal_stem_mode=str(raw.get("temporal_stem_mode", "natal_palace_stem")),
        day_hour_stem_mode=str(raw.get("day_hour_stem_mode", "liang_p130_return")),
        include_xiaoxian=bool(raw.get("include_xiaoxian", True)),
    )


class ZiweiExpertService:
    """线程安全的梁派飞星专家引擎统一服务实例。"""

    def __init__(self, db_path: Path | str | None = None, *, mem_cache_size: int = 64):
        self.storage = WorkbenchStorage(db_path)
        if str(self.storage.db_path) == ":memory:":
            self.rust_db_path = ":memory:"
        else:
            self.rust_db_path = str(self.storage.db_path.with_name("rust_full_life_v1.sqlite3"))
        self._mem_cache: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._mem_limit = mem_cache_size

    def _mem_get(self, key: str) -> dict[str, Any] | None:
        val = self._mem_cache.get(key)
        if val is not None:
            self._mem_cache.move_to_end(key)
            self.storage.cache_hits += 1
        return val

    def _mem_put(self, key: str, val: dict[str, Any]) -> None:
        self._mem_cache[key] = val
        self._mem_cache.move_to_end(key)
        while len(self._mem_cache) > self._mem_limit:
            self._mem_cache.popitem(last=False)

    def invalidate_caches(self) -> int:
        self._mem_cache.clear()
        return self.storage.invalidate_all_cache()

    # ------------------------------------------------------------------
    # 核心权威计算包（完整静态盘 + 穷尽符号推理 + 18模块报告 + 六层时间快照）
    # ------------------------------------------------------------------
    def compute_bundle(
        self,
        chart_req: dict[str, Any],
        *,
        reference_datetime: str | None = None,
        temporal_cfg_raw: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        chart, canon_params = parse_chart_request(chart_req)
        tcfg = parse_temporal_config(temporal_cfg_raw)
        ref_dt = reference_datetime or Date.today().isoformat()

        cache_key = compute_deterministic_cache_key(
            "bundle",
            canon_params,
            school_config={"school": canon_params.get("school", "tongxing")},
            temporal_config=tcfg.to_dict(),
            extra={"ref_dt": ref_dt},
        )
        hit = self._mem_get(cache_key)
        if hit is not None:
            return {**hit, "cache_hit": "memory", "elapsed_ms": round((time.perf_counter() - t0) * 1000, 3)}

        db_hit = self.storage.get_cached(cache_key)
        if db_hit is not None:
            self._mem_put(cache_key, db_hit)
            return {**db_hit, "cache_hit": "sqlite", "elapsed_ms": round((time.perf_counter() - t0) * 1000, 3)}

        inf_eng = LiangInferenceEngine(chart)
        temp_eng = LiangTemporalEngine(chart, inf_eng, tcfg)
        temp_snap = temp_eng.analyze_date(ref_dt)
        inf_res = inf_eng.run_all(active_temporal=temp_snap)
        nlg_eng = LiangNLGEngine(chart, inf_res, temp_snap)
        full_report = nlg_eng.generate_full_report()
        verification = verify_chart_and_proofs(chart, inf_res)
        chronicle = getattr(nlg_eng, "full_chronicle", {})

        bundle = {
            "result_id": cache_key,
            "engine_version": C.ENGINE_VERSION,
            "ruleset_version": C.RULESET_VERSION,
            "canon_params": canon_params,
            "chart": chart.to_dict(),
            "inference": inf_res,
            "temporal": temp_snap,
            "chronicle": chronicle,
            "report": full_report,
            "verification": verification,
        }
        self.storage.put_cached(cache_key, "bundle", bundle)
        self._mem_put(cache_key, bundle)
        return {**bundle, "cache_hit": "miss", "elapsed_ms": round((time.perf_counter() - t0) * 1000, 3)}

    def get_bundle_by_id(self, result_id: str) -> dict[str, Any]:
        hit = self._mem_get(result_id)
        if hit is not None:
            return hit
        db_hit = self.storage.get_cached(result_id)
        if db_hit is not None:
            self._mem_put(result_id, db_hit)
            return db_hit
        raise KeyError(f"未找到缓存句柄 {result_id!r}（可能因版本升级已失效，请重新调用 analyze）")

    # ------------------------------------------------------------------
    # MCP & 高效渐进披露四大标准接口：analyze / query / explain / verify
    # ------------------------------------------------------------------
    def mcp_analyze(
        self,
        chart_req: dict[str, Any],
        *,
        reference_datetime: str | None = None,
        topic: str | None = None,
        temporal_cfg_raw: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """1. analyze：完成全盘 100% 穷尽推理，返回高密度结构化结论与稳定证据句柄（约 1,200–2,200 tokens）。"""
        bundle = self.compute_bundle(chart_req, reference_datetime=reference_datetime, temporal_cfg_raw=temporal_cfg_raw)
        ch = bundle["chart"]
        inf = bundle["inference"]
        temp = bundle["temporal"]

        topics_view = {}
        target_topics = [topic] if (topic and topic in inf["topics"]) else list(inf["topics"].keys())
        for tid in target_topics:
            t = inf["topics"][tid]
            topics_view[tid] = {
                "title": t["liang_title"],
                "state": t["state"],
                "grade": t["pattern_grade"],
                "max_lu": t["auspicious"]["max_lu_chain"],
                "max_ji": t["inauspicious"]["max_ji_count"],
                "ji_axes": sorted({ax for s in t["inauspicious"]["structures"] for ax in s["two_ends_axes"]}),
            }

        supported_handles = [
            f"{c['conclusion_id']}|{c['rule_id']}|{c['polarity']}"
            for c in inf["conclusions"]
            if c["state"] == "SUPPORTED" and c["rule_id"] not in ("LR-001", "LR-002", "LR-003", "LR-004")
        ]
        unknown_disclosures = [
            f"{c['rule_id']}:{c['state']}({c['rule_title']})"
            for c in inf["conclusions"]
            if c["state"] == "UNKNOWN"
        ]

        # 跨四大主题（家道/健康/婚姻/事业）轮询交错抽取，杜绝字典序截断吞没排在末位的事业断语
        sf_groups = list(inf["special_formulas"].values())
        interleaved_special: list[str] = []
        max_grp_len = max((len(g) for g in sf_groups), default=0)
        for idx in range(max_grp_len):
            for grp in sf_groups:
                if idx < len(grp):
                    v = grp[idx]
                    interleaved_special.append(f"{v['code']}: {v['verdict']}")
        max_special_cap = 12

        return {
            "result_id": bundle["result_id"],
            "engine_version": bundle["engine_version"],
            "ruleset_version": bundle["ruleset_version"],
            "completeness": inf["completeness"],
            "evaluated_rules": inf["evaluated_rule_count"],
            "unique_evidence_count": inf["unique_evidence_count"],
            "total_graph_edges": inf.get("total_graph_edges", inf["unique_evidence_count"]),
            "referenced_evidence_count": inf.get("referenced_evidence_count", 0),
            "cache_hit": bundle["cache_hit"],
            "elapsed_ms": bundle["elapsed_ms"],
            "chart_summary": {
                "year_ganzhi": ch["year_ganzhi"],
                "gender": bundle["canon_params"]["gender"],
                "lunar": ch["birth"]["lunar"],
                "soul_branch": ch["soul_branch"],
                "body_branch": ch["body_branch"],
                "ju_name": ch["ju_name"],
                "laiyin": ch["laiyin"],
                "sihua": ch["sihua"],
            },
            "special_verdicts": interleaved_special[:max_special_cap],
            "special_verdicts_total": len(interleaved_special),
            "special_verdicts_truncated": max(0, len(interleaved_special) - max_special_cap),
            "topics": topics_view,
            "temporal_snapshot": {
                "datetime": temp["datetime"],
                "virtual_age": temp["virtual_age"],
                "decadal": f"{temp['positions']['decadal'].get('soul_branch')}({temp['positions']['decadal'].get('overlaps_natal_palace')})",
                "annual": f"{temp['positions']['annual'].get('soul_branch')}({temp['positions']['annual'].get('overlaps_natal_palace')})",
                "monthly": (
                    f"{temp['positions']['monthly'].get('soul_branch')}({temp['positions']['monthly'].get('overlaps_natal_palace')})"
                    if temp["positions"]["monthly"].get("available") else "UNKNOWN_LEAP_MONTH"
                ),
                "daily_branch": temp["positions"]["daily"].get("soul_branch"),
                "hourly_branch": temp["positions"]["hourly"].get("soul_branch"),
                "stable_triggers": [x["summary"] for x in temp["pattern_breakdown"]["stable_configurations"]],
                "opposing_triggers": [x["summary"] for x in temp["pattern_breakdown"]["opposing_conditions"]],
            },
            "conflicts": [
                f"{x['conclusion_id']}|{x['rule_id']}|{x['topic_scope']}"
                for x in inf["conflicts"]
            ],
            "unknown_and_unsupported": unknown_disclosures,
            "conclusions_page": {
                "supported_total": len(supported_handles),
                "items": supported_handles[:12],
                "expand_hint": "用 query(result_id, scope='palace'|'topic'|'temporal_date') 或 explain(target_id, result_id) 展开证明链。",
            },
            "verification_ok": bundle["verification"]["ok"],
        }

    def mcp_query(
        self,
        *,
        result_id: str | None = None,
        chart_req: dict[str, Any] | None = None,
        scope: str = "palace",
        target: str = "命宫",
        start_date: str | None = None,
        end_date: str | None = None,
        year: int | None = None,
        offset: int = 0,
        limit: int = 25,
        temporal_cfg_raw: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """2. query：按需增量查询单宫直断、飞化链、六层日/时/年扫描、624象或本地 FTS5 规则知识库。"""
        if scope == "knowledge_search":
            hits = self.storage.search_knowledge(target, limit=min(max(1, limit), 50))
            return {"scope": scope, "query": target, "count": len(hits), "items": hits}
        if scope == "symbol_624":
            # target 格式 "birth::命宫:禄" 或 "flight:夫妻:田宅:禄" 或 "self:福德:忌"
            parts = target.split(":")
            if len(parts) == 3 and parts[0] in ("birth", "self"):
                return lookup_624_symbol(parts[0], parts[1], parts[1], parts[2])
            if len(parts) == 4:
                return lookup_624_symbol(parts[0], parts[1], parts[2], parts[3])
            raise ValueError("symbol_624 查询格式应为 'birth:宫名:化' / 'self:宫名:化' / 'flight:源宫:落宫:化'")

        bundle = self.get_bundle_by_id(result_id) if result_id else self.compute_bundle(chart_req or {}, temporal_cfg_raw=temporal_cfg_raw)
        ch_obj, _ = parse_chart_request(bundle["canon_params"])
        inf = bundle["inference"]
        tcfg = parse_temporal_config(temporal_cfg_raw)

        if scope == "palace":
            nlg = LiangNLGEngine(ch_obj, inf, bundle["temporal"])
            return {"result_id": bundle["result_id"], "palace": nlg.explain_palace(target)}

        if scope == "conclusions":
            items = inf["conclusions"][offset: offset + limit]
            return {"result_id": bundle["result_id"], "total": len(inf["conclusions"]), "offset": offset, "limit": limit, "items": items}

        if scope == "topic":
            if target not in inf["topics"]:
                raise ValueError(f"未知主题 {target!r}，可选 {sorted(inf['topics'])}")
            return {"result_id": bundle["result_id"], "topic": inf["topics"][target]}

        if scope in ("temporal_date", "temporal_range", "scan_year_daily", "scan_year_hourly", "scan_multi_year"):
            te = LiangTemporalEngine(ch_obj, LiangInferenceEngine(ch_obj), tcfg)
            if scope == "temporal_date":
                return {"result_id": bundle["result_id"], "temporal": te.analyze_date(target)}
            if scope == "temporal_range":
                res = te.analyze_range(start_date or Date.today().isoformat(), end_date or Date.today().isoformat())
                res["days"] = res["days"][offset: offset + limit]
                return {"result_id": bundle["result_id"], "range": res}
            if scope == "scan_year_daily":
                yr = int(year or Date.today().year)
                res = te.scan_year_daily(yr)
                res["days_page"] = res["days"][offset: offset + limit]
                del res["days"]
                return {"result_id": bundle["result_id"], "yearly_daily_scan": res}
            if scope == "scan_year_hourly":
                yr = int(year or Date.today().year)
                return {"result_id": bundle["result_id"], "yearly_hourly_scan": te.scan_year_hourly(yr, include_hourly_rows=False)}
            if scope == "scan_multi_year":
                y0 = int(start_date or ch_obj.birth.lunar_year)
                y1 = int(end_date or (y0 + 79))
                return {"result_id": bundle["result_id"], "multi_year_scan": te.scan_multi_year(y0, y1)}

        if scope == "report_module":
            mods = bundle["report"]["modules"]
            if target not in mods:
                raise ValueError(f"未知报告模块 {target!r}，可选 {list(mods)}")
            return {"result_id": bundle["result_id"], "module": mods[target]}

        if scope == "calibration":
            return {"result_id": bundle["result_id"], "calibration": inf.get("calibration", {})}
        if scope == "relatives":
            return {"result_id": bundle["result_id"], "borrowed_relatives": (inf.get("calibration") or {}).get("borrowed_relatives", {})}
        if scope == "yangzhai":
            return {"result_id": bundle["result_id"], "yangzhai_layout": (inf.get("calibration") or {}).get("yangzhai_layout", {})}
        if scope == "classical_patterns":
            return {"result_id": bundle["result_id"], "classical_patterns": (inf.get("calibration") or {}).get("classical_patterns", {})}
        if scope == "special_formulas":
            return {"result_id": bundle["result_id"], "special_formulas": inf.get("special_formulas", {})}

        if scope in ("rust_full_life", "rust_day", "rust_master_book"):
            cparams = bundle["canon_params"]
            if cparams.get("mode") in ("grid", "partial_palace_grid") or "palace_grid" in cparams:
                return {
                    "result_id": bundle["result_id"],
                    "available": False,
                    "reason": "当前为无公历生辰坐标之局部教学夹具盘，不生成85年公历/农历逐日编年。",
                }
            from ..rust_bridge import get_rust_engine
            reng = get_rust_engine()
            if scope == "rust_full_life":
                fl = reng.compile_full_life(cparams, self.rust_db_path)
                return {"result_id": bundle["result_id"], "available": True, "full_life": fl}
            if scope == "rust_day":
                dt_iso = target if (target and "-" in target) else (start_date or Date.today().isoformat())
                dd = reng.query_day(cparams, dt_iso, self.rust_db_path)
                return {"result_id": bundle["result_id"], "available": True, "day_detail": dd}
            fmt = "html" if target == "html" else "markdown"
            natal_md = bundle["report"]["markdown"]
            mb = reng.export_master_book(cparams, natal_18_md=natal_md, fmt=fmt, db_path=self.rust_db_path)
            return {"result_id": bundle["result_id"], "available": True, "master_book": mb}

        if scope in ("life_chronicle", "love_chronicle", "wealth_chronicle"):
            from .chronicle import LiangLifeChronicleEngine
            fy = int(year or (target if (target and target.isdigit()) else Date.today().year))
            ce = LiangLifeChronicleEngine(ch_obj, inf, tcfg)
            if scope == "love_chronicle":
                return {"result_id": bundle["result_id"], "love_chronicle": ce.build_love_chronicle(start_year=fy)}
            if scope == "wealth_chronicle":
                return {"result_id": bundle["result_id"], "wealth_chronicle": ce.build_wealth_chronicle(focus_year=fy)}
            return {"result_id": bundle["result_id"], "chronicle": ce.build_full_chronicle(focus_year=fy)}

        if scope in ("daily_briefing", "monthly_panorama", "annual_panorama", "major_decision", "ai_escalation"):
            alm = LiangAlmanacEngine(ch_obj, inf, tcfg)
            if scope == "daily_briefing":
                d_target = target if (target and "-" in target) else (start_date or Date.today().isoformat())
                return {"result_id": bundle["result_id"], "daily_briefing": alm.daily_briefing(d_target)}
            if scope == "monthly_panorama":
                if target and "-" in target and len(target) >= 7:
                    y_m = target.split("-")
                    yr_v, mo_v = int(y_m[0]), int(y_m[1])
                else:
                    yr_v = int(year or Date.today().year)
                    mo_v = int(target) if (target and target.isdigit()) else Date.today().month
                return {"result_id": bundle["result_id"], "monthly_panorama": alm.monthly_panorama(yr_v, mo_v)}
            if scope == "annual_panorama":
                yr_v = int(year or (target if (target and target.isdigit()) else Date.today().year))
                return {"result_id": bundle["result_id"], "annual_panorama": alm.annual_panorama(yr_v)}
            if scope == "major_decision":
                ev_type = target if target in MAJOR_EVENT_SPECS else "entrepreneurship"
                d_target = start_date or Date.today().isoformat()
                return {"result_id": bundle["result_id"], "major_decision": alm.adjudicate_major_event(ev_type, d_target)}
            if scope == "ai_escalation":
                ev_type = target if target in MAJOR_EVENT_SPECS else None
                d_target = start_date or Date.today().isoformat()
                return {"result_id": bundle["result_id"], "ai_escalation": alm.evaluate_ai_escalation(context="general", target_date=d_target, event_type=ev_type)}

        raise ValueError(f"未知 query scope: {scope!r}")

    def mcp_explain(
        self,
        target_id: str,
        *,
        result_id: str | None = None,
        chart_req: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """3. explain：将任意结论句柄（conc:...）、证据句柄（ev:...）、规则编号（LR-...）或链标识展开为完整规则证明链与一手文献引用。"""
        rules_map = rule_by_id()
        sources_map = source_by_id()

        if target_id in rules_map and not result_id and not chart_req:
            spec = rules_map[target_id]
            return {
                "kind": "rule_definition",
                "rule": spec.to_dict(),
                "source": sources_map.get(spec.source_id),
            }

        bundle = self.get_bundle_by_id(result_id) if result_id else self.compute_bundle(chart_req or {})
        inf = bundle["inference"]

        if target_id.startswith("ev:"):
            ev = inf["evidence_store"].get(target_id)
            if ev is None:
                raise KeyError(f"未找到证据编号: {target_id}")
            sym = None
            if ev.get("origin_kind") == "birth" and ev.get("target_palace"):
                sym = lookup_624_symbol("birth", "", ev["target_palace"], ev["hua"])
            elif ev.get("origin_kind") == "palace" and ev.get("target_palace"):
                sym = lookup_624_symbol("self" if ev["is_self"] else "flight", ev["source_palace"], ev["target_palace"], ev["hua"])
            return {"kind": "evidence_detail", "result_id": bundle["result_id"], "evidence": ev, "course_624": sym}

        if target_id.startswith("lu_chain/") or target_id in inf["lu_chains"]:
            key = target_id.split("/", 1)[1] if target_id.startswith("lu_chain/") else target_id
            chain = inf["lu_chains"][key]
            return {
                "kind": "auspicious_chain_proof",
                "result_id": bundle["result_id"],
                "chain": chain,
                "expanded_evidence": [inf["evidence_store"][eid] for eid in chain["evidence_ids"] if eid in inf["evidence_store"]],
            }

        if target_id.startswith("ji_chain/") or target_id in inf["ji_chains"]:
            key = target_id.split("/", 1)[1] if target_id.startswith("ji_chain/") else target_id
            chain = inf["ji_chains"][key]
            return {
                "kind": "inauspicious_chain_proof",
                "result_id": bundle["result_id"],
                "chain": chain,
                "expanded_evidence": [inf["evidence_store"][eid] for eid in chain["evidence_ids"] if eid in inf["evidence_store"]],
            }

        # 查找结论 conc:... 或按 rule_id 查找当盘结论
        for c in inf["conclusions"]:
            if c["conclusion_id"] == target_id or c["rule_id"] == target_id:
                spec = rules_map.get(c["rule_id"])
                ch_obj, _ = parse_chart_request(bundle["canon_params"])
                bproof = LiangInferenceEngine(ch_obj).verify_conclusion_backward(c)
                return {
                    "kind": "conclusion_proof_dag",
                    "result_id": bundle["result_id"],
                    "conclusion": c,
                    "rule_spec": spec.to_dict() if spec else None,
                    "expanded_evidence": [inf["evidence_store"][eid] for eid in c["evidence_ids"] if eid in inf["evidence_store"]],
                    "source": sources_map.get(c["source_id"]),
                    "backward_verification": bproof,
                }

        raise KeyError(f"未找到可展开的目标标识: {target_id!r}")

    def mcp_verify(
        self,
        *,
        result_id: str | None = None,
        chart_req: dict[str, Any] | None = None,
        include_suite: str = "chart_proof",
    ) -> dict[str, Any]:
        """4. verify：独立校验命盘几何不变量、后向证明树有效性与三级验证基准。"""
        out: dict[str, Any] = {
            "engine_version": C.ENGINE_VERSION,
            "ruleset_version": C.RULESET_VERSION,
            "ruleset_static_check": validate_ruleset(load_rules()),
        }
        if result_id or chart_req:
            bundle = self.get_bundle_by_id(result_id) if result_id else self.compute_bundle(chart_req or {})
            out["result_id"] = bundle["result_id"]
            out["chart_and_proof_verification"] = bundle["verification"]

        if include_suite in ("tier_a", "all_tiers"):
            out["tier_a"] = run_tier_a_chart_validation()
        if include_suite in ("tier_b", "all_tiers"):
            out["tier_b"] = run_tier_b_rule_validation()
        if include_suite in ("tier_c", "all_tiers"):
            tc = run_tier_c_historical_evaluation()
            out["tier_c"] = {k: v for k, v in tc.items() if k != "records"}
        return out
