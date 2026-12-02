"""本地 JSON API（stdlib http.server，无第三方依赖）。

第五轮缺陷 11 修复：**所有端点统一走 pipeline.Pipeline（唯一推演口径）**。
此前：
- ``/timeline`` 走 FastScan（仅时间轴索引，无规则）
- ``/scan``    走旧 Scan（独立内核，口径与 fullscan 不同）
现两者统一经由 ``FullScan``／``Pipeline``，输出形状一致。

端点：
  GET  /                      离线单页界面（web/index.html）
  GET  /health
  POST /chart    {"date":"2000-06-15 12:00","gender":"男","lon":120.0,"true_solar":true}
  POST /fly      {..., "palace":"命宫","mode":"zhui_ji","depth":3}
  POST /patterns {..., "ref":"2026-11-27"}
  POST /scan     {..., "start":"2026-11-24","end":"2026-12-07"}
  POST /timeline {..., "start":...,"end":...}
  POST /detail   {..., "date":"2026-11-27","window":15}
  POST /find     {..., "rule":"D12"} 或 {"signal":{...}}
  POST /graph    {...}
  POST /explain  {..., "date":"..."}   十段式叙述
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socketserver import TCPServer
from threading import Lock, Thread
from urllib.parse import parse_qs, urlsplit
from pathlib import Path
import gzip
import logging

from .calendar import SHICHEN
from .horizon import Horizon, DEFAULT_ROOT, anniversary

from .chart import chart_from_datetime
from .feixing import FlyingGraph
from .fullscan import FullScan
from .pipeline import Pipeline, PipelineConfig
from .config import CONFIG_SCOPE, FAMILY_KIND, FAMILY_LABELS, COMBINED_FAMILY
from . import constants as C
from . import references, relationship, xiang
from . import ontology, registry, report, orchestrator, case_library, llm_policy, handlers


def _cfg_from(payload: dict, chart) -> PipelineConfig:
    """从请求体读取全部口径参数（每个都真正进入计算）。"""
    base = dict(sihua=payload.get("school", chart.school),
                sihua_overrides=tuple(tuple(x) for x in (payload.get("sihua_overrides") or ())),
                liuri_method=payload.get("liuri_method", "zhi"),
                liunian_divide=payload.get("liunian_divide", "lunar"),
                monthly_method=payload.get("monthly_method", "doujun"),
                day_boundary=payload.get("day_boundary", chart.birth.day_boundary),
                year_divide=payload.get("year_divide", chart.birth.year_divide),
                self_hua_mode=payload.get("self_hua_mode", "strict"),
                zhui_lu_same_star=payload.get("zhui_lu_same_star", True),
                soul_star_method=payload.get("soul_star_method", "auto"),
                natal_convention=payload.get("natal_convention", "auto"),
                rule_family=payload.get("rule_family", "compiled"),
                compatibility_policy=payload.get("compatibility_policy", "documented"))
    return PipelineConfig(**base)


def _chart(payload: dict):
    dt = datetime.strptime(payload.get("date", "2000-01-01 12:00"), "%Y-%m-%d %H:%M")
    return chart_from_datetime(
        dt, payload.get("gender", "男"), school=payload.get("school", "tongxing"),
        longitude=payload.get("lon"), true_solar=payload.get("true_solar", False),
        day_boundary=payload.get("day_boundary", "zi23"),
        year_divide=payload.get("year_divide", "lunar"),
        fix_leap=payload.get("fix_leap", True),
        soul_star_method=payload.get("soul_star_method", "auto"),
        sihua_overrides=dict(payload.get("sihua_overrides") or ()),
        natal_convention=payload.get("natal_convention", "auto"))


def _timeline(payload: dict) -> dict:
    """时间轴：**统一引擎**逐日推演后按月聚合（第五轮缺陷 11：不再走 FastScan）。"""
    c = _chart(payload)
    cfg = _cfg_from(payload, c)
    start = date.fromisoformat(payload["start"]) if payload.get("start") else c.birth.input_solar.date()
    end = date.fromisoformat(payload["end"]) if payload.get("end") else anniversary(start) - timedelta(days=1)
    fs = FullScan(c, start, end, cfg=cfg)
    months: dict[str, dict] = {}
    for r in fs.stream(with_explain=False):
        key = r.date[:7]
        m = months.setdefault(key, {"m": key, "days": 0, "formed": 0, "L": 0, "echo": {}})
        m["days"] += 1
        m["L"] = max(m["L"], r.max_level)
        if r.echo:
            m["formed"] += 1
            for e in r.echo:
                m["echo"][e] = m["echo"].get(e, 0) + 1
    rows = [{"m": v["m"], "d": v["days"], "f": v["formed"], "L": v["L"],
             "top": sorted(v["echo"].items(), key=lambda x: -x[1])[:3]} for v in months.values()]
    return {"stats": {"days": sum(m["d"] for m in rows), "formed": sum(m["f"] for m in rows)}, "months": rows}


def _detail(payload: dict) -> dict:
    """单日完整象义：统一引擎 + 前后关联 + 十段式叙述。"""
    birth = dict(payload)
    birth["date"] = payload.get("birth", payload.get("date"))
    c = _chart(birth)
    cfg = _cfg_from(payload, c)
    d = date.fromisoformat(payload["date"])
    window = min(31, max(0, int(payload.get("window", 15))))
    fs = FullScan(c, d - timedelta(days=window), d + timedelta(days=window), cfg=cfg).build()
    rec = fs.get(d.isoformat())
    if payload.get("slot", "日") != "日":
        from .temporal import context
        hourly = SHICHEN.index(payload["slot"])
        rows = [fs.pipeline.execute(d + timedelta(days=i), hourly).to_dict()
                for i in range(-window, window + 1)]
        rec = rows[window]
        rec["context"] = {"links": context(rows, window, window)}
    else:
        rec["context"] = fs.context(d.isoformat(), window)
    rec["birth"] = {"soul": fs.chart.soul, "ju": fs.chart.ju_name, "school": C.SCHOOLS[fs.chart.school]}
    rec["narrative"] = (rec.get("explanation") or {}).get("narrative", {})
    return rec


def _scan(payload: dict) -> dict:
    """区间推演：统一引擎（第五轮缺陷 11：不再走旧 Scan 内核）。"""
    c = _chart(payload)
    cfg = _cfg_from(payload, c)
    s = date.fromisoformat(payload["start"])
    e = date.fromisoformat(payload["end"])
    fs = FullScan(c, s, e, cfg=cfg).build()
    return {"stats": fs.stats(), "records": [r.to_dict() for r in fs.records]}


def _find(payload: dict) -> dict:
    """全时间域反查：规则 / 星 / 宫位 在区间内的命中日。"""
    birth = dict(payload)
    birth["date"] = payload.get("birth", payload.get("date"))
    c = _chart(birth)
    cfg = _cfg_from(payload, c)
    start = date.fromisoformat(payload["start"])
    end = date.fromisoformat(payload["end"])
    fs = FullScan(c, start, end, cfg=cfg).build(with_explain=False)
    out = {"stats": fs.stats()}
    if payload.get("rule"):
        out["dates"] = fs.find_rule(payload["rule"])
    if payload.get("signal"):
        sig = payload["signal"]
        out["dates"] = fs.find_signal(sig.get("layer", "流日"), sig.get("hua", "忌"),
                                      sig.get("star"), sig.get("target_name"))
    return out


def _explain(payload: dict) -> dict:
    """十段式纯算法叙述（统一引擎口径）。"""
    birth = dict(payload)
    birth["date"] = payload.get("birth", payload.get("date"))
    c = _chart(birth)
    cfg = _cfg_from(payload, c)
    d = date.fromisoformat(payload["date"])
    pl = Pipeline(c, cfg)
    requested = payload.get("slot", "日")
    rec = pl.execute(d, SHICHEN.index(requested) if requested != "日" else None).to_dict()
    from .narrative import render
    narr = rec["explanation"]["narrative"]
    return {"date": rec["date"], "narrative": narr, "text": render(narr),
            "combos": rec["combos"], "rules": rec["rules"], "proof": rec["proof"]}


def _dispatch(path: str, payload: dict) -> dict:
    from .runtime_coverage import track
    track("T071", fired=True, proof=False, scope="API")
    if path == "/health":
        return {"ok": True, "engine": "ziwei-engine", "version": C.ENGINE_VERSION,
                "ruleset": C.RULESET_VERSION, "pipeline": "pipeline.Pipeline"}
    if path == "/chart":
        chart = _chart(payload)
        return _cfg_from(payload, chart).effective_chart(chart).to_dict()
    if path == "/fly":
        c = _chart(payload)
        cfg = _cfg_from(payload, c)
        fg = Pipeline(c, cfg).fg
        p = payload.get("palace", "命宫")
        b = p if p in c.palaces else c.branch_by_name(p)
        mode = payload.get("mode", "zhui_ji")
        depth = int(payload["depth"]) if payload.get("depth") is not None else None
        if mode == "zhuan_ji":
            tr = fg.zhuan_ji(b, payload.get("first_hua", "禄"), depth)
        elif mode == "zhui_lu":
            tr = fg.zhui_lu(b, depth, same_star=cfg.zhui_lu_same_star)
        elif mode == "du_zhuan_ji":
            tr = fg.du_zhuan_ji(b, 2 if depth is None else depth)
        else:
            tr = fg.zhui_ji(b, depth)
        return {"palace": c.palaces[b].name, "trace": tr.to_dict()}
    if path == "/patterns":
        c = _chart(payload)
        cfg = _cfg_from(payload, c)
        ref = payload.get("ref", payload.get("date"))
        dt = datetime.strptime(ref if " " in ref else ref + " 12:00", "%Y-%m-%d %H:%M")
        pl = Pipeline(c, cfg)
        facts = pl.layer_facts(dt.date())
        fg = pl.fg
        return {"decadal": facts[0].ganzhi,
                "patterns": fg.patterns(facts[0].soul),
                "principle_one": {"count": 48, "sample": xiang.principle_one(fg)[:6]},
                "taiji_overlap": xiang.taiji_overlap(pl.chart, facts[0].soul) if facts[0].available else []}
    if path == "/find":
        return _find(payload)
    if path == "/timeline":
        return _timeline(payload)
    if path == "/detail":
        return _detail(payload)
    if path == "/scan":
        return _scan(payload)
    if path == "/explain":
        return _explain(payload)
    if path == "/graph":
        c = _chart(payload)
        cfg = _cfg_from(payload, c)
        return Pipeline(c, cfg).fg.export_graph()
    return {"error": f"未知端点 {path}"}


def dispatch(path: str, payload: dict) -> dict:
    try:
        return _dispatch(path, payload)
    except Exception as e:  # noqa: BLE001
        return {"error": f"{type(e).__name__}: {e}"}


class Workbench:
    def __init__(self, root: Path):
        from .liang.service import ZiweiExpertService
        self.root = Path(root)
        self.store = Horizon(self.root / "workbench.sqlite3")
        self.expert = ZiweiExpertService(self.root / "expert_v1.sqlite3")
        self.sources = json.loads((Path(__file__).parent / "data" / "sources.json").read_bytes())
        self.lock = Lock()
        self.active = set()

    def _start(self, identity, chart, cfg):
        with self.lock:
            if identity in self.active or self.store.status(identity)["complete"]:
                return
            if self.active:
                raise ValueError("已有计算任务在运行")
            self.active.add(identity)
            Thread(target=self._compute, args=(identity, chart, cfg), daemon=True).start()

    def _compute(self, identity, chart, cfg):
        try:
            self.store.compute(identity, chart, cfg)
        except Exception:
            logging.exception("区间计算失败")
        finally:
            with self.lock:
                self.active.discard(identity)

    def state(self, identity):
        return {**self.store.status(identity), "running": identity in self.active}

    def handle(self, route, payload):
        if route == "/workbench/profiles":
            from .daily import ACTIVATION as atomic_scopes
            from .compose import ACTIVATION as composition_scopes
            return {"profiles": self.store.profiles(),
                    "schools": C.SCHOOLS, "options": PipelineConfig.VALID, "sources": self.sources,
                    "activation_scopes": {**atomic_scopes, **composition_scopes},
                    "config_scope": CONFIG_SCOPE, "family_kind": FAMILY_KIND,
                    "family_labels": FAMILY_LABELS, "combined_family": COMBINED_FAMILY}
        if route == "/workbench/topics":
            from .topics import list_topics
            from .runtime_coverage import track
            track("TOPIC_ENTRY", fired=True, query_only=True, scope="工作台主题清单")
            return {"topics": list_topics()}
        if route == "/workbench/save":
            settings = {k: payload[k] for k in PROFILE_FIELDS if k in payload}
            c = _chart(settings)
            cfg = _cfg_from(settings, c)
            cfg.effective_chart(c)
            identity = self.store.save_profile(payload["name"], settings)
            return {"id": identity}
        if route in ("/workbench/chart", "/workbench/runs", "/workbench/compute", "/workbench/live", "/workbench/instant"):
            identity = payload["profile"]
            settings = self.store.profile(identity)
            chart = _chart(settings)
            cfg = _cfg_from(settings, chart)
            if route == "/workbench/chart":
                from .runtime_coverage import track
                track("T078", fired=True, query_only=True, scope="工作台命盘与飞化图")
                engine = Pipeline(chart, cfg)
                return {"chart": engine.chart.to_dict(), "graph": engine.fg.export_graph(),
                        "config": cfg.to_dict(), "settings": settings}
            if route == "/workbench/runs":
                return {"runs": [{**r, "running": r["id"] in self.active}
                                 for r in self.store.runs(identity)]}
            if route == "/workbench/instant":
                instant = datetime.fromisoformat(payload["instant"])
                if not 1600 <= instant.year <= 2400:
                    raise ValueError("日期范围为 1600–2400")
                return {"result": Pipeline(chart, cfg).execute_at(instant).to_dict()}
            if route == "/workbench/live":
                return _detail({**settings, "birth": settings.get("date", "2000-01-01 12:00"),
                                "date": payload["date"], "slot": payload.get("slot", "日")})
            start = date.fromisoformat(payload["start"]) if payload.get("start") else chart.birth.input_solar.date()
            end = date.fromisoformat(payload["end"]) if payload.get("end") else anniversary(start) - timedelta(days=1)
            if not 1600 <= start.year <= end.year <= 2400:
                raise ValueError("当前工作台日期范围为 1600–2400")
            hourly = payload.get("hourly", True)
            if type(hourly) is not bool:
                raise ValueError("hourly 必须为布尔值")
            run = self.store.prepare(identity, chart, cfg, start, end, hourly)
            self._start(run, chart, cfg)
            return self.state(run)
        if route == "/workbench/topic" and not payload.get("date"):
            from .runtime_coverage import track
            track("TOPIC_ENTRY", fired=True, query_only=True, scope="工作台主题本命核")
            if payload.get("profile"):
                prow = payload["profile"]
            else:
                with self.store.connect() as db:
                    prow = self.store._run(db, payload["run"])["profile"]
            settings = self.store.profile(prow)
            chart = _chart(settings)
            cfg = _cfg_from(settings, chart)
            return self.store.topic_natal("natal:" + prow, payload["topic"],
                                          chart=chart, cfg=cfg)
        if route == "/workbench/ontology":
            return {"tree": ontology.list_topic_tree(), "events": ontology.list_events()}
        if route == "/workbench/capabilities":
            return {"tools": registry.list_capabilities()}
        if route == "/workbench/describe_tool":
            return registry.describe_tool(payload["tool"])
        if route == "/workbench/search_cases":
            return {"cases": case_library.search_cases(
                topic=payload.get("topic"), event_id=payload.get("event_id"),
                keyword=payload.get("keyword"),
                include_reference=bool(payload.get("include_reference")),
                limit=int(payload.get("limit", 20)))}
        if route == "/workbench/search_doctrine":
            return {"entries": case_library.search_doctrine(
                payload.get("query", ""), limit=int(payload.get("limit", 20)))}
        if route == "/workbench/reference_audit":
            return references.audit(kind=payload.get("kind", ""), origin=payload.get("origin", ""),
                                    target=payload.get("target", ""), hua=payload.get("hua", ""),
                                    only_missing=bool(payload.get("only_missing")))
        if route == "/workbench/rule_coverage":
            return {"cases": case_library.case_count(),
                    "doctrine": case_library.doctrine_index(), "sources": case_library.source_catalog()}
        if route in ("/workbench/evidence", "/workbench/counterevidence"):
            prow = self.store.analysis_profile(payload.get("run"), payload.get("profile"))
            settings = self.store.profile(prow)
            chart = _chart(settings)
            cfg = _cfg_from(settings, chart)
            identity = payload.get("run") or prow
            natal = self.store.topic_natal(identity, payload["topic"], chart=chart, cfg=cfg)
            kernel = natal.get("natal_kernel") or natal.get("kernel") or {}
            if route == "/workbench/evidence":
                out = {"topic": payload["topic"],
                       "positive_proofs": kernel.get("positive_proofs", []),
                       "activation_signals": []}
                if payload.get("date") and payload.get("run"):
                    rec = self.store.topic_record(
                        payload["run"], payload["topic"],
                        date.fromisoformat(payload["date"]), payload.get("slot", "日"),
                        chart=chart, cfg=cfg)
                    if "activation" in rec:
                        out["activation_signals"] = rec["activation"].get("signals", [])
                return out
            return {"topic": payload["topic"],
                    "negative_proofs": kernel.get("negative_proofs", []),
                    "counterevidence": kernel.get("counterevidence", []),
                    "unresolved": kernel.get("unresolved", []),
                    "school_audit": kernel.get("school_audit", [])}
        if route == "/workbench/llm_policy":
            return llm_policy.from_settings(payload).describe()
        if route == "/workbench/analysis":
            topic = payload["topic"]
            policy = llm_policy.from_settings(payload)
            prow = self.store.analysis_profile(payload.get("run"), payload.get("profile"))
            settings = self.store.profile(prow)
            chart = _chart(settings)
            cfg = _cfg_from(settings, chart)
            return orchestrator.analyze(
                self.store, chart=chart, cfg=cfg, topic_id=topic,
                event_type=payload.get("event_type"), run=payload.get("run"),
                profile=prow, date_str=payload.get("date"), slot=payload.get("slot", "日"),
                start=payload.get("start"), end=payload.get("end"),
                query_id=payload.get("query_id"), question=payload.get("question"),
                options=payload.get("options"),
                llm_policy=policy)
        if route == "/workbench/report":
            return {"report": report.render_markdown(payload["result"])}
        if route == "/workbench/verify":
            return report.verify_result(payload["result"])
        if route == "/workbench/tool":
            return handlers.call(self, payload["tool"], payload)
        run = payload["run"]
        if route == "/workbench/status":
            return self.state(run)
        if route == "/workbench/get":
            d = date.fromisoformat(payload["date"])
            slot = payload.get("slot", "日")
            row = self.store.get(run, d, slot)
            if row is None:
                return {"result": None}
            return {"result": row, "context": self._context(run, d, row)}
        if route == "/workbench/related":
            d = date.fromisoformat(payload["date"])
            if payload.get("kind"):
                if payload["kind"] not in ("rule", "star", "palace", "theme", "signal", "timing"):
                    raise ValueError("不支持的证据类型")
                return self.store.related(run, d, [(payload["kind"], payload["value"])],
                                          granularity=payload.get("granularity", "all"),
                                          anchor_slot=payload.get("slot", "日"),
                                          limit=payload.get("limit", 5))
            row = self.store.get(run, d, payload.get("slot", "日"))
            return self.store.related_to_record(run, row) if row else {"references": []}
        if route == "/workbench/topic_timing":
            profile = self.store.analysis_profile(run, payload.get("profile"))
            settings = self.store.profile(profile)
            chart = _chart(settings)
            cfg = _cfg_from(settings, chart)
            status = self.store.status(run)
            topic = payload["topic"]
            if topic == "health":
                raise ValueError("相关条款只提供宫位四化的结构查阅")
            event = ontology.describe_event(payload["event_type"], topic_id=topic) if payload.get("event_type") else None
            if event and event["status"] == "blocked":
                raise ValueError("此事项未登记可执行的时间条件")
            if event and event["event_id"] in relationship.EVENTS:
                first = date.fromisoformat(payload.get("start") or status["start"])
                last = date.fromisoformat(payload.get("end") or status["end"])
                return {"coverage": status, "month_windows": [], "day_windows": [],
                        "totals": {"months": 0, "days": 0}, "required_jobs": event["required_palaces"],
                        "year_audit": relationship.annual_audit(chart, cfg, first, last, event["event_id"])}
            return self.store.topic_timing(
                run, topic, date.fromisoformat(payload.get("start") or status["start"]),
                date.fromisoformat(payload.get("end") or status["end"]), slot=payload.get("slot", "日"),
                required_jobs=event["required_palaces"] if event else (),
                chart=chart, cfg=cfg, limit=payload.get("limit", 50))
        if route == "/workbench/period":
            return self.store.period_report(run, payload["kind"], date.fromisoformat(payload["date"]))
        if route in ("/workbench/topic", "/workbench/topic_query"):
            from .runtime_coverage import track
            track("TOPIC_ENTRY", fired=True, query_only=True, scope="工作台主题入口")
            topic = payload["topic"]
            with self.store.connect() as db:
                prow = self.store._run(db, run)
            settings = self.store.profile(prow["profile"])
            chart = _chart(settings)
            cfg = _cfg_from(settings, chart)
            if route == "/workbench/topic":
                if payload.get("date"):
                    d = date.fromisoformat(payload["date"])
                    slot = payload.get("slot", "日")
                    record = self.store.topic_record(run, topic, d, slot, chart=chart, cfg=cfg)
                    return {"result": record if "activation" in record else None}
                return self.store.topic_natal(run, topic, chart=chart, cfg=cfg)
            status = self.store.status(run)
            start = date.fromisoformat(payload.get("start") or status["start"])
            end = date.fromisoformat(payload.get("end") or status["end"])
            return self.store.topic_query(
                run, topic, start, end, anchor=payload.get("anchor"),
                slot=payload.get("slot", "日"), granularity=payload.get("granularity", "daily"),
                limit=payload.get("limit", 50), offset=payload.get("offset", 0),
                chart=chart, cfg=cfg)
        if route == "/workbench/timeline":
            return {"months": self.store.timeline(run)}
        if route in ("/workbench/calendar", "/workbench/search"):
            status = self.store.status(run)
            start = date.fromisoformat(payload.get("start") or status["start"])
            end = date.fromisoformat(payload.get("end") or status["end"])
            if end < start:
                raise ValueError("结束日期早于开始日期")
            if route == "/workbench/calendar":
                return {"calendar": self.store.calendar(run, start, end)}
            return self.store.search(run, payload["kind"], payload["value"], start, end,
                                     payload.get("limit", 250), payload.get("granularity", "daily"))
        raise ValueError(f"未知端点 {route}")

    def handle_expert(self, route: str, payload: dict) -> dict:
        """梁派飞星专家系统权威端点族（UI / CLI / API / MCP 同源）。"""
        import resource
        import statistics
        import sys
        import time as _time
        from .liang.dsl import load_rules, validate_ruleset
        from .liang.inference import LIANG_TOPIC_SPECS, QUESTION_SELECTION_GUIDES
        from .liang.provenance import (
            QUESTION_RESOLUTION_LEDGER,
            load_source_registry,
            special_course_doctrines,
            star_definitions_map,
        )

        # 兼容顶层直接传入运限参数（如 liuri_method / monthly_method / liunian_divide），绝不静默丢弃
        _t_keys = (
            "liunian_divide", "monthly_method", "leap_month_mode", "liuri_method",
            "liushi_method", "day_boundary", "temporal_stem_mode", "day_hour_stem_mode", "include_xiaoxian",
        )
        tcfg_merged = {k: payload[k] for k in _t_keys if k in payload}
        if isinstance(payload.get("temporal_config"), dict):
            tcfg_merged.update(payload["temporal_config"])
        eff_tcfg = tcfg_merged or None

        if route == "/expert/bundle":
            chart_req = payload.get("chart") or payload
            return self.expert.compute_bundle(
                chart_req,
                reference_datetime=payload.get("reference_datetime"),
                temporal_cfg_raw=eff_tcfg,
            )

        if route == "/expert/analyze":
            chart_req = payload.get("chart") or payload
            return self.expert.mcp_analyze(
                chart_req,
                reference_datetime=payload.get("reference_datetime"),
                topic=payload.get("topic"),
                temporal_cfg_raw=eff_tcfg,
            )

        if route == "/expert/palace":
            return self.expert.mcp_query(
                result_id=payload.get("result_id"),
                chart_req=payload.get("chart"),
                scope="palace",
                target=payload.get("palace", "命宫"),
                temporal_cfg_raw=eff_tcfg,
            )

        if route == "/expert/temporal":
            mode = payload.get("mode", "temporal_date")
            return self.expert.mcp_query(
                result_id=payload.get("result_id"),
                chart_req=payload.get("chart"),
                scope=mode,
                target=payload.get("target", date.today().isoformat()),
                start_date=payload.get("start_date"),
                end_date=payload.get("end_date"),
                year=payload.get("year"),
                offset=int(payload.get("offset", 0)),
                limit=int(payload.get("limit", 400)),
                temporal_cfg_raw=eff_tcfg,
            )

        if route == "/expert/explain":
            return self.expert.mcp_explain(
                target_id=payload["target_id"],
                result_id=payload.get("result_id"),
                chart_req=payload.get("chart"),
            )

        if route == "/expert/query":
            return self.expert.mcp_query(
                result_id=payload.get("result_id"),
                chart_req=payload.get("chart"),
                scope=payload.get("scope", "palace"),
                target=payload.get("target", "命宫"),
                start_date=payload.get("start_date"),
                end_date=payload.get("end_date"),
                year=payload.get("year"),
                offset=int(payload.get("offset", 0)),
                limit=int(payload.get("limit", 30)),
                temporal_cfg_raw=eff_tcfg,
            )

        if route == "/expert/verify":
            return self.expert.mcp_verify(
                result_id=payload.get("result_id"),
                chart_req=payload.get("chart"),
                include_suite=payload.get("include_suite", "chart_proof"),
            )

        if route in ("/expert/rust_full_life", "/expert/rust_day", "/expert/rust_master_book"):
            sc_map = {
                "/expert/rust_full_life": "rust_full_life",
                "/expert/rust_day": "rust_day",
                "/expert/rust_master_book": "rust_master_book",
            }
            return self.expert.mcp_query(
                result_id=payload.get("result_id"),
                chart_req=payload.get("chart"),
                scope=sc_map[route],
                target=str(payload.get("target") or payload.get("format") or payload.get("date") or ""),
                start_date=payload.get("date") or payload.get("start_date"),
                temporal_cfg_raw=payload.get("temporal_config"),
            )

        if route == "/expert/chronicle":
            sc = payload.get("scope", "life_chronicle")
            return self.expert.mcp_query(
                result_id=payload.get("result_id"),
                chart_req=payload.get("chart"),
                scope=sc,
                year=payload.get("year"),
                temporal_cfg_raw=eff_tcfg,
            )

        if route == "/expert/almanac":
            mode = payload.get("mode", "daily_briefing")
            return self.expert.mcp_query(
                result_id=payload.get("result_id"),
                chart_req=payload.get("chart"),
                scope=mode,
                target=str(payload.get("target", "")),
                start_date=payload.get("start_date") or payload.get("date"),
                year=payload.get("year"),
                temporal_cfg_raw=eff_tcfg,
            )

        if route == "/expert/catalog":
            from .liang.almanac import MAJOR_EVENT_SPECS
            rules = [r.to_dict() for r in load_rules()]
            return {
                "engine_version": C.ENGINE_VERSION,
                "ruleset_version": C.RULESET_VERSION,
                "ruleset_check": validate_ruleset(load_rules()),
                "rules": rules,
                "sources": load_source_registry(),
                "stars_18": star_definitions_map(),
                "topics": LIANG_TOPIC_SPECS,
                "major_events": MAJOR_EVENT_SPECS,
                "question_guides": QUESTION_SELECTION_GUIDES,
                "question_ledger": list(QUESTION_RESOLUTION_LEDGER),
                "doctrines": special_course_doctrines(),
                "schools": C.SCHOOLS,
                "sihua_base": C.SIHUA_BASE,
                "sihua_variants": C.SIHUA_VARIANTS,
                "mcp_config": {
                    "server_name": "ziwei-workbench",
                    "transport_default": "stdio",
                    "tools": ["analyze", "query", "explain", "verify"],
                    "resources": ["ziwei://meta/info", "ziwei://rules/catalog", "ziwei://stars/18"],
                    "stdio_command": [sys.executable, "-m", "ziwei_e.mcp_server", "--transport", "stdio"],
                    "codex_toml": (
                        '[mcp_servers.ziwei-workbench]\n'
                        f'command = "{sys.executable}"\n'
                        'args = ["-m", "ziwei_e.mcp_server", "--transport", "stdio"]'
                    ),
                },
            }

        if route == "/expert/profiles":
            act = payload.get("action", "list")
            st = self.expert.storage
            if act == "list":
                return {"profiles": st.list_chart_profiles(), "settings": st.get_all_settings(), "cache": st.cache_stats()}
            if act == "save":
                prof = st.save_chart_profile(
                    payload["label"],
                    payload["birth_payload"],
                    chart_id=payload.get("chart_id"),
                    tags=payload.get("tags", []),
                    notes=payload.get("notes", ""),
                )
                return {"ok": True, "profile": prof}
            if act == "delete":
                return {"ok": st.delete_chart_profile(payload["chart_id"])}
            if act == "settings_set":
                for k, v in (payload.get("settings") or {}).items():
                    st.set_setting(k, v)
                self.expert.invalidate_caches()
                return {"ok": True, "settings": st.get_all_settings()}
            if act == "clear_cache":
                removed = self.expert.invalidate_caches()
                return {"ok": True, "removed": removed}
            if act == "backup":
                return st.export_backup()
            if act == "restore":
                res = st.restore_backup(payload["envelope"])
                self.expert.invalidate_caches()
                return res
            raise ValueError(f"未知档案操作: {act!r}")

        if route == "/expert/perf":
            rss_bytes = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            if sys.platform != "darwin":
                rss_bytes *= 1024
            out: dict = {
                "engine_version": C.ENGINE_VERSION,
                "ruleset_version": C.RULESET_VERSION,
                "peak_rss_mb": round(rss_bytes / (1024 * 1024), 2),
                "cache": self.expert.storage.cache_stats(),
            }
            if payload.get("run_microbench"):
                sample_req = payload.get("chart") or {"calendar_mode": "lunar", "year": 1977, "month": 3, "day": 29, "hour": 12, "minute": 0, "gender": "男"}
                t0 = _time.perf_counter()
                b = self.expert.compute_bundle(sample_req)
                first_ms = (_time.perf_counter() - t0) * 1000
                rid = b["result_id"]
                click_times = []
                for p in C.PALACE_NAMES:
                    tc = _time.perf_counter()
                    self.expert.mcp_query(result_id=rid, scope="palace", target=p)
                    click_times.append((_time.perf_counter() - tc) * 1000)
                t_d0 = _time.perf_counter()
                self.expert.mcp_query(result_id=rid, scope="scan_year_daily", year=2026)
                daily_ms = (_time.perf_counter() - t_d0) * 1000
                t_h0 = _time.perf_counter()
                self.expert.mcp_query(result_id=rid, scope="scan_year_hourly", year=2026)
                hourly_ms = (_time.perf_counter() - t_h0) * 1000
                t_r0 = _time.perf_counter()
                r_fl = self.expert.mcp_query(result_id=rid, scope="rust_full_life")
                rust_fl_ms = (_time.perf_counter() - t_r0) * 1000
                rust_engine_ms = (
                    r_fl.get("full_life", {}).get("elapsed_ms", round(rust_fl_ms, 3))
                    if r_fl.get("available")
                    else round(rust_fl_ms, 3)
                )
                t_rd0 = _time.perf_counter()
                self.expert.mcp_query(result_id=rid, scope="rust_day", target="2026-12-02")
                rust_day_ms = (_time.perf_counter() - t_rd0) * 1000
                click_sorted = sorted(click_times)
                out["microbench"] = {
                    "bundle_compute_or_hit_ms": round(first_ms, 3),
                    "cached_palace_click_p50_ms": round(statistics.median(click_sorted), 3),
                    "cached_palace_click_p95_ms": round(click_sorted[int(len(click_sorted) * 0.95)], 3),
                    "year_daily_scan_ms": round(daily_ms, 3),
                    "year_hourly_scan_ms": round(hourly_ms, 3),
                    "rust_85y_372k_hours_ms": round(float(rust_engine_ms), 3),
                    "rust_single_day_12h_ms": round(rust_day_ms, 3),
                }
            return out

        raise ValueError(f"未知专家端点 {route}")

    def _context(self, run, day, slot):
        from .temporal import context

        rows, target = [], 0
        for offset in range(-7, 8):
            d = day + timedelta(days=offset)
            row = slot if not offset else self.store.get(run, d, slot["slot"])
            if not offset:
                target = len(rows)
            if row:
                rows.append(row)
        return context(rows, target, 7)


PROFILE_FIELDS = ("date", "gender", "school", "lon", "true_solar", "fix_leap", "sihua_overrides",
                  *PipelineConfig.VALID, "zhui_lu_same_star")


class Handler(BaseHTTPRequestHandler):
    def _send(self, obj, code=200):
        self._body(json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8", code)

    def _body(self, body, mime, code=200):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; "
                         "style-src 'self'; script-src 'self'; worker-src 'self'; img-src 'self' data:")
        self.end_headers()
        self.wfile.write(body)

    def _local(self):
        host = self.headers.get("Host", "")
        suffix = f":{self.server.server_port}"
        allowed = {"localhost" + suffix, "127.0.0.1" + suffix}
        if host not in allowed:
            return False
        origin = self.headers.get("Origin")
        return self.headers.get("Sec-Fetch-Site") not in ("cross-site", "same-site") and (
            not origin or origin == "http://" + host)

    def do_GET(self):
        if not self._local():
            self._send({"error": "请求来源无效"}, 403)
            return
        url = urlsplit(self.path)
        assets = {"/": ("index.html", "text/html"), "/index.html": ("index.html", "text/html"),
                  "/app.js": ("app.js", "text/javascript"), "/app.css": ("app.css", "text/css"),
                  "/full_life_worker.js": ("full_life_worker.js", "text/javascript")}
        if url.path in assets:
            file, mime = assets[url.path]
            source = Path(__file__).parent / "web" / file
            if not source.exists():
                source = Path(__file__).parent.parent / "web" / file
            self._body(source.read_bytes(), mime + "; charset=utf-8")
            return
        if url.path == "/workbench/export":
            try:
                run = parse_qs(url.query)["run"][0]
                stream = self.server.workbench.store.export(run)
                initial = next(stream)
            except (ValueError, KeyError) as exc:
                self._send({"error": str(exc)}, 400)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/gzip")
            self.send_header("Content-Disposition", f'attachment; filename="ziwei-{run}.jsonl.gz"')
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                with gzip.GzipFile(fileobj=self.wfile, mode="wb", compresslevel=1, mtime=0) as dest:
                    dest.write(initial)
                    for chunk in stream:
                        dest.write(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                stream.close()
            return
        result = dispatch(url.path, {})
        self._send(result, 200 if "error" not in result else 404)

    def do_POST(self):
        if not self._local():
            self._send({"error": "请求来源无效"}, 403)
            return
        try:
            if self.headers.get_content_type() != "application/json":
                raise ValueError("请求需要 JSON")
            size = int(self.headers.get("Content-Length", 0))
            max_body = 4 * 1024 * 1024 if self.path in ("/workbench/report", "/workbench/verify", "/expert/profiles") else 256 * 1024
            if not 0 < size <= max_body:
                raise ValueError("请求体长度无效")
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict):
                raise ValueError("请求体应为 JSON 对象")
            if self.path == "/workbench/quit":
                self._send({"ok": True})
                Thread(target=self.server.shutdown, daemon=True).start()
                return
            if self.path.startswith("/expert/"):
                result = self.server.workbench.handle_expert(self.path, payload)
            elif self.path.startswith("/workbench/"):
                result = self.server.workbench.handle(self.path, payload)
            else:
                result = dispatch(self.path, payload)
            self._send(result, 200 if not result.get("error") or "complete" in result else 400)
        except (ValueError, KeyError, TypeError) as exc:
            self._send({"error": str(exc)}, 400)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            logging.exception("请求处理失败")
            self._send({"error": "本地服务处理失败，详见运行日志"}, 500)

    def log_message(self, *args):
        return


class LoopbackHTTPServer(ThreadingHTTPServer):
    def server_bind(self):
        # HTTPServer.server_bind performs a reverse DNS lookup before serving.
        # This application binds only to the local interface and uses its numeric address.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]



def serve(host="127.0.0.1", port=8765, root=DEFAULT_ROOT, *, open_browser=False, on_ready=None):
    if host not in ("127.0.0.1", "localhost"):
        raise ValueError("工作台只接受 IPv4 本机回环连接")
    with LoopbackHTTPServer(("127.0.0.1", port), Handler) as server:
        server.workbench = Workbench(Path(root))
        url = f"http://127.0.0.1:{server.server_port}"
        print(f"紫微飞星工作台 {url}", flush=True)
        if on_ready:
            on_ready(url)
        if open_browser:
            import webbrowser
            webbrowser.open(url)
        server.serve_forever()
