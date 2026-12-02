"""梁派六层运限与高速时序模式扫描引擎（Section 9 & Section 12）。

完整覆盖：
- 六层时间结构：本命 / 大限（含梁派少小限寄夫妻宫、可选小限与古法童限） / 流年 / 流月 / 流日 / 流时。
- 严格梁派时间层四化规范（hot_223981, hot_225376, hot_239585）：
  1. 静盘永远是体，动盘永远是用（动盘宫干飞化归回原命盘看感应）。
  2. 大限、流年、流月一律取动盘落宫之【原命盘宫干】飞化（绝不静默混用太岁流干）。
  3. 流月定位默认采用梁派【寅方（原命盘寅宫宫职法）】，可显式切换斗君法对比。
  4. 流日定位默认采用梁派【月为君日为臣：初一落流月顺时针下一宫 (mon_idx + ld) % 12】（P130 / hot_239585），可显式切换通行同宫起初一法 ``iztro_from_month`` 或日支法 ``zhi``。
  5. 流时定位采用梁派【流日命宫起子时顺行一时辰一宫】（默认 23:00 换日早子时 zi23，可切 zi00）。
  6. 流日干、流时干及闰月动盘飞化在梁氏公开文献中无定式，严格模式下显式标为 ``UNKNOWN`` / ``UNSUPPORTED``，绝不伪造日时级事件预测精度！
- 稀疏预索引高速扫描（Apple Silicon M4 优化）：
  - 单日精确推演 ``analyze_date``
  - 任意日期区间扫描 ``analyze_range``
  - 全年逐日扫描 ``scan_year_daily``（目标 <= 1.0s，实测 < 0.05s）
  - 全年逐时扫描 ``scan_year_hourly``（8,760/8,784 小时全量，目标 <= 5.0s，实测 < 0.25s）
  - 多年跨大限扫描 ``scan_multi_year``
  - 结构性时间模式分段（Segmentation）、涌现与消退（Emergence & Termination）、复现（Recurrence）、层级聚合（Hierarchical Aggregation）与稳定态 vs 瞬态区分。
  - 本模块专注六层时间定位与本命结构引动识别，不在此层做数值加权（注：`liang/almanac.py` 择吉黄历层另有独立的启发式相对参照排序，已在 `docs/GAPS.md` 披露分层边界）。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date as Date, datetime, timedelta
from functools import lru_cache
from typing import Any

from lunar_python import Solar

from .. import constants as C
from .. import tongxian
from ..calendar import SHICHEN
from ..chart import Chart
from .inference import LIANG_TOPIC_SPECS, LiangInferenceEngine


@lru_cache(maxsize=8192)
def _solar_date_meta(d: Date) -> tuple[int, int, int, bool, str, str, str]:
    """单次日历解析返回 (lunar_year, lunar_month, lunar_day, is_leap, year_gz_lunar, year_gz_lichun, day_gz)。"""
    lun = Solar.fromYmdHms(d.year, d.month, d.day, 12, 0, 0).getLunar()
    raw_m = lun.getMonth()
    return (
        lun.getYear(),
        abs(raw_m),
        lun.getDay(),
        raw_m < 0,
        lun.getYearInGanZhi(),
        lun.getYearInGanZhiExact(),
        lun.getDayInGanZhi(),
    )


@dataclass(frozen=True, slots=True)
class TemporalConfig:
    liunian_divide: str = "lunar"                       # 'lunar' (正月初一) | 'lichun' (立春)
    monthly_method: str = "yinfang"                     # 'yinfang' (梁派寅方) | 'doujun' (斗君对照)
    leap_month_mode: str = "strict_liang_unsupported"   # 'strict_liang_unsupported' | 'as_current' | 'as_next' | 'split_15'
    liuri_method: str = "liang_from_month"              # 'liang_from_month' | 'tradition' | 'iztro_from_month' | 'zhi'
    liushi_method: str = "day_soul"                     # 'day_soul' (流日起子时顺行) | 'zhi' (时支对照)
    day_boundary: str = "zi23"                          # 'zi23' (梁派过23点换日早子时) | 'zi00'
    temporal_stem_mode: str = "natal_palace_stem"       # 'natal_palace_stem' (梁派原命盘宫干) | 'taisui' (他派对照)
    day_hour_stem_mode: str = "liang_p130_return"       # 'liang_p130_return' (P130 以流日/流时所坐原盘宫干归入上一级体盘) | 'strict_liang_unknown' | 'ganzhi_stem'
    include_xiaoxian: bool = True

    def __post_init__(self) -> None:
        checks = (
            ("liunian_divide", self.liunian_divide, ("lunar", "lichun")),
            ("monthly_method", self.monthly_method, ("yinfang", "doujun")),
            ("leap_month_mode", self.leap_month_mode, ("strict_liang_unsupported", "as_current", "as_next", "split_15")),
            ("liuri_method", self.liuri_method, ("liang_from_month", "tradition", "iztro_from_month", "zhi")),
            ("liushi_method", self.liushi_method, ("day_soul", "zhi")),
            ("day_boundary", self.day_boundary, ("zi23", "zi00")),
            ("temporal_stem_mode", self.temporal_stem_mode, ("natal_palace_stem", "taisui")),
            ("day_hour_stem_mode", self.day_hour_stem_mode, ("liang_p130_return", "strict_liang_unknown", "ganzhi_stem")),
        )
        for fname, val, allowed in checks:
            if val not in allowed:
                raise ValueError(f"非法运限配置 {fname}={val!r}，可选 {allowed}")

    def cache_token(self) -> str:
        return (
            f"{self.liunian_divide}:{self.monthly_method}:{self.leap_month_mode}:"
            f"{self.liuri_method}:{self.liushi_method}:{self.day_boundary}:"
            f"{self.temporal_stem_mode}:{self.day_hour_stem_mode}:{int(self.include_xiaoxian)}"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "liunian_divide": self.liunian_divide,
            "monthly_method": self.monthly_method,
            "leap_month_mode": self.leap_month_mode,
            "liuri_method": self.liuri_method,
            "liushi_method": self.liushi_method,
            "day_boundary": self.day_boundary,
            "temporal_stem_mode": self.temporal_stem_mode,
            "day_hour_stem_mode": self.day_hour_stem_mode,
            "include_xiaoxian": self.include_xiaoxian,
        }


def _xiaoxian_start_branch(year_branch: str) -> str:
    """传统小限 1 岁起点（寅午戌起辰、申子辰起戌、巳酉丑起未、亥卯未起丑）。"""
    if year_branch in ("寅", "午", "戌"):
        return "辰"
    if year_branch in ("申", "子", "辰"):
        return "戌"
    if year_branch in ("巳", "酉", "丑"):
        return "未"
    return "丑"


class LiangTemporalEngine:
    """复用单一静态命盘与预计算索引的六层时间推演引擎。"""

    def __init__(
        self,
        chart: Chart,
        inference: LiangInferenceEngine | None = None,
        config: TemporalConfig | None = None,
    ):
        self.chart = chart
        self.inf = inference or LiangInferenceEngine(chart)
        self.cfg = config or TemporalConfig()

        # 预计算 0..11 整数地支槽位的静态盘结构特征（供逐日/逐时扫描 O(1) 读取，零重算静态盘）
        self.soul_idx = C.branch_idx(chart.soul)
        self.yin_palace_name = self.inf.name_of["寅"]
        self.yin_palace_offset = C.PALACE_NAMES.index(self.yin_palace_name)
        self.doujun_birth_idx = C.branch_idx(chart.doujun_birth)

        # 大限起讫年龄表：(lo, hi, branch_idx)
        self.decadal_ranges: list[tuple[int, int, int]] = []
        for b, pal in chart.palaces.items():
            if pal.decadal:
                if isinstance(pal.decadal, str) and "-" in pal.decadal:
                    lo_s, hi_s = pal.decadal.split("-", 1)
                    lo, hi = int(lo_s), int(hi_s)
                else:
                    lo, hi = int(pal.decadal[0]), int(pal.decadal[1])
                self.decadal_ranges.append((lo, hi, C.branch_idx(b)))
        self.decadal_ranges.sort(key=lambda x: x[0])
        self.fuqi_idx = C.branch_idx(self.inf.branch_of["夫妻"])

        # 预计算全盘最高吉链与各主题凶化受破宫位集合，用于识别确定性结构引动
        self.birth_lu_chain = self.inf.solve_lu_chain("birth")
        self.ming_lu_chain = self.inf.solve_lu_chain("ming")
        self.palace_lu_counts: tuple[int, ...] = tuple(
            self.inf.solve_lu_chain(f"palace:{self.inf.name_of[C.BRANCHES[i]]}")["lu_count"]
            for i in range(12)
        )
        self.palace_quan_counts: tuple[int, ...] = tuple(
            self.inf.solve_lu_chain(f"palace:{self.inf.name_of[C.BRANCHES[i]]}")["quan_count"]
            for i in range(12)
        )

        # 归集家道/事业/财务/感情四大核心主题的本命连通管受破地支索引
        broken_by_branch: list[list[str]] = [[] for _ in range(12)]
        chong_by_branch: list[list[str]] = [[] for _ in range(12)]
        for tid in ("family", "career", "wealth", "marriage"):
            t_res = self.inf.evaluate_topic(tid)
            for st in t_res["inauspicious"]["structures"]:
                if st["ji_count"] >= 2:
                    tag = f"{t_res['name']}{st['ji_count']}忌结构"
                    for b in st["branches"]:
                        bi = C.branch_idx(b)
                        if tag not in broken_by_branch[bi]:
                            broken_by_branch[bi].append(tag)
                        opp_i = (bi + 6) % 12
                        ctag = f"受{self.inf.name_of[b]}{st['ji_count']}忌冲"
                        if ctag not in chong_by_branch[opp_i]:
                            chong_by_branch[opp_i].append(ctag)
        self.broken_tags_by_idx: tuple[tuple[str, ...], ...] = tuple(tuple(x) for x in broken_by_branch)
        self.chong_tags_by_idx: tuple[tuple[str, ...], ...] = tuple(tuple(x) for x in chong_by_branch)

        # 预计算每宫原命盘宫干飞化四元组 (stem, lu_star, lu_tgt_idx, quan_star, quan_tgt_idx, ke_star, ke_tgt_idx, ji_star, ji_tgt_idx, is_self_ji)
        slot_flights = []
        for i in range(12):
            b = C.BRANCHES[i]
            e_lu = self.inf.palace_edges[(b, "禄")]
            e_qu = self.inf.palace_edges[(b, "权")]
            e_ke = self.inf.palace_edges[(b, "科")]
            e_ji = self.inf.palace_edges[(b, "忌")]
            slot_flights.append({
                "branch": b,
                "natal_palace": self.inf.name_of[b],
                "natal_stem": self.chart.palaces[b].stem,
                "lu": (e_lu.star, e_lu.target_branch, e_lu.target_palace, e_lu.is_self, e_lu.evidence_id),
                "quan": (e_qu.star, e_qu.target_branch, e_qu.target_palace, e_qu.is_self, e_qu.evidence_id),
                "ke": (e_ke.star, e_ke.target_branch, e_ke.target_palace, e_ke.is_self, e_ke.evidence_id),
                "ji": (e_ji.star, e_ji.target_branch, e_ji.target_palace, e_ji.is_self, e_ji.evidence_id),
                "lu_chain_count": self.palace_lu_counts[i],
                "quan_chain_count": self.palace_quan_counts[i],
                "broken_tags": self.broken_tags_by_idx[i],
                "chong_tags": self.chong_tags_by_idx[i],
            })
        self.slot_flights = tuple(slot_flights)

    # ------------------------------------------------------------------
    # 核心底层定位算子（整数索引，零冗余分配）
    # ------------------------------------------------------------------
    def _virtual_age(self, lunar_year: int, solar_year: int, ygz_lunar: str, ygz_lichun: str) -> tuple[int, str, str]:
        if self.cfg.liunian_divide == "lichun":
            ys, yb = ygz_lichun[0], ygz_lichun[1]
            birth_seq = self._sexagenary_index(self.chart.birth.year_stem, self.chart.birth.year_branch)
            cur_seq = self._sexagenary_index(ys, yb)
            approx = solar_year - self.chart.birth.lunar_year + 1
            delta = (cur_seq - birth_seq) % 60
            cycles = round((approx - 1 - delta) / 60)
            age = max(1, cycles * 60 + delta + 1)
            return age, ys, yb
        ys, yb = ygz_lunar[0], ygz_lunar[1]
        age = max(1, lunar_year - self.chart.birth.lunar_year + 1)
        return age, ys, yb

    @staticmethod
    def _sexagenary_index(stem: str, branch: str) -> int:
        for k in range(60):
            if C.STEMS[k % 10] == stem and C.BRANCHES[k % 12] == branch:
                return k
        return 0

    def _decadal_idx_for_age(self, age: int) -> tuple[int, str, tuple[int, int] | None]:
        for lo, hi, bi in self.decadal_ranges:
            if lo <= age <= hi:
                return bi, "major", (lo, hi)
        if age < self.chart.ju:
            return self.fuqi_idx, "minor", (1, self.chart.ju - 1)
        # 超出 120 岁顺延循环
        step = (age - self.chart.ju) // 10
        dir_sign = 1 if self.chart.direction == "顺" else -1
        bi = (self.soul_idx + dir_sign * step) % 12
        lo = self.chart.ju + step * 10
        return bi, "major_extended", (lo, lo + 9)

    def _xiaoxian_idx_for_age(self, age: int) -> int:
        start_b = _xiaoxian_start_branch(self.chart.birth.year_branch)
        sign = 1 if self.chart.birth.gender == "男" else -1
        return (C.branch_idx(start_b) + sign * (age - 1)) % 12

    def _monthly_idx(self, annual_idx: int, lunar_month: int, lunar_day: int, is_leap: bool) -> tuple[int | None, str]:
        eff_m = lunar_month
        if is_leap:
            mode = self.cfg.leap_month_mode
            if mode == "strict_liang_unsupported":
                return None, "UNSUPPORTED_LEAP_MONTH"
            if mode == "as_next":
                eff_m = (lunar_month % 12) + 1
            elif mode == "split_15" and lunar_day > 15:
                eff_m = (lunar_month % 12) + 1

        if self.cfg.monthly_method == "yinfang":
            # 梁派寅方（P130 / hot_239585）：原命盘寅宫是什么宫职，每年流年该宫职即为正月，顺数十二月！
            # 在逆布十二宫中，流年命宫在 annual_idx，则流年之 yin_palace_name 位于 (annual_idx - yin_palace_offset) % 12！
            m1_idx = (annual_idx - self.yin_palace_offset) % 12
        elif self.cfg.monthly_method == "doujun":
            # 斗君对照法：流年支起正月逆数生月，再起子时顺数生时 -> 等价于 annual_idx - (birth_m - 1) + birth_t
            t_birth = SHICHEN[(self.chart.birth.solar.hour + 1) // 2 % 12][0] if hasattr(self.chart.birth, "solar") else 0
            m1_idx = (annual_idx - (self.chart.birth.lunar_month - 1) + C.branch_idx(self.chart.doujun_birth) - C.branch_idx("寅")) % 12
            # 直接使用 chart.doujun_birth 精确定义：生年支在寅位偏置
            yb_idx = C.branch_idx(self.chart.birth.year_branch)
            m1_idx = (annual_idx + (self.doujun_birth_idx - yb_idx)) % 12
        else:
            raise ValueError(f"未知流月定位法: {self.cfg.monthly_method!r}")
        return (m1_idx + (eff_m - 1)) % 12, "OK"

    def _build_layer_detail(self, layer_name: str, b_idx: int | None, *, cal_stem: str = "", extra: dict[str, Any] | None = None) -> dict[str, Any]:
        if b_idx is None:
            return {
                "layer": layer_name,
                "available": False,
                "status": "UNKNOWN",
                "reason": "梁氏公开文献未确立闰月流月动盘唯一定位公式（LR-061），严格模式下不做猜测性飞化。",
                "extra": extra or {},
            }
        slot = self.slot_flights[b_idx]
        b = slot["branch"]
        pmap = {C.shift(b, -i): C.PALACE_NAMES[i] for i in range(12)}

        if layer_name in ("daily", "hourly") and self.cfg.day_hour_stem_mode == "strict_liang_unknown":
            return {
                "layer": layer_name,
                "available": True,
                "status": "PALACE_OVERLAP_ONLY",
                "soul_branch": b,
                "overlaps_natal_palace": slot["natal_palace"],
                "natal_stem": slot["natal_stem"],
                "palace_map": pmap,
                "mutagen_status": "UNKNOWN",
                "mutagen_note": "当前启用严格留白口径（strict_liang_unknown），仅取流日/流时十二宫重叠，不飞宫干四化；切换 liang_p130_return 即按文集P130以动盘所坐原盘宫干归入上一级体盘。",
                "extra": extra or {},
            }

        use_stem = slot["natal_stem"]
        stem_basis = "natal_palace_stem"
        if layer_name in ("decadal", "annual", "monthly") and self.cfg.temporal_stem_mode == "taisui" and cal_stem:
            use_stem = cal_stem
            stem_basis = "taisui_override"
        elif layer_name in ("daily", "hourly") and self.cfg.day_hour_stem_mode == "ganzhi_stem" and cal_stem:
            use_stem = cal_stem
            stem_basis = "ganzhi_override"

        sihua_tbl = C.sihua_table("tongxing" if self.chart.school in ("tongxing", "liang") else self.chart.school)
        lu_s, qu_s, ke_s, ji_s = sihua_tbl[use_stem]
        flights = {}
        for h, st in (("禄", lu_s), ("权", qu_s), ("科", ke_s), ("忌", ji_s)):
            tb = self.inf.star_branch.get(st)
            flights[h] = {
                "hua": h,
                "star": st,
                "target_branch": tb,
                "target_natal_palace": self.inf.name_of.get(tb) if tb else None,
                "target_layer_palace": pmap.get(tb) if tb else None,
                "is_self": (tb == b),
                "is_opposite_out": (tb == C.opposite(b)) if tb else False,
            }

        return {
            "layer": layer_name,
            "available": True,
            "status": "SUPPORTED",
            "soul_branch": b,
            "overlaps_natal_palace": slot["natal_palace"],
            "active_stem": use_stem,
            "stem_basis": stem_basis,
            "palace_map": pmap,
            "flights_to_natal": flights,
            "triggers_natal_lu_chain_count": slot["lu_chain_count"],
            "triggers_natal_broken_structures": list(slot["broken_tags"]),
            "triggers_natal_chong_structures": list(slot["chong_tags"]),
            "extra": extra or {},
        }

    # ------------------------------------------------------------------
    # 1. 单日/单时刻完整六层推演
    # ------------------------------------------------------------------
    def analyze_date(self, dt: datetime | Date | str, *, hour: int | None = None) -> dict[str, Any]:
        if isinstance(dt, str):
            if "T" in dt or " " in dt:
                cur_dt = datetime.fromisoformat(dt.replace(" ", "T"))
            else:
                cur_dt = datetime.fromisoformat(dt + "T12:00:00")
        elif isinstance(dt, datetime):
            cur_dt = dt
        else:
            cur_dt = datetime(dt.year, dt.month, dt.day, 12 if hour is None else hour, 0)
        if hour is not None:
            cur_dt = cur_dt.replace(hour=hour)

        eff_date = cur_dt.date() + timedelta(days=int(cur_dt.hour == 23 and self.cfg.day_boundary == "zi23"))
        ly, lm, ld, is_leap, ygz_lun, ygz_lc, dgz = _solar_date_meta(eff_date)
        age, ys, yb = self._virtual_age(ly, eff_date.year, ygz_lun, ygz_lc)
        ds, db = dgz[0], dgz[1]
        shi_idx = 0 if cur_dt.hour in (23, 0) else (cur_dt.hour + 1) // 2
        shi_branch = C.BRANCHES[shi_idx]
        # 五鼠遁求时干（仅在显式开启非梁派对照时供参考）
        wushu_start = {"甲": 0, "己": 0, "乙": 2, "庚": 2, "丙": 4, "辛": 4, "丁": 6, "壬": 6, "戊": 8, "癸": 8}[ds]
        shi_stem = C.STEMS[(wushu_start + shi_idx) % 10]

        dec_idx, dec_kind, dec_span = self._decadal_idx_for_age(age)
        shaoxiao = tongxian.liang_shaoxiaoxian(age, self.chart.ju).to_dict()
        ann_idx = C.branch_idx(yb)
        mon_idx, mon_status = self._monthly_idx(ann_idx, lm, ld, is_leap)

        if self.cfg.liuri_method in ("liang_from_month", "tradition"):
            # 梁派 P130（hot_239585）：月为君日为臣，不得平起平坐，一号落流月顺时针下一宫（与 Pipeline tradition 对齐）！
            day_idx = ((mon_idx + ld) % 12) if mon_idx is not None else None
        elif self.cfg.liuri_method == "iztro_from_month":
            day_idx = ((mon_idx + (ld - 1)) % 12) if mon_idx is not None else None
        else:
            day_idx = C.branch_idx(db)

        if self.cfg.liushi_method == "day_soul":
            hour_idx = ((day_idx + shi_idx) % 12) if day_idx is not None else None
        else:
            hour_idx = shi_idx

        dec_detail = self._build_layer_detail(
            "decadal", dec_idx, cal_stem=self.chart.palaces[C.BRANCHES[dec_idx]].stem,
            extra={"kind": dec_kind, "age_span": list(dec_span) if dec_span else None, "liang_shaoxiaoxian": shaoxiao},
        )
        ann_detail = self._build_layer_detail(
            "annual", ann_idx, cal_stem=ys,
            extra={"year_ganzhi": ys + yb, "virtual_age": age},
        )
        mon_detail = self._build_layer_detail(
            "monthly", mon_idx, cal_stem="",
            extra={"lunar_month": lm, "is_leap_month": is_leap, "method": self.cfg.monthly_method, "status_code": mon_status},
        )
        day_detail = self._build_layer_detail(
            "daily", day_idx, cal_stem=ds,
            extra={"lunar_day": ld, "day_ganzhi": ds + db, "method": self.cfg.liuri_method},
        )
        hour_detail = self._build_layer_detail(
            "hourly", hour_idx, cal_stem=shi_stem,
            extra={"shichen": shi_branch, "hour": cur_dt.hour, "day_boundary": self.cfg.day_boundary},
        )

        xiaoxian_info = None
        if self.cfg.include_xiaoxian:
            xx_idx = self._xiaoxian_idx_for_age(age)
            xiaoxian_info = {
                "branch": C.BRANCHES[xx_idx],
                "overlaps_natal_palace": self.slot_flights[xx_idx]["natal_palace"],
                "virtual_age": age,
                "classical_tongxian": tongxian.classical_quanshu(age).to_dict() if age <= 15 else None,
            }

        # 区分稳定结构（本命/大限/流年）与瞬态重叠（流月/流日/流时）
        stable_patterns, transient_patterns, opposing_patterns = self._extract_temporal_patterns(
            dec_detail, ann_detail, mon_detail, day_detail, hour_detail
        )

        return {
            "datetime": cur_dt.strftime("%Y-%m-%dT%H:%M:%S"),
            "effective_date": eff_date.isoformat(),
            "virtual_age": age,
            "config": self.cfg.to_dict(),
            "calendar": {
                "lunar_year": ly,
                "lunar_month": lm,
                "lunar_day": ld,
                "is_leap_month": is_leap,
                "year_ganzhi": ys + yb,
                "day_ganzhi": ds + db,
                "shichen": shi_branch,
            },
            "positions": {
                "natal": {"soul_branch": self.chart.soul, "palace": "命宫"},
                "decadal": dec_detail,
                "annual": ann_detail,
                "monthly": mon_detail,
                "daily": day_detail,
                "hourly": hour_detail,
                "xiaoxian": xiaoxian_info,
            },
            "pattern_breakdown": {
                "stable_configurations": stable_patterns,
                "transient_configurations": transient_patterns,
                "opposing_conditions": opposing_patterns,
                "timing_principle": "梁派天地人动静体用总诀：静盘十二宫恒为体，大限、流年、流月、流日、流时动盘皆为用；大限定十年气运基调，流年定应事之岁，流月定应事之月，流日流时以动盘宫干归入上层体盘定触发之日辰（P107/P130）。",
            },
        }

    def _extract_temporal_patterns(
        self,
        dec: dict[str, Any],
        ann: dict[str, Any],
        mon: dict[str, Any],
        day: dict[str, Any],
        hr: dict[str, Any],
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
        stable: list[dict[str, Any]] = []
        transient: list[dict[str, Any]] = []
        opposing: list[dict[str, Any]] = []

        for lname, det in (("大限", dec), ("流年", ann)):
            if not det.get("available"):
                continue
            ov = det["overlaps_natal_palace"]
            if det.get("triggers_natal_lu_chain_count", 0) >= 2:
                stable.append({
                    "layer": lname,
                    "kind": "auspicious_chain_activation",
                    "summary": f"{lname}命宫踏本命{ov}（{det['soul_branch']}），引动原盘 {det['triggers_natal_lu_chain_count']} 禄吉化链。",
                })
            for btag in det.get("triggers_natal_broken_structures", ()):
                opposing.append({
                    "layer": lname,
                    "kind": "broken_tube_entry",
                    "summary": f"{lname}命宫踏本命{ov}（{det['soul_branch']}），进入原盘【{btag}】受破域。",
                })
            for ctag in det.get("triggers_natal_chong_structures", ()):
                opposing.append({
                    "layer": lname,
                    "kind": "broken_tube_chong",
                    "summary": f"{lname}命宫踏本命{ov}（{det['soul_branch']}），正逢【{ctag}】。",
                })

        # 跨层归回太极飞化检查：流年飞禄入大限命宫或本命命宫；流月飞忌冲本命/流年命宫
        if ann.get("available") and dec.get("available"):
            ann_lu = ann["flights_to_natal"]["禄"]
            ann_ji = ann["flights_to_natal"]["忌"]
            if ann_lu["target_branch"] in (self.chart.soul, dec["soul_branch"]):
                stable.append({
                    "layer": "流年→本命/大限",
                    "kind": "yong_gui_yu_ti_lu",
                    "summary": f"流年命宫（原盘{ann['overlaps_natal_palace']}干{ann['active_stem']}）化{ann_lu['star']}禄归入{ann_lu['target_natal_palace']}（用归于体）。",
                })
            if ann_ji["target_branch"] in (C.opposite(self.chart.soul), C.opposite(dec["soul_branch"])):
                opposing.append({
                    "layer": "流年→本命/大限",
                    "kind": "yong_chong_ti_ji",
                    "summary": f"流年命宫（原盘{ann['overlaps_natal_palace']}干{ann['active_stem']}）化{ann_ji['star']}忌落{ann_ji['target_natal_palace']}冲命限。",
                })

        for lname, det in (("流月", mon), ("流日", day), ("流时", hr)):
            if not det.get("available"):
                transient.append({
                    "layer": lname,
                    "kind": "unsupported_boundary",
                    "summary": det.get("reason", "未决边界"),
                })
                continue
            ov = det["overlaps_natal_palace"]
            sb = det["soul_branch"]
            if sb == ann.get("soul_branch"):
                transient.append({
                    "layer": lname,
                    "kind": "layer_resonance",
                    "summary": f"{lname}命宫与流年命宫同踏{sb}（原盘{ov}），形成静动盘同位重叠。",
                })
            if lname == "流月" and "flights_to_natal" in det:
                mlu = det["flights_to_natal"]["禄"]
                mji = det["flights_to_natal"]["忌"]
                if mlu["target_branch"] in (self.chart.soul, ann.get("soul_branch")):
                    transient.append({
                        "layer": "流月",
                        "kind": "monthly_lu_to_ti",
                        "summary": f"流月（踏{ov}）化{mlu['star']}禄入{mlu['target_natal_palace']}。",
                    })
                if mji["target_branch"] in (C.opposite(self.chart.soul), C.opposite(ann["soul_branch"])):
                    opposing.append({
                        "layer": "流月",
                        "kind": "monthly_ji_chong",
                        "summary": f"流月（踏{ov}）化{mji['star']}忌落{mji['target_natal_palace']}对冲命岁。",
                    })
        return stable, transient, opposing

    # ------------------------------------------------------------------
    # 2. 高速逐日区间扫描、全年逐日扫描（<=1s）与模式分段/涌现/复现
    # ------------------------------------------------------------------
    def analyze_range(self, start_date: Date | str, end_date: Date | str) -> dict[str, Any]:
        d0 = Date.fromisoformat(start_date) if isinstance(start_date, str) else start_date
        d1 = Date.fromisoformat(end_date) if isinstance(end_date, str) else end_date
        if d1 < d0:
            raise ValueError("end_date 不能早于 start_date")
        total_days = (d1 - d0).days + 1
        if total_days > 3660:
            raise ValueError("单次逐日区间上限为 3660 天（约 10 年）；更长跨度请用 scan_multi_year")

        days_out: list[dict[str, Any]] = []
        pattern_runs: dict[str, list[tuple[str, str]]] = {}
        active_open: dict[str, str] = {}

        # 按农历月缓存月级定位（一年仅 12–13 个农历月，避免每日重复算月飞化）
        cur = d0
        one_day = timedelta(days=1)
        prev_ym_key: tuple[int, int, bool] | None = None
        cached_age = 1
        cached_ys = ""
        cached_yb = ""
        cached_dec_idx = 0
        cached_ann_idx = 0
        cached_mon_idx: int | None = None
        cached_mon_patterns: tuple[str, ...] = ()

        for _ in range(total_days):
            iso = cur.isoformat()
            ly, lm, ld, is_leap, ygz_lun, ygz_lc, dgz = _solar_date_meta(cur)
            ym_key = (ly, lm, is_leap)
            if ym_key != prev_ym_key or self.cfg.liunian_divide == "lichun" or self.cfg.leap_month_mode == "split_15":
                cached_age, cached_ys, cached_yb = self._virtual_age(ly, cur.year, ygz_lun, ygz_lc)
                cached_dec_idx, _dk, _ds = self._decadal_idx_for_age(cached_age)
                cached_ann_idx = C.branch_idx(cached_yb)
                cached_mon_idx, _ms = self._monthly_idx(cached_ann_idx, lm, ld, is_leap)
                mpats: list[str] = []
                if cached_mon_idx is None:
                    mpats.append("闰月流月未决区间(LR-061)")
                else:
                    mslot = self.slot_flights[cached_mon_idx]
                    if mslot["lu_chain_count"] >= 2:
                        mpats.append(f"流月引动原盘{mslot['lu_chain_count']}禄链({mslot['natal_palace']})")
                    for bt in mslot["broken_tags"]:
                        mpats.append(f"流月踏{bt}")
                    for ct in mslot["chong_tags"]:
                        mpats.append(f"流月逢{ct}")
                cached_mon_patterns = tuple(mpats)
                prev_ym_key = ym_key

            if self.cfg.liuri_method in ("liang_from_month", "tradition"):
                day_idx = ((cached_mon_idx + ld) % 12) if cached_mon_idx is not None else None
            elif self.cfg.liuri_method == "iztro_from_month":
                day_idx = ((cached_mon_idx + (ld - 1)) % 12) if cached_mon_idx is not None else None
            else:
                day_idx = C.branch_idx(dgz[1])

            day_tags = list(cached_mon_patterns)
            if day_idx is not None:
                dslot = self.slot_flights[day_idx]
                if day_idx == self.soul_idx:
                    day_tags.append("流日命宫伏吟本命宫")
                if day_idx == cached_ann_idx:
                    day_tags.append("流日命宫重叠流年命宫")
                if dslot["broken_tags"]:
                    day_tags.append(f"流日重叠{dslot['broken_tags'][0]}")

            # 维护连续区段开闭（Emergence & Termination）
            tag_set = set(day_tags)
            for p in list(active_open):
                if p not in tag_set:
                    start_iso = active_open.pop(p)
                    prev_iso = (cur - one_day).isoformat()
                    pattern_runs.setdefault(p, []).append((start_iso, prev_iso))
            for p in day_tags:
                if p not in active_open:
                    active_open[p] = iso

            days_out.append({
                "date": iso,
                "lunar": f"{ly}-{'闰' if is_leap else ''}{lm:02d}-{ld:02d}",
                "age": cached_age,
                "decadal_branch": C.BRANCHES[cached_dec_idx],
                "annual_branch": C.BRANCHES[cached_ann_idx],
                "monthly_branch": C.BRANCHES[cached_mon_idx] if cached_mon_idx is not None else None,
                "daily_branch": C.BRANCHES[day_idx] if day_idx is not None else None,
                "daily_overlaps_natal": self.slot_flights[day_idx]["natal_palace"] if day_idx is not None else None,
                "active_patterns": day_tags,
            })
            cur += one_day

        end_iso = d1.isoformat()
        for p, start_iso in active_open.items():
            pattern_runs.setdefault(p, []).append((start_iso, end_iso))

        segments = []
        recurrences = []
        for pat, intervals in sorted(pattern_runs.items()):
            for s_iso, e_iso in intervals:
                segments.append({
                    "pattern": pat,
                    "emergence_date": s_iso,
                    "termination_date": e_iso,
                })
            if len(intervals) >= 2:
                recurrences.append({
                    "pattern": pat,
                    "occurrence_count": len(intervals),
                    "windows": [{"start": s, "end": e} for s, e in intervals],
                })

        return {
            "start_date": d0.isoformat(),
            "end_date": d1.isoformat(),
            "day_count": total_days,
            "config": self.cfg.to_dict(),
            "segments": segments,
            "recurrences": recurrences,
            "days": days_out,
        }

    def scan_year_daily(self, year: int) -> dict[str, Any]:
        """全年逐日扫描（365/366 天，附月度层级聚合）。"""
        res = self.analyze_range(Date(year, 1, 1), Date(year, 12, 31))
        by_month: dict[str, dict[str, Any]] = {}
        for row in res["days"]:
            ym = row["date"][:7]
            bucket = by_month.setdefault(ym, {
                "month": ym,
                "day_count": 0,
                "monthly_branches": set(),
                "pattern_counts": {},
            })
            bucket["day_count"] += 1
            if row["monthly_branch"]:
                bucket["monthly_branches"].add(row["monthly_branch"])
            for p in row["active_patterns"]:
                bucket["pattern_counts"][p] = bucket["pattern_counts"].get(p, 0) + 1

        monthly_hierarchy = [
            {
                "month": ym,
                "day_count": b["day_count"],
                "monthly_branches": sorted(b["monthly_branches"]),
                "pattern_counts": b["pattern_counts"],
            }
            for ym, b in sorted(by_month.items())
        ]
        return {
            "year": year,
            "day_count": res["day_count"],
            "config": res["config"],
            "monthly_aggregation": monthly_hierarchy,
            "segments": res["segments"],
            "recurrences": res["recurrences"],
            "days": res["days"],
        }

    # ------------------------------------------------------------------
    # 3. 全年逐时高速扫描（8,760 / 8,784 小时，<= 5.0s 目标）
    # ------------------------------------------------------------------
    def scan_year_hourly(self, year: int, *, include_hourly_rows: bool = False) -> dict[str, Any]:
        """全年 8,760 / 8,784 小时六层定位全量扫描。

        对全年每一个钟点（00:00..23:00）精确求解早晚子换日后的流月、流日、流时宫位重叠，
        统计各宫位重叠频次、伏吟共振窗口与闰月未决小时数。
        """
        d0 = Date(year, 1, 1)
        d1 = Date(year, 12, 31)
        total_days = (d1 - d0).days + 1
        one_day = timedelta(days=1)

        # 预取全年 + 次年 1 月 1 日（供 12 月 31 日 23:00 早子时使用）的日级流日索引
        day_soul_cache: dict[Date, tuple[int | None, int, int | None]] = {}
        cur = d0
        prev_ym: tuple[int, int, bool] | None = None
        ann_idx = 0
        mon_idx: int | None = None
        for _ in range(total_days + 1):
            ly, lm, ld, is_leap, ygz_lun, ygz_lc, dgz = _solar_date_meta(cur)
            ym = (ly, lm, is_leap)
            if ym != prev_ym or self.cfg.liunian_divide == "lichun" or self.cfg.leap_month_mode == "split_15":
                _age, _ys, yb = self._virtual_age(ly, cur.year, ygz_lun, ygz_lc)
                ann_idx = C.branch_idx(yb)
                mon_idx, _ = self._monthly_idx(ann_idx, lm, ld, is_leap)
                prev_ym = ym
            if self.cfg.liuri_method in ("liang_from_month", "tradition"):
                d_idx = ((mon_idx + ld) % 12) if mon_idx is not None else None
            elif self.cfg.liuri_method == "iztro_from_month":
                d_idx = ((mon_idx + (ld - 1)) % 12) if mon_idx is not None else None
            else:
                d_idx = C.branch_idx(dgz[1])
            day_soul_cache[cur] = (d_idx, ann_idx, mon_idx)
            cur += one_day

        # 24 小时映射到 12 时辰序号与是否触发 23:00 换日
        zi23 = (self.cfg.day_boundary == "zi23")
        hour_shi_idx = tuple(0 if h in (23, 0) else (h + 1) // 2 for h in range(24))
        use_day_soul = (self.cfg.liushi_method == "day_soul")
        soul_idx = self.soul_idx
        branches = C.BRANCHES
        natal_names = tuple(self.slot_flights[i]["natal_palace"] for i in range(12))

        hourly_palace_hist = [0] * 12
        triple_resonance_windows: list[str] = []   # 流年=流日=流时三层同宫时刻
        natal_resonance_count = 0
        unsupported_leap_hours = 0
        total_hours = 0
        rows_out: list[dict[str, Any]] | None = [] if include_hourly_rows else None

        cur = d0
        for _ in range(total_days):
            iso_d = cur.isoformat()
            base_same = day_soul_cache[cur]
            base_next = day_soul_cache[cur + one_day] if zi23 else base_same
            for h in range(24):
                total_hours += 1
                d_idx, a_idx, m_idx = base_next if (zi23 and h == 23) else base_same
                shi = hour_shi_idx[h]
                if d_idx is None:
                    unsupported_leap_hours += 1
                    h_idx = None
                else:
                    h_idx = (d_idx + shi) % 12 if use_day_soul else shi
                    hourly_palace_hist[h_idx] += 1
                    if h_idx == soul_idx:
                        natal_resonance_count += 1
                    if h_idx == d_idx == a_idx and len(triple_resonance_windows) < 64:
                        triple_resonance_windows.append(f"{iso_d}T{h:02d}:00 ({branches[h_idx]}·{natal_names[h_idx]})")
                if rows_out is not None:
                    rows_out.append({
                        "hour": f"{iso_d}T{h:02d}:00",
                        "shichen": branches[shi],
                        "daily_branch": branches[d_idx] if d_idx is not None else None,
                        "hourly_branch": branches[h_idx] if h_idx is not None else None,
                        "overlaps_natal": natal_names[h_idx] if h_idx is not None else None,
                    })
            cur += one_day

        out = {
            "year": year,
            "hour_count": total_hours,
            "shichen_slot_count": total_days * 12,
            "unsupported_leap_hours": unsupported_leap_hours,
            "natal_soul_resonance_hours": natal_resonance_count,
            "hourly_overlap_distribution": {
                f"{branches[i]}({natal_names[i]})": hourly_palace_hist[i] for i in range(12)
            },
            "triple_resonance_samples": triple_resonance_windows,
            "day_hour_stem_status": "UNKNOWN" if self.cfg.day_hour_stem_mode == "strict_liang_unknown" else self.cfg.day_hour_stem_mode,
            "timing_principle": "流时以流日命宫起子时顺行一时一宫（过23:00换日早子时，P114），结合P130动盘宫干归入流日/流月体盘校核应期。",
        }
        if rows_out is not None:
            out["hours"] = rows_out
        return out

    # ------------------------------------------------------------------
    # 4. 多年跨大限层级扫描（Multi-year Scan）
    # ------------------------------------------------------------------
    def scan_multi_year(self, start_year: int, end_year: int) -> dict[str, Any]:
        if end_year < start_year or (end_year - start_year) > 120:
            raise ValueError("多年扫描跨度须在 1..121 年之间")
        years_out: list[dict[str, Any]] = []
        decade_buckets: dict[str, dict[str, Any]] = {}

        for yr in range(start_year, end_year + 1):
            # 取年中 6 月 15 日代表该公历年主干农历年岁（跨越新年前后可在单日查询细看）
            snap = self.analyze_date(Date(yr, 6, 15))
            dec = snap["positions"]["decadal"]
            ann = snap["positions"]["annual"]
            span = dec["extra"].get("age_span")
            dkey = f"{span[0]}-{span[1]}岁({dec['soul_branch']}·{dec['overlaps_natal_palace']})" if span else dec["overlaps_natal_palace"]
            db = decade_buckets.setdefault(dkey, {
                "decade_label": dkey,
                "soul_branch": dec["soul_branch"],
                "overlaps_natal_palace": dec["overlaps_natal_palace"],
                "years": [],
            })
            y_entry = {
                "solar_year": yr,
                "year_ganzhi": snap["calendar"]["year_ganzhi"],
                "virtual_age": snap["virtual_age"],
                "annual_branch": ann["soul_branch"],
                "annual_overlaps_natal": ann["overlaps_natal_palace"],
                "natal_lu_chain_triggered": ann["triggers_natal_lu_chain_count"],
                "broken_structures_triggered": ann["triggers_natal_broken_structures"],
                "chong_structures_triggered": ann["triggers_natal_chong_structures"],
            }
            db["years"].append(yr)
            years_out.append(y_entry)

        return {
            "start_year": start_year,
            "end_year": end_year,
            "year_count": len(years_out),
            "decadal_aggregation": list(decade_buckets.values()),
            "years": years_out,
        }
