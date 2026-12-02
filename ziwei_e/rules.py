"""规则注册表与流派配置加载（版本化知识库）。

- techniques.json 是技法覆盖矩阵的唯一数据源（docs/COVERAGE.md 由它生成）；
- 每条技法必须带 status 与 source，禁止"假装已实现"；
- 流派冲突在 constants.SIHUA_VARIANTS 登记，不在推演中暗混。
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from . import constants as C

RULES_DIR = Path(__file__).resolve().parent / "data"


@lru_cache(maxsize=1)
def registry() -> dict:
    path = RULES_DIR / "techniques.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    ids = [t["id"] for t in data["techniques"]]
    assert len(ids) == len(set(ids)), "技法 ID 重复"
    for t in data["techniques"]:
        assert t["status"] in {"implemented", "partial", "documented", "blocked"}, t["id"]
    return data


def techniques(status: str | None = None, school: str | None = None) -> list[dict]:
    rows = registry()["techniques"]
    if status:
        rows = [r for r in rows if r["status"] == status]
    if school:
        rows = [r for r in rows if r["school"] == school]
    return rows


def coverage_summary() -> dict:
    rows = registry()["techniques"]
    by_status: dict[str, int] = {}
    by_school: dict[str, dict[str, int]] = {}
    for r in rows:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
        s = by_school.setdefault(r["school"], {})
        s[r["status"]] = s.get(r["status"], 0) + 1
    return {"total": len(rows), "version": registry()["version"],
            "by_status": by_status, "by_school": by_school}


def _resolve(path: str) -> bool:
    """解析 a.b.c：优先按最长可导入模块，再逐段 getattr。"""
    import importlib
    parts = path.split(".")
    for i in range(len(parts), 0, -1):
        try:
            obj = importlib.import_module("ziwei_e." + ".".join(parts[:i]))
        except Exception:  # noqa: BLE001
            continue
        try:
            for attr in parts[i:]:
                obj = getattr(obj, attr)
            return True
        except AttributeError:
            return False
    return False


def verify_registry() -> list[str]:
    """自检：模块路径是否可导入、函数是否存在。返回问题清单。"""
    import importlib
    problems = []
    for r in registry()["techniques"]:
        mod = r.get("module", "-")
        if mod in ("-", ""):
            continue
        if mod.startswith("docs/") or "/" in mod:
            continue
        if "." not in mod:
            problems.append(f"{r['id']} 模块路径不合法: {mod}")
            continue
        if not _resolve(mod):
            problems.append(f"{r['id']} 路径无法解析: {mod}")
    return problems


def sihua_variant_report() -> dict:
    """庚/壬/戊 三干的版本差异登记（不暗混）。"""
    from .runtime_coverage import track
    track("T066", fired=True, query_only=True, scope="版本差异")
    return {
        "庚": C.SIHUA_VARIANTS["庚"],
        "壬": C.SIHUA_VARIANTS["壬"],
        "戊": C.SIHUA_VARIANTS["戊"],
        "note": "同一盘同一时刻只用一套表；涉及歧义干的核心论断须双版并列或显式声明所用流派。",
    }
