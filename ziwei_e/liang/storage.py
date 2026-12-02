"""本地优先 SQLite + FTS5 存储、版本化确定性缓存、迁移与备份恢复引擎（Section 12, 14, 18）。

严格保证：
1. 缓存键完整纳入：命盘输入参数、ENGINE_VERSION、RULESET_VERSION、门派十干/安星配置、历法时区/夏令时配置及运限参数。
   任何规则或门派配置变更均自动产生新键并支持一键清理旧版本缓存（自动缓存失效）。
2. SQLite WAL 模式 + 显式 ``schema_migrations`` 表管理无损升级迁移。
3. SQLite FTS5（``unicode61`` 分词）索引梁派规则库、十八星性、文献登记表与宫位化象，支持毫秒级本地检索，
   使 MCP 客户端按需拉取单条证据而无需向大模型灌入整套规则文档。
4. 完整本地命盘档案增删改查、SHA-256 完整性校验备份导出与恢复导入，零遥测、零云端上传。
"""
from __future__ import annotations

from datetime import datetime
import hashlib
import json
from pathlib import Path
import sqlite3
import threading
import zlib
from typing import Any

from .. import constants as C
from .dsl import load_rules
from .provenance import LIANG_PALACE_DOMAINS, load_liang_primary_data, load_source_registry

SCHEMA_VERSION = 2

DEFAULT_DB_DIR = Path.home() / ".ziwei-workbench"
DEFAULT_DB_PATH = DEFAULT_DB_DIR / "workbench_v1.sqlite3"


def compute_deterministic_cache_key(
    namespace: str,
    chart_params: dict[str, Any],
    *,
    school_config: dict[str, Any] | None = None,
    temporal_config: dict[str, Any] | None = None,
    extra: dict[str, Any] | None = None,
) -> str:
    """构造包含引擎版本、规则集版本、排盘/门派/历法/运限全参数的确定性内容寻址缓存键。"""
    envelope = {
        "ns": namespace,
        "engine_version": C.ENGINE_VERSION,
        "ruleset_version": C.RULESET_VERSION,
        "chart": chart_params,
        "school": school_config or {},
        "temporal": temporal_config or {},
        "extra": extra or {},
    }
    canonical_bytes = json.dumps(envelope, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(canonical_bytes).hexdigest()[:20]
    return f"res:{namespace}:{digest}"


class WorkbenchStorage:
    """线程安全的本地 SQLite + FTS5 存储与缓存管理器。"""

    def __init__(self, db_path: Path | str | None = None):
        self.db_path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
        if str(self.db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self.cache_hits = 0
        self.cache_misses = 0
        self._init_and_migrate()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _init_and_migrate(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute("PRAGMA synchronous=NORMAL;")
            cur.execute("PRAGMA foreign_keys=ON;")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL,
                    description TEXT NOT NULL
                );
                """
            )
            applied = {row["version"] for row in cur.execute("SELECT version FROM schema_migrations")}

            if 1 not in applied:
                cur.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS saved_charts (
                        chart_id TEXT PRIMARY KEY,
                        label TEXT NOT NULL,
                        gender TEXT NOT NULL,
                        calendar_mode TEXT NOT NULL,
                        birth_payload_json TEXT NOT NULL,
                        tags_json TEXT NOT NULL DEFAULT '[]',
                        notes TEXT NOT NULL DEFAULT '',
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS analysis_cache (
                        cache_key TEXT PRIMARY KEY,
                        namespace TEXT NOT NULL,
                        engine_version TEXT NOT NULL,
                        ruleset_version TEXT NOT NULL,
                        payload_zlib BLOB NOT NULL,
                        raw_bytes INTEGER NOT NULL,
                        created_at TEXT NOT NULL,
                        hit_count INTEGER NOT NULL DEFAULT 0
                    );
                    CREATE INDEX IF NOT EXISTS idx_cache_versions
                        ON analysis_cache(engine_version, ruleset_version);

                    CREATE TABLE IF NOT EXISTS app_settings (
                        key TEXT PRIMARY KEY,
                        value_json TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );
                    """
                )
                cur.execute(
                    "INSERT INTO schema_migrations(version, applied_at, description) VALUES (?, ?, ?)",
                    (1, datetime.now().astimezone().isoformat(), "Initial saved_charts, analysis_cache, app_settings"),
                )

            if 2 not in applied:
                cur.executescript(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS fts_knowledge USING fts5(
                        doc_id UNINDEXED,
                        kind,
                        title,
                        body,
                        source_id UNINDEXED,
                        tokenize = 'unicode61'
                    );
                    """
                )
                cur.execute(
                    "INSERT INTO schema_migrations(version, applied_at, description) VALUES (?, ?, ?)",
                    (2, datetime.now().astimezone().isoformat(), "Add FTS5 local knowledge index for rules, stars, and sources"),
                )
            self._conn.commit()
            self.invalidate_stale_versions()
            self._ensure_fts_populated()

    def invalidate_stale_versions(self) -> int:
        """自动清除不匹配当前 ENGINE_VERSION 或 RULESET_VERSION 的陈旧缓存。"""
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM analysis_cache WHERE engine_version != ? OR ruleset_version != ?",
                (C.ENGINE_VERSION, C.RULESET_VERSION),
            )
            self._conn.commit()
            return cur.rowcount

    def invalidate_all_cache(self) -> int:
        """当门派或规则自定义变更后手动/自动清空全部推理缓存。"""
        with self._lock:
            cur = self._conn.execute("DELETE FROM analysis_cache")
            self._conn.commit()
            return cur.rowcount

    def _ensure_fts_populated(self) -> None:
        with self._lock:
            cnt = self._conn.execute("SELECT COUNT(*) AS n FROM fts_knowledge").fetchone()["n"]
            if cnt > 0:
                return
            rows: list[tuple[str, str, str, str, str]] = []
            for r in load_rules():
                rows.append((
                    r.rule_id,
                    "rule",
                    f"{r.rule_id} {r.title}",
                    f"{r.category} {r.interpretation_template} {' '.join(r.question_links)}",
                    r.source_id,
                ))
            pdata = load_liang_primary_data()
            for s in pdata.get("star_definitions", []):
                if isinstance(s, dict) and "star" in s:
                    rows.append((
                        f"STAR-{s['star']}",
                        "star",
                        f"{s['star']}（{s.get('element', '')}·{s.get('archetype', '')}）",
                        f"{s.get('domains', '')} {s.get('health_rules', '')} {s.get('note', '')}",
                        "SRC-2A-LIANG-02",
                    ))
            for pname, dom in LIANG_PALACE_DOMAINS.items():
                rows.append((f"PALACE-{pname}", "palace", f"{pname}职司", dom, "SRC-2A-LIANG-03"))
            for src in load_source_registry().get("sources", []):
                rows.append((
                    src["source_id"],
                    "source",
                    src.get("name", src["source_id"]),
                    f"{src.get('category', '')} {src.get('role', '')} {src.get('url', '')}",
                    src["source_id"],
                ))
            self._conn.executemany(
                "INSERT INTO fts_knowledge(doc_id, kind, title, body, source_id) VALUES (?, ?, ?, ?, ?)",
                rows,
            )
            self._conn.commit()

    def search_knowledge(self, query_text: str, *, limit: int = 12) -> list[dict[str, Any]]:
        """检索本地规则、星性与文献知识库（FTS5 优先，短词自动回退 LIKE 精确子串匹配）。"""
        q = query_text.strip()
        if not q:
            return []
        with self._lock:
            # 对中文单字/双字术语（如「贪狼」「两头见忌」「棋逢敌手」）使用确定性子串优先匹配 + FTS5 联合
            like_pat = f"%{q}%"
            rows = self._conn.execute(
                """
                SELECT doc_id, kind, title, body, source_id
                FROM fts_knowledge
                WHERE title LIKE ? OR body LIKE ?
                LIMIT ?
                """,
                (like_pat, like_pat, limit),
            ).fetchall()
            if not rows:
                safe_tokens = [tok for tok in q.replace('"', ' ').split() if tok]
                if safe_tokens:
                    fts_expr = " OR ".join(f'"{t}"' for t in safe_tokens[:6])
                    try:
                        rows = self._conn.execute(
                            "SELECT doc_id, kind, title, body, source_id FROM fts_knowledge WHERE fts_knowledge MATCH ? LIMIT ?",
                            (fts_expr, limit),
                        ).fetchall()
                    except sqlite3.OperationalError:
                        rows = []
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # 内容寻址推理缓存读写
    # ------------------------------------------------------------------
    def get_cached(self, cache_key: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT payload_zlib FROM analysis_cache
                WHERE cache_key = ? AND engine_version = ? AND ruleset_version = ?
                """,
                (cache_key, C.ENGINE_VERSION, C.RULESET_VERSION),
            ).fetchone()
            if row is None:
                self.cache_misses += 1
                return None
            self.cache_hits += 1
            self._conn.execute(
                "UPDATE analysis_cache SET hit_count = hit_count + 1 WHERE cache_key = ?",
                (cache_key,),
            )
            self._conn.commit()
            raw = zlib.decompress(row["payload_zlib"])
            return json.loads(raw.decode("utf-8"))

    def put_cached(self, cache_key: str, namespace: str, payload: dict[str, Any]) -> int:
        raw_bytes = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        comp = zlib.compress(raw_bytes, level=3)
        now = datetime.now().astimezone().isoformat()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO analysis_cache(cache_key, namespace, engine_version, ruleset_version, payload_zlib, raw_bytes, created_at, hit_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, 0)
                ON CONFLICT(cache_key) DO UPDATE SET
                    payload_zlib = excluded.payload_zlib,
                    raw_bytes = excluded.raw_bytes,
                    created_at = excluded.created_at
                """,
                (cache_key, namespace, C.ENGINE_VERSION, C.RULESET_VERSION, comp, len(raw_bytes), now),
            )
            self._conn.commit()
        return len(raw_bytes)

    def cache_stats(self) -> dict[str, Any]:
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) AS entries, COALESCE(SUM(raw_bytes), 0) AS raw_total, COALESCE(SUM(LENGTH(payload_zlib)), 0) AS comp_total FROM analysis_cache"
            ).fetchone()
            total_reqs = self.cache_hits + self.cache_misses
            return {
                "db_path": str(self.db_path),
                "schema_version": SCHEMA_VERSION,
                "entries": row["entries"],
                "raw_bytes_total": row["raw_total"],
                "compressed_bytes_total": row["comp_total"],
                "session_hits": self.cache_hits,
                "session_misses": self.cache_misses,
                "hit_rate": round(self.cache_hits / total_reqs, 4) if total_reqs else 0.0,
            }

    # ------------------------------------------------------------------
    # 本地命盘档案与偏好设置 CRUD
    # ------------------------------------------------------------------
    def save_chart_profile(
        self,
        label: str,
        birth_payload: dict[str, Any],
        *,
        chart_id: str | None = None,
        tags: list[str] | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        if not label or not label.strip():
            raise ValueError("命盘名称不能为空")
        gender = str(birth_payload.get("gender", "男"))
        if gender not in ("男", "女"):
            raise ValueError("性别须为 男 或 女")
        cal_mode = str(birth_payload.get("calendar_mode", "solar"))
        raw_json = json.dumps(birth_payload, ensure_ascii=False, sort_keys=True)
        cid = chart_id or ("chart:" + hashlib.sha256(f"{label}:{raw_json}".encode("utf-8")).hexdigest()[:12])
        now = datetime.now().astimezone().isoformat()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO saved_charts(chart_id, label, gender, calendar_mode, birth_payload_json, tags_json, notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(chart_id) DO UPDATE SET
                    label = excluded.label,
                    gender = excluded.gender,
                    calendar_mode = excluded.calendar_mode,
                    birth_payload_json = excluded.birth_payload_json,
                    tags_json = excluded.tags_json,
                    notes = excluded.notes,
                    updated_at = excluded.updated_at
                """,
                (cid, label.strip(), gender, cal_mode, raw_json, json.dumps(tags or [], ensure_ascii=False), notes, now, now),
            )
            self._conn.commit()
        return self.get_chart_profile(cid)  # type: ignore[return-value]

    def get_chart_profile(self, chart_id: str) -> dict[str, Any] | None:
        with self._lock:
            r = self._conn.execute("SELECT * FROM saved_charts WHERE chart_id = ?", (chart_id,)).fetchone()
            if r is None:
                return None
            return {
                "chart_id": r["chart_id"],
                "label": r["label"],
                "gender": r["gender"],
                "calendar_mode": r["calendar_mode"],
                "birth_payload": json.loads(r["birth_payload_json"]),
                "tags": json.loads(r["tags_json"]),
                "notes": r["notes"],
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            }

    def list_chart_profiles(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM saved_charts ORDER BY updated_at DESC").fetchall()
            return [
                {
                    "chart_id": r["chart_id"],
                    "label": r["label"],
                    "gender": r["gender"],
                    "calendar_mode": r["calendar_mode"],
                    "birth_payload": json.loads(r["birth_payload_json"]),
                    "tags": json.loads(r["tags_json"]),
                    "notes": r["notes"],
                    "created_at": r["created_at"],
                    "updated_at": r["updated_at"],
                }
                for r in rows
            ]

    def delete_chart_profile(self, chart_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM saved_charts WHERE chart_id = ?", (chart_id,))
            self._conn.commit()
            return cur.rowcount > 0

    def set_setting(self, key: str, value: Any) -> None:
        now = datetime.now().astimezone().isoformat()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO app_settings(key, value_json, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at
                """,
                (key, json.dumps(value, ensure_ascii=False), now),
            )
            self._conn.commit()
        if key in ("school_config", "temporal_config"):
            self.invalidate_all_cache()

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self._lock:
            row = self._conn.execute("SELECT value_json FROM app_settings WHERE key = ?", (key,)).fetchone()
            return json.loads(row["value_json"]) if row else default

    def get_all_settings(self) -> dict[str, Any]:
        with self._lock:
            rows = self._conn.execute("SELECT key, value_json FROM app_settings").fetchall()
            return {r["key"]: json.loads(r["value_json"]) for r in rows}

    # ------------------------------------------------------------------
    # 备份导出与完整性校验恢复（Section 18）
    # ------------------------------------------------------------------
    def export_backup(self) -> dict[str, Any]:
        body = {
            "schema_version": SCHEMA_VERSION,
            "engine_version": C.ENGINE_VERSION,
            "exported_at": datetime.now().astimezone().isoformat(),
            "saved_charts": self.list_chart_profiles(),
            "settings": self.get_all_settings(),
        }
        canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        sha256 = hashlib.sha256(canonical).hexdigest()
        return {"backup": body, "sha256": sha256}

    def restore_backup(self, envelope: dict[str, Any]) -> dict[str, Any]:
        if "backup" not in envelope or "sha256" not in envelope:
            raise ValueError("备份包缺少 backup 或 sha256 校验字段")
        body = envelope["backup"]
        canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        actual_sha = hashlib.sha256(canonical).hexdigest()
        if actual_sha != envelope["sha256"]:
            raise ValueError("备份包 SHA-256 完整性校验失败，拒绝恢复以防损坏数据")
        restored_charts = 0
        for ch in body.get("saved_charts", []):
            self.save_chart_profile(
                ch["label"],
                ch["birth_payload"],
                chart_id=ch.get("chart_id"),
                tags=ch.get("tags", []),
                notes=ch.get("notes", ""),
            )
            restored_charts += 1
        for k, v in body.get("settings", {}).items():
            self.set_setting(k, v)
        return {"ok": True, "restored_charts": restored_charts, "restored_settings": len(body.get("settings", {}))}
