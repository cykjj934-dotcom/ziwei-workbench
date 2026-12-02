"""排盘内核：命身宫 → 五行局 → 紫微/天府 → 50 星安星 → 生年四化 → 大限/小限/斗君。

算法来源：安星口诀经 iztro 源码逐条核对（MIT），本文件为独立 Python 实现。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from . import constants as C
from .runtime_coverage import track
from .calendar import BirthData, SHICHEN, month_index_for_palace


@dataclass
class Star:
    name: str
    kind: str                 # major / minor / yearly
    branch: str
    brightness: str = ""
    mutagen: str = ""         # 生年四化：禄/权/科/忌

    def to_dict(self) -> dict:
        d = {"name": self.name, "kind": self.kind}
        if self.brightness:
            d["brightness"] = self.brightness
        if self.mutagen:
            d["mutagen"] = self.mutagen
        return d


@dataclass
class Palace:
    branch: str
    stem: str
    name: str                 # 本命宫职
    stars: list[Star] = field(default_factory=list)
    is_body: bool = False
    decadal: str = ""         # "5-14"
    ages: list[int] = field(default_factory=list)
    extra_natal_name: str = ""  # 重排前的本命宫职（回归太极回查用）

    def star_names(self) -> list[str]:
        return [s.name for s in self.stars]

    def major(self) -> list[str]:
        return [s.name for s in self.stars if s.kind == "major"]

    def to_dict(self) -> dict:
        return {
            "branch": self.branch,
            "stem": self.stem,
            "ganzhi": self.stem + self.branch,
            "name": self.name,
            "is_body": self.is_body,
            "decadal": self.decadal,
            "ages": self.ages,
            "stars": [s.to_dict() for s in sorted(self.stars, key=lambda x: (x.kind != "major", x.name))],
        }


@dataclass
class Chart:
    birth: BirthData
    school: str
    palaces: dict[str, Palace]
    soul: str
    body: str
    ju: int
    ju_name: str
    soul_star: str
    body_star: str
    year_ganzhi: str
    sihua: dict[str, str]              # 生年四化：禄→星名
    doujun_birth: str                  # 生年斗君宫
    direction: str                     # '顺' | '逆'
    laiyin: list[str] = field(default_factory=list)  # 来因宫（宫干=生年干，且支不取子丑）
    meta: dict = field(default_factory=dict)

    # ---------- 查询 ----------
    def palace_of_star(self, star: str) -> str | None:
        for b, p in self.palaces.items():
            if star in p.star_names():
                return b
        return None

    def palace_by_name(self, name: str) -> Palace:
        for p in self.palaces.values():
            if p.name == name:
                return p
        raise KeyError(name)

    def branch_by_name(self, name: str) -> str:
        return self.palace_by_name(name).branch

    def stem_of(self, branch: str) -> str:
        return self.palaces[branch].stem

    @property
    def sihua_school(self):
        return self.school

    @property
    def placement_school(self):
        chosen = self.meta.get("natal_convention", "auto")
        if chosen == "auto":
            return self.school
        return "tongxing" if chosen == "standard" else chosen

    def birth_transformations(self):
        yield from self.sihua.items()
        for star in C.EXTRA_JI.get(self.school, {}).get(self.birth.year_stem, ()):
            if star != self.sihua.get("忌"):
                yield "忌", star

    def sihua_landing(self) -> dict[str, str]:
        from .runtime_coverage import track
        track("T018", fired=True, scope="本命")
        """生年四化落宫：{禄: 宫职, 权: 宫职, 科: 宫职, 忌: 宫职}"""
        out = {}
        for hua, star in self.sihua.items():
            b = self.palace_of_star(star)
            out[hua] = self.palaces[b].name if b else "（星不在盘）"
        return out

    def decadal_at_age(self, age: int) -> dict | None:
        for p in self.palaces.values():
            if p.decadal:
                a, b = (int(x) for x in p.decadal.split("-"))
                if a <= age <= b:
                    return {"branch": p.branch, "stem": p.stem, "range": p.decadal,
                            "palace_index_from_soul": (C.branch_idx(p.branch) - C.branch_idx(self.soul)) % 12}
        return None

    def minor_decadal_at_age(self, age: int) -> dict | None:
        """梁派少小限：第二大限以前（1 <= 虚岁 < 局数 + 10）寄于夫妻宫，以父母宫立太极（P37/P64 hot_189809）。"""
        if age < 1 or age >= int(self.ju) + 10:
            return None
        spouse = self.palace_by_name("夫妻")
        parents = self.palace_by_name("父母")
        return {
            "branch": spouse.branch,
            "stem": spouse.stem,
            "palace": "夫妻",
            "taiji_anchor": "父母",
            "taiji_branch": parents.branch,
            "age": age,
            "exit_age": int(self.ju) + 10,
            "source_url": "https://www.transtar-csft-liang.url.tw/hot_189809.html",
        }

    def age_palace(self, age: int) -> str:
        """小限宫位。"""
        for b, p in self.palaces.items():
            if age in p.ages:
                return b
        raise KeyError(age)

    def to_dict(self) -> dict:
        return {
            "engine_version": C.ENGINE_VERSION,
            "ruleset_version": C.RULESET_VERSION,
            "school": self.school,
            "school_name": C.SCHOOLS[self.school],
            "birth": self.birth.to_dict(),
            "year_ganzhi": self.year_ganzhi,
            "soul_branch": self.soul,
            "body_branch": self.body,
            "ju": self.ju,
            "ju_name": self.ju_name,
            "soul_star": self.soul_star,
            "body_star": self.body_star,
            "direction": self.direction,
            "doujun_birth": self.doujun_birth,
            "laiyin": self.laiyin,
            "sihua": self.sihua,
            "birth_transformations": [{"hua": hua, "star": star, "branch": self.palace_of_star(star)}
                                      for hua, star in self.birth_transformations()],
            "sihua_landing": self.sihua_landing(),
            "palaces": [self.palaces[b].to_dict() for b in (C.shift("寅", i) for i in range(12))],
            "meta": self.meta,
        }


# ---------------------------------------------------------------- 安星辅助
def _place(palaces: dict[str, Palace], branch: str, name: str, kind: str,
           brightness: str = "", mutagen: str = "") -> Star:
    st = Star(name=name, kind=kind, branch=branch, brightness=brightness, mutagen=mutagen)
    palaces[branch].stars.append(st)
    return st


def _brightness(star: str, branch: str, school: str = "tongxing") -> str:
    if school == "quanshu":
        from .brightness_quanshu import BRIGHTNESS_QUANSHU
        return BRIGHTNESS_QUANSHU.get(branch, {}).get(star, "")
    arr = C.BRIGHTNESS.get(star)
    return arr[C.yin_idx(branch)] if arr else ""


def _ziwei_branch(day: int, ju: int) -> str:
    """求紫微星宫位：凑整除 → 商定宫 → 借数奇逆偶顺。"""
    offset = 0
    while (day + offset) % ju != 0:
        offset += 1
    quotient = (day + offset) // ju
    idx = quotient - 1  # 寅=0 基准
    idx = idx + offset if offset % 2 == 0 else idx - offset
    return C.from_yin(idx)


def build_chart(birth: BirthData, school: str = "tongxing",
                gender_direction_basis: str = "branch",
                soul_star_method: str = "auto", sihua_overrides=None,
                natal_convention: str = "auto") -> Chart:
    sihua_tbl = C.sihua_table(school, sihua_overrides)
    placement = school if natal_convention == "auto" else {"standard": "tongxing"}.get(natal_convention, natal_convention)
    if placement not in C.SCHOOLS:
        raise ValueError("不支持的本命排盘口径")
    ystem, ybranch = birth.year_stem, birth.year_branch
    m, t = birth.month_for_palace, birth.time_index

    # 1. 命宫 / 身宫（寅=0：命 = (月-1)-时，身 = (月-1)+时）
    track("T001", fired=True, proof=False, scope="本命")
    soul = C.from_yin((m - 1) - t)
    body = C.from_yin((m - 1) + t)
    # 2. 宫干：五虎遁，寅宫起
    track("T002", fired=True, proof=False, scope="本命")
    tiger = C.WUHU[ystem]
    stems_by_branch = {}
    for i in range(12):
        b = C.shift("寅", i)
        stems_by_branch[b] = C.STEMS[(C.STEMS.index(tiger) + i) % 10]
    # 3. 五行局
    track("T003", fired=True, proof=False, scope="本命")
    nayin = C.NAYIN_ELEMENT[stems_by_branch[soul] + soul]
    ju = C.JU_NUMBER[nayin]

    # 4. 宫职（命宫起，逆布十二宫）
    track("T004", fired=True, proof=False, scope="本命")
    palaces: dict[str, Palace] = {}
    for i in range(12):
        b = C.shift(soul, -i)
        palaces[b] = Palace(branch=b, stem=stems_by_branch[b], name=C.PALACE_NAMES[i])
    palaces[body].is_body = True

    # 5. 生年四化表
    track("T009", fired=True, proof=False, scope="本命")
    lu, quan, ke, ji = sihua_tbl[ystem]
    sihua = {"禄": lu, "权": quan, "科": ke, "忌": ji}
    mutagen_of = {star: h for h, star in sihua.items()}
    mutagen_of.update({star: "忌" for star in C.EXTRA_JI.get(school, {}).get(ystem, ())})

    # 6. 主星
    track("T005", fired=True, proof=False, scope="本命")
    track("T008", fired=True, scope="亮度表")
    zw = _ziwei_branch(birth.lunar_day, ju)
    for star, off in C.ZIWEI_OFFSETS.items():
        b = C.shift(zw, -off)
        _place(palaces, b, star, "major", _brightness(star, b, placement), mutagen_of.get(star, ""))
    tf = C.BRANCHES[(4 - C.branch_idx(zw)) % 12]  # 天府与紫微以寅申轴对称
    for star, off in C.TIANFU_OFFSETS.items():
        b = C.shift(tf, off)
        _place(palaces, b, star, "major", _brightness(star, b, placement), mutagen_of.get(star, ""))

    # 7. 辅星（14）
    track("T006", fired=True, proof=False, scope="本命")
    def put(branch: str, star: str, kind: str = "minor"):
        _place(palaces, branch, star, kind, _brightness(star, branch), mutagen_of.get(star, ""))

    put(C.shift("辰", m - 1), "左辅")
    put(C.shift("戌", -(m - 1)), "右弼")
    put(C.shift("戌", -t), "文昌")
    put(C.shift("辰", t), "文曲")
    kui, yue = C.KUIMAP[ystem]
    put(kui, "天魁")
    put(yue, "天钺")
    put(C.LU_BRANCH[ystem], "禄存")
    put(C.TIANMA[ybranch], "天马")
    put(C.shift(C.LU_BRANCH[ystem], 1), "擎羊")
    put(C.shift(C.LU_BRANCH[ystem], -1), "陀罗")
    huo_start, ling_start = C.HUOLING_START[ybranch]
    put(C.shift(huo_start, t), "火星")
    put(C.shift(ling_start, t), "铃星")
    put(C.shift("亥", -t), "地空")
    put(C.shift("亥", t), "地劫")

    # 8. 年曜与月曜
    track("T007", fired=True, proof=False, scope="本命")
    put(C.shift("卯", -C.branch_idx(ybranch)), "红鸾", "yearly")
    put(C.shift(C.shift("卯", -C.branch_idx(ybranch)), 6), "天喜", "yearly")
    put(C.shift("酉", m - 1), "天刑", "yearly")
    put(C.shift("丑", m - 1), "天姚", "yearly")
    put(C.HUAGAI[ybranch], "华盖", "yearly")
    put(C.XIANCHI[ybranch], "咸池", "yearly")
    gu, gua = C.GUGUA[ybranch]
    put(gu, "孤辰", "yearly")
    put(gua, "寡宿", "yearly")
    put(C.shift("午", -C.branch_idx(ybranch)), "天哭", "yearly")
    put(C.shift("午", C.branch_idx(ybranch)), "天虚", "yearly")
    put(C.POSUI[C.branch_idx(ybranch) % 3], "破碎", "yearly")
    put(C.FEILIAN[ybranch], "蜚廉", "yearly")
    put(C.shift("辰", C.branch_idx(ybranch)), "龙池", "yearly")
    put(C.shift("戌", -C.branch_idx(ybranch)), "凤阁", "yearly")
    put(C.TIANGUAN[ystem], "天官", "yearly")
    put(C.TIANFU_YEAR[ystem], "天福", "yearly")
    put(C.TIANCHU[ystem], "天厨", "yearly")
    put(C.shift("酉", C.branch_idx(ybranch)), "天德", "yearly")
    put(C.shift("巳", C.branch_idx(ybranch)), "月德", "yearly")
    put(C.shift(ybranch, 1), "天空", "yearly")
    # 天伤在仆役宫、天使在疾厄宫（全书通行）；中州派：阴男阳女互换
    _yang_year = C.branch_idx(ybranch) % 2 == 0
    _male = birth.gender == "男"
    if placement == "zhongzhou":
        track("T067", fired=True, scope="中州本命")
    track("T073", fired=True, scope="杂曜")
    _swap = (placement == "zhongzhou") and ((_yang_year and not _male) or ((not _yang_year) and _male))
    put(C.shift(soul, -7 if not _swap else -5), "天伤", "yearly")
    put(C.shift(soul, -5 if not _swap else -7), "天使", "yearly")
    # 年解：戌起子年逆数至生年支
    put(C.shift("戌", -C.branch_idx(ybranch)), "年解", "yearly")
    # 天巫：巳→申→寅→亥 按生月循环
    put(["巳", "申", "寅", "亥"][(m - 1) % 4], "天巫", "yearly")
    # 旬空（年干支旬空两支）
    gi, bi = C.STEMS.index(ystem), C.branch_idx(ybranch)
    xun_start = (bi - gi) % 12
    put(C.BRANCHES[(xun_start - 2) % 12], "旬空", "yearly")
    put(C.BRANCHES[(xun_start - 1) % 12], "旬空", "yearly")
    # 截空（按年干取两支，阳年取阳支、阴年取阴支）
    pair = C.JIEGONG_PAIR[ystem]
    yang_year = C.STEMS.index(ystem) % 2 == 0
    pick = next((b for b in pair if C.branch_idx(b) % 2 == (0 if yang_year else 1)), pair[0])
    put(pick, "截空", "yearly")

    # 9. 大限（阳男阴女顺行；默认以年支阴阳为准，可配置年干）
    track("T010", fired=True, proof=False, scope="本命")
    basis = ybranch if gender_direction_basis == "branch" else ystem
    yang = C.branch_idx(basis) % 2 == 0 if gender_direction_basis == "branch" else C.STEMS.index(ystem) % 2 == 0
    male = birth.gender == "男"
    forward = (yang and male) or ((not yang) and (not male))
    direction = "顺" if forward else "逆"
    soul_i = C.branch_idx(soul)
    for i in range(12):
        b = C.BRANCHES[(soul_i + i) % 12] if forward else C.BRANCHES[(soul_i - i) % 12]
        start = ju + 10 * i
        palaces[b].decadal = f"{start}-{start + 9}"

    # 10. 小限（寅午戌起辰、申子辰起戌、巳酉丑起未、亥卯未起丑；男顺女逆）
    track("T011", fired=True, proof=False, scope="本命")
    age_i = C.branch_idx(C.AGE_START[ybranch])
    for i in range(12):
        b = C.BRANCHES[(age_i + i) % 12] if male else C.BRANCHES[(age_i - i) % 12]
        palaces[b].ages = [1 + i + 12 * j for j in range(14)]

    # 11. 斗君（生年）：年支起正月逆数生月 → 起子时顺数生时
    doujun = C.shift(ybranch, -(m - 1) + t)

    # 12. 来因宫：宫干=生年干，且支不取子丑（借干宫不作来因）
    track("T049", fired=True, proof=False, scope="本命")
    laiyin = [b for b in C.BRANCHES
              if stems_by_branch[b] == ystem and b not in ("子", "丑")]

    return Chart(
        birth=birth, school=school, palaces=palaces, soul=soul, body=body,
        ju=ju, ju_name=C.JU_NAME[ju],
        # 命主：通行按命宫支；中州派按生年年支（两派同一张表，两独立源一致）
        soul_star=C.SOUL_STAR[soul if (soul_star_method == "minggong" or
                                       (soul_star_method == "auto" and placement != "zhongzhou")) else ybranch],
        body_star=C.BODY_STAR[ybranch],
        year_ganzhi=ystem + ybranch, sihua=sihua, doujun_birth=doujun,
        direction=direction, laiyin=laiyin,
        meta={"natal_convention": natal_convention, "gender_direction_basis": gender_direction_basis,
              "sihua_overrides": {k: list(v) for k, v in C.normalize_sihua_overrides(sihua_overrides).items()},
              "soul_star_config": soul_star_method,
              "soul_star_method": ("年支" if (soul_star_method == "nianzhi" or
                                              (soul_star_method == "auto" and placement == "zhongzhou")) else "命宫支"),
              "tianshang_swap": _swap,
              "sihua_table": "base" if school == "tongxing" else f"override:{school}"},
    )


def chart_from_datetime(dt: datetime, gender: str = "男", *, school: str = "tongxing",
                        longitude: float | None = None, true_solar: bool = False,
                        day_boundary: str = "zi23", year_divide: str = "lunar",
                        fix_leap: bool = True, leap_month_mode: str | None = None,
                        timezone_name: str | None = None, dst_policy: str = "off",
                        eot_method: str = "spencer", gender_direction_basis: str = "branch",
                        soul_star_method: str = "auto", sihua_overrides=None,
                        natal_convention: str = "auto") -> Chart:
    bd = BirthData(input_solar=dt, gender=gender, longitude=longitude, true_solar=true_solar,
                   day_boundary=day_boundary, year_divide=year_divide, fix_leap=fix_leap,
                   leap_month_mode=leap_month_mode, timezone_name=timezone_name,
                   dst_policy=dst_policy, eot_method=eot_method)
    return build_chart(bd, school=school, gender_direction_basis=gender_direction_basis,
                       soul_star_method=soul_star_method, sihua_overrides=sihua_overrides,
                       natal_convention=natal_convention)


def chart_from_lunar(lunar_year: int, lunar_month: int, lunar_day: int,
                     hour: int = 12, minute: int = 0, gender: str = "男", *,
                     is_leap_month: bool = False, late_zi: bool = False,
                     school: str = "tongxing", longitude: float | None = None,
                     true_solar: bool = False, day_boundary: str = "zi23",
                     year_divide: str = "lunar", fix_leap: bool = True,
                     leap_month_mode: str | None = None, timezone_name: str | None = None,
                     dst_policy: str = "off", eot_method: str = "spencer",
                     gender_direction_basis: str = "branch", soul_star_method: str = "auto",
                     sihua_overrides=None, natal_convention: str = "auto") -> Chart:
    """直接以农历出生年月日时排盘（支持真闰月与早晚子校验）。"""
    bd = BirthData.from_lunar(
        lunar_year, lunar_month, lunar_day, hour, minute, gender,
        is_leap_month=is_leap_month, late_zi=late_zi, longitude=longitude,
        true_solar=true_solar, day_boundary=day_boundary, year_divide=year_divide,
        fix_leap=fix_leap, leap_month_mode=leap_month_mode,
        timezone_name=timezone_name, dst_policy=dst_policy, eot_method=eot_method,
    )
    return build_chart(bd, school=school, gender_direction_basis=gender_direction_basis,
                       soul_star_method=soul_star_method, sihua_overrides=sihua_overrides,
                       natal_convention=natal_convention)


def chart_from_palace_grid(
    palace_grid: dict[str, dict],
    *,
    birth_year_stem: str,
    birth_year_branch: str = "子",
    gender: str = "男",
    school: str = "tongxing",
    fixture_id: str = "",
) -> Chart:
    """由公开教学图例（已知生年天干与十二宫天干地支坐星，未给完整公历年月日）构造规范命盘对象。

    用于精确复验梁派教材《逻辑心法——忌的串连》及《运动、棋逢敌手》等无公历生日的原书文字盘，
    绝不伪造缺失的出生年月日，在 ``meta["is_partial_grid_fixture"] = True`` 中显式披露。
    """
    from .palace_graph import canonical_palace_name

    sihua_tbl = C.sihua_table(school)
    lu, quan, ke, ji = sihua_tbl[birth_year_stem]
    sihua = {"禄": lu, "权": quan, "科": ke, "忌": ji}
    mutagen_of = {star: h for h, star in sihua.items()}

    palaces: dict[str, Palace] = {}
    soul_branch = ""
    for raw_name, spec in palace_grid.items():
        pname = canonical_palace_name(raw_name.replace("宮", "宫").replace("財", "财").replace("遷", "迁").replace("事業", "官禄").replace("事业", "官禄").replace("交友", "仆役"))
        sb = spec["stem_branch"]
        stem, branch = sb[0], sb[1]
        pal = Palace(branch=branch, stem=stem, name=pname)
        palaces[branch] = pal
        for st_raw in spec.get("stars", ()):
            st_simp = (
                st_raw.replace("殺", "杀").replace("貞", "贞").replace("門", "门")
                .replace("貪", "贪").replace("陰", "阴").replace("機", "机")
                .replace("陽", "阳").replace("軍", "军").replace("輔", "辅")
                .replace("鉞", "钺").replace("祿", "禄").replace("馬", "马")
                .replace("鈴", "铃")
            )
            kind = "major" if st_simp in C.MAJOR_STARS else "minor"
            _place(palaces, branch, st_simp, kind, _brightness(st_simp, branch, school), mutagen_of.get(st_simp, ""))
        if pname == "命宫":
            soul_branch = branch

    if len(palaces) != 12 or not soul_branch:
        raise ValueError(f"文字盘必须完整提供十二宫及命宫，当前宫数={len(palaces)}")

    nayin = C.NAYIN_ELEMENT[palaces[soul_branch].stem + soul_branch]
    ju = C.JU_NUMBER[nayin]
    # 合成占位 BirthData（显式标注为 partial_grid_fixture，不作真实生日解释）
    dummy_bd = BirthData(input_solar=datetime(2000, 1, 1, 12, 0), gender=gender)
    dummy_bd.year_stem = birth_year_stem
    dummy_bd.year_branch = birth_year_branch
    dummy_bd.lunar_text = f"教学文字盘夹具（{birth_year_stem}年生，无具体公历生日）"

    laiyin = [b for b, p in palaces.items() if p.stem == birth_year_stem and b not in ("子", "丑")]
    return Chart(
        birth=dummy_bd,
        school=school,
        palaces=palaces,
        soul=soul_branch,
        body=soul_branch,
        ju=ju,
        ju_name=C.JU_NAME[ju],
        soul_star=C.SOUL_STAR[soul_branch],
        body_star=C.BODY_STAR[birth_year_branch],
        year_ganzhi=birth_year_stem + birth_year_branch,
        sihua=sihua,
        doujun_birth="寅",
        direction="顺",
        laiyin=laiyin,
        meta={
            "is_partial_grid_fixture": True,
            "fixture_id": fixture_id,
            "natal_convention": "auto",
            "sihua_table": "base" if school == "tongxing" else f"override:{school}",
        },
    )


def rebase_chart(chart: Chart, new_soul: str) -> Chart:
    """以任一宫为命宫"从头安星"（王亭之天地人盘：身宫/福德宫为命宫重排）。

    五行局按新命宫干支纳音重算 → 紫微重定位 → 主星重安；宫干支不变。
    """
    from .runtime_coverage import track
    nayin = C.NAYIN_ELEMENT[chart.stem_of(new_soul) + new_soul]
    track("T097", fired=True, scope="重排查询", query_only=True)
    ju = C.JU_NUMBER[nayin]
    zw = _ziwei_branch(chart.birth.lunar_day, ju)
    # 第五轮缺陷 6 修复：此前新建**空** Palace 再"过滤 major"，等于把原盘全部
    # 辅星与杂曜一并丢弃。现在：继承原盘全部非主星星曜（辅星/年曜/月曜），
    # 主星随后按新五行局重新安放。
    palaces = {}
    for b, src in chart.palaces.items():
        pal = Palace(branch=b, stem=chart.stem_of(b), name=src.name,
                     is_body=(b == chart.body), decadal=src.decadal, ages=list(src.ages))
        pal.stars = [Star(st.name, st.kind, st.branch, st.brightness, st.mutagen)
                     for st in src.stars if st.kind != "major"]
        palaces[b] = pal
    mutagen_of = {star: h for h, star in chart.birth_transformations()}
    for star, off in C.ZIWEI_OFFSETS.items():
        b = C.shift(zw, -off)
        _place(palaces, b, star, "major", _brightness(star, b, chart.placement_school), mutagen_of.get(star, ""))
    tf = C.BRANCHES[(4 - C.branch_idx(zw)) % 12]
    for star, off in C.TIANFU_OFFSETS.items():
        b = C.shift(tf, off)
        _place(palaces, b, star, "major", _brightness(star, b, chart.placement_school), mutagen_of.get(star, ""))
    # 宫职重命名（原本命宫职存入 extra.natal_name，便于回归太极回查）
    for i in range(12):
        pal = palaces[C.shift(new_soul, -i)]
        pal.extra_natal_name = pal.name
        pal.name = C.PALACE_NAMES[i]
    out = Chart(birth=chart.birth, school=chart.school, palaces=palaces, soul=new_soul,
                body=chart.body, ju=ju, ju_name=C.JU_NAME[ju],
                soul_star=C.SOUL_STAR[new_soul], body_star=chart.body_star,
                year_ganzhi=chart.year_ganzhi, sihua=chart.sihua, doujun_birth=chart.doujun_birth,
                direction=chart.direction, laiyin=chart.laiyin,
                meta={**chart.meta, "rebase": {"from": chart.soul, "to": new_soul, "ju": C.JU_NAME[ju],
                                 "ziwei": zw, "note": "以新命宫从头安星（王亭之天地人盘）"}})
    return out
