# 第三方组件与参考资料许可声明（THIRD PARTY NOTICES）

## 1. 运行时与构建期 Python 依赖库（均含于 `vendor/`）
- **lunar-python (`1.4.9`)** — License: MIT (`vendor/lunar_python-LICENSE`)。用于公农历转换、干支节气基础历算。
- **orjson (`3.13.0`)** — License: Apache-2.0 OR MIT (`vendor/orjson-LICENSE-APACHE`, `vendor/orjson-LICENSE-MIT`)。用于高速 JSON 序列化。
- **zstandard (`0.25.0`)** — License: BSD-3-Clause (`vendor/zstandard-LICENSE`)。用于历史快照流压缩。
- **mcp (`2.3.0`) & mcp-types (`2.3.0`)** — License: MIT。Model Context Protocol 官方 Python SDK，用于本地只读 MCP 服务。
- **pydantic (`2.14.4`) / pydantic-core (`2.50.5`) / anyio (`4.16.0`) / starlette (`1.10.0`) / uvicorn (`0.55.0`) / httpx2 (`2.17.0`)** — License: MIT / BSD-3-Clause。MCP SDK 传输与类型校验依赖。
- **pytest (`9.2.0`) / hypothesis (`6.170.27`, MPL-2.0) / ephem (`4.2.1`, LGPL/MIT) / pyinstaller (`6.22.3`, GPLv2-with-bootloader-exception)** — 仅用于开发测试与桌面打包构建。

## 2. 外部对拍基准与学术参考声明
- **SylarLong/iztro & x-haose/x-iztro**（MIT License）：仅用作 Tier A 排盘星曜与宫干支跨引擎对拍基准，未复制其业务代码。
- **Renhuai123/ziwei-doushu & learnwithu/mingli-master**（MIT License）：仅作《紫微斗数全书》卷一四十九格安星几何可达性核对（含 6 项安星几何无解证明）与空宫借星/三维行为指标对照，本引擎为独立 Python 实现，且明确标为【古籍全书星格对照】分层，不覆盖梁派飞星主推理权。
- **shunshi-ai/fate-bench**（MIT License，收录香港青年术数家协会 HKJFMA 公开赛题）：用作 Tier C 历史选择题独立留出集评估基准。
- **香港天文台公历-农历转换表（1901–2100）**：仅在研究阶段用于验证本地历法转换边界一致性，发布包中未打包天文台原始文本表。
- **梁若瑜飞星紫微斗数教学网站（`transtar-csft-liang.url.tw`）**：全量审计官网全部 237 篇公开文献，规则语义提炼自公开可访问之教学纲要与案例逻辑，每一条规则均通过 `SOURCE_REGISTRY.json`（共 112 项溯源）保留出处索引，不批量复制受版权保护之付费书籍全文。
