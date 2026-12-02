"""十二宫几何拓扑与梁派四组三方、阴阳收藏、一六共宗及立太极转宫图引擎。

核心不变量（按地支固定循环序 i ∈ 0..11，子=0 … 亥=11）：
- 对宫（六冲）：``(i + 6) % 12``
- 三合两宫：``(i + 4) % 12`` 与 ``(i + 8) % 12``
- 三方四正：``(i, (i + 4) % 12, (i + 6) % 12, (i + 8) % 12)``
- 六组对宫：子午、丑未、寅申、卯酉、辰戌、巳亥（共 6 对互逆无向边）
- 梁派四组三方（梁若瑜《四组三方、禄权坐照、收藏宫》hot_117574）：
  - 命三方：命宫、财帛、官禄（事业）—— 阳宫（动态格局、自我作为与财官表现）
  - 福德三方：福德、夫妻、迁移 —— 照命三方（福德照财帛、迁移照命宫、夫妻照官禄）
  - 田宅三方：田宅、兄弟、疾厄 —— 阴宫／收藏宫（家产财富总和、库藏、身体承载）
  - 交友三方：仆役（交友）、父母、子女 —— 照田宅三方（交友照兄弟、父母照疾厄、子女照田宅）
"""
from __future__ import annotations

from dataclasses import dataclass
from . import constants as C

# 传统 4x4 盘面坐标（0-based row, col，寅在左下角 (3, 0)，顺时针排布）
# 行 0: 巳(0,0) 午(0,1) 未(0,2) 申(0,3)
# 行 1: 辰(1,0) [中宫 2x2]      酉(1,3)
# 行 2: 卯(2,0) [中宫 2x2]      戌(2,3)
# 行 3: 寅(3,0) 丑(3,1) 子(3,2) 亥(3,3)
GRID_CELL_BY_BRANCH: dict[str, tuple[int, int]] = {
    "子": (3, 2),
    "丑": (3, 1),
    "寅": (3, 0),
    "卯": (2, 0),
    "辰": (1, 0),
    "巳": (0, 0),
    "午": (0, 1),
    "未": (0, 2),
    "申": (0, 3),
    "酉": (1, 3),
    "戌": (2, 3),
    "亥": (3, 3),
}

PALACE_DISPLAY_ALIASES: dict[str, str] = {
    "事业": "官禄",
    "事業": "官禄",
    "官禄": "官禄",
    "官祿": "官禄",
    "交友": "仆役",
    "奴仆": "仆役",
    "奴僕": "仆役",
    "仆役": "仆役",
    "僕役": "仆役",
    "命": "命宫",
    "命宮": "命宫",
    "財帛": "财帛",
    "遷移": "迁移",
}

# 梁派四组三方（宫职标准名）
FOUR_TRINE_GROUPS: dict[str, tuple[str, str, str]] = {
    "命三方": ("命宫", "财帛", "官禄"),
    "福德三方": ("福德", "夫妻", "迁移"),
    "田宅三方": ("田宅", "兄弟", "疾厄"),
    "交友三方": ("仆役", "父母", "子女"),
}

TRINE_GROUP_META: dict[str, dict[str, str]] = {
    "命三方": {
        "yin_yang": "阳宫",
        "opposite_group": "福德三方",
        "role": "自我主轴、赚钱方式与事业表现（得三吉坐佳、三吉照更宽广；坐忌胜于忌冲）",
        "source_url": "https://www.transtar-csft-liang.url.tw/hot_117574-cn.html",
    },
    "福德三方": {
        "yin_yang": "阳宫对偶（照命三方）",
        "opposite_group": "命三方",
        "role": "福份心性、婚姻对待与社会外显；三吉坐此三宫可照命三方",
        "source_url": "https://www.transtar-csft-liang.url.tw/hot_117574-cn.html",
    },
    "田宅三方": {
        "yin_yang": "阴宫（收藏宫）",
        "opposite_group": "交友三方",
        "role": "收藏宫（家庭资产总和、现金库位、身体本体；四化飞入皆主入库守成，忌冲则散）",
        "source_url": "https://www.transtar-csft-liang.url.tw/hot_117574-cn.html",
    },
    "交友三方": {
        "yin_yang": "阴宫对偶（照田宅三方）",
        "opposite_group": "田宅三方",
        "role": "平辈众生、父母长辈文书与子女晚辈合伙；忌坐此组冲田宅三方则损库藏",
        "source_url": "https://www.transtar-csft-liang.url.tw/hot_117574-cn.html",
    },
}

# 六组对宫（宫职固定对偶）
SIX_OPPOSITE_PALACE_PAIRS: tuple[tuple[str, str], ...] = (
    ("命宫", "迁移"),
    ("兄弟", "仆役"),
    ("夫妻", "官禄"),
    ("子女", "田宅"),
    ("财帛", "福德"),
    ("疾厄", "父母"),
)

# 收藏宫 / 守成宫 / 表象宫（梁派核心结构分类）
STORAGE_PALACES: frozenset[str] = frozenset({"田宅", "兄弟", "疾厄"})
SHOUCHENG_PALACES: frozenset[str] = frozenset({"命宫", "财帛", "官禄", "田宅", "兄弟", "疾厄"})
EXPRESSION_PALACES: frozenset[str] = frozenset({"迁移", "父母"})
YANG_TRINE_PALACES: frozenset[str] = frozenset({"命宫", "财帛", "官禄"})
YIN_TRINE_PALACES: frozenset[str] = frozenset({"田宅", "兄弟", "疾厄"})

# 梁氏明文列举的一六共宗衍生同参对（hot_155392）与传统六组共宗位
LIANG_GONGZONG_PAIRS: tuple[tuple[str, str], ...] = (
    ("命宫", "疾厄"),
    ("财帛", "田宅"),
    ("官禄", "兄弟"),
)
CLASSICAL_GONGZONG_PAIRS: tuple[tuple[str, str], ...] = (
    ("命宫", "疾厄"),   # 一六共宗
    ("兄弟", "迁移"),   # 二七同道
    ("夫妻", "仆役"),   # 三八为朋
    ("子女", "官禄"),   # 四九作友
    ("财帛", "田宅"),   # 五十同途
    ("福德", "父母"),   # 十一十二相通
)


def canonical_palace_name(name: str) -> str:
    n = PALACE_DISPLAY_ALIASES.get(name, name)
    if n not in C.PALACE_NAMES:
        raise ValueError(f"未知宫职名称: {name!r}")
    return n


def opposite_idx(i: int) -> int:
    return (i + 6) % 12


def trine_indices(i: int) -> tuple[int, int]:
    return ((i + 4) % 12, (i + 8) % 12)


def sanfang_sizheng_indices(i: int) -> tuple[int, int, int, int]:
    return (i % 12, (i + 4) % 12, (i + 6) % 12, (i + 8) % 12)


def sanfang_sizheng_branches(branch: str) -> dict[str, object]:
    idx = C.branch_idx(branch)
    s, t1, opp, t2 = sanfang_sizheng_indices(idx)
    return {
        "self": C.BRANCHES[s],
        "opposite": C.BRANCHES[opp],
        "trines": [C.BRANCHES[t1], C.BRANCHES[t2]],
        "all": [C.BRANCHES[s], C.BRANCHES[t1], C.BRANCHES[opp], C.BRANCHES[t2]],
        "bitmask": (1 << s) | (1 << t1) | (1 << opp) | (1 << t2),
    }


def trine_group_of(palace_name: str) -> str:
    canon = canonical_palace_name(palace_name)
    for grp, members in FOUR_TRINE_GROUPS.items():
        if canon in members:
            return grp
    raise KeyError(palace_name)


def derived_palace_name(base_palace: str, target_palace: str) -> str:
    """转宫法（立太极）：以 ``base_palace`` 立太极作命宫，求 ``target_palace`` 是其何宫。

    十二宫按逆时针排布（PALACE_NAMES 序号 0..11 对应地支 -0..-11）：
    若本命命宫在 S，base 在 S - b，target 在 S - t，
    则以 base 为新太极时，target 相对偏移为 (t - b) mod 12。
    例：base='财帛'(4), target='兄弟'(1) -> (1 - 4) % 12 = 9 -> '田宅'（兄弟为财帛之田宅）。
    例：base='疾厄'(5), target='父母'(11) -> (11 - 5) % 12 = 6 -> '迁移'（父母为疾厄之迁移）。
    """
    b_idx = C.PALACE_NAMES.index(canonical_palace_name(base_palace))
    t_idx = C.PALACE_NAMES.index(canonical_palace_name(target_palace))
    rel = (t_idx - b_idx) % 12
    return C.PALACE_NAMES[rel]


def resolve_derived_target(base_palace: str, relative_role: str) -> str:
    """求 ``base_palace`` 的 ``relative_role`` 在本命盘是哪一宫。

    例：resolve_derived_target('财帛', '田宅') -> '兄弟'（财之田＝兄弟）。
    例：resolve_derived_target('夫妻', '福德') -> '命宫'（夫妻之福德＝命宫，P050）。
    """
    b_idx = C.PALACE_NAMES.index(canonical_palace_name(base_palace))
    r_idx = C.PALACE_NAMES.index(canonical_palace_name(relative_role))
    return C.PALACE_NAMES[(b_idx + r_idx) % 12]


@dataclass(frozen=True, slots=True)
class PalaceGraph:
    """绑定具体命盘的十二宫几何与结构关系图（紧凑不可变索引）。"""

    soul_branch: str
    branch_to_palace: dict[str, str]
    palace_to_branch: dict[str, str]
    palace_bitmask: dict[str, int]

    @classmethod
    def from_chart(cls, chart) -> "PalaceGraph":
        b2p = {b: p.name for b, p in chart.palaces.items()}
        p2b = {p.name: b for b, p in chart.palaces.items()}
        masks = {b: (1 << C.branch_idx(b)) for b in C.BRANCHES}
        return cls(soul_branch=chart.soul, branch_to_palace=b2p, palace_to_branch=p2b, palace_bitmask=masks)

    def node(self, branch: str) -> dict:
        idx = C.branch_idx(branch)
        pname = self.branch_to_palace[branch]
        sfsz = sanfang_sizheng_branches(branch)
        grp = trine_group_of(pname)
        opp_b = C.BRANCHES[opposite_idx(idx)]
        liang_partner = next(
            (b if a == pname else a for a, b in LIANG_GONGZONG_PAIRS if pname in (a, b)),
            None,
        )
        return {
            "id": f"palace/{branch}",
            "branch": branch,
            "branch_index": idx,
            "palace_name": pname,
            "grid_cell": list(GRID_CELL_BY_BRANCH[branch]),
            "opposite_branch": opp_b,
            "opposite_palace": self.branch_to_palace[opp_b],
            "trine_branches": sfsz["trines"],
            "trine_palaces": [self.branch_to_palace[b] for b in sfsz["trines"]],
            "sanfang_sizheng_branches": sfsz["all"],
            "sanfang_sizheng_bitmask": sfsz["bitmask"],
            "trine_group": grp,
            "trine_group_meta": TRINE_GROUP_META[grp],
            "is_six_inner": pname in C.SIX_INNER,
            "is_storage_palace": pname in STORAGE_PALACES,
            "is_shoucheng_palace": pname in SHOUCHENG_PALACES,
            "is_expression_palace": pname in EXPRESSION_PALACES,
            "is_yang_trine": pname in YANG_TRINE_PALACES,
            "is_yin_trine": pname in YIN_TRINE_PALACES,
            "liang_gongzong_partner": liang_partner,
            "liang_gongzong_branch": self.palace_to_branch[liang_partner] if liang_partner else None,
            "derived_roles": {
                base: derived_palace_name(base, pname)
                for base in ("命宫", "兄弟", "夫妻", "子女", "财帛", "疾厄", "迁移", "仆役", "官禄", "田宅", "福德", "父母")
                if base != pname
            },
        }

    def verify_invariants(self) -> dict:
        """验证全部几何与结构关系不变量（100% 确定性自检）。"""
        errors: list[str] = []
        if set(self.branch_to_palace.keys()) != set(C.BRANCHES):
            errors.append("地支集合不完整")
        if set(self.palace_to_branch.keys()) != set(C.PALACE_NAMES):
            errors.append("十二宫职集合不完整")
        for i in range(12):
            b = C.BRANCHES[i]
            s, t1, opp, t2 = sanfang_sizheng_indices(i)
            if opp != (i + 6) % 12 or opposite_idx(opp) != i:
                errors.append(f"{b} 对宫不满足对合性")
            if (t1, t2) != ((i + 4) % 12, (i + 8) % 12):
                errors.append(f"{b} 三合索引错误")
            if len({s, t1, opp, t2}) != 4:
                errors.append(f"{b} 三方四正不足四宫")
        for a, b in SIX_OPPOSITE_PALACE_PAIRS:
            ba, bb = self.palace_to_branch[a], self.palace_to_branch[b]
            if C.opposite(ba) != bb:
                errors.append(f"对宫宫职错位: {a}({ba}) vs {b}({bb})")
        for grp, members in FOUR_TRINE_GROUPS.items():
            bs = [self.palace_to_branch[m] for m in members]
            if set(bs) != C.trine(bs[0]):
                errors.append(f"{grp} 不构成几何三合: {members} -> {bs}")
        return {"ok": not errors, "checked_branches": 12, "errors": errors}

    def to_dict(self) -> dict:
        return {
            "soul_branch": self.soul_branch,
            "nodes": {b: self.node(b) for b in C.BRANCHES},
            "four_trine_groups": {
                grp: {
                    "palaces": list(members),
                    "branches": [self.palace_to_branch[m] for m in members],
                    **TRINE_GROUP_META[grp],
                }
                for grp, members in FOUR_TRINE_GROUPS.items()
            },
            "six_opposite_pairs": [
                {"palaces": [a, b], "branches": [self.palace_to_branch[a], self.palace_to_branch[b]]}
                for a, b in SIX_OPPOSITE_PALACE_PAIRS
            ],
            "liang_gongzong_pairs": [
                {"palaces": [a, b], "branches": [self.palace_to_branch[a], self.palace_to_branch[b]]}
                for a, b in LIANG_GONGZONG_PAIRS
            ],
            "invariants": self.verify_invariants(),
        }
