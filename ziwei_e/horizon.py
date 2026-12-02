"""Indexed, resumable offline storage for the complete daily and hourly pipeline."""
from contextlib import contextmanager
from datetime import date, timedelta
import json
from pathlib import Path
import sqlite3
import orjson
import zstandard as zstd

from .calendar import SHICHEN
from .chart_store import config_hash, config_of
from .constants import ENGINE_VERSION, RULESET_VERSION
from .narrative import rule_reference
from .pipeline import Pipeline
from .runtime_coverage import track
from .temporal import timing_dependencies, timing_keys, topic_activation_palaces
from .topic_engine import TopicEngine

SLOTS = ("日", *SHICHEN)
SCHEMA = 3
DEFAULT_ROOT = Path.home() / "Library" / "Application Support" / "Ziwei Workbench"
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY, profile TEXT NOT NULL REFERENCES profiles(id),
    version TEXT NOT NULL, config TEXT NOT NULL, start INTEGER NOT NULL,
    end INTEGER NOT NULL, hourly INTEGER NOT NULL, next INTEGER NOT NULL,
    error TEXT
);
CREATE TABLE IF NOT EXISTS results (
    run TEXT NOT NULL, day INTEGER NOT NULL, slot INTEGER NOT NULL, payload BLOB NOT NULL,
    echo INTEGER NOT NULL, PRIMARY KEY(run, day, slot)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS terms (
    run TEXT NOT NULL, kind TEXT NOT NULL, value TEXT NOT NULL, day INTEGER NOT NULL,
    mask INTEGER NOT NULL, PRIMARY KEY(run, kind, value, day)
) WITHOUT ROWID;
"""
VERSION = f"{ENGINE_VERSION}/{RULESET_VERSION}/{SCHEMA}"


def encode(obj):
    return orjson.dumps(obj, option=orjson.OPT_NON_STR_KEYS)


def decode_slot(data):
    record = orjson.loads(data)
    basis = record["explanation"]["narrative"]["sections"]["10"]
    if "飞星规则证明" not in basis:
        basis["飞星规则证明"] = [rule_reference(rule) for rule in record["rules"]]
    return record


def anniversary(start: date, years: int = 80) -> date:
    try:
        return start.replace(year=start.year + years)
    except ValueError:
        if (start.month, start.day) != (2, 29):
            raise
        return date(start.year + years, 2, 28)


class Horizon:
    def __init__(self, path=DEFAULT_ROOT / "workbench.sqlite3"):
        self._topic_engines: dict[str, TopicEngine] = {}
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path.touch(mode=0o600, exist_ok=True)
        with self.connect() as db:
            if db.execute("PRAGMA user_version").fetchone()[0] not in (0, SCHEMA):
                raise ValueError("工作台数据库版本不兼容")
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA_SQL)
            db.execute(f"PRAGMA user_version={SCHEMA}")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=20)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def save_profile(self, name, payload):
        name = str(name).strip()
        if not name or len(name) > 80:
            raise ValueError("命盘名称须为 1–80 个字符")
        identity = config_hash(payload)
        with self.connect() as db:
            db.execute("INSERT INTO profiles VALUES (?, ?, ?) ON CONFLICT(id) "
                       "DO UPDATE SET name=excluded.name", (identity, name, encode(payload)))
        return identity

    def profiles(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT id, name FROM profiles ORDER BY name, id")]

    def profile(self, identity):
        with self.connect() as db:
            row = db.execute("SELECT payload FROM profiles WHERE id=?", (identity,)).fetchone()
        if row is None:
            raise ValueError("命盘档案不存在")
        return json.loads(row["payload"])

    def prepare(self, profile, chart, cfg, start, end, hourly):
        if end < start:
            raise ValueError("结束日期早于开始日期")
        config = config_of(chart, cfg, start=str(start), end=str(end), hourly=hourly)
        identity = config_hash({**config, "profile": profile, "format": VERSION})
        start, end = start.toordinal(), end.toordinal()
        with self.connect() as db:
            db.execute("INSERT OR IGNORE INTO runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL)",
                       (identity, profile, VERSION, encode(config), start, end, int(hourly), start))
        return identity

    def _run(self, db, identity):
        row = db.execute("SELECT * FROM runs WHERE id=? AND version=?", (identity, VERSION)).fetchone()
        if row is None:
            raise ValueError("计算任务不存在或版本已失效")
        return row

    def runs(self, profile):
        with self.connect() as db:
            rows = db.execute("SELECT * FROM runs WHERE profile=? AND version=? ORDER BY rowid DESC",
                              (profile, VERSION)).fetchall()
        return [self.status_row(row) for row in rows]

    @staticmethod
    def status_row(row):
        return {"id": row["id"], "profile": row["profile"], "start": str(date.fromordinal(row["start"])),
                "end": str(date.fromordinal(row["end"])), "hourly": bool(row["hourly"]),
                "days": row["end"] - row["start"] + 1, "done": row["next"] - row["start"],
                "complete": row["next"] > row["end"], "error": row["error"]}

    def analysis_profile(self, identity=None, profile=None):
        if identity:
            stored = self.status(identity)["profile"]
            if profile is not None and profile != stored:
                raise ValueError("计算区间与命盘档案不匹配")
            return stored
        if profile is None:
            raise ValueError("需要 profile 或 run 之一")
        return profile

    def status(self, identity):
        with self.connect() as db:
            return self.status_row(self._run(db, identity))

    @staticmethod
    def search_terms(result):
        terms = {("rule", row["id"]) for row in (*result["rules"], *result["combos"])}
        for signal in result["signals"]:
            layer, hua, star = signal["layer"], signal["hua"], signal["star"]
            target, role = signal["target"], signal["target_name"]
            terms.update({("star", star), ("palace", target), ("palace", role),
                          ("signal", f"{layer}|{hua}|{star}|{role}")})
        if result["echo"]:
            terms.add(("theme", "月日同指"))
        if any(event["kind"] == "转折" for event in result["temporal_events"]):
            terms.add(("theme", "禄忌转换"))
        terms.update(("theme", row["name"]) for row in result["combos"])
        rules, layers = result["rules"], result["layers"]
        timing = list(timing_keys(rules, layers))
        if timing:
            terms.update(("timing", "|".join(key)) for key in timing)
        deps = list(timing_dependencies(rules, layers, keys=timing))
        if deps:
            terms.update(("timing_dependency", dependency.index_key(stage))
                         for dependency, stage in deps)
        return terms

    def compute(self, identity, chart, cfg, *, batch_days=64):
        with self.connect() as db:
            run = self._run(db, identity)
            expected = config_of(chart, cfg, start=str(date.fromordinal(run["start"])),
                                 end=str(date.fromordinal(run["end"])), hourly=bool(run["hourly"]))
            if config_hash(expected) != config_hash(json.loads(run["config"])):
                raise ValueError("命盘或配置与已存区间不一致")
            db.execute("UPDATE runs SET error=NULL WHERE id=?", (identity,))
        if run["next"] > run["end"]:
            return self.status(identity)
        track("T095", evaluated=True, scope="SQLite日时域")
        self._topic_engines[identity] = TopicEngine(chart, cfg)
        pipeline = Pipeline(chart, cfg, date.fromordinal(run["start"]), date.fromordinal(run["end"]))
        db = sqlite3.connect(self.path, timeout=20)
        db.execute("PRAGMA synchronous=NORMAL")
        daily_compressor = zstd.ZstdCompressor(level=1, write_checksum=True)
        try:
            for n in range(run["next"], run["end"] + 1, batch_days):
                stop = min(run["end"] + 1, n + batch_days)
                results, terms = [], []
                for ordinal in range(n, stop):
                    d = date.fromordinal(ordinal)
                    masks = {}
                    for index in range(13 if run["hourly"] else 1):
                        result = pipeline.execute(d, index - 1 if index else None, serialized=True)
                        # The narrative references the same rule proofs as the slot.
                        # Store those proofs once and reconstruct the full public record on reads.
                        del result["explanation"]["narrative"]["sections"][10]["飞星规则证明"]
                        data = encode(result)
                        if index:
                            packed = hourly_compressor.compress(data)
                        else:
                            packed = daily_compressor.compress(data)
                            if run["hourly"]:
                                hourly_compressor = zstd.ZstdCompressor(level=1, dict_data=self.dictionary(data),
                                                                         write_checksum=True)
                        results.append((identity, ordinal, index, packed, bool(result["echo"])))
                        for term in self.search_terms(result):
                            masks[term] = masks.get(term, 0) | (1 << index)
                    terms.extend((identity, kind, value, ordinal, mask)
                                 for (kind, value), mask in sorted(masks.items()))
                with db:
                    changed = db.execute("UPDATE runs SET next=? WHERE id=? AND next=?",
                                         (stop, identity, n))
                    if changed.rowcount != 1:
                        return self.status(identity)
                    db.executemany("INSERT INTO results VALUES (?, ?, ?, ?, ?)", results)
                    db.executemany("INSERT INTO terms VALUES (?, ?, ?, ?, ?)", terms)
        except Exception as exc:
            with self.connect() as db:
                db.execute("UPDATE runs SET error=? WHERE id=?", (str(exc), identity))
            raise
        finally:
            db.close()
        status = self.status(identity)
        track("T095", fired=status["complete"], scope="SQLite日时域")
        return status

    def get(self, identity, d, slot="日"):
        ordinal, index = d.toordinal(), SLOTS.index(slot)
        with self.connect() as db:
            self._run(db, identity)
            rows = db.execute("SELECT slot, payload FROM results WHERE run=? AND day=? "
                              "AND slot IN (0, ?) ORDER BY slot",
                              (identity, ordinal, index)).fetchall()
        if not rows or rows[-1]["slot"] != index:
            return None
        data = zstd.ZstdDecompressor().decompress(rows[0]["payload"])
        return decode_slot(self.unpack(rows[-1]["payload"], data) if index else data)

    @staticmethod
    def dictionary(daily):
        return zstd.ZstdCompressionDict(daily, dict_type=zstd.DICT_TYPE_RAWCONTENT)

    @classmethod
    def unpack(cls, blob, daily):
        return zstd.ZstdDecompressor(dict_data=cls.dictionary(daily)).decompress(blob)

    def calendar(self, identity, start, end):
        with self.connect() as db:
            self._run(db, identity)
            rows = db.execute("SELECT day, count(*) AS slots, max(CASE WHEN slot=0 THEN echo ELSE 0 END) AS echo "
                              "FROM results WHERE run=? AND day BETWEEN ? AND ? GROUP BY day",
                              (identity, start.toordinal(), end.toordinal())).fetchall()
        return [{"date": str(date.fromordinal(row["day"])), "slots": row["slots"], "echo": bool(row["echo"])}
                for row in rows]

    def timeline(self, identity):
        with self.connect() as db:
            self._run(db, identity)
            rows = db.execute("SELECT day, echo FROM results WHERE run=? AND slot=0 ORDER BY day",
                              (identity,)).fetchall()
        months = {}
        for row in rows:
            key = str(date.fromordinal(row["day"]))[:7]
            month = months.setdefault(key, {"m": key, "d": 0, "f": 0})
            month["d"] += 1
            month["f"] += row["echo"]
        return list(months.values())

    def search(self, identity, kind, value, start, end, limit=250, granularity="daily",
               offset=0):
        if kind not in ("rule", "star", "palace", "theme", "signal") or not value:
            raise ValueError("请输入查找类型与名称")
        mask = {"daily": 1, "hourly": 8190, "all": 8191}[granularity]
        limit = min(max(int(limit), 1), 1000)
        offset = max(int(offset), 0)
        with self.connect() as db:
            self._run(db, identity)
            rows = db.execute("SELECT day, mask FROM terms WHERE run=? AND kind=? AND value=? "
                              "AND day BETWEEN ? AND ? AND (mask & ?) != 0 ORDER BY day "
                              "LIMIT ? OFFSET ?",
                              (identity, kind, value, start.toordinal(), end.toordinal(), mask,
                               limit + 1, offset)).fetchall()
        hits = [{"date": str(date.fromordinal(row["day"])),
                 "slots": [slot for i, slot in enumerate(SLOTS) if row["mask"] & mask & (1 << i)]}
                for row in rows[:limit]]
        windows = []
        for hit in hits:
            day = hit["date"]
            if windows and date.fromisoformat(day) - date.fromisoformat(windows[-1]["end"]) == timedelta(days=1):
                windows[-1]["end"] = day
            else:
                windows.append({"start": day, "end": day})
        track("T096", fired=bool(hits), proof=bool(hits), query_only=True, scope="SQLite时间域索引")
        return {"hits": hits, "windows": windows, "more": len(rows) > limit}

    def related(self, identity, anchor, queries, *, granularity="all", anchor_slot="日",
                limit=2, include_anchor=False, start=None, end=None):
        """Nearest exact matches on both sides, chronological by date then slot.

        The anchor carries a slot index. Rows on the anchor date are split by
        slot: earlier slots fall under ``before``, later slots under ``after``;
        cross-day rows keep their full scope mask. Cross-day and cross-period
        indexing is unchanged.

        ``include_anchor`` keeps the anchor-date row itself in an ``anchor``
        side; this is used for within-month funnel links whose anchor record
        is the hit, not a neighbor. Neighbor-only inheritance queries leave it
        off.
        """
        mask = {"daily": 1, "hourly": 8190, "all": 8191}[granularity]
        if anchor_slot not in SLOTS:
            raise ValueError("时辰基准无效")
        anchor_idx = SLOTS.index(anchor_slot)
        anchor_ord = anchor.toordinal()
        limit = min(max(int(limit), 1), 10)
        out = []

        lower = start.toordinal() if start else date.min.toordinal()
        upper = end.toordinal() if end else date.max.toordinal()
        if upper < lower:
            raise ValueError("结束日期早于开始日期")

        def slots_for(bits, day_ord):
            return {"date": str(date.fromordinal(day_ord)),
                    "slots": [label for i, label in enumerate(SLOTS) if bits & (1 << i)]}

        with self.connect() as db:
            run = self._run(db, identity)
            for kind, value in dict.fromkeys(queries):
                group = {"kind": kind, "value": value}
                same_day = db.execute(
                    "SELECT mask FROM terms WHERE run=? AND kind=? AND value=? AND day=?",
                    (identity, kind, value, anchor_ord)).fetchone() if lower <= anchor_ord <= upper else None
                anchor_mask = same_day["mask"] & mask if same_day else 0
                for side, cmp, order in (("before", "<", "DESC"), ("after", ">", "ASC")):
                    # The day summary is a separate resolution with no position among the twelve hours.
                    same_bits = 0
                    if anchor_idx:
                        if side == "before":
                            same_bits = anchor_mask & ((1 << anchor_idx) - 2)
                        else:
                            same_bits = anchor_mask & ~((1 << (anchor_idx + 1)) - 1)
                    hits = [slots_for(same_bits, anchor_ord)] if same_bits else []
                    rows = db.execute(
                        "SELECT day, mask FROM terms WHERE run=? AND kind=? AND value=? "
                        f"AND day BETWEEN ? AND ? AND day {cmp} ? AND (mask & ?) != 0 "
                        f"ORDER BY day {order} LIMIT ?",
                        (identity, kind, value, lower, upper, anchor_ord, mask, limit - len(hits)))
                    hits.extend(slots_for(row["mask"] & mask, row["day"]) for row in rows)
                    group[side] = hits
                if include_anchor:
                    group["anchor"] = [slots_for(anchor_mask, anchor_ord)] if anchor_mask else []
                if group["before"] or group["after"] or group.get("anchor"):
                    out.append(group)
                    if kind == "timing_dependency":
                        track("D06", temporal=True, scope="跨期")
            return {"coverage": self.status_row(run), "references": out}

    def related_to_record(self, identity, record):
        d = date.fromisoformat(record["date"])
        anchor_slot = record.get("slot", "日")
        queries = [("signal", "|".join(s[key] for key in ("layer", "hua", "star", "target_name")))
                   for s in record["signals"] if s["layer"] in ("流日", "流时")]
        # Look for other stages of the same physical D06 edge, even when the
        # anchor is only an annual or monthly match.
        edges = {key[:-1] for key in timing_keys(record["rules"], record["layers"])}
        queries.extend(("timing", "|".join((*edge, stage))) for edge in sorted(edges)
                       for stage in ("流年", "流月", "流日", "流时"))
        original_scope = "daily" if anchor_slot == "日" else "hourly"
        result = self.related(identity, d, queries, granularity=original_scope,
                              anchor_slot=anchor_slot)
        inheritance_queries, funnel_queries = [], []
        dependencies = {dep for dep, _ in timing_dependencies(record["rules"], record["layers"])}
        for dep in sorted(dependencies, key=lambda dep: (dep.edge, dep.annual_year, dep.month_identity)):
            if dep.family == "month_day_funnel":
                stages = ("流日",)
                funnel_queries.extend(("timing_dependency", dep.index_key(stage)) for stage in stages)
            else:
                stages = ("流月", "流日", "流时") if dep.month_identity else ("流年", "流月", "流日", "流时")
                inheritance_queries.extend(("timing_dependency", dep.index_key(stage)) for stage in stages)
        if inheritance_queries:
            result["references"].extend(self.related(identity, d, inheritance_queries,
                                                     anchor_slot=anchor_slot)["references"])
        if funnel_queries:
            # 月内漏斗的锚点记录本身即命中，需保留锚点日行。
            result["references"].extend(self.related(identity, d, funnel_queries,
                                                     anchor_slot=anchor_slot,
                                                     include_anchor=True)["references"])
        for ref in result["references"]:
            if ref["kind"] == "timing_dependency":
                *edge, year, month, stage = ref["value"].split("|")
                family = "month_day_funnel" if edge and edge[0] == "D12" else "period_inheritance"
                ref["dependency"] = {"edge": edge, "annual_year": int(year),
                                     "lunar_month_identity": month or None, "stage": stage,
                                     "family": family}
                ref["relation"] = "month_day_funnel" if family == "month_day_funnel" else "background_inheritance"
            elif ref["kind"] == "timing":
                ref["relation"] = "structural_recurrence"
        return result

    def _topic_engine(self, identity, chart=None, cfg=None) -> TopicEngine:
        eng = self._topic_engines.get(identity)
        if eng is None:
            if chart is None or cfg is None:
                raise ValueError("主题引擎尚未随计算初始化；请先 compute 或传入命盘与配置")
            eng = TopicEngine(chart, cfg)
            self._topic_engines[identity] = eng
        return eng

    def topic_query(self, identity, topic_id, start, end, *, anchor=None, slot="日",
                    granularity="daily", limit=50, offset=0, chart=None, cfg=None,
                    exact_slot=False):
        """主题定向区间查询：索引层宫位匹配 + 分页 + 前后向锚点。

        这是索引激活匹配，不等同于完整时序推断；单槽完整符号核见 ``topic_record``。
        """
        eng = self._topic_engine(identity, chart, cfg)
        lens = eng.natal(topic_id)[0]
        roles = topic_activation_palaces(lens)
        mask = {"daily": 1, "hourly": 8190, "all": 8191}[granularity]
        limit = min(max(int(limit), 1), 1000)
        if exact_slot:
            mask &= 1 << SLOTS.index(slot)
        offset = max(int(offset), 0)
        track("TOPIC_TIME", query_only=True, scope="主题区间查询")
        track("TOPIC_QUERY", query_only=True, scope="主题分页/时辰锚点查询")

        if anchor is not None:
            if isinstance(anchor, str):
                anchor = date.fromisoformat(anchor)
            res = self.related(identity, anchor, [("palace", r) for r in roles],
                               granularity=granularity, anchor_slot=slot, limit=limit, start=start, end=end)
            return {"topic": topic_id, "label": lens.label, "roles": roles, **res}

        placeholders = ",".join("?" for _ in roles)
        with self.connect() as db:
            self._run(db, identity)
            total = db.execute(
                f"SELECT COUNT(DISTINCT day) FROM terms WHERE run=? AND kind='palace' "
                f"AND value IN ({placeholders}) AND day BETWEEN ? AND ? AND (mask & ?) != 0",
                (identity, *roles, start.toordinal(), end.toordinal(), mask)).fetchone()[0]
            day_sub = (f"SELECT DISTINCT day FROM terms WHERE run=? AND kind='palace' "
                       f"AND value IN ({placeholders}) AND day BETWEEN ? AND ? AND (mask & ?) != 0 "
                       f"ORDER BY day LIMIT ? OFFSET ?")
            sub_args = (identity, *roles, start.toordinal(), end.toordinal(), mask, limit, offset)
            rows = db.execute(
                f"SELECT day, mask, value FROM terms WHERE run=? AND kind='palace' "
                f"AND value IN ({placeholders}) AND day IN ({day_sub})",
                (identity, *roles, *sub_args)).fetchall()
        # 跨角色掩码在 Python 层按日合并（SQLite 无位或聚合），避免分组只取单角色槽位。
        merged: dict[int, dict] = {}
        for row in rows:
            bits = row["mask"] & mask
            if not bits:
                continue
            slots = [s for i, s in enumerate(SLOTS) if bits & (1 << i)]
            bucket = merged.setdefault(row["day"], {"date": str(date.fromordinal(row["day"])),
                                                    "slots": set(), "roles": set()})
            bucket["slots"].update(slots)
            bucket["roles"].add(row["value"])
        ordered = sorted(merged.values(), key=lambda r: r["date"])
        timeline = [{"date": v["date"], "slots": [name for name in SLOTS if name in v["slots"]],
                     "roles": sorted(v["roles"])} for v in ordered]
        return {"topic": topic_id, "label": lens.label, "roles": roles,
                "range": {"start": str(start), "end": str(end)},
                "pagination": {"limit": limit, "offset": offset, "total": total,
                               "more": offset + len(timeline) < total},
                "timeline": timeline}

    def topic_timing(self, identity, topic_id, start, end, *, slot="日",
                     required_jobs=(), chart=None, cfg=None, limit=50):
        """Verified D06 refinements and D12 within-month anchors for the topic."""
        if end < start:
            raise ValueError("结束日期早于开始日期")
        eng = self._topic_engine(identity, chart, cfg)
        lens = eng.natal(topic_id)[0]
        primary = frozenset(required_jobs or (lens.primary_job,))
        targets = {branch for branch, job in lens.palace_names.items() if job in primary}
        bit = 1 << SLOTS.index(slot)
        limit = min(max(int(limit), 1), 366)
        months = {}
        days = {}
        with self.connect() as db:
            run = self._run(db, identity)
            rows = db.execute(
                "SELECT value,day FROM terms WHERE run=? AND kind='timing_dependency' "
                "AND day BETWEEN ? AND ? AND (mask & ?) != 0",
                (identity, start.toordinal(), end.toordinal(), bit))
            for row in rows:
                *edge, year, month, stage = row["value"].split("|")
                if not month or stage == "流年":
                    continue
                funnel = edge[0] == "D12"
                target = edge[4] if funnel else edge[2]
                if target not in targets:
                    continue
                rule = "D12" if funnel else "D06"
                item = {"rule": rule, "edge": edge, "annual_year": int(year),
                        "lunar_month_identity": month, "stage": stage,
                        "target": target, "target_role": lens.job_of(target)}
                if not funnel and stage == "流月":
                    group = months.setdefault(row["value"], [item, row["day"], row["day"]])
                    group[1] = min(group[1], row["day"])
                    group[2] = max(group[2], row["day"])
                if stage == "流日" or stage == "流时" and slot != "日":
                    days.setdefault(row["day"], []).append(item)
            coverage = self.status_row(run)
        month_rows = [{"start": str(date.fromordinal(first)), "end": str(date.fromordinal(last)),
                       **item} for item, first, last in sorted(months.values(), key=lambda x: (x[1], x[0]["edge"]))]
        day_rows = [{"date": str(date.fromordinal(ordinal)), "slot": slot,
                     "evidence": sorted(proofs, key=lambda p: (p["rule"], p["stage"], p["edge"]))}
                    for ordinal, proofs in sorted(days.items())]
        return {"coverage": coverage, "month_windows": month_rows[:limit], "day_windows": day_rows[:limit],
                "totals": {"months": len(month_rows), "days": len(day_rows)}, "required_jobs": sorted(primary)}

    def topic_record(self, identity, topic_id, d, slot="日", *, chart=None, cfg=None):
        """单槽完整主题推断：本命缓存符号核 + 当期信号增量激活。"""
        eng = self._topic_engine(identity, chart, cfg)
        row = self.get(identity, d, slot)
        if row is None:
            return {"result": None}
        refs = self.related_to_record(identity, row).get("references", [])
        dependencies: list[dict] = []
        for ref in refs:
            if "dependency" in ref:
                dependencies.append(ref["dependency"])
            elif ref.get("relation") == "structural_recurrence":
                dependencies.append({"family": "structural_recurrence", "value": ref.get("value")})
        result = eng.activate(topic_id, row, dependencies=dependencies)
        result.update(date=row["date"], slot=row["slot"], references=refs)
        return result

    def topic_natal(self, identity, topic_id, *, chart=None, cfg=None):
        """本命符号核缓存摘要（不含当期时序事实）。"""
        return self._topic_engine(identity, chart, cfg).natal_summary(topic_id)

    def topic_timeline(self, identity, lens, start, end, *, anchor=None, limit=200,
                       granularity="daily"):
        """兼容 0.8 接口：按已给透镜做主题时间线查询。"""
        return self.topic_query(identity, lens.topic_id, start, end, anchor=anchor,
                                granularity=granularity, limit=limit)

    def period_report(self, identity, kind, day):
        if kind not in ("month", "year"):
            raise ValueError("区间口径应为 month 或 year")
        start = day.replace(day=1, **({"month": 1} if kind == "year" else {}))
        if kind == "year":
            next_period = start.replace(year=start.year + 1)
        else:
            next_period = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
        end = next_period - timedelta(days=1)
        calendar = self.calendar(identity, start, end)
        with self.connect() as db:
            run = self._run(db, identity)
            matches = db.execute(
                "SELECT value, min(day) AS first, max(day) AS last, count(*) AS days "
                "FROM terms WHERE run=? AND kind='timing' AND day BETWEEN ? AND ? AND (mask & 1) != 0 "
                "GROUP BY value ORDER BY value", (identity, start.toordinal(), end.toordinal())).fetchall()
            dep_matches = db.execute(
                "SELECT value, min(day) AS first, max(day) AS last, count(*) AS days "
                "FROM terms WHERE run=? AND kind='timing_dependency' AND day BETWEEN ? AND ? "
                "AND (mask & 1) != 0 GROUP BY value ORDER BY value",
                (identity, start.toordinal(), end.toordinal())).fetchall()
        rows = [{"edge": row["value"].split("|"), "days": row["days"],
                 "first": str(date.fromordinal(row["first"])), "last": str(date.fromordinal(row["last"]))}
                for row in matches]
        inheritance, funnel = [], []
        for row in dep_matches:
            parts = row["value"].split("|")
            edge, year, month, stage = parts[:-3], parts[-3], parts[-2], parts[-1]
            entry = {"edge": edge, "annual_year": int(year), "lunar_month": month or None,
                     "stage": stage, "days": row["days"],
                     "first": str(date.fromordinal(row["first"])), "last": str(date.fromordinal(row["last"]))}
            (funnel if edge and edge[0] == "D12" else inheritance).append(entry)
        refined = [r for r in rows if r["edge"][-1] == "流日"]
        selected = refined[0]["first"] if refined else calendar[0]["date"] if calendar else None
        sample = self.get(identity, date.fromisoformat(selected)) if selected else None
        label = "月份" if kind == "month" else "年份"
        text = [f"这个公历{label}已有 {len(calendar)} 天计算完成。"]
        if refined:
            text.append(f"{len(refined)} 条大限飞化在同一落宫、星曜及宫职下落实至流日，可打开实例查证（结构重现）。")
        if inheritance:
            text.append(f"{len(inheritance)} 条 D06 跨期继承在本期间内延续至流日；继承依赖同一飞化边的期间身份。")
        if funnel:
            text.append(f"{len(funnel)} 条 D12 月→日漏斗锚点在同一农历月内细化流日；跨月不相连。")
        if sample:
            text.extend(sample["explanation"]["preconditions"][:3])
        return {"period": text, "kind": kind, "start": str(start), "end": str(end),
                "coverage": self.status_row(run), "evidence": rows,
                "dependencies": {"inheritance": inheritance, "funnel": funnel},
                "representative": sample,
                "sample_links": self.related_to_record(identity, sample) if sample else None,
                "limitation": "公历区间汇总；命中表示条款在结构上成立。未计算或无大限的日期不会补造前提。"
                "结构重现、跨期继承与月内漏斗分别统计，不互相升格。"}

    def export(self, identity):
        with self.connect() as db:
            run = self._run(db, identity)
            if run["next"] <= run["end"]:
                raise ValueError("请等待区间计算完成")
            yield encode({"_header": {"version": VERSION, "config": json.loads(run["config"])}}) + b"\n"
            daily = b""
            for row in db.execute("SELECT slot, payload FROM results WHERE run=? ORDER BY day, slot", (identity,)):
                if not row["slot"]:
                    daily = zstd.ZstdDecompressor().decompress(row["payload"])
                    yield encode(decode_slot(daily)) + b"\n"
                else:
                    yield encode(decode_slot(self.unpack(row["payload"], daily))) + b"\n"
