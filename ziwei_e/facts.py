"""事实层：六层运限事实结构（**唯一来源**）。

第五轮缺陷 7 修复：``LayerFacts`` 此前只有 level/stem/branch/soul 四个字段，
宫职映射方向与 ``layers.Layer`` 相反且无处可查。现集中于此，字段完整。

放在独立模块以避免 ``daily`` 与 ``pipeline`` 循环导入：
- ``daily``（原子规则）依赖本模块
- ``pipeline``（统一执行）依赖本模块
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class LayerFacts:
    """一层运限的完整事实。

    字段：
    - ``level``    层名（大限/流年/流月/流日/流时）
    - ``stem``/``branch``/``soul``/``ganzhi``
    - ``palace_map``  该层支 → 宫职（**与 layers.Layer.make 同向**：命宫起逆布）
    - ``mutagen``     该层干的四化星（禄权科忌 → 星名）
    - ``stars``       该层流曜（支 → 列表）
    - ``age``         虚岁
    - ``index``       层位序（1=大限 … 5=流时）
    - ``extra``       该层的口径附加信息（斗君/农历月/定位法…）
    """

    level: str
    stem: str
    branch: str
    soul: str
    ganzhi: str = ""
    palace_map: dict[str, str] = field(default_factory=dict)
    mutagen: dict[str, str] = field(default_factory=dict)
    stars: dict[str, list[str]] = field(default_factory=dict)
    age: int = 0
    index: int = 0
    extra: dict = field(default_factory=dict)

    @property
    def available(self) -> bool:
        return bool(self.stem and self.soul)

    def name_at(self, branch: str) -> str:
        if not self.available:
            return ""
        return self.palace_map.get(branch, "") if self.palace_map else palace_roles(self.soul).get(branch, "")

    def branch_of(self, name: str) -> str | None:
        for b, n in self.palace_map.items():
            if n == name:
                return b
        return None

    def to_dict(self) -> dict:
        return {"level": self.level, "ganzhi": self.ganzhi, "stem": self.stem,
                "branch": self.branch, "soul": self.soul, "age": self.age,
                "palace_map": self.palace_map, "mutagen": self.mutagen,
                "stars": {b: v for b, v in self.stars.items() if v},
                "extra": self.extra, "available": self.available}


def palace_roles(soul: str) -> dict[str, str]:
    from . import constants as C
    return {C.shift(soul, -i): role for i, role in enumerate(C.PALACE_NAMES)}
