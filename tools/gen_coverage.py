"""从规则注册表生成 docs/COVERAGE.md（保持矩阵与代码同步）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ziwei_e import rules  # noqa: E402

STATUS_LABEL = {"implemented": "已实现", "partial": "部分实现",
                "documented": "仅知识库", "blocked": "资料不足"}


def main() -> None:
    reg = rules.registry()
    cov = rules.coverage_summary()
    lines = ["# 技法覆盖矩阵（自动生成，唯一数据源 rules/techniques.json）", ""]
    lines.append(f"版本：{cov['version']} ｜ 技法总数：**{cov['total']}** ｜ "
                 + " ｜ ".join(f"{STATUS_LABEL[k]}：**{v}**" for k, v in cov["by_status"].items()))
    lines.append("")
    lines.append("## 按流派分布")
    lines.append("")
    lines.append("| 流派 | 已实现 | 部分 | 仅知识库 | 资料不足 |")
    lines.append("|---|---|---|---|---|")
    for school, d in cov["by_school"].items():
        lines.append(f"| {school} | {d.get('implemented', 0)} | {d.get('partial', 0)} | "
                     f"{d.get('documented', 0)} | {d.get('blocked', 0)} |")
    lines.append("")
    lines.append("## 全量清单")
    lines.append("")
    lines.append("| ID | 技法 | 流派 | 状态 | 实现位置 | 出处/说明 |")
    lines.append("|---|---|---|---|---|---|")
    for t in reg["techniques"]:
        lines.append(f"| {t['id']} | {t['name']} | {t['school']} | {STATUS_LABEL[t['status']]} | "
                     f"`{t['module']}` | {t['source']} |")
    lines.append("")
    lines.append("> 纪律：`已实现` 必须能在代码中定位且被测试覆盖；`仅知识库` 与 `资料不足` "
                 "不得在输出中伪装为实现；部分实现须在 GAPS.md 写清缺哪一步。")
    out = ROOT / "docs" / "COVERAGE.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"written {out} ({len(lines)} lines)")


if __name__ == "__main__":
    main()
