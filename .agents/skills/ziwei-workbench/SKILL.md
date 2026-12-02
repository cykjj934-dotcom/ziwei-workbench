---
name: ziwei-workbench
description: 调用本地梁派飞星紫微斗数确定性专家系统（ziwei-workbench MCP）完成高精度排盘、吉凶串连、精修624象与六层运限直断。凡涉及紫微斗数排盘、飞星四化、运限应期或命例核验均必须启用本技能。
---

# 梁派飞星紫微斗数确定性专家技能（Minimal AI Skill）

## 铁律（Strict Rules）
1. **必调引擎**：一切紫微斗数排盘、宫干四化、追禄追权、忌转忌连通管、精修 624 象与大限流年流月流日流时推算，**必须调用 `ziwei-workbench` MCP 工具**，严禁自行推算安星或飞化。
2. **忠实采信**：以引擎返回的 `special_verdicts`、`topics`、`conflicts`、`unknown_and_unsupported` 为唯一依据，保留全部冲突与未决项，绝不编造未经引擎证实的飞星规则，亦不隐瞒凶象断语。
3. **单次高阶优先**：
   - 第一步：调用 `analyze(year, month, day, hour, minute, gender, calendar_mode, reference_datetime)` 取得 `result_id`；
   - 第二步（按需）：调用 `query(result_id=..., scope="palace"|"topic"|"temporal_date"|"scan_year_daily"|"scan_year_hourly"|"symbol_624"|"knowledge_search", target=...)`；
   - 第三步（按需）：对关键 `conc:...` / `ev:...` / `LR-...` 调用 `explain(target_id=..., result_id=...)` 获取证明链与梁若瑜原典出处；
   - 第四步（核验）：调用 `verify(result_id=...)`。
4. **禁止写操作**：分析命盘过程中严禁修改引擎代码或规则库文件；所有规则细节均储存在本地 SQLite FTS5 与 `ziwei://rules/catalog` 资源中，切勿将整套规则库灌入上下文。
