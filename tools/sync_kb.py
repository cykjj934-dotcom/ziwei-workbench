"""把 07_紫微资料库 的规则表 Markdown 同步进引擎内置离线知识库。

引擎运行时优先读 `ziwei_e/data/kb/`（随包分发），开发态再回落到 `07_紫微资料库/02_规则表/`。
本脚本只做复制，不改写正文；来源等级与出处以原表标注为准。

用法：.venv/bin/python tools/sync_kb.py
"""
from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT.parent / "07_紫微资料库" / "02_规则表"
DST = ROOT / "ziwei_e" / "data" / "kb"


def main() -> None:
    if not SRC.exists():
        raise SystemExit(f"规则表目录不存在：{SRC}")
    if DST.exists():
        shutil.rmtree(DST)
    DST.mkdir(parents=True, exist_ok=True)
    count = 0
    for md in SRC.rglob("*.md"):
        rel = md.relative_to(SRC)
        target = DST / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(md, target)
        count += 1
    print(f"已同步 {count} 个规则表到 {DST}")


if __name__ == "__main__":
    main()
