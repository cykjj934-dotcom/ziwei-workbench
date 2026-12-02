"""确定性主题透镜（Topic Lens）：按所问事项立太极、定体用与相关宫位。

来源纪律（见 docs/SOURCE_PROVENANCE.md）：
- 立太极／中太极：任一宫可立为小太极；象不在命宫时，命宫＋主题宫合为中太极，
  使象与「我」发生关系（qintian 02-taiji，A01/A03 f02）。
- 体用宫分组：六体宫＝命夫疾田福父；六用宫＝兄子财迁官友；六亲＝命兄夫子友父；
  六事＝财疾迁官田福（verified-supplements §四，B/A/C 级）。
- 体用动态：生年四化为体（先天定数），飞宫与自化为用（后天变数）。
- 梁氏體宮／用宮與十二字訣「用歸於體、體用合一、用不離體」：hot_195757。
- 配宫：夫妻配财帛看婚后对待；子女三重隐藏义须与疾厄/迁移交易方成立（07-hidden）。

本模块只做宫位身份与语境角色的确定性归类；健康、寿元按传统符号结构呈现，不作医学诊断、不推定死亡年月。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import constants as C
from .runtime_coverage import track

# ---- 来源登记（等级与链接见 SOURCE_PROVENANCE）----
SRC_TAIJI = "qintian 02-taiji（A01/A03 f02 立太极/中太极）"
SRC_BODY_USE = "qintian verified-supplements §四（六体/六用/六亲/六事分组）"
SRC_LIANG_BODY_USE = "梁若瑜 hot_195757（體宮/用宮、十二字訣）"
SRC_PAIRED = "qintian 07-hidden-palace（配宫与隐藏义）"

# 六体宫 / 六用宫（verified-supplements §四）
BODY_PALACES = ("命宫", "夫妻", "疾厄", "田宅", "福德", "父母")
USE_PALACES = ("兄弟", "子女", "财帛", "迁移", "官禄", "仆役")
SIX_RELATION = ("命宫", "兄弟", "夫妻", "子女", "仆役", "父母")
SIX_AFFAIR = ("财帛", "疾厄", "迁移", "官禄", "田宅", "福德")

# 河洛配宫（verified-supplements §三，A级原书印证）
HELUO_PAIRS = (("命宫", "疾厄"), ("兄弟", "迁移"), ("夫妻", "仆役"),
               ("子女", "官禄"), ("财帛", "田宅"))


@dataclass(frozen=True, slots=True)
class TopicSpec:
    """一个可独立扫描的主题（不含命盘实例）。"""
    topic_id: str
    label: str
    primary_job: str                 # 主太极宫职
    use_jobs: tuple[str, ...]        # 相关用宫宫职
    paired_jobs: tuple[str, ...]     # 配宫/参照宫职
    school: str                      # 基础选题归属：shared / liang / xu
    doctrine: tuple[str, ...]
    excluded: tuple[str, ...]


# 主题注册表。宫职对应为传统十二宫基本义；用宫/配宫仅在对应教义前提下参与串连。
TOPICS: tuple[TopicSpec, ...] = (
    TopicSpec("self", "自身主轴", "命宫", ("迁移", "福德"), (), "shared",
              (SRC_TAIJI,), ("不替其他主题立太极；命宫不是所有事项的通用中心。",)),
    TopicSpec("wealth", "财运", "财帛", ("田宅", "福德", "命宫"), (), "shared",
              (SRC_TAIJI, SRC_BODY_USE), ("忌入内/外宫的收藏解须按六内六外口径，不单列吉凶分数。",)),
    TopicSpec("career", "事业学业", "官禄", ("迁移", "命宫", "财帛"), (), "shared",
              (SRC_TAIJI, SRC_BODY_USE), ("不推断职位升降或录用结果。",)),
    TopicSpec("marriage", "婚姻对待", "夫妻", ("财帛",), ("财帛",), "shared",
              (SRC_PAIRED,), ("配偶前提缺失时不论配偶之力；不推断成婚或离异。",)),
    TopicSpec("children", "子女/合伙/产出", "子女", ("田宅", "仆役"), (), "shared",
              (SRC_PAIRED,), ("意外宫义须子女与疾厄/迁移交易方成立，不孤立论断。",)),
    TopicSpec("home", "家宅根基", "田宅", ("命宫", "福德", "迁移"), (), "liang",
              (SRC_LIANG_BODY_USE,), ("梁氏家道例：田宅为体，命/福/迁为用。",)),
    TopicSpec("friends", "人际部属", "仆役", ("兄弟", "迁移"), (), "shared",
              (SRC_BODY_USE,), ("仆役绝情宫义在人际主题内取用；其寿元义归健康主题合参。",)),
    TopicSpec("siblings", "手足同辈", "兄弟", ("仆役",), (), "shared",
              (SRC_BODY_USE,), ("",)),
    TopicSpec("health", "身心承载", "疾厄", ("田宅", "父母", "仆役", "福德"), (), "shared",
              (SRC_BODY_USE,), ("健康/寿元按传统符号结构呈现；不作医学诊断，不推定死亡年月。",)),
    TopicSpec("travel", "外出环境", "迁移", ("命宫",), (), "shared",
              (SRC_BODY_USE,), ("",)),
    TopicSpec("spirit", "精神福德", "福德", ("命宫", "田宅"), (), "shared",
              (SRC_BODY_USE,), ("",)),
    TopicSpec("elders", "长辈文书", "父母", ("兄弟", "命宫"), (), "shared",
              (SRC_BODY_USE,), ("",)),
)

TOPIC_BY_ID = {t.topic_id: t for t in TOPICS}


@dataclass(slots=True)
class TopicLens:
    """绑定到具体命盘的主题透镜。

    身份四分（互不混用）：
    - ``primary_branch`` 等宫支：实体宫位身份（十二地支）；
    - ``palace_names``：本宫职名（命宫/财帛…），由命盘宫位反查；
    - ``contextual_roles``：语境角色标签（体宫/用宫/六内/六外/六亲/六事）；
    - ``body_use()``：体/用/中性归类，仅按是否主太极/用宫集合判定。
    """
    topic_id: str
    label: str
    primary_branch: str
    primary_job: str
    secondary_taiji: tuple[str, str]      # 中太极：命宫＋主题宫
    use_branches: tuple[str, ...]
    paired_branches: tuple[str, ...]
    palace_names: dict[str, str]           # 宫支 → 本宫职名
    contextual_roles: dict[str, list[str]]
    applicable_school: str
    supporting_doctrine: tuple[str, ...]
    excluded: tuple[str, ...]

    def job_of(self, branch: str) -> str:
        return self.palace_names.get(branch, "")

    def body_use(self, branch: str) -> str:
        if branch == self.primary_branch:
            return "body"
        if branch in self.use_branches:
            return "use"
        return "neutral"

    def _entry(self, branch: str) -> dict:
        return {"branch": branch, "job": self.job_of(branch),
                "roles": self.contextual_roles.get(branch, [])}

    def to_dict(self) -> dict:
        return {
            "topic_id": self.topic_id, "label": self.label,
            "primary": {"branch": self.primary_branch, "job": self.primary_job},
            "secondary_taiji": [self._entry(b) for b in self.secondary_taiji],
            "use_palaces": [self._entry(b) for b in self.use_branches],
            "paired_palaces": [self._entry(b) for b in self.paired_branches],
            "palace_names": self.palace_names,
            "contextual_roles": self.contextual_roles,
            "applicable_school": self.applicable_school,
            "supporting_doctrine": list(self.supporting_doctrine),
            "excluded": list(self.excluded),
        }


def list_topics() -> list[dict]:
    return [{"topic_id": t.topic_id, "label": t.label, "primary_job": t.primary_job,
             "use_jobs": list(t.use_jobs), "school": t.school} for t in TOPICS]


def _role_labels(chart, branch: str) -> list[str]:
    job = chart.palaces[branch].name
    roles = []
    if job in BODY_PALACES:
        roles.append("体宫")
    if job in USE_PALACES:
        roles.append("用宫")
    if job in C.SIX_INNER:
        roles.append("六内")
    if job in C.SIX_OUTER:
        roles.append("六外")
    if job in SIX_RELATION:
        roles.append("六亲")
    if job in SIX_AFFAIR:
        roles.append("六事")
    return roles


def resolve_topic(chart, topic_id: str) -> TopicLens:
    """按主题宫职在盘中定位主太极、中太极与用宫；非法主题抛出 ValueError。"""
    if topic_id not in TOPIC_BY_ID:
        raise ValueError(f"未知主题：{topic_id!r}；可选 {sorted(TOPIC_BY_ID)}")
    spec = TOPIC_BY_ID[topic_id]
    primary = chart.branch_by_name(spec.primary_job)
    soul = chart.soul
    name_of = {b: p.name for b, p in chart.palaces.items()}

    def branch_of(job: str) -> str:
        return chart.branch_by_name(job)

    use = tuple(dict.fromkeys(branch_of(j) for j in spec.use_jobs if j != spec.primary_job))
    paired = tuple(dict.fromkeys(branch_of(j) for j in spec.paired_jobs if j not in spec.use_jobs))
    roles = {b: _role_labels(chart, b) for b in C.BRANCHES}
    palace_names = {b: p.name for b, p in chart.palaces.items()}
    secondary = tuple(dict.fromkeys((soul, primary)))
    lens = TopicLens(
        topic_id=spec.topic_id, label=spec.label, primary_branch=primary, primary_job=spec.primary_job,
        secondary_taiji=secondary, use_branches=use, paired_branches=paired,
        palace_names=palace_names, contextual_roles=roles, applicable_school=spec.school,
        supporting_doctrine=spec.doctrine, excluded=spec.excluded)
    track("TOPIC", query_only=True, scope="主题选题")
    return lens


def he_luo_partner(job: str) -> str | None:
    for a, b in HELUO_PAIRS:
        if job == a:
            return b
        if job == b:
            return a
    return None
