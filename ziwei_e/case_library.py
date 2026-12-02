"""本地案例库与规则知识库检索（离线，不联网）。

两个子系统：
- 案例库：加载 `data/benchmark/cases.jsonl`（由 tools/import_fate_bench.py 生成），
  按专题/事件/关键词检索历史命例；excluded 条目不进入检索结果。
- 规则库：检索本地 Markdown 规则表，返回文件、小节标题与片段；命中只代表资料相关，
  不等于应期结论。

纪律：
- 案例答案为竞赛题选项/旁证，不构成对命主的断语；third-party 答案已在记录中标注。
- 性格/外貌类 reference_only 条目默认不返回，需显式 include_reference。
- 检索不到返回空列表，不编造条目。
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

PKG_DIR = Path(__file__).resolve().parent
BENCHMARK_DIR = PKG_DIR / "data" / "benchmark"

# 规则表候选根目录（按顺序探测；环境变量优先）
def _kb_roots() -> list[Path]:
    roots: list[Path] = []
    env = os.environ.get("ZIWEI_KB_ROOT")
    if env:
        roots.append(Path(env))
    roots.append(PKG_DIR / "data" / "kb")
    # 开发态：06_紫微飞星工作台/ziwei_e → 项目根/07_紫微资料库
    project_root = PKG_DIR.parent.parent
    roots.append(project_root / "07_紫微资料库" / "02_规则表")
    roots.append(project_root.parent / "07_紫微资料库" / "02_规则表")
    return [r for r in roots if r.exists()]


# ---------- 案例库 ----------

@lru_cache(maxsize=1)
def _load_cases() -> list[dict]:
    path = BENCHMARK_DIR / "cases.jsonl"
    if not path.exists():
        return []
    out: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("boundary") == "excluded":
            continue
        out.append(rec)
    return out


def _case_summary(rec: dict) -> dict:
    zt = rec.get("ziwei") or {}
    return {
        "question_id": rec.get("question_id"),
        "case_id": rec.get("case_id"),
        "source": rec.get("source"),
        "provenance": rec.get("provenance"),
        "topic_id": rec.get("topic_id"),
        "event_id": rec.get("event_id"),
        "boundary": rec.get("boundary"),
        "question": rec.get("question"),
        "options": rec.get("options", []),
        "answer": rec.get("answer"),
        "birth": rec.get("birth", {}),
        "ziwei_summary": {
            "soul": zt.get("soul"), "body": zt.get("body"),
            "five_elements_class": zt.get("five_elements_class"),
        },
        "source_url": rec.get("source_url"),
        "note": "竞赛题选项与旁证，不构成断语；人物身份为传统取象。",
    }


def search_cases(topic: str | None = None, event_id: str | None = None,
                 keyword: str | None = None, include_reference: bool = False,
                 limit: int = 20) -> list[dict]:
    """按专题/事件/关键词检索本地历史命例摘要。"""
    hits: list[dict] = []
    kw = (keyword or "").strip().lower()
    for rec in _load_cases():
        if not include_reference and rec.get("boundary") == "reference_only":
            continue
        if topic and rec.get("topic_id") != topic:
            continue
        if event_id and rec.get("event_id") != event_id:
            continue
        if kw:
            hay = " ".join([str(rec.get("question") or ""), str(rec.get("category_raw") or "")]).lower()
            if kw not in hay:
                continue
        hits.append(_case_summary(rec))
        if len(hits) >= limit:
            break
    return hits


def case_count() -> dict:
    recs = _load_cases()
    return {
        "total": len(recs),
        "output": sum(1 for r in recs if r.get("boundary") == "output"),
        "reference_only": sum(1 for r in recs if r.get("boundary") == "reference_only"),
        "with_event": sum(1 for r in recs if r.get("event_id")),
    }


# ---------- 规则知识库 ----------

def _kb_files() -> list[Path]:
    files: list[Path] = []
    seen: set[str] = set()
    for root in _kb_roots():
        for p in root.rglob("*.md"):
            key = p.relative_to(root).as_posix()
            if key not in seen:
                seen.add(key)
                files.append(p)
    return files


def _sections(path: Path) -> list[dict]:
    """按 Markdown 标题切分小节，保留标题层级与正文片段。"""
    sections: list[dict] = []
    heading = path.stem
    buf: list[str] = []
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if line.lstrip().startswith("#"):
            if buf:
                sections.append({"heading": heading, "body": "\n".join(buf).strip()})
            heading = line.lstrip("# ").strip()
            buf = []
        else:
            buf.append(line)
    if buf:
        sections.append({"heading": heading, "body": "\n".join(buf).strip()})
    return [s for s in sections if s["body"]]


def search_doctrine(query: str, limit: int = 20) -> list[dict]:
    """关键词检索本地规则表；返回文件、小节、命中片段与来源编号。"""
    tokens = [t for t in (query or "").strip().lower().split() if t]
    if not tokens:
        return []
    hits: list[dict] = []
    for path in _kb_files():
        for sec in _sections(path):
            body_low = sec["body"].lower()
            head_low = sec["heading"].lower()
            score = sum(2 if t in head_low else 1 for t in tokens if t in body_low or t in head_low)
            if score == 0:
                continue
            snippet = sec["body"].strip().splitlines()
            snippet = snippet[0][:160] if snippet else ""
            hits.append({
                "rule_ref": f"KB/{path.name}",
                "file": str(path),
                "heading": sec["heading"],
                "snippet": snippet,
                "score": score,
            })
    hits.sort(key=lambda h: -h["score"])
    return hits[:limit]


def doctrine_index() -> list[dict]:
    """列出本地规则表条目（不含正文），供能力清单与覆盖核对。"""
    out: list[dict] = []
    for path in _kb_files():
        out.append({"rule_ref": f"KB/{path.name}", "file": str(path),
                    "sections": [s["heading"] for s in _sections(path)]})
    return out


def source_catalog() -> dict:
    """Return the checked source inventory, separately from executable doctrine."""
    path = PKG_DIR / "data" / "source_catalog.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
