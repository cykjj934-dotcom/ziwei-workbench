# 本地 HTTP API 与只读 MCP 协议参考（API & MCP REFERENCE）

## 1. 本地 HTTP API（仅限 `127.0.0.1` 回环调用，`POST application/json`）

| 路由 | 用途 | 核心请求参数 |
| :--- | :--- | :--- |
| `/expert/bundle` | 计算并返回全量排盘、86条规则推理、结构轻重校准、六层运限、18模块报告与证明核验 | `chart`, `reference_datetime`, `temporal_config` |
| `/expert/analyze` | 返回与 MCP `analyze` 完全一致的紧凑高密度摘要与 `result_id` | `chart`, `reference_datetime`, `topic`, `temporal_config` |
| `/expert/palace` | 基于 `result_id` 毫秒级返回指定宫职六层直断与 624 象 | `result_id`, `palace` (`命宫..父母`) |
| `/expert/temporal` | 单日、区间、全年365日、全年8760小时、80年多年运限扫描 | `result_id`, `mode`, `target` / `year` / `start_date` / `end_date` |
| `/expert/almanac` | 每日全息罗盘、每月全景日历、每年十二月排行、八大人生大事裁决与智能 AI 升级闸门 | `result_id`, `mode` (`daily`/`monthly`/`annual`/`major_event`/`ai_escalation`), `target_date`, `year`, `month`, `event_type` |
| `/expert/explain` | 展开 `conc:...`、`ev:...`、`LR-001..LR-086`、`lu_chain/...` 后向证明树 | `result_id`, `target_id` |
| `/expert/query` | 通用增量查询（含 `symbol_624`、`daily_briefing`、`major_decision` 与 `knowledge_search` FTS5 检索） | `scope`, `target`, `result_id`, `limit` |
| `/expert/verify` | 独立几何不变量校验及实时运行 `tier_a` / `tier_b` / `tier_c` | `result_id`, `include_suite` |
| `/expert/catalog` | 读取 86 规则、112 文献源、18 星性、十大专题、八大断大事规格与十干四化表 | `{}` |
| `/expert/profiles` | 本地档案 CRUD、门派设置保存、SHA-256 备份导出与恢复、清缓存 | `action` (`list`/`save`/`delete`/`backup`/`restore`/`clear_cache`) |
| `/expert/perf` | 读取峰值 RSS 内存、缓存命中率或触发实时微基准测试 | `run_microbench` (`bool`) |

---

## 2. 本地只读 MCP 服务器（`ziwei_e.mcp_server`）

### 传输安全契约
- **默认传输**：`stdio`（无任何网络端口监听，零攻击面）。
- **可选回环 HTTP 传输**：`ziwei-mcp --transport streamable-http --host 127.0.0.1 --port 8766 --token <SECRET>`（强制绑定 `127.0.0.1` 并启用 Bearer Token 校验）。
- **只读保证**：全部 4 个工具均声明 `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`。

### 四大高内聚工具（渐进披露，极致省流）
1. **`analyze`**：输入公历或农历生辰，本地完成 100% 穷尽符号推理，返回约 `2,388 tokens` 的结构化摘要与缓存句柄 `result_id`（形如 `res:bundle:...`）。
2. **`query`**：凭 `result_id` 按需查询单宫（`palace`）、专题（`topic`）、全尺度直断罗盘（`daily_briefing` / `monthly_panorama` / `annual_panorama` / `major_decision` / `ai_escalation`）、运限扫描（`temporal_date` / `scan_year_daily` / `scan_year_hourly` / `scan_multi_year`）、精修 624 象（`symbol_624`）或本地 FTS5 检索（`knowledge_search`）。
3. **`explain`**：凭 `target_id`（`LR-...` / `conc:...` / `ev:...` / `lu_chain/...` / `ji_chain/...`）展开完整推导步骤、一手文献出处与独立后向校验回执。
4. **`verify`**：独立校验当盘几何不变量与证明树（`chart_proof`）或运行跨引擎与原典基准套件（`tier_a` / `tier_b` / `tier_c`）。

### Codex CLI / Codex App 接入配置（`~/.codex/config.toml`）
```toml
[mcp_servers.ziwei-workbench]
command = "/absolute/path/to/ziwei-workbench/.venv/bin/python"
args = ["-m", "ziwei_e.mcp_server", "--transport", "stdio"]
```
将示例里的绝对路径替换为你的仓库路径。仓库提供 `AGENTS.md` 和 `.agents/skills/ziwei-workbench/SKILL.md`。
