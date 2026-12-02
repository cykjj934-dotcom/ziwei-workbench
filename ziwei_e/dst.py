"""历史时区、夏令时（DST）与高精度真太阳时计算模块。

覆盖范围：
1. 标准 IANA 时区（stdlib ``zoneinfo``，如 Asia/Shanghai、Asia/Hong_Kong、
   Asia/Taipei、Asia/Macau、Asia/Tokyo、Asia/Singapore、Asia/Kuala_Lumpur 等）。
2. 历史夏令时（DST）显式策略：
   - ``off``：按输入的本地钟表时间直接排盘（默认兼容旧接口，防重复扣减已换算时间）；
   - ``iana``：按系统 IANA tzdata（如 2026f）计算历史 UTC 偏移与夏令时拨快分钟数；
   - ``prc_1988_apr10``：中国大陆 1988 年采用国务院通知/主流排盘表「1988-04-10 02:00」起点
     （IANA tzdata 将「四月中旬第一个星期日」记为 1988-04-17 02:00，存在 7 天口径分歧）；
   - ``manual_minus_60``：显式扣减 60 分钟夏令时。
3. 真太阳时（True Solar Time）：
   - 同时提供 Spencer 级数与 NOAA/Meeus 分数年高精度均时差（Equation of Time）；
   - 经度时差严格相对于「当前有效民用时 UTC 偏移对应的基准子午线（15° × UTC_hours）」计算：
     当夏令时生效（如北京夏令时 UTC+9，表观基准线 135°E）时，
     ``4 * (lon - 135) == 4 * (lon - 120) - 60``，自然完成夏令时还原与经度校正，不重复扣减。
4. 交界预警：距最近时辰交界（奇数整点 01:00, 03:00, ..., 23:00）<= 5 分钟时生成显式预警。
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DST_POLICIES = ("off", "iana", "prc_1988_apr10", "manual_minus_60")
EOT_METHODS = ("noaa", "spencer")

# 1988 年中国大陆夏令时起点分歧区间：
# 国务院办公厅通知及主流命理软件（文墨天机 XLS_CN 等）记 1988-04-10 02:00，
# IANA tzdata (Asia/Shanghai) 按 Sun>=11 规则记 1988-04-17 02:00。
PRC_1988_DISPUTE_START = datetime(1988, 4, 10, 2, 0)
PRC_1988_DISPUTE_END = datetime(1988, 4, 17, 2, 0)

# 中国大陆 1986–1991 全国夏令时表（XLS_CN 口径，供 prc_1988_apr10 与审计对照）
PRC_DST_INTERVALS_XLS = (
    (datetime(1986, 5, 4, 2, 0), datetime(1986, 9, 14, 2, 0)),
    (datetime(1987, 4, 12, 2, 0), datetime(1987, 9, 13, 2, 0)),
    (datetime(1988, 4, 10, 2, 0), datetime(1988, 9, 11, 2, 0)),
    (datetime(1989, 4, 16, 2, 0), datetime(1989, 9, 17, 2, 0)),
    (datetime(1990, 4, 15, 2, 0), datetime(1990, 9, 16, 2, 0)),
    (datetime(1991, 4, 14, 2, 0), datetime(1991, 9, 15, 2, 0)),
)


def equation_of_time_spencer(dt: datetime) -> float:
    """Spencer (1971) 均时差近似式（分钟）。"""
    n = dt.timetuple().tm_yday
    b = 2.0 * math.pi * (n - 81) / 364.0
    return 9.87 * math.sin(2.0 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)


def equation_of_time_noaa(dt: datetime) -> float:
    """NOAA / Meeus 分数年均时差公式（分钟），计入闰年日数与当日时刻。"""
    year = dt.year
    is_leap = (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)
    days_in_year = 366.0 if is_leap else 365.0
    yday = dt.timetuple().tm_yday
    frac_hour = dt.hour + dt.minute / 60.0 + dt.second / 3600.0
    gamma = (2.0 * math.pi / days_in_year) * (yday - 1 + (frac_hour - 12.0) / 24.0)
    return 229.18 * (
        0.000075
        + 0.001868 * math.cos(gamma)
        - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2.0 * gamma)
        - 0.040849 * math.sin(2.0 * gamma)
    )


def shichen_boundary_distance_minutes(dt: datetime) -> float:
    """返回距离最近时辰交界（奇数整点 01:00, 03:00, ..., 23:00）的绝对分钟数。"""
    minute_of_day = dt.hour * 60.0 + dt.minute + dt.second / 60.0
    # 交界点在 60, 180, 300, ..., 1380（每 120 分钟一个，相移 60 分钟）
    phase = (minute_of_day - 60.0) % 120.0
    return min(phase, 120.0 - phase)


@dataclass(frozen=True, slots=True)
class TimeResolution:
    """时间标准化与真太阳时解析结果（完全确定性、可审计）。"""

    input_local: datetime
    timezone_name: str
    dst_policy: str
    standard_utc_offset_min: float
    civil_utc_offset_min: float
    dst_offset_min: float
    dst_applied: bool
    dst_ambiguity: str | None
    clock_folding_warning: str | None
    standard_dt: datetime           # 扣除夏令时后的本地标准时间（未加经度/均时差）
    effective_dt: datetime          # 最终用于排盘的时间（若启用真太阳时则为真太阳时，否则为 standard_dt）
    longitude: float | None
    true_solar_applied: bool
    eot_method: str
    longitude_correction_min: float
    eot_minutes: float
    total_correction_min: float
    boundary_distance_min: float
    boundary_warning: bool

    def to_dict(self) -> dict:
        return {
            "input_local": self.input_local.strftime("%Y-%m-%d %H:%M"),
            "timezone_name": self.timezone_name,
            "dst_policy": self.dst_policy,
            "standard_utc_offset_min": round(self.standard_utc_offset_min, 2),
            "civil_utc_offset_min": round(self.civil_utc_offset_min, 2),
            "dst_offset_min": round(self.dst_offset_min, 2),
            "dst_applied": self.dst_applied,
            "dst_ambiguity": self.dst_ambiguity,
            "clock_folding_warning": self.clock_folding_warning,
            "standard_solar": self.standard_dt.strftime("%Y-%m-%d %H:%M"),
            "effective_solar": self.effective_dt.strftime("%Y-%m-%d %H:%M"),
            "longitude": self.longitude,
            "true_solar_applied": self.true_solar_applied,
            "eot_method": self.eot_method,
            "longitude_correction_min": round(self.longitude_correction_min, 2),
            "eot_minutes": round(self.eot_minutes, 2),
            "total_correction_min": round(self.total_correction_min, 2),
            "boundary_distance_min": round(self.boundary_distance_min, 2),
            "boundary_warning": self.boundary_warning,
        }


def resolve_birth_time(
    dt: datetime,
    *,
    timezone_name: str | None = None,
    dst_policy: str = "off",
    longitude: float | None = None,
    true_solar: bool = False,
    eot_method: str = "spencer",
    fold: int = 0,
) -> TimeResolution:
    """解析出生民用时间、历史时区、夏令时与真太阳时。

    兼容约定：
    - 当 ``timezone_name is None`` 且 ``dst_policy == "off"`` 时，严格保持东八区（UTC+8，基准线 120°E）
      无夏令时折算，确保全部历史黄金用例 100% 字节级一致。
    """
    if dst_policy not in DST_POLICIES:
        raise ValueError(f"不支持的夏令时策略: {dst_policy!r}，可选 {DST_POLICIES}")
    if eot_method not in EOT_METHODS:
        raise ValueError(f"不支持的均时差公式: {eot_method!r}，可选 {EOT_METHODS}")
    if fold not in (0, 1):
        raise ValueError("fold 须为 0 或 1")
    if longitude is not None and not (-180.0 <= longitude <= 180.0):
        raise ValueError("经度必须在 -180 到 180 度之间")
    if true_solar and longitude is None:
        raise ValueError("启用真太阳时必须提供经度")

    tz_label = timezone_name or "Asia/Shanghai"
    try:
        zone = ZoneInfo(tz_label)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"未知时区: {tz_label}") from exc

    if dt.tzinfo is not None:
        aware = dt.astimezone(timezone.utc).astimezone(zone)
        naive = aware.replace(tzinfo=None)
    else:
        naive = dt
        aware = naive.replace(tzinfo=zone, fold=fold)

    # 检测拨快/拨慢临界小时（gap 或 fold）
    alt = naive.replace(tzinfo=zone, fold=1 - fold)
    clock_warning: str | None = None
    if aware.utcoffset() != alt.utcoffset():
        clock_warning = "该时刻处于夏令时结束回拨重叠区间（fold），请确认第一次或第二次经过该钟点。"
    else:
        roundtrip = aware.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None)
        if roundtrip != naive:
            clock_warning = "该时刻处于夏令时开始拨快跳空区间（gap），当地钟表不存在该分钟。"

    iana_utc_min = (aware.utcoffset() or timedelta(0)).total_seconds() / 60.0
    iana_dst_min = (aware.dst() or timedelta(0)).total_seconds() / 60.0
    std_utc_min = iana_utc_min - iana_dst_min

    # 1988-04-10..17 中国大陆夏令时起点分歧检测
    dst_ambiguity: str | None = None
    if tz_label in ("Asia/Shanghai", "Asia/Chongqing", "Asia/Harbin", "PRC") and (
        PRC_1988_DISPUTE_START <= naive < PRC_1988_DISPUTE_END
    ):
        dst_ambiguity = (
            "1988-04-10 02:00 至 1988-04-17 02:00 处于中国夏令时起点口径分歧区间："
            "国务院通知与主流命理表（prc_1988_apr10）作夏令时（UTC+9），"
            "IANA tzdata（iana）作标准时（UTC+8）。请核实出生记录所用钟表口径。"
        )

    dst_applied = False
    active_dst_min = 0.0
    if dst_policy == "off":
        # 若未传显式时区，保持传统固定 UTC+8（120°E）；若传了非东八区时区，采用该时区标准偏移
        if timezone_name is None:
            std_utc_min = 480.0
        civil_utc_min = std_utc_min
    elif dst_policy == "iana":
        active_dst_min = iana_dst_min
        civil_utc_min = iana_utc_min
        dst_applied = active_dst_min != 0.0
    elif dst_policy == "prc_1988_apr10":
        if tz_label in ("Asia/Shanghai", "Asia/Chongqing", "Asia/Harbin", "PRC") and any(
            start <= naive < end for start, end in PRC_DST_INTERVALS_XLS
        ):
            std_utc_min = 480.0
            active_dst_min = 60.0
            civil_utc_min = 540.0
            dst_applied = True
        else:
            active_dst_min = iana_dst_min
            civil_utc_min = iana_utc_min
            dst_applied = active_dst_min != 0.0
    elif dst_policy == "manual_minus_60":
        if timezone_name is None:
            std_utc_min = 480.0
        active_dst_min = 60.0
        civil_utc_min = std_utc_min + 60.0
        dst_applied = True

    standard_dt = naive - timedelta(minutes=active_dst_min)

    lon_corr_min = 0.0
    eot_min = 0.0
    if true_solar and longitude is not None:
        # 相对于标准时子午线 (std_utc_min / 60 * 15) 的经度修正，叠加在已扣除 DST 的 standard_dt 上：
        # 等价于 naive + 4*(lon - 15*(civil_utc_min/60)) + EoT
        standard_meridian = (std_utc_min / 60.0) * 15.0
        lon_corr_min = (longitude - standard_meridian) * 4.0
        eot_fn = equation_of_time_noaa if eot_method == "noaa" else equation_of_time_spencer
        eot_min = eot_fn(standard_dt)
        effective_dt = standard_dt + timedelta(minutes=lon_corr_min + eot_min)
        total_corr = -active_dst_min + lon_corr_min + eot_min
    else:
        effective_dt = standard_dt
        total_corr = -active_dst_min

    bdist = shichen_boundary_distance_minutes(effective_dt)
    return TimeResolution(
        input_local=naive,
        timezone_name=tz_label,
        dst_policy=dst_policy,
        standard_utc_offset_min=std_utc_min,
        civil_utc_offset_min=civil_utc_min,
        dst_offset_min=active_dst_min,
        dst_applied=dst_applied,
        dst_ambiguity=dst_ambiguity,
        clock_folding_warning=clock_warning,
        standard_dt=standard_dt,
        effective_dt=effective_dt,
        longitude=longitude,
        true_solar_applied=true_solar,
        eot_method=eot_method,
        longitude_correction_min=lon_corr_min,
        eot_minutes=eot_min,
        total_correction_min=total_corr,
        boundary_distance_min=bdist,
        boundary_warning=(bdist <= 5.0),
    )
