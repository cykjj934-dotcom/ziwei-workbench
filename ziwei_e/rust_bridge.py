"""Python <-> Rust Native C-ABI FFI Bridge (`libziwei_rust_core.dylib`).

零拷贝/零内存泄漏安全契约：
- 返回指针一律声明为 ``ctypes.c_void_p``，由 ``ctypes.string_at`` 解码 UTF-8 JSON 后在 ``finally`` 块调用
  ``ziwei_rust_free_str`` 归还 Rust 分配器释放，杜绝任何堆泄漏。
- 自动探测打包态（``ziwei_e/bin/libziwei_rust_core.dylib``）与源码编译态（``crates/ziwei-core/target/release/``）。
"""
from __future__ import annotations

import ctypes
import json
from pathlib import Path
import sys
from typing import Any

PKG_DIR = Path(__file__).resolve().parent
REPO_ROOT = PKG_DIR.parent


def _find_dylib_path() -> Path:
    candidates = [
        PKG_DIR / "bin" / "libziwei_rust_core.dylib",
        REPO_ROOT / "crates" / "ziwei-core" / "target" / "release" / "libziwei_rust_core.dylib",
    ]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        mp = Path(meipass)
        candidates.insert(0, mp / "ziwei_e" / "bin" / "libziwei_rust_core.dylib")
        candidates.insert(1, mp / "libziwei_rust_core.dylib")
    for p in candidates:
        if p.exists():
            return p
    raise FileNotFoundError(
        f"未找到 Rust 原生引擎动态库 libziwei_rust_core.dylib（已检索 {[str(x) for x in candidates]}）"
    )


class ZiweiRustEngine:
    """线程安全的 Rust 原生多核全量推演引擎 FFI 封装。"""

    def __init__(self, dylib_path: Path | str | None = None):
        self.dylib_path = Path(dylib_path) if dylib_path else _find_dylib_path()
        self._lib = ctypes.CDLL(str(self.dylib_path))

        self._lib.ziwei_rust_compile_full_life.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        self._lib.ziwei_rust_compile_full_life.restype = ctypes.c_void_p

        self._lib.ziwei_rust_query_day.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p]
        self._lib.ziwei_rust_query_day.restype = ctypes.c_void_p

        self._lib.ziwei_rust_export_master_book.argtypes = [
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
        ]
        self._lib.ziwei_rust_export_master_book.restype = ctypes.c_void_p

        self._lib.ziwei_rust_free_str.argtypes = [ctypes.c_void_p]
        self._lib.ziwei_rust_free_str.restype = None

    def _consume_json_ptr(self, ptr: int | None) -> dict[str, Any]:
        if not ptr:
            raise RuntimeError("Rust FFI returned null pointer")
        try:
            raw_bytes = ctypes.string_at(ptr)
            data = json.loads(raw_bytes.decode("utf-8"))
        finally:
            self._lib.ziwei_rust_free_str(ctypes.c_void_p(ptr))
        if isinstance(data, dict) and "error" in data and len(data) == 1:
            raise ValueError(f"Rust 引擎执行异常: {data['error']}")
        return data

    @staticmethod
    def normalize_birth_payload(chart_req: dict[str, Any]) -> dict[str, Any]:
        raw_cm = chart_req.get("calendar_mode")
        raw_m = chart_req.get("mode")
        if raw_cm is not None and str(raw_cm) not in ("solar", "lunar"):
            raise ValueError(f"Rust 引擎不支持的 calendar_mode: {raw_cm!r}（仅支持 'solar' | 'lunar'）")
        if raw_m is not None and str(raw_m) not in ("solar", "lunar"):
            raise ValueError(f"Rust 引擎不支持的 mode: {raw_m!r}（仅支持 'solar' | 'lunar'）")
        cal_mode = str(raw_cm or raw_m or "solar")
        gender = str(chart_req.get("gender") or "男")
        if gender not in ("男", "女"):
            raise ValueError(f"性别必须为 '男' 或 '女'，收到: {gender!r}")
        day_boundary = str(chart_req.get("day_boundary") or "zi23")
        year_divide = str(chart_req.get("year_divide") or "lunar")
        dst_policy = str(chart_req.get("dst_policy") or "off")
        tz_name = str(chart_req.get("timezone_name") or "Asia/Shanghai")
        school = str(chart_req.get("school") or "tongxing")
        lon_raw = chart_req.get("longitude")
        lon_val = float(lon_raw) if lon_raw not in (None, "") else None

        if "iso" in chart_req and "year" not in chart_req:
            iso_s = str(chart_req["iso"]).replace(" ", "T")
            d_part, t_part = (iso_s.split("T") + ["12:00:00"])[:2]
            y, m, d = (int(x) for x in d_part.split("-")[:3])
            hh, mm = (int(x) for x in t_part.split(":")[:2])
        elif cal_mode == "lunar" and "lunar_year" in chart_req:
            y = int(chart_req["lunar_year"])
            m = int(chart_req["lunar_month"])
            d = int(chart_req["lunar_day"])
            hh = int(chart_req.get("hour") if chart_req.get("hour") is not None else 12)
            mm = int(chart_req.get("minute") if chart_req.get("minute") is not None else 0)
        else:
            y = int(chart_req.get("year") if chart_req.get("year") is not None else 2000)
            m = int(chart_req.get("month") if chart_req.get("month") is not None else 1)
            d = int(chart_req.get("day") if chart_req.get("day") is not None else 1)
            hh = int(chart_req.get("hour") if chart_req.get("hour") is not None else 12)
            mm = int(chart_req.get("minute") if chart_req.get("minute") is not None else 0)

        return {
            "calendar_mode": "lunar" if cal_mode == "lunar" else "solar",
            "year": y,
            "month": m,
            "day": d,
            "hour": hh,
            "minute": mm,
            "gender": gender,
            "is_leap_month": bool(chart_req.get("is_leap_month", False)),
            "day_boundary": day_boundary,
            "year_divide": year_divide,
            "fix_leap": bool(chart_req.get("fix_leap", True)),
            "longitude": lon_val,
            "true_solar": bool(chart_req.get("true_solar", False)),
            "dst_policy": dst_policy,
            "timezone_name": tz_name,
            "school": school,
        }

    @staticmethod
    def _clean_db_bytes(db_path: str | Path) -> bytes:
        s = str(db_path).strip()
        if s in ("markdown", "html"):
            raise ValueError(f"db_path 误传导出格式名 {s!r}，请使用关键字参数 fmt={s!r}")
        return s.encode("utf-8")

    def compile_full_life(self, chart_req: dict[str, Any], db_path: str | Path = "") -> dict[str, Any]:
        norm = self.normalize_birth_payload(chart_req)
        b_bytes = json.dumps(norm, ensure_ascii=False).encode("utf-8")
        db_bytes = self._clean_db_bytes(db_path)
        ptr = self._lib.ziwei_rust_compile_full_life(b_bytes, db_bytes)
        return self._consume_json_ptr(ptr)

    def query_day(self, chart_req: dict[str, Any], target_date: str, db_path: str | Path = "") -> dict[str, Any]:
        norm = self.normalize_birth_payload(chart_req)
        b_bytes = json.dumps(norm, ensure_ascii=False).encode("utf-8")
        db_bytes = self._clean_db_bytes(db_path)
        d_bytes = target_date.strip().encode("utf-8")
        ptr = self._lib.ziwei_rust_query_day(b_bytes, db_bytes, d_bytes)
        return self._consume_json_ptr(ptr)

    def export_master_book(
        self,
        chart_req: dict[str, Any],
        natal_18_md: str = "",
        fmt: str = "markdown",
        db_path: str | Path = "",
    ) -> dict[str, Any]:
        norm = self.normalize_birth_payload(chart_req)
        b_bytes = json.dumps(norm, ensure_ascii=False).encode("utf-8")
        db_bytes = self._clean_db_bytes(db_path)
        md_bytes = natal_18_md.encode("utf-8")
        fmt_bytes = fmt.encode("utf-8")
        ptr = self._lib.ziwei_rust_export_master_book(b_bytes, db_bytes, md_bytes, fmt_bytes)
        return self._consume_json_ptr(ptr)


_SINGLETON: ZiweiRustEngine | None = None


def get_rust_engine() -> ZiweiRustEngine:
    global _SINGLETON
    if _SINGLETON is None:
        _SINGLETON = ZiweiRustEngine()
    return _SINGLETON
