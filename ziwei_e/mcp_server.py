"""梁派飞星紫微斗数本地只读 MCP 服务器（官方 mcp v2.3.0 SDK，Section 13 & Section 14）。

设计铁律：
1. 本地确定性引擎是唯一排盘与推理权威，MCP 层绝不把核心推理委托给大模型。
2. 仅暴露 4 个高内聚只读工具：``analyze``、``query``、``explain``、``verify``（附严格 Typed Schema 与只读注解）。
3. 极致省流渐进披露：``analyze`` 先在本地完成 100% 穷尽符号推理，再返回带稳定句柄（``res:...`` / ``conc:...`` / ``ev:...``）的高密度摘要，单次常规增量上下文约 1,000–2,500 tokens。
4. 默认 STDIO 本地传输；可选开启仅绑定 ``127.0.0.1`` 的 Bearer 令牌鉴权 ``streamable-http`` 传输。
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any, Literal

from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.types import ToolAnnotations

from . import constants as C
from .liang.dsl import load_rules
from .liang.inference import LIANG_TOPIC_SPECS, QUESTION_SELECTION_GUIDES
from .liang.provenance import star_definitions_map
from .liang.service import ZiweiExpertService

READONLY_ANNOTATIONS = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=False,
)


class _LoopbackBearerVerifier(TokenVerifier):
    """本地回环 HTTP 可选静态 Bearer 令牌校验器。"""

    def __init__(self, expected_token: str):
        self._expected = expected_token

    async def verify_token(self, token: str) -> AccessToken | None:
        if token and token == self._expected:
            return AccessToken(token=token, client_id="local-mcp-client", scopes=["read"])
        return None


def create_mcp_server(db_path: Path | str | None = None, *, bearer_token: str | None = None) -> MCPServer:
    svc = ZiweiExpertService(db_path=db_path)
    verifier = _LoopbackBearerVerifier(bearer_token) if bearer_token else None

    mcp = MCPServer(
        name="ziwei-workbench",
        title="梁派飞星紫微斗数确定性专家系统",
        version=C.ENGINE_VERSION,
        instructions=(
            "本地梁派飞星紫微斗数确定性符号推理引擎。必须始终以本引擎排盘与结论作为唯一领域权威；"
            "严禁自行编造星曜落宫、宫干四化或飞星规则；优先调用一次 analyze 获取全盘摘要句柄，再按需用 query/explain 渐进展开。"
        ),
        token_verifier=verifier,
    )

    @mcp.tool(
        name="analyze",
        title="全盘穷尽飞星推理",
        description="执行完整梁派飞星排盘、64条规则穷尽推理、专论直断与六层运限快照，返回紧凑结论摘要与稳定句柄 res:...",
        annotations=READONLY_ANNOTATIONS,
        structured_output=True,
    )
    def analyze(
        year: int,
        month: int,
        day: int,
        hour: int = 12,
        minute: int = 0,
        gender: Literal["男", "女"] = "男",
        calendar_mode: Literal["solar", "lunar"] = "solar",
        is_leap_month: bool = False,
        day_boundary: Literal["zi23", "zi00"] = "zi23",
        year_divide: Literal["lunar", "lichun"] = "lunar",
        timezone_name: str | None = None,
        dst_policy: Literal["off", "iana", "prc_1988_apr10", "manual_minus_60"] = "off",
        longitude: float | None = None,
        true_solar: bool = False,
        reference_datetime: str | None = None,
        topic: str | None = None,
    ) -> dict[str, Any]:
        req = {
            "calendar_mode": calendar_mode,
            "year": year,
            "month": month,
            "day": day,
            "hour": hour,
            "minute": minute,
            "gender": gender,
            "is_leap_month": is_leap_month,
            "day_boundary": day_boundary,
            "year_divide": year_divide,
            "timezone_name": timezone_name,
            "dst_policy": dst_policy,
            "longitude": longitude,
            "true_solar": true_solar,
        }
        return svc.mcp_analyze(req, reference_datetime=reference_datetime, topic=topic)

    @mcp.tool(
        name="query",
        title="增量查询宫位/时序/624象/规则检索",
        description=(
            "基于 analyze 返回的 result_id（或本地知识检索）按需拉取单宫直断(palace)、专题(topic)、"
            "单日/区间/全年逐日/全年逐时/多年运限扫描(temporal_date/temporal_range/scan_year_daily/scan_year_hourly/scan_multi_year)、"
            "报告模块(report_module)、精修624象(symbol_624)或本地FTS5检索(knowledge_search)。"
        ),
        annotations=READONLY_ANNOTATIONS,
        structured_output=True,
    )
    def query(
        scope: Literal[
            "palace",
            "topic",
            "conclusions",
            "temporal_date",
            "temporal_range",
            "scan_year_daily",
            "scan_year_hourly",
            "scan_multi_year",
            "report_module",
            "symbol_624",
            "knowledge_search",
        ] = "palace",
        target: str = "命宫",
        result_id: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        year: int | None = None,
        offset: int = 0,
        limit: int = 25,
    ) -> dict[str, Any]:
        return svc.mcp_query(
            result_id=result_id,
            scope=scope,
            target=target,
            start_date=start_date,
            end_date=end_date,
            year=year,
            offset=offset,
            limit=limit,
        )

    @mcp.tool(
        name="explain",
        title="展开结论或飞化链证明树",
        description="将结论句柄(conc:...)、证据句柄(ev:...)、规则编号(LR-001..LR-064)或吉凶链(birth/palace:命宫)展开为完整证明链与梁派一手文献出处。",
        annotations=READONLY_ANNOTATIONS,
        structured_output=True,
    )
    def explain(
        target_id: str,
        result_id: str | None = None,
    ) -> dict[str, Any]:
        return svc.mcp_explain(target_id=target_id, result_id=result_id)

    @mcp.tool(
        name="verify",
        title="独立复核排盘不变量与证明链",
        description="独立复核十二宫三方四正几何不变量、五虎遁宫干、后向证明树一致性及 Tier A/B/C 基准核验结果。",
        annotations=READONLY_ANNOTATIONS,
        structured_output=True,
    )
    def verify(
        result_id: str | None = None,
        include_suite: Literal["chart_proof", "tier_a", "tier_b", "tier_c", "all_tiers"] = "chart_proof",
    ) -> dict[str, Any]:
        return svc.mcp_verify(result_id=result_id, include_suite=include_suite)

    # 紧凑只读资源（供客户端按需懒加载，不占每轮工具上下文）
    @mcp.resource("ziwei://meta/info", name="engine_info", description="引擎与规则集版本、门派及选宫配置索引", mime_type="application/json")
    def res_info() -> str:
        return json.dumps({
            "engine_version": C.ENGINE_VERSION,
            "ruleset_version": C.RULESET_VERSION,
            "school": "liang_flying_star",
            "topics": list(LIANG_TOPIC_SPECS.keys()),
            "question_guides": QUESTION_SELECTION_GUIDES,
        }, ensure_ascii=False)

    @mcp.resource("ziwei://rules/catalog", name="rule_catalog", description="64条梁派声明式规则目录摘要", mime_type="application/json")
    def res_rules() -> str:
        return json.dumps([
            {"rule_id": r.rule_id, "title": r.title, "category": r.category, "status": r.implementation_status, "source_id": r.source_id}
            for r in load_rules()
        ], ensure_ascii=False)

    @mcp.resource("ziwei://stars/18", name="eighteen_stars", description="梁派十八飞化星性与疾厄病灶速查表", mime_type="application/json")
    def res_stars() -> str:
        return json.dumps(star_definitions_map(), ensure_ascii=False)

    return mcp


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="梁派飞星紫微斗数本地只读 MCP 服务器")
    ap.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio")
    ap.add_argument("--host", default="127.0.0.1", help="HTTP 模式仅允许绑定本地回环 127.0.0.1")
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--db", default=os.environ.get("ZIWEI_DB_PATH"))
    ap.add_argument("--token", default=os.environ.get("ZIWEI_MCP_TOKEN"), help="streamable-http 模式可选/推荐 Bearer 令牌")
    args = ap.parse_args(argv)

    if args.transport == "streamable-http" and args.host not in ("127.0.0.1", "::1", "localhost"):
        raise ValueError("安全策略限制：MCP HTTP 传输仅允许绑定本地回环地址 127.0.0.1 / localhost")

    server = create_mcp_server(db_path=args.db, bearer_token=args.token)
    if args.transport == "stdio":
        server.run(transport="stdio")
    else:
        import uvicorn
        app = server.streamable_http_app()
        uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
