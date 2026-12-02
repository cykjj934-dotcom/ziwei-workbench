"""统一配置（唯一事实源）。

第五轮架构重构：配置类此前分散为 ``daily.SchoolConfig`` 与
``pipeline.PipelineConfig`` 两个不同类型，导致同一引擎内出现"配置不兼容"错误
（PipelineConfig 无 birth_sihua_override 等字段）。

现本模块是**唯一**配置定义处：
- ``pipeline.Pipeline``  → 导入本模块
- ``daily.Static``        → 导入本模块
- ``daily.SchoolConfig``  → 本模块的别名（保持向后兼容）

纪律：每个字段都必须真正进入计算（见 ``PipelineConfig.effective_fields``）。
"""
from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class PipelineConfig:
    """全部推演口径参数集中于此。"""

    sihua: str = "tongxing"              # 四化表流派
    sihua_overrides: tuple = ()          # 四化表自定义覆盖（登记未定之争）
    liuri_method: str = "zhi"            # 流日定位：zhi 日支法 / tradition 传统法
    liunian_divide: str = "lunar"        # 流年换年：lunar 正月初一 / lichun 立春
    monthly_method: str = "doujun"       # 流月：doujun / zhixing / liang
    day_boundary: str = "zi23"           # 换日：zi23 子时换日 / zi00 午夜换日
    year_divide: str = "lunar"           # 生年换年
    self_hua_mode: str = "strict"        # 自化定义：strict 仅本宫 / wide 含视同自化
    # 作用域（0.7 审计明确）：本开关只影响**专项追禄轨迹查询**（/fly zhui_lu、
    # CLI --allow-cross-star-pursuit、T024）。确定性转移引擎 D16/D17 的禄会合前提
    # 按已登记教材口径固定为「独立来源同星禄」，不受本开关左右；转忌/追忌链路
    # 本就不要求同星。两侧口径不同，不得互相套用。
    zhui_lu_same_star: bool = True
    soul_star_method: str = "auto"       # 命主：auto / minggong / nianzhi
    natal_convention: str = "auto"
    rule_family: str = "compiled"
    compatibility_policy: str = "documented"
    # 生年四化显式覆盖：仅供**人工构造最小盘**的独立参考验证使用。
    # 生产路径不设此参数 —— 生年四化一律由「生年干 + 四化表」推出。
    birth_sihua_override: tuple = ()

    @classmethod
    def from_chart(cls, chart, **changes):
        fields = dict(sihua=chart.sihua_school, day_boundary=chart.birth.day_boundary,
                      year_divide=chart.birth.year_divide,
                      natal_convention=chart.meta.get("natal_convention", "auto"),
                      soul_star_method=chart.meta.get("soul_star_config", "auto"),
                      sihua_overrides=tuple((k, tuple(v)) for k, v in
                                            chart.meta.get("sihua_overrides", {}).items()))
        fields.update(changes)
        return cls(**fields)

    def effective_chart(self, chart):
        from .chart import chart_from_datetime
        from .constants import sihua_table
        errors = self.validate()
        if errors:
            raise ValueError("，".join(errors))
        sihua_table(self.sihua, self.overrides)
        birth = chart.birth
        effective = self.from_chart(chart)
        if all(getattr(self, k) == getattr(effective, k) for k in
               ("sihua", "day_boundary", "year_divide", "soul_star_method", "natal_convention")) and self.overrides == effective.overrides:
            return chart
        return chart_from_datetime(
            birth.input_solar, birth.gender, school=self.sihua, longitude=birth.longitude,
            true_solar=birth.true_solar, day_boundary=self.day_boundary, year_divide=self.year_divide,
            natal_convention=self.natal_convention, fix_leap=birth.fix_leap, soul_star_method=self.soul_star_method, sihua_overrides=self.overrides,
            gender_direction_basis=chart.meta.get("gender_direction_basis", "branch"))

    def permits(self, family: str) -> bool:
        if family == "engine":
            return True
        if self.rule_family != "compiled":
            return family == self.rule_family
        return self.compatibility_policy == "documented" and family in ("xu", "liang")

    # ---------------- 序列化 ----------------
    def key(self) -> tuple:
        return tuple(sorted(asdict(self).items(), key=lambda kv: kv[0]))

    def to_dict(self) -> dict:
        d = asdict(self)
        d["sihua_overrides"] = [list(x) for x in self.sihua_overrides]
        d["birth_sihua_override"] = dict(self.birth_sihua_override)
        return d

    @staticmethod
    def from_dict(d: dict) -> "PipelineConfig":
        d = dict(d)
        ov = d.get("sihua_overrides") or ()
        d["sihua_overrides"] = tuple(tuple(x) for x in ov)
        bo = d.get("birth_sihua_override") or {}
        if isinstance(bo, dict):
            bo = tuple(bo.items())
        d["birth_sihua_override"] = tuple(bo)
        known = set(PipelineConfig.__dataclass_fields__)
        return PipelineConfig(**{k: v for k, v in d.items() if k in known})

    @property
    def overrides(self) -> dict:
        return {k: tuple(v) for k, v in self.sihua_overrides}

    # ---------------- 有效性 ----------------
    VALID = {
        "natal_convention": ("auto", "standard", "zhongzhou", "quanshu"),
        "rule_family": ("compiled", "xu", "liang", "qipu", "shared"),
        "compatibility_policy": ("documented", "isolated"),
        "liuri_method": ("zhi", "tradition", "liang_from_month", "iztro_from_month"),
        "liunian_divide": ("lunar", "lichun"),
        "monthly_method": ("doujun", "zhixing", "liang"),
        "day_boundary": ("zi23", "zi00"),
        "year_divide": ("lunar", "lichun"),
        "self_hua_mode": ("strict", "wide"),
        "soul_star_method": ("auto", "minggong", "nianzhi"),
    }

    def validate(self) -> list[str]:
        """返回非法字段列表（应为空）。"""
        bad = []
        for f, allowed in self.VALID.items():
            v = getattr(self, f)
            if v not in allowed:
                bad.append(f"{f}={v!r} 不在 {allowed}")
        if self.rule_family == "compiled" and self.compatibility_policy == "isolated":
            bad.append("单派隔离须选择一套解释规则或共用结构")
        from .constants import STEMS
        from .constants import SIHUA_BASE, SIHUA_OVERRIDES, EXTRA_JI
        known_stars = {star for row in SIHUA_BASE.values() for star in row}
        known_stars.update(star for t in (*SIHUA_OVERRIDES.values(), *EXTRA_JI.values())
                           for row in t.values() for star in row)
        for stem, row in self.sihua_overrides:
            if stem not in STEMS or len(row) != 4 or any(star not in known_stars for star in row):
                bad.append(f"四化覆盖无效：{stem} {row}")
        if type(self.zhui_lu_same_star) is not bool:
            bad.append("zhui_lu_same_star 必须为布尔值")
        return bad


# ---- 规则家族适用分类（0.7 审计，UI / API / 文档共用本表）----
# shared          与流派无关的共用结构，始终参与计算；
# school_specific 流派专属规则，按 rule_family 与 compatibility_policy 放行；
# combined        C 系列跨前提组合，仅在类型化成员前提齐备且家族放行时成立。
FAMILY_KIND = {
    "engine": "shared",
    "xu": "school_specific",
    "liang": "school_specific",
    "qipu": "school_specific",
    "cai": "school_specific",
    "he_luo": "school_specific",
    "zhongzhou": "school_specific",
    "beipai": "school_specific",
}
FAMILY_LABELS = {
    "engine": "共用结构（不随流派设置关闭）",
    "xu": "徐氏飞宫专属",
    "liang": "梁氏飞星专属",
    "qipu": "忌星棋谱结构（二手资料可计算子集）",
    "cai": "蔡氏钦天四化结构",
    "he_luo": "河洛理数结构（待证子集）",
    "zhongzhou": "中州派排盘口径",
    "beipai": "北派自化结构",
}
# 组合规则（C 系列）的归属：combined 表示由已放行的原子规则前提合成，
# 不单独属于某一流派；C05 为登记兼容桥接，仅在 compiled + documented 下启用。
COMBINED_FAMILY = "combined"

# 配置项作用域说明（0.7 审计；API 与文档据此对齐，避免把专项口径误报为引擎口径）
CONFIG_SCOPE = {
    "zhui_lu_same_star": {
        "kind": "school_specific",
        "applies_to": "专项追禄轨迹查询（T024：/fly zhui_lu、CLI --allow-cross-star-pursuit）",
        "does_not_affect": "确定性转移引擎 D16/D17 的禄会合前提；转忌、追忌链路不要求同星",
        "doctrine": "登记教材口径：追禄逐跳以转忌边星为同星键；异星续追属另一流派口径，仅在专项查询放开。",
    },
}


# 向后兼容别名
SchoolConfig = PipelineConfig
