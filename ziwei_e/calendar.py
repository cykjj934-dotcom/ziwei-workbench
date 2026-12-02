"""历法层：公历/农历转换、历史时区与夏令时、真太阳时、时辰与早晚子换日、年干支与闰月口径。

依赖 lunar_python（第三方历法库，MIT）做农历与干支换算；
历史时区、夏令时与高精度均时差（Spencer / NOAA）经由 ``ziwei_e.dst`` 统一解析。
"""
from __future__ import annotations

import math
from functools import lru_cache
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from lunar_python import Lunar, LunarMonth, Solar

from .dst import (
    DST_POLICIES,
    EOT_METHODS,
    TimeResolution,
    equation_of_time_noaa,
    equation_of_time_spencer,
    resolve_birth_time,
)
from .runtime_coverage import track
from .constants import BRANCHES, STEMS

# 12 时辰名
SHICHEN = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]
LEAP_MONTH_MODES = ("split15", "current", "next", "liang_dual", "quanshu_zhengyue")


def equation_of_time_minutes(dt: datetime, method: str = "spencer") -> float:
    """均时差（分钟），支持 Spencer 与 NOAA/Meeus 公式。"""
    if method == "noaa":
        return equation_of_time_noaa(dt)
    return equation_of_time_spencer(dt)


def true_solar_time(
    dt: datetime,
    longitude: float,
    *,
    timezone_name: str | None = None,
    dst_policy: str = "off",
    eot_method: str = "spencer",
) -> tuple[datetime, float]:
    """按时区基准子午线、夏令时与均时差校正真太阳时。longitude 东经为正。"""
    res = resolve_birth_time(
        dt,
        timezone_name=timezone_name,
        dst_policy=dst_policy,
        longitude=longitude,
        true_solar=True,
        eot_method=eot_method,
    )
    track("T069", fired=True, scope="真太阳时")
    return res.effective_dt, res.total_correction_min


def shichen_index(dt: datetime) -> int:
    """时辰索引：子=0 … 亥=11（23:00-00:59 为子）。"""
    return ((dt.hour + 1) // 2) % 12


@dataclass
class BirthData:
    """排盘输入经解析后的确定性事实层（L1）。"""

    input_solar: datetime
    gender: str                           # '男' | '女'
    longitude: float | None = None
    true_solar: bool = False
    day_boundary: str = "zi23"            # 'zi23' 23 点换日 | 'zi00' 0 点换日
    year_divide: str = "lunar"            # 'lunar' 正月初一换年 | 'lichun' 立春换年
    fix_leap: bool = True                 # 兼容旧开关：True->split15, False->current
    leap_month_mode: str | None = None    # 'split15' | 'current' | 'next' | 'liang_dual' | 'quanshu_zhengyue'
    timezone_name: str | None = None      # IANA 时区名（None 时默认东八区兼容旧接口）
    dst_policy: str = "off"               # 'off' | 'iana' | 'prc_1988_apr10' | 'manual_minus_60'
    eot_method: str = "spencer"           # 'spencer' | 'noaa'
    fold: int = 0

    effective_dt: datetime = field(init=False)
    correction_min: float = field(init=False, default=0.0)
    time_resolution: TimeResolution = field(init=False)
    lunar_year: int = field(init=False, default=0)
    lunar_month: int = field(init=False, default=0)
    lunar_day: int = field(init=False, default=0)
    is_leap_month: bool = field(init=False, default=False)
    year_stem: str = field(init=False, default="")
    year_branch: str = field(init=False, default="")
    month_for_palace: int = field(init=False, default=1)
    leap_dual_candidate_month: int | None = field(init=False, default=None)
    time_index: int = field(init=False, default=0)
    zi_phase: str = field(init=False, default="normal")
    day_ganzhi: str = field(init=False, default="")
    lunar_text: str = field(init=False, default="")

    def __post_init__(self):
        if self.gender not in ("男", "女"):
            raise ValueError("性别参数应为男或女")
        if self.day_boundary not in ("zi23", "zi00") or self.year_divide not in ("lunar", "lichun"):
            raise ValueError("换日或换年参数无效")
        if self.input_solar.tzinfo is not None and self.timezone_name is None:
            raise ValueError("请输入当地 UTC+08:00 民用时间，或显式指定 timezone_name")
        lmode = self.leap_month_mode or ("split15" if self.fix_leap else "current")
        if lmode not in LEAP_MONTH_MODES:
            raise ValueError(f"不支持的闰月策略: {lmode!r}")

        self.time_resolution = resolve_birth_time(
            self.input_solar,
            timezone_name=self.timezone_name,
            dst_policy=self.dst_policy,
            longitude=self.longitude,
            true_solar=self.true_solar,
            eot_method=self.eot_method,
            fold=self.fold,
        )
        if self.true_solar:
            track("T069", fired=True, scope="真太阳时")
        dt = self.time_resolution.effective_dt
        self.effective_dt = dt
        self.correction_min = self.time_resolution.total_correction_min

        # 早晚子标注与换日：23 点后在 zi23 口径下按次日取农历日与日干支（梁派 P114 亦确证）
        if dt.hour >= 23:
            self.zi_phase = "late_zi"
        elif dt.hour == 0:
            self.zi_phase = "early_zi"
        else:
            self.zi_phase = "normal"

        boundary_dt = dt
        if self.day_boundary == "zi23" and dt.hour >= 23:
            boundary_dt = dt + timedelta(days=1)
        if dt.hour >= 23 or dt.hour == 0:
            track("T070", fired=boundary_dt != dt, scope=self.day_boundary)

        # 使用 12:00 锚定 boundary_dt 的历法日，避免 lunar_python 内部对 23:00 再次进位
        solar = Solar.fromYmdHms(boundary_dt.year, boundary_dt.month, boundary_dt.day, 12, 0, 0)
        lunar = solar.getLunar()
        self.lunar_year = lunar.getYear()
        self.lunar_month = abs(lunar.getMonth())
        self.lunar_day = lunar.getDay()
        self.is_leap_month = lunar.getMonth() < 0
        if self.year_divide == "lichun":
            year = lichun_year(dt)
            gz = ganzhi_of_year(year)
        else:
            gz = lunar.getYearInGanZhi()
        self.year_stem, self.year_branch = gz[0], gz[1]
        self.time_index = shichen_index(dt)
        self.day_ganzhi = lunar.getDayInGanZhi()

        # 闰月修正策略（显式版本化）
        m = self.lunar_month
        if self.is_leap_month:
            if lmode == "split15":
                if self.lunar_day > 15:
                    m = (m % 12) + 1
            elif lmode == "next":
                m = (m % 12) + 1
            elif lmode == "quanshu_zhengyue":
                # 《全书》卷二：闰正月整月作二月；其余闰月前半本月、后半下月
                if self.lunar_month == 1 or self.lunar_day > 15:
                    m = (m % 12) + 1
            elif lmode == "liang_dual":
                # 梁氏《论闰月》hot_487191：1–15 当月、16–30 下月；11–20 提示双盘校对
                if self.lunar_day > 15:
                    m = (m % 12) + 1
                if 11 <= self.lunar_day <= 20:
                    self.leap_dual_candidate_month = (
                        (self.lunar_month % 12) + 1 if m == self.lunar_month else self.lunar_month
                    )
            track("T068", fired=m != self.lunar_month, scope="本命闰月")
        self.month_for_palace = m
        self.lunar_text = (
            f"{lunar.getYearInChinese()}年{lunar.getMonthInChinese()}月"
            f"{lunar.getDayInChinese()} {SHICHEN[self.time_index]}时"
            + ("（闰月）" if self.is_leap_month else "")
        )

    @classmethod
    def from_lunar(
        cls,
        lunar_year: int,
        lunar_month: int,
        lunar_day: int,
        hour: int = 12,
        minute: int = 0,
        gender: str = "男",
        *,
        is_leap_month: bool = False,
        late_zi: bool = False,
        longitude: float | None = None,
        true_solar: bool = False,
        day_boundary: str = "zi23",
        year_divide: str = "lunar",
        fix_leap: bool = True,
        leap_month_mode: str | None = None,
        timezone_name: str | None = None,
        dst_policy: str = "off",
        eot_method: str = "spencer",
    ) -> "BirthData":
        """支持直接以农历年月日时构建排盘输入（Q31），自动校验大小月与真闰月。"""
        if not (1 <= lunar_month <= 12):
            raise ValueError("农历月必须在 1..12 之间")
        signed_month = -lunar_month if is_leap_month else lunar_month
        lm_obj = LunarMonth.fromYm(lunar_year, signed_month)
        if lm_obj is None:
            raise ValueError(f"{lunar_year} 年不存在{'闰' if is_leap_month else ''}{lunar_month}月")
        max_days = lm_obj.getDayCount()
        if not (1 <= lunar_day <= max_days):
            raise ValueError(f"{lunar_year}年{'闰' if is_leap_month else ''}{lunar_month}月只有 {max_days} 天，无效日号 {lunar_day}")
        # 先取当日正午对应公历日期，再设定钟点；若指定 late_zi 且 day_boundary=='zi23'，回退一日 23:30 使进位后恰落该农历日早子
        solar_noon = Lunar.fromYmdHms(lunar_year, signed_month, lunar_day, 12, 0, 0).getSolar()
        base_dt = datetime(solar_noon.getYear(), solar_noon.getMonth(), solar_noon.getDay(), hour, minute)
        if late_zi:
            if day_boundary == "zi23":
                base_dt = datetime(solar_noon.getYear(), solar_noon.getMonth(), solar_noon.getDay(), 23, minute) - timedelta(days=1)
            else:
                base_dt = datetime(solar_noon.getYear(), solar_noon.getMonth(), solar_noon.getDay(), 23, minute)
        return cls(
            input_solar=base_dt,
            gender=gender,
            longitude=longitude,
            true_solar=true_solar,
            day_boundary=day_boundary,
            year_divide=year_divide,
            fix_leap=fix_leap,
            leap_month_mode=leap_month_mode,
            timezone_name=timezone_name,
            dst_policy=dst_policy,
            eot_method=eot_method,
        )

    @property
    def year_ganzhi(self) -> str:
        return self.year_stem + self.year_branch

    @property
    def year_index_cycle(self) -> int:
        """年干支在 60 甲子中的序号（用于虚岁/年差计算）。"""
        for i in range(60):
            if STEMS[i % 10] == self.year_stem and BRANCHES[i % 12] == self.year_branch:
                return i
        raise ValueError("非法年干支")

    def to_dict(self) -> dict:
        out = {
            "input_solar": self.input_solar.strftime("%Y-%m-%d %H:%M"),
            "effective_solar": self.effective_dt.strftime("%Y-%m-%d %H:%M"),
            "true_solar_applied": self.true_solar,
            "correction_minutes": round(self.correction_min, 2),
            "lunar": self.lunar_text,
            "lunar_year": self.lunar_year,
            "lunar_month": self.lunar_month,
            "lunar_day": self.lunar_day,
            "is_leap_month": self.is_leap_month,
            "month_for_palace": self.month_for_palace,
            "year_ganzhi": self.year_ganzhi,
            "year_divide": self.year_divide,
            "day_ganzhi": self.day_ganzhi,
            "time_index": self.time_index,
            "time_branch": SHICHEN[self.time_index],
            "zi_phase": self.zi_phase,
            "day_boundary": self.day_boundary,
            "timezone_name": self.time_resolution.timezone_name,
            "dst_policy": self.dst_policy,
            "dst_applied": self.time_resolution.dst_applied,
            "dst_offset_minutes": round(self.time_resolution.dst_offset_min, 2),
            "boundary_warning": self.time_resolution.boundary_warning,
        }
        if self.time_resolution.dst_ambiguity:
            out["dst_ambiguity"] = self.time_resolution.dst_ambiguity
        if self.leap_dual_candidate_month is not None:
            out["leap_dual_candidate_month"] = self.leap_dual_candidate_month
        return out


def year_ganzhi_of(dt: datetime, year_divide: str = "lunar") -> tuple[str, str]:
    """取某公历日期的年干支（供流年层使用）。"""
    solar = Solar.fromYmdHms(dt.year, dt.month, dt.day, 12, 0, 0)
    lunar = solar.getLunar()
    gz = lunar.getYearInGanZhiExact() if year_divide == "lichun" else lunar.getYearInGanZhi()
    return gz[0], gz[1]


def month_index_for_palace(dt: datetime, fix_leap: bool = True) -> int:
    """流月层用：取该日农历月（闰月后半归下月）。"""
    solar = Solar.fromYmdHms(dt.year, dt.month, dt.day, 12, 0, 0)
    lunar = solar.getLunar()
    m = abs(lunar.getMonth())
    if lunar.getMonth() < 0 and fix_leap and lunar.getDay() > 15:
        m = (m % 12) + 1
    return m


def day_ganzhi_of(dt: datetime, day_boundary: str = "zi23") -> str:
    b = dt
    if day_boundary == "zi23" and dt.hour >= 23:
        b = dt + timedelta(days=1)
    solar = Solar.fromYmdHms(b.year, b.month, b.day, 12, 0, 0)
    return solar.getLunar().getDayInGanZhi()


def ganzhi_of_year_stem_branch(stem: str, branch: str) -> str:
    return stem + branch


def ganzhi_of_year(year: int) -> str:
    return STEMS[(year - 4) % 10] + BRANCHES[(year - 4) % 12]


@lru_cache(maxsize=256)
def lichun_at(year: int) -> datetime:
    solar = Solar.fromYmd(year, 7, 1).getLunar().getJieQiTable()["立春"]
    return datetime.fromisoformat(solar.toYmdHms())


def lichun_year(dt: datetime) -> int:
    return dt.year - int(dt < lichun_at(dt.year))
