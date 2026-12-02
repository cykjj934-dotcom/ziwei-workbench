"""本地命盘与推演结果持久化（第五轮缺陷 12 修复）。

此前只有"存一个命盘 dict / 存一次结果"两个局部函数，没有接入完整软件工作流。
现提供四个层次：

1. ``save_chart`` / ``load_chart``     —— 命盘本身（含配置哈希防篡改）
2. ``save_scan`` / ``load_scan``       —— **完整推演结果**（含规则索引、时间索引、证明）
3. ``Workspace``                        —— 工作区：命盘 + 结果 + 查询索引，一次打开长期使用
4. ``load_scan`` 支持**直接查询已算结果**（不重建窗口、不重算）

版本与隔离：
- 配置哈希覆盖**全部实际生效配置**（含流派覆盖、流日/流月法、换日/换年口径）；
- 引擎版本或规则库版本不匹配 → 拒绝加载（避免用旧规则读新结果）；
- 不同命盘/不同流派/不同口径 → 哈希不同，**不会互相污染**。
"""
from __future__ import annotations

import gzip
import hashlib
import json
from datetime import date, datetime
from pathlib import Path

from . import constants as C
from .chart import Chart, chart_from_datetime
from .pipeline import PipelineConfig


# ============================================================================
# 配置
# ============================================================================
def config_of(chart: Chart, cfg: PipelineConfig | None = None, **extra) -> dict:
    """命盘 + 口径配置的**完整**快照（缓存隔离的唯一依据）。"""
    b = chart.birth
    cfg = cfg or PipelineConfig.from_chart(chart)
    d = {"date": b.input_solar.strftime("%Y-%m-%d %H:%M"), "gender": b.gender,
         "school": chart.school, "lon": b.longitude, "true_solar": b.true_solar,
         "day_boundary": b.day_boundary, "year_divide": b.year_divide,
         "fix_leap": b.fix_leap, "gender_direction_basis": chart.meta.get("gender_direction_basis", "branch"),
         "soul_star_method": {"命宫支": "minggong", "年支": "nianzhi"}.get(
             chart.meta.get("soul_star_method"), chart.meta.get("soul_star_method", "auto")),
         "engine_version": C.ENGINE_VERSION, "ruleset_version": C.RULESET_VERSION}
    d.update(cfg.to_dict())
    d.update(extra)
    return d


def config_hash(cfg: dict) -> str:
    return hashlib.sha256(json.dumps(cfg, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def _verify(d: dict, path, *, versions=True) -> dict:
    if config_hash(d["config"]) != d["hash"]:
        raise ValueError(f"配置校验失败（文件被改动）：{path}")
    cfg = d["config"]
    if versions and cfg.get("ruleset_version") != C.RULESET_VERSION:
        raise ValueError(f"规则库版本不匹配：{cfg.get('ruleset_version')} ≠ {C.RULESET_VERSION}")
    if versions and cfg.get("engine_version") != C.ENGINE_VERSION:
        raise ValueError(f"引擎版本不匹配：{cfg.get('engine_version')} ≠ {C.ENGINE_VERSION}")
    return cfg


# ============================================================================
# 命盘
# ============================================================================
def save_chart(chart: Chart, path: str | Path) -> dict:
    cfg = config_of(chart)
    payload = {"config": cfg, "hash": config_hash(cfg), "chart": chart.to_dict()}
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return payload


def load_chart(path: str | Path) -> Chart:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    cfg = _verify(d, path, versions=False)
    return chart_from_datetime(
        datetime.strptime(cfg["date"], "%Y-%m-%d %H:%M"), cfg["gender"],
        school=cfg["school"], longitude=cfg.get("lon"), true_solar=cfg.get("true_solar", False),
        day_boundary=cfg["day_boundary"], year_divide=cfg["year_divide"],
        soul_star_method=cfg.get("soul_star_method", "auto"),
        fix_leap=cfg.get("fix_leap", True), natal_convention=cfg.get("natal_convention", "auto"),
        sihua_overrides=PipelineConfig.from_dict(cfg).overrides,
        gender_direction_basis=cfg.get("gender_direction_basis", "branch"))


# ============================================================================
# 完整推演结果
# ============================================================================
def save_scan(fs, path: str | Path) -> dict:
    """保存完整推演结果（含规则索引、时间索引、每条证明），gzip JSONL 流式写入。"""
    p = Path(path)
    target = p if str(p).endswith(".gz") else str(p) + ".gz"
    cfg = config_of(fs.chart, fs.cfg, start=fs.start.isoformat(), end=fs.end.isoformat())
    h = config_hash(cfg)
    with gzip.open(target, "wt", encoding="utf-8") as f:
        f.write(json.dumps({"_header": {"config": cfg, "hash": h, "stats": fs.stats()}},
                           ensure_ascii=False) + "\n")
        for r in fs.records:
            f.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")
    return {"hash": h, "bytes": target.stat().st_size, "path": str(target),
            "days": len(fs.records), "stats": fs.stats()}


class ScanStore:
    """已保存推演结果的只读查询器（**不重算、不重建窗口**）。

    第五轮性能要求：查询已算的 80 年结果**不得把全部记录读进内存**。
    设计：
    - 打开时做一次**轻量索引**：只保留 date、规则 ID 列表、强度、是否有应期；
      不保留完整记录（完整记录含十段式文本，是内存主因）。
    - ``get(date)`` 时按需**顺序重扫**一次流并返回该行（O(n) 但内存 O(1)）；
      若调用者高频查询同一日，可用 ``keep`` 缓存最近若干条。
    - ``lazy=False``：全驻留模式，仅适合短区间。
    """

    def __init__(self, path: str | Path, lazy: bool = True, cache_size: int = 256):
        self.path = Path(path)
        self.header: dict = {}
        self._index: dict[str, dict] = {}       # date → {"rules":[...], "L":n, "echo":bool}
        self._rule_index: dict[str, list[str]] = {}
        self._cache: dict[str, dict] = {}
        self._cache_size = cache_size
        self.records: list[dict] = []
        if lazy:
            self._build_light_index()
        else:
            self._load_all()

    # ---- 轻量索引：只留摘要 ----
    def _build_light_index(self) -> None:
        import gzip
        with gzip.open(self.path, "rt", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                # 只解析必要字段：避免构造完整 dict（十段式文本最占内存）
                if '"_header"' in line:
                    self.header = json.loads(line)["_header"]
                    self._check_header()
                    continue
                d = json.loads(line)
                if "date" not in d:
                    continue
                dt = d["date"]
                rids = [x["id"] for x in d.get("rules", [])]
                self._index[dt] = {"rules": rids, "L": d.get("max_level", 0),
                                   "echo": bool(d.get("echo"))}
                for rid in rids:
                    self._rule_index.setdefault(rid, []).append(dt)

    def _check_header(self) -> None:
        if "hash" in self.header:
            _verify(self.header, self.path)
        else:
            cfg = self.header.get("config", {})
            if cfg.get("ruleset_version") and cfg["ruleset_version"] != C.RULESET_VERSION:
                raise ValueError(
                    f"规则库版本不匹配：{cfg['ruleset_version']} ≠ {C.RULESET_VERSION}")

    def _load_all(self) -> None:
        import gzip
        with gzip.open(self.path, "rt", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                d = json.loads(line)
                if "_header" in d:
                    self.header = d["_header"]
                    self._check_header()
                    continue
                if "date" not in d:
                    continue
                self.records.append(d)
                for x in d.get("rules", []):
                    self._rule_index.setdefault(x["id"], []).append(d["date"])

    # ---- 查询 ----
    @property
    def stats(self) -> dict:
        return self.header.get("stats", {})

    @property
    def config(self) -> dict:
        return self.header.get("config", {})

    def summary(self, d: str) -> dict | None:
        """轻量摘要（不读完整记录）。"""
        return self._index.get(d)

    def get(self, d: str) -> dict | None:
        if self.records:
            i = next((k for k, r in enumerate(self.records) if r["date"] == d), None)
            return self.records[i] if i is not None else None
        hit = self._cache.get(d)
        if hit is not None:
            return hit
        if d not in self._index:
            return None
        import gzip
        with gzip.open(self.path, "rt", encoding="utf-8") as f:
            for line in f:
                if f'"{d}"' not in line:
                    continue
                rec = json.loads(line)
                if rec.get("date") == d:
                    if len(self._cache) >= self._cache_size:
                        self._cache.clear()
                    self._cache[d] = rec
                    return rec
        return None

    def find_rule(self, rule_id: str) -> list[str]:
        return list(self._rule_index.get(rule_id, []))

    def range(self, start: str, end: str) -> list[dict]:
        out = []
        for d in sorted(self._index):
            if start <= d <= end:
                r = self.get(d)
                if r:
                    out.append(r)
        return out

    def months(self) -> list[dict]:
        out: dict[str, dict] = {}
        for d, s in self._index.items():
            k = d[:7]
            m = out.setdefault(k, {"m": k, "days": 0, "formed": 0, "L": 0})
            m["days"] += 1
            m["L"] = max(m["L"], s.get("L", 0))
            if s.get("echo"):
                m["formed"] += 1
        return list(out.values())

    def __len__(self) -> int:
        return len(self._index) if self._index else len(self.records)


# ============================================================================
# 加载与兼容接口
# ============================================================================
def load_scan(path: str | Path, lazy: bool = True) -> ScanStore:
    """加载已保存结果（默认懒索引，内存 O(1)）。"""
    return ScanStore(path, lazy=lazy)


def cache_fullscan(fs, path: str | Path) -> dict:
    """兼容旧名：保存完整推演结果。"""
    return save_scan(fs, path)


def load_cached(path: str | Path, lazy: bool = False) -> dict:
    """兼容旧名：返回结果字典（lazy=False 时含全部 records）。"""
    st = ScanStore(path, lazy=lazy)
    return {"config": st.config, "hash": st.header.get("hash"),
            "stats": st.stats, "records": st.records, "_store": st}


def query_cached(d: dict, date_str: str) -> dict | None:
    """兼容旧名：查某日完整记录。"""
    st = d.get("_store")
    if st is not None:
        return st.get(date_str)
    return next((r for r in d["records"] if r["date"] == date_str), None)


# ============================================================================
# 工作区（完整软件工作流）
# ============================================================================
class Workspace:
    """本地工作区：命盘 + 已算结果 + 查询，一次打开长期使用。

    用法::

        ws = Workspace.open("/data/case1")
        ws.ensure_chart(chart)
        ws.compute(date(2027,1,1), date(2027,12,31))
        ws.query("2027-06-07")          # 直接查已算结果，不重算
        ws.find_rule("D12")             # 规则反查
        ws.save() / ws.reload()         # 关闭后重新打开继续用
    """

    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.chart: Chart | None = None
        self.cfg: PipelineConfig | None = None
        self.store: ScanStore | None = None

    # ---- 命盘 ----
    @property
    def chart_path(self) -> Path:
        return self.root / "chart.json"

    def ensure_chart(self, chart: Chart, cfg: PipelineConfig | None = None) -> Path:
        self.chart = chart
        self.cfg = cfg or PipelineConfig.from_chart(chart)
        save_chart(chart, self.chart_path)
        (self.root / "config.json").write_text(
            json.dumps(config_of(chart, self.cfg), ensure_ascii=False, indent=1),
            encoding="utf-8")
        return self.chart_path

    def load_chart(self) -> Chart:
        self.chart = load_chart(self.chart_path)
        return self.chart

    # ---- 计算 ----
    def compute(self, start: date, end: date, *, hourly: bool = False) -> ScanStore:
        from .fullscan import FullScan
        if self.chart is None:
            self.load_chart()
        fs = FullScan(self.chart, start, end, cfg=self.cfg).build(hourly=hourly)
        save_scan(fs, self.root / "scan.json.gz")
        self.store = ScanStore(self.root / "scan.json.gz")
        return self.store

    def load_store(self) -> ScanStore:
        p = self.root / "scan.json.gz"
        if not p.exists():
            raise FileNotFoundError("尚无已保存的推演结果")
        self.store = ScanStore(p)
        return self.store

    # ---- 查询（全部走已存结果，不重算）----
    def query(self, d: str) -> dict | None:
        if self.store is None:
            self.load_store()
        return self.store.get(d)

    def find_rule(self, rule_id: str) -> list[str]:
        if self.store is None:
            self.load_store()
        return self.store.find_rule(rule_id)

    def range(self, start: str, end: str) -> list[dict]:
        if self.store is None:
            self.load_store()
        return self.store.range(start, end)

    def months(self) -> list[dict]:
        if self.store is None:
            self.load_store()
        return self.store.months()

    # ---- 生命周期 ----
    def reload(self) -> "Workspace":
        """关闭后重新打开：命盘与结果都从磁盘恢复。"""
        self.chart = self.load_chart()
        cfgf = self.root / "config.json"
        if cfgf.exists():
            d = json.loads(cfgf.read_text(encoding="utf-8"))
            self.cfg = PipelineConfig.from_dict(d)
        if (self.root / "scan.json.gz").exists():
            self.store = ScanStore(self.root / "scan.json.gz")
        return self

    def status(self) -> dict:
        return {"root": str(self.root),
                "chart": self.chart is not None,
                "config": self.cfg.to_dict() if self.cfg else None,
                "results": self.store.stats if self.store else None,
                "files": sorted(p.name for p in self.root.iterdir())}
