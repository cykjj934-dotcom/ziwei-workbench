# 紫微飞星工作台 · Ziwei Workbench

紫微飞星工作台是一款为 Apple Silicon Mac 打包的离线紫微斗数软件。输入公历或农历生辰后，可以查看十二宫命盘、追踪四化飞星、逐层查询大限和流年，并把规则依据与推导步骤一起导出。核心排盘和推演在本机运行，无需联网或调用大模型。

## 能做什么

- **看命盘和飞化**。点击十二宫查看星曜、禄权科忌飞化和串连路径。可配置真太阳时、闰月、子时换日与流月口径。
- **沿时间轴查询**。在本命、大限、流年、流月、流日和流时之间切换。Rust 引擎可生成覆盖 85 年的时间轴，并展开指定日期的十二时辰。
- **核对规则依据**。内置 624 种宫位组合、18 项星性资料与 86 条梁派规则。工作台展示规则编号、文献出处、触发条件、冲突和未决项，并提供排盘字段对照与命例复算。
- **保存和导出**。命盘和缓存存于本机。报告支持 Markdown 和可打印 HTML。命令行、本地 HTTP API 和只读 MCP 可供脚本或工具客户端使用。

软件适用于传统紫微斗数规则学习、排盘和复算。命例复算检验软件能否按指定规则重现结果。命理解读仅供文化研究，现实中的医疗、投资和法律决策应以专业意见为依据。

## 下载与使用

在 [Releases](../../releases) 下载 `Ziwei-Workbench-1.0.0-macOS-arm64.zip`，解压后打开「紫微飞星工作台.app」。安装包内含运行时，无需另装 Python 或 Rust。应用采用临时签名，尚未经过 Apple 公证。下载后可用同页的 SHA-256 清单核对文件。

打开「命盘工作台」填写生辰并排盘。点击宫位查看飞化，再到「规则证据」查出处，或在报告页导出结果。

## 从源码运行

以下命令在 Apple Silicon macOS 上使用 Python 3.13 和 Rust 工具链。Python 依赖可从 `vendor/` 离线安装。首次编译 Rust 时需要 Cargo 能获取锁定的依赖。

```bash
./scripts/install.sh
cargo build --locked --release --manifest-path crates/ziwei-core/Cargo.toml
.venv/bin/python -m ziwei_e.cli serve --host 127.0.0.1 --port 8765 --open
```

工作台地址为 `http://127.0.0.1:8765`，终端按 `Ctrl+C` 停止服务。排盘命令可使用下面的合成示例。

```bash
.venv/bin/python -m ziwei_e.cli chart --date '2000-06-15 12:00' --gender 女
```

## 开发与验证

- `ziwei_e/` 提供历法、排盘、规则推理、HTTP API、MCP 和工作台前端。
- `crates/ziwei-core/` 提供时间轴批量计算、单日查询和报告导出。
- `app/` 提供 Swift/WebKit 桌面窗口和 macOS 打包入口。

```bash
.venv/bin/python -m pytest
cargo test --locked --release --manifest-path crates/ziwei-core/Cargo.toml
.venv/bin/python -m ziwei_e.cli validate --tier all
```

更多信息见 [使用指南](docs/USER_GUIDE.md)、[开发指南](docs/DEVELOPER_GUIDE.md)、[HTTP API 与 MCP](docs/API_AND_MCP.md)、[已知边界](KNOWN_LIMITATIONS.md)及[第三方声明](THIRD_PARTY.md)。
