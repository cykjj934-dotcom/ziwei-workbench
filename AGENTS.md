# AGENTS.md — 紫微飞星工作台（梁派飞星确定性专家系统）

## 核心权威准则（Mandatory Domain Authority Rules）
1. **引擎唯一权威**：本地 `ziwei_e` 确定性引擎是全部排盘计算、宫干飞化、吉凶串连、六层运限与 624 象断语的唯一权威。
2. **零编造铁律**：
   - 严禁心算或猜测任何星曜落宫、宫干支、五行局、大限起运岁、流年/流月/流日/流时位置；
   - 严禁自行发明梁派飞星规则或静默混入三合派、中州派、钦天派（如离心/向心自化）术语；
   - 严禁篡改、覆盖、弱化引擎输出的吉凶忌数、伤破品级、冲突（`CONFLICT`）与未决状态（`UNKNOWN`）。
3. **高效渐进式调用（1,000–3,000 Tokens 目标）**：
   - 每次分析新命盘时，**优先只调用一次高阶 MCP 工具 `analyze`**，获取全盘结论摘要与稳定句柄 `result_id`（`res:bundle:...`）；
   - 需要查看特定宫位、专题连通管、全年逐日/逐时应期扫描或精修 624 象时，调用 `query(result_id=..., scope=..., target=...)`；
   - 需要展开某条结论或飞化链的完整证明树与梁若瑜一手文献出处时，调用 `explain(target_id=..., result_id=...)`；
   - 需要独立复核三方四正几何不变量或证明链一致性时，调用 `verify(result_id=...)`。
4. **只读保护**：常规命盘分析期间严禁修改 `ziwei_e/` 源码、规则库 `liang_rule_dsl.json` 或验证基准。
5. **纯正命理忠实呈现**：严格忠实传达引擎依据梁氏原典（《独门心法》《宫位组合化象》《星性定义》《逻辑心法——忌的串连》《网路家族文集》）推导出的全部命理直断（含家道伤破、疾厄病灶、寿元救应、婚姻桃花、事业升迁与创业八式），不做虚构增删。

## 常用开发与验证命令
```bash
# 运行完整测试套件
.venv/bin/pytest -q

# 启动本地桌面服务端（127.0.0.1）
.venv/bin/python -m ziwei_e.cli serve --port 8765

# 启动本地只读 MCP 服务器（STDIO）
.venv/bin/python -m ziwei_e.mcp_server --transport stdio

# 执行三级实证校验（Tier A / Tier B / Tier C）
.venv/bin/python -m ziwei_e.cli validate --all
```
