"""本地只读 MCP Server 协议契约、只读注解、省流 Token 预算与异常处理测试（Section 13, 14, 16）。"""
from __future__ import annotations

import asyncio
import json
import sys

import mcp.client.stdio as mstdio
from mcp.client.session import ClientSession


def test_mcp_stdio_contract_token_budget_and_error_handling():
    async def _exercise():
        params = mstdio.StdioServerParameters(
            command=sys.executable,
            args=["-m", "ziwei_e.mcp_server", "--transport", "stdio"],
        )
        async with mstdio.stdio_client(params) as (r_stream, w_stream):
            async with ClientSession(r_stream, w_stream) as session:
                await session.initialize()

                # 1. 只暴露 4 个高内聚只读工具，且具备严格只读注解
                tools_resp = await session.list_tools()
                tool_map = {t.name: t for t in tools_resp.tools}
                assert set(tool_map.keys()) == {"analyze", "query", "explain", "verify"}
                for t in tools_resp.tools:
                    assert t.annotations is not None
                    assert t.annotations.read_only_hint is True
                    assert t.annotations.destructive_hint is False

                # 2. 暴露 3 个静态元数据资源
                res_resp = await session.list_resources()
                uris = {str(r.uri) for r in res_resp.resources}
                assert {"ziwei://meta/info", "ziwei://rules/catalog", "ziwei://stars/18"} <= uris

                # 3. analyze 省流返回（控制在 1,000–3,000 tokens 预算内）
                r_an = await session.call_tool("analyze", {
                    "calendar_mode": "lunar", "year": 1977, "month": 3, "day": 29,
                    "hour": 12, "minute": 0, "gender": "男", "reference_datetime": "2026-12-01",
                })
                assert not r_an.is_error
                raw_text = r_an.content[0].text
                payload = json.loads(raw_text)
                approx_tokens = int(len(raw_text) * 0.45)
                assert 800 <= approx_tokens <= 3000, f"Token 预算越界: {approx_tokens}"
                assert payload["completeness"] == "COMPLETE"
                assert payload["verification_ok"] is True
                rid = payload["result_id"]

                # 4. query 按需展开单宫、624 象与知识库检索
                r_q_pal = await session.call_tool("query", {"result_id": rid, "scope": "palace", "target": "命宫"})
                assert not r_q_pal.is_error
                assert json.loads(r_q_pal.content[0].text)["palace"]["ganzhi"] == "庚戌"

                r_q_624 = await session.call_tool("query", {"scope": "symbol_624", "target": "flight:夫妻:田宅:禄"})
                assert not r_q_624.is_error
                assert json.loads(r_q_624.content[0].text)["meaning"]

                # 5. explain 展开后向证明树
                r_exp = await session.call_tool("explain", {"target_id": "LR-001", "result_id": rid})
                assert not r_exp.is_error
                assert json.loads(r_exp.content[0].text)["backward_verification"]["ok"] is True

                # 6. verify 独立校验
                r_ver = await session.call_tool("verify", {"result_id": rid, "include_suite": "chart_proof"})
                assert not r_ver.is_error
                assert json.loads(r_ver.content[0].text)["chart_and_proof_verification"]["ok"] is True

                # 7. 非法输入结构化报错，进程不崩溃且后续调用仍正常
                r_bad = await session.call_tool("analyze", {"mode": "lunar", "year": 1977, "month": 3, "day": 29, "gender": "未知性别"})
                assert r_bad.is_error or "error" in r_bad.content[0].text

                r_alive = await session.call_tool("verify", {"result_id": rid})
                assert not r_alive.is_error

    asyncio.run(_exercise())
