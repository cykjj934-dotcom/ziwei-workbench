# 紫微飞星工作台 v1.0.0 — 发布验收门禁核查表（ACCEPTANCE）

所有验收门禁均在 **Apple Silicon Mac mini M4 (16 GB Unified Memory, macOS arm64)** 实机执行通过，零跳过、零弱化断言。

| 门禁编号 | 验收准则 | 目标阈值 | 实测结果 | 状态 | 证据文件 / 命令 |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **G-01** | 本地引擎唯一推理权威（98% 每日/每月/每年/断大事 0 Token 自治，2% 疑难智能升级闸门） | `0 tokens` | **`0 tokens`** | **PASS** | `BENCHMARK.json`, `ziwei_e/liang/almanac.py` |
| **G-02** | 跨端一致性（桌面 UI / HTTP API / CLI / MCP 四端输出完全一致） | 100% 字节/结构一致 | **100% 一致** | **PASS** | `tests/test_liang_expert.py` |
| **G-03** | Tier A 跨引擎排盘黄金核验（`iztro 388` + `x-iztro 1,560` + HKO 历表） | 100% 吻合或已证明边界差异 | **388/388 & 1,560/1,560** | **PASS** | `CASE_VALIDATION.json` |
| **G-04** | Tier B 梁若瑜公开图例与真实命例复现（含 6 幅忌串连图例、`248001`、`P47韩信`、`P59`、`P121`、`P132` 等） | 100% 通过可执行命例 | **24 / 24 PASS (100%)** | **PASS** | `CASE_VALIDATION.json` |
| **G-05** | Tier C 历史竞赛（HKJFMA 335 题）按人物零重叠分桶留出集评估 | 冻结规则、零人物泄漏、超越随机基线 | **71人 (`all_335` 37.84%, `dev` 50.00%, `held_out` 26.32%)** | **PASS** | `CASE_VALIDATION.json` |
| **G-06** | 声明式规则库静态分层检验与后向独立证明树复核 | 无负向环、后向失败=0 | **86条规则 Stratum 0..7，失败=0** | **PASS** | `RULE_COVERAGE.json` |
| **G-07** | 精修班 624 象、18 星性、26 席六亲借盘、阳宅十二方与《全书》49 格对照 | 100% 录入、流派边界严明 | **624/624 象 + 18/18 星 + 86 规则 + 112 溯源** | **PASS** | `ziwei_e/data/liang_primary_data.json` |
| **G-08** | 十七页完整桌面交互界面（4×4 传统盘 + SVG 贝塞尔飞线 + 每日/每月/每年/八大断大事驾驶舱） | 17 页零占位符，严格 CSP | **17 页全量实现，0 内联脚本/样式** | **PASS** | `ziwei_e/web/index.html`, `app.js` |
| **G-09** | Apple Silicon M4 性能门禁（冷启动 / 切宫 P95 / 全盘推理 P95 / 逐日 / 逐时） | `≤2000 / ≤100 / ≤1000 / ≤1000 / ≤5000 ms` | **`79.33 / 2.23 / 28.28 / 182.75 / 9.53 ms`** | **PASS** | `BENCHMARK.json` |
| **G-10** | MCP 只读协议契约与单次省流上下文预算 | 只读 4 工具，`1,000–3,000 tokens` | **4 只读工具，`2,388 tokens`** | **PASS** | `tests/test_mcp_contract.py` |
| **G-11** | 全量自动化测试（单元 + 集成 + Hypothesis 属性 + MCP 契约 + 变异猎杀） | 100% 通过 | **296 / 296 passed** | **PASS** | `.venv/bin/pytest -q` |
| **G-12** | 原生 Apple Silicon `.app` 打包、代码签名校验与双进程重启冒烟测试 | `codesign --strict` + `smoke_macos.py` 通过 | **`紫微飞星工作台.app` 签名与冒烟全通过** | **PASS** | `tools/smoke_macos.py` |
| **G-13** | 断网纯净虚拟环境（`--no-index --find-links vendor`）一键离线安装验证 | 零网络请求成功安装并运行 CLI/MCP | **44 离线轮子纯净安装验证通过** | **PASS** | `scripts/install.sh` |
