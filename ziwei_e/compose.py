"""Declarative composition over typed premises produced by the atomic rules."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EvidenceKey:
    layer: str
    hua: str
    star: str
    target: str
    source: str = ""
    role: str = ""

    @classmethod
    def from_step(cls, step, layer=None):
        return cls(layer or step["layer"], step["hua"], step["star"], step["to"],
                   step.get("from", ""), step.get("dec_job", ""))

    def to_list(self):
        return [self.layer, self.hua, self.star, self.target, self.source, self.role]

    def label(self):
        origin = f"{self.source}→" if self.source else ""
        return f"{self.layer}{self.hua}{self.star} {origin}{self.target}"


@dataclass(frozen=True, slots=True)
class CompositeSpec:
    id: str
    name: str
    school: str
    required: tuple[str, ...]
    conclusion: str
    source: str


@dataclass(slots=True)
class Composite:
    spec: CompositeSpec
    keys: list[EvidenceKey]
    limits: list[str]

    @property
    def id(self):
        return self.spec.id

    @property
    def name(self):
        return self.spec.name

    @property
    def members(self):
        return self.spec.required

    @property
    def shared(self):
        return [key.label() for key in self.keys]

    @property
    def chain(self):
        return [*self.members, *self.shared]

    @property
    def source(self):
        return self.spec.source

    def to_dict(self):
        return {"id": self.id, "name": self.name, "school": self.spec.school,
                "members": list(self.members),
                "required_members": [m for m in self.members if m.startswith("D")],
                "optional_members": [], "shared_evidence": self.shared,
                "shared_keys": [k.to_list() for k in self.keys],
                "chain": self.chain, "conclusion": self.spec.conclusion,
                "limits": self.limits, "source": self.source,
                "recursive_from": [m for m in self.members if m.startswith("C")]}


ACTIVATION = {"C01": ("流日", "流时"), "C02": ("流月", "流日", "流时"),
              "C03": ("流年",), "C04": ("流月",), "C05": ("流年",),
              "C06": (), "C07": ("生年", "大限", "流年", "流月", "流日", "流时"),
              "C08": ("流日",), "C09": ("流日",)}
DOCUMENTED_BRIDGES = {"C05"}

SPECS = (
    CompositeSpec("C01", "同位双忌", "xu", ("D02",),
                  "同一星分别承接流层忌与宫干忌", "04 §1 同位忌"),
    CompositeSpec("C02", "同星禄忌交会", "xu", ("D15",),
                  "独立宫干的禄忌同星同宫，月日时化象触及", "07 §8；D15"),
    CompositeSpec("C03", "反弓时位", "xu", ("D11", "D06"),
                  "同一大限宫干飞忌既冲本命同名宫，又落对应流年宫职", "理则四；09 §5"),
    CompositeSpec("C04", "应期收窄链", "xu", ("D06",),
                  "同一飞化落点在流年与流月保持相应宫职", "09 §5 第 5 条"),
    CompositeSpec("C05", "回归太极", "liang", ("D06",),
                  "借用大限宫职发化，落宫返回本命宫职解释", "梁若瑜 hot_161865"),
    CompositeSpec("C06", "冲忌与生年禄科", "qipu", ("D05",),
                  "以生年禄科落宫为象征性并见条件", "06 棋谱救应条；结构部分"),
    CompositeSpec("C07", "三层同星引动", "liang", ("D03",),
                  "同星、同化、同一实体落宫有三层以上证据", "01 §4 三层同星共振"),
    CompositeSpec("C08", "背景忌与流日同宫", "xu", ("D02", "D04"),
                  "长期背景忌和当日忌共用同一实体落宫", "04 §1 背景与当日引动"),
    CompositeSpec("C09", "应期三段俱备", "xu", ("D06", "C04"),
                  "同一条飞化的流年、流月及流日宫职相符", "09 §5 第 5 条"),
)


def evaluate(chart, static, ev, layers) -> list[Composite]:
    from .runtime_coverage import tracker

    receipt = tracker()

    rules = {rule.id: rule for rule in ev["rules"]}
    composed = {}
    proof = {key: rule.proof for key, rule in rules.items()}
    signals = ev["signals"]

    def conditions(rule_id):
        if rule_id == "C01":
            for step in proof["D02"]:
                if step["kind"] == "真同位忌":
                    yield EvidenceKey.from_step(step)
                    yield EvidenceKey("宫干", "忌", step["star"], step["to"], step["to"])
        elif rule_id == "C02":
            for step in proof["D15"]:
                yield EvidenceKey(step["layer"], step["hua"], step["activation_star"], step["to"])
                yield EvidenceKey("宫干", "禄", step["star"], step["to"], step["lu_from"])
                yield EvidenceKey("宫干", "忌", step["star"], step["to"], step["ji_from"])
        elif rule_id == "C03":
            keys = {(step.get("source"), step.get("to"), step.get("star"), step.get("job"))
                    for step in proof["D11"]}
            for step in proof["D06"]:
                if (step["from"], step["to"], step["star"], step["dec_job"]) in keys:
                    yield EvidenceKey.from_step(step)
        elif rule_id in ("C04", "C09"):
            required = "流月" if rule_id == "C04" else "流日"
            for step in proof["D06"]:
                if required in step["stages"]:
                    key = EvidenceKey.from_step(step)
                    if rule_id == "C04" or key in composed["C04"].keys:
                        yield key
        elif rule_id == "C05":
            for step in proof["D06"]:
                for hop in static.fg.flights(step["from"], "忌"):
                    if hop.target == step["to"] and hop.star == step["star"]:
                        yield EvidenceKey("大限", "忌", hop.star, hop.target, hop.source,
                                          static.name_of[hop.target])
        elif rule_id == "C07":
            for step in proof["D03"]:
                if len(step["layers"]) >= 3:
                    yield from (EvidenceKey.from_step(step, layer) for layer in step["layers"])
        elif rule_id == "C08":
            anchor = {(p["star"], p["to"]) for p in proof["D04"]
                      if p["layer"] == "流日"}
            for step in proof["D02"]:
                if step["layer"] != "流日" or (step["star"], step["to"]) not in anchor:
                    continue
                background = [s for s in signals if s.layer in ("大限", "流年")
                              and s.hua == "忌" and s.target == step["to"]]
                if background:
                    yield EvidenceKey.from_step(step)
                    yield from (EvidenceKey(s.layer, s.hua, s.star, s.target) for s in background)

    for spec in SPECS:
        in_family = static.cfg.permits(spec.school) and bool(ACTIVATION[spec.id])
        if spec.id in DOCUMENTED_BRIDGES:
            in_family = in_family and static.cfg.rule_family == "compiled"
        applicable = in_family and all(key in rules or key in composed for key in spec.required)
        keys = list(dict.fromkeys(conditions(spec.id))) if applicable else []
        if receipt is not None:
            receipt.record(spec.id, fired=bool(keys) if applicable else None,
                           not_applicable=not applicable, proof=bool(keys), scope="组合")
        if not keys:
            continue
        limits = ["以梁氏回归太极标注徐氏飞化位的本命宫职"] if spec.id == "C05" else []
        composed[spec.id] = Composite(spec, keys, limits)
        if receipt is not None:
            for member in spec.required:
                receipt.record(member, composite=True)
    if receipt is not None:
        receipt.record("T099", fired=bool(composed), proof=bool(composed), scope="组合")
    return list(composed.values())


def narrative_ready(combos):
    return "；".join(f"{c.name}（{c.spec.conclusion}）" for c in combos)
