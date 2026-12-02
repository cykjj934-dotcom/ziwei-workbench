# 合成图表

本目录 SVG 由 `tools/gen_charts.py` 从 `docs/benchmark-*.json` 的原始测量数字生成，仅汇总合成日期区间的运行结果；不含任何真实命主资料。

- `chart-latency.svg`：逐日／逐时索引查询 p50／p95／max 延迟（ms）。
- `chart-phase-timings.svg`：4745 个槽位各阶段耗时（秒）。
- `chart-resource.svg`：峰值驻留内存（MiB）与落盘行数（×10k）。

重新生成：`.venv/bin/python tools/gen_charts.py`。图表数值以原始 JSON 为准；如基准重跑后 SVG 未刷新，以 `docs/benchmark-*.json` 为证据来源。
