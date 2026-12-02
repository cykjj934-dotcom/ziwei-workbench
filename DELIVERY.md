# 0.10.0 源码交付

[本轮算法、资料与限制](docs/ACCURACY_010.md) · [0.10.0 验收](docs/ACCEPTANCE.md)

## 旧版演进记录

[安装与复现](README.md) · [验收](docs/ACCEPTANCE.md) · [全部测试编号](docs/test-collected.txt) · [原始结果](docs/test-results.txt) · [证据样本](docs/examples/topic-kernel.json) · [待证来源](docs/SOURCE_PROVENANCE.md)

## 交付内容

- `ziwei_e` 源码、Web 前端、命令行与批量接口；0.7.1／0.8.0 既有 218 项回归全部保留，新增 15 项 0.9 定向用例，全量 **233 项通过**，iztro 对拍 388 例零差异。
- 0.9 修复独立审计复现的五类缺陷：宫位身份/角色混用、流派隔离缺口、空前提超边、多路径静默截断、主题引擎未接入 Horizon/API/CLI/Web。
- 新增模块 `topic_engine.py`（本命不变量缓存 + 当期增量激活）；`horizon.py` 提供 `topic_query`（分页/时辰锚点/区间约束）与 `topic_record`（单槽完整符号核）；API 路由 `/workbench/topics`、`/workbench/topic`、`/workbench/topic_query`；CLI `topics`/`topic`；Web 主题面板。
- 运行覆盖矩阵 `docs/coverage.json`、运行统计 `docs/RUNTIME_COVERAGE.md`、来源校勘 `docs/SOURCE_PROVENANCE.md`。
- 原始基准 `docs/benchmark-daily.json`、`docs/benchmark-hourly.json`、`docs/benchmark-phases.json`（既有热路径未改动）；80 年主题感知负载单独计量于 `docs/benchmark-topic-scan.json`；合成样例见 `docs/examples/`。
- 显式剩余限制见 `docs/GAPS.md` 与 `docs/SOURCE_PROVENANCE.md`：原典待证条款保持 partial／documented／blocked，不补写结论；未取得正文的传承与教义不进入实现。
- 解释输出为传统斗数规则推演的象义候选与条件，不是现实事件断言；健康、寿元内容仅保留抽象符号层。确定性符号推断不构成现实事件保证。

## 0.9.1 确定性断事架构层

- 新增事件本体 `ontology.py`、统一结果协议 `protocol.py`、工具注册中心 `registry.py`（24 工具）、handler 包装层 `handlers.py`、编排器 `orchestrator.py`、本地报告 `report.py`、离线案例/知识库 `case_library.py`、LLM 策略 `llm_policy.py`、保守事件识别 `recognition.py`。
- API 新增 `/workbench/ontology`、`/capabilities`、`/describe_tool`、`/analysis`、`/report`、`/verify`、`/search_cases`、`/search_doctrine`、`/rule_coverage`、`/evidence`、`/counterevidence`、`/llm_policy`、`/tool`（按注册名分发全部 24 工具）。
- 离线导入 fate-bench 公开基准 274 例（252 输出 / 22 取象参考，61 条边界排除）；基准盘结构对照：269 盘可算，命宫主星、身宫主星、五行局三项 100% 一致（立春换年口径，`docs/benchmark-cases.json`）。
- 本构建不调用外部大模型：默认纯算法，受控润色/混合模式预留且混合回落纯算法；`llm_used_for_reasoning` 恒 False。
- 前端「断事分析」「案例与规则」两面板已接通：专题→事件归类、一致性校验、正反证、流派备选、未决条件与本地 Markdown 报告均可在工作台内复核；浏览器控制台无报错。
- 事件识别补充简繁同义词（财务波动/合作伙伴/家产/转学/享福/留学归入 blocked 等）；本体 KB 规则引用全部对齐本地规则表文件名。
- 结构倾向层（`outcome`）：归并本命正反证与六内/六外落点，给成/破/相持/未决倾向、计数与落点，并按正反证数量出自用启发式强度与粗估成局区间（非统计概率、非定论）。
- 选项归类排序（`option_match.py`）：选项文本归二级事件类别、正负极性、健康/外伤/寿元标签、年份干支标签，结合倾向与候选窗口给相对契合度排序与首选项；健康类照常参与排序，标注为传统取象。
- 健康/寿元符号层：`symptom_tendency`（体质症状取象）、`longevity_risk`（奴疾田/福德禄出科出重大劫数结构）、`injury_accident`（命迁疾子女外伤结构）开放为 partial；规则表并入飞星 vB 星卡与 LOC-SKILL 三合/中州疾厄取象对照。健康内容不作医学诊断、不推定死亡年月。
- 全量 **260 项测试通过**；源码归档 `Ziwei-Workbench-0.9.1.zip`（含架构层模块、基准案例与规则表）；剩余 blocked/partial 条目与未蒸馏语料见 `docs/GAPS.md` 0.9.1 节。

## 0.9 缺陷对照

| 审计缺陷 | 处置 | 回归用例 |
|---|---|---|
| 宫位身份被语境角色标签覆盖 | 宫支/宫职名/语境角色/体用归类四分；序列化与时序索引按宫职名 | `test_workbench_09.py::test_palace_job_is_real_palace_name_not_role_label` |
| E3 未随流派配置门控 | E3/E4 双重门控；全主题节点/边/证明/组合逐项审计 | `test_workbench_09.py::test_xu_config_isolation_across_all_topics` |
| E2/E4 空证据节点列表 | 绑定实际节点与前提身份；悬空结构入 unresolved；`why_not` 可执行 | `test_workbench_09.py::test_every_edge_bound_to_real_nodes_and_premises` |
| 默认三步预算静默截断 | 默认无预算；截断路径 `truncated` + `caller_limit`；禄同星子群分组 | `test_workbench_09.py::test_explicit_budget_marks_truncated_paths`、`test_lu_corroboration_groups_by_same_star` |
| 主题模块未接入口 | Horizon/API/CLI/Web 全链路接线；分页、时辰锚点、持久化重开 | `test_workbench_09.py::test_workbench_api_topic_routes`、`test_persistence_reopen_restores_topic_natal` |
