# 紫微飞星工作台 v1.0.0 — 开发者与架构指南（DEVELOPER GUIDE）

## 1. 模块分层架构
```text
ziwei_e/
├── constants.py          # 十干四化基准、门派表、版本号 ENGINE_VERSION / RULESET_VERSION
├── dst.py                # IANA 时区、1988-04-10 夏令时策略、Spencer & NOAA 均时差
├── calendar.py           # 公农历互转、早晚子时、换年界限、闰月双候选构建
├── palace_graph.py       # 十二地支二面体群几何、梁派四组三方、收藏宫、12x12 立太极转宫
├── chart.py              # 标准排盘与教学局部文字盘还原 chart_from_palace_grid
├── tongxian.py           # 全书童限、通行童限与梁派「少小限寄夫妻宫」
├── liang/
│   ├── provenance.py     # SOURCE_REGISTRY (80源)、Q01-Q35 台账、精修624象与18星性检索
│   ├── dsl.py            # 24字段强类型声明式规则模型 RuleSpec 与分层无环静态校验器
│   ├── inference.py      # 52边飞化图、Tarjan SCC、同星追禄追权、单干互斥XOR凶化不动点求解器
│   ├── temporal.py       # 本命/大限/流年/流月/流日(P130)/流时六层运限与 365日/8760时高速扫描
│   ├── nlg.py            # 18模块纯命理确定性报告生成与单宫六层精解器
│   ├── verifier.py       # 独立几何不变量校验、后向证明树复核器及 Tier A/B/C 验证套件
│   ├── storage.py        # SQLite WAL + FTS5 知识库 + zlib 确定性缓存 + SHA-256 备份恢复
│   └── service.py        # UI / CLI / HTTP API / MCP 四端共享统一门面 ZiweiExpertService
├── api.py                # 仅绑定 127.0.0.1 的严格 CSP 本地 HTTP 服务（/expert/* & /workbench/*）
├── mcp_server.py         # 官方 mcp==2.3.0 只读服务器（analyze / query / explain / verify）
├── cli.py                # 统一命令行入口 ziwei
└── web/                  # 零框架原生 ES2022 17页交互式前端（index.html, app.css, app.js）
```

## 2. 关键算法不变量
1. **单干角色互斥律（Single-Use Stem XOR，`inference.py:solve_topic_ji_fixed_point`）**：
   - 依据 `hot_234680` 技巧 #3/#6/#7，任一活跃宫位 $P$ 之宫干化忌边 $e_P: P \to Q$ 在同一凶化结构中至多扮演一种角色：或作为 `+1` 独立忌源（Root），或作为 `+0` 转忌桥梁（Transport），严禁重复计忌。
2. **前向推理与后向证明对偶（`verifier.py:verify_chart_and_proofs`）**：
   - 每条 `SUPPORTED` 结论均携带 `evidence_ids` 原子飞化凭证；独立校验器从原始盘面重新反演核验每条凭证与规则谓词，确保零悬空结论。
3. **版本感知确定性缓存（`storage.py:compute_deterministic_cache_key`）**：
   - 缓存键由 `(namespace, ENGINE_VERSION, RULESET_VERSION, canon_params, school_config, temporal_config)` 的规范化 JSON SHA-256 构成；任一规则或门派配置变更即自动产生新键，绝不返回脏缓存。

## 3. 构建、测试与发布复现命令
```bash
# 1. 离线构建纯净开发环境
./scripts/install.sh

# 2. 编译 Rust 引擎并运行测试
cargo build --locked --release --manifest-path crates/ziwei-core/Cargo.toml
.venv/bin/python -m pytest
cargo test --locked --release --manifest-path crates/ziwei-core/Cargo.toml

# 3. 重新生成硬件性能基准与三级验证报告
.venv/bin/python tools/generate_release_reports.py

# 4. 构建并签名 Apple Silicon 原生桌面包 紫微飞星工作台.app
./app/build-macos.sh

# 5. 运行双进程重启原生包冒烟验证
.venv/bin/python tools/smoke_macos.py macos-build/紫微飞星工作台.app
```
