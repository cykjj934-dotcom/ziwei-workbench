"""工具能力注册中心（Capability Registry）。

对外暴露全部计算/检索工具的元数据：参数、返回字段、适用流派、时间精度、
是否需要已计算区间、实现状态与限制。大模型或上层编排器先查注册中心，
再决定调用哪个工具；未实现工具明确返回 stub，不伪造结果。
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    summary: str
    params: tuple[tuple[str, str], ...]
    returns: str
    schools: tuple[str, ...]
    precision: tuple[str, ...]
    needs_run: bool
    status: str                       # implemented / partial / stub
    limit: str = ""


def _t(name, summary, params, returns, schools, precision, needs_run, status, limit=""):
    return ToolSpec(name, summary, tuple(params), returns, tuple(schools),
                    tuple(precision), needs_run, status, limit)


TOOLS: tuple[ToolSpec, ...] = (
    _t("list_capabilities", "获取系统全部计算与检索能力清单",
       ((),), "工具元数据列表", ("shared",), ("natal",), False, "implemented"),
    _t("describe_tool", "查询指定工具的参数、限制与返回字段",
       (("tool", "工具名"),), "工具元数据", ("shared",), ("natal",), False, "implemented"),
    _t("list_topics", "查询全部可断事专题与二级事件",
       ((),), "专题树与事件类型", ("shared", "liang", "xu"), ("natal",), False, "implemented"),
    _t("describe_event", "获取事件正式定义、判定条件与规则引用",
       (("event_id", "事件编号"),), "事件本体条目", ("shared",), ("natal",), False, "implemented"),
    _t("get_chart", "读取指定层级命盘",
       (("run", "区间 id，可空"), ("layer", "natal/decadal/year/month/day/hour")), "盘体与星曜四化",
       ("shared",), ("natal", "decadal", "year", "month", "day", "hour"), False, "implemented"),
    _t("get_palace", "获取宫位及动态宫职",
       (("run", "区间 id"), ("palace", "宫职名"),), "宫位星曜、四化、语境角色",
       ("shared",), ("natal", "decadal", "year"), True, "implemented"),
    _t("get_transformations", "获取完整飞化关系（生年/飞宫/自化/追禄追忌）",
       (("run", "区间 id"), ("depth", "递归深度，可空")), "飞化边与证明图",
       ("liang", "xu", "shared"), ("natal", "decadal", "year"), True, "implemented"),
    _t("run_event_analysis", "高级入口：自动编排全部必要计算，输出统一协议结果",
       (("run", "区间 id"), ("topic", "专题 id"), ("event_type", "事件编号，可空"),
        ("date", "锚点日期，可空"), ("slot", "时辰，可空")), "统一断事结果协议对象",
       ("shared", "liang", "xu"), ("natal", "decadal", "year", "month", "day", "hour"),
       True, "partial", "事件识别细则部分缺依据，按协议返回 unknown/partial"),
    _t("search_events", "查询指定事项的候选时间窗口",
       (("run", "区间 id"), ("topic", "专题 id"), ("start", "起"), ("end", "止"),
        ("anchor", "锚点日期，可空")), "候选窗口列表",
       ("shared",), ("decadal", "year", "month", "day"), True, "implemented"),
    _t("trace_backward", "追溯前因与必要条件",
       (("run", "区间 id"), ("date", "锚点日期"), ("slot", "时辰")), "上游触发链与前置条件",
       ("shared", "liang", "xu"), ("year", "month", "day"), True, "implemented",
       "仅返回索引可溯的同边/继承/漏斗关联，不补自由因果。"),
    _t("trace_forward", "正向追踪状态发展、转折及终止",
       (("run", "区间 id"), ("date", "锚点日期"), ("topic", "专题 id")), "后续窗口与走向",
       ("shared",), ("year", "month", "day"), True, "implemented",
       "后续窗口为索引命中，不构成走向或终止断言。"),
    _t("resolve_timing", "细化时间范围（候选窗口筛选）",
       (("run", "区间 id"), ("topic", "专题 id"), ("start", "起"), ("end", "止")),
       "分层候选窗口与支持精度", ("shared",), ("year", "month", "day"), True, "implemented",
       "候选窗口为索引命中；事件本体未登记精度时返回 null。"),
    _t("analyze_profile", "人物及环境传统取象（非客观识别）",
       (("run", "区间 id"), ("palace", "宫职名")), "外貌/性格/背景符号列表",
       ("shared",), ("natal",), True, "partial",
       "仅取命/身宫主星的传统星性本义；外貌与未来人物身份不做客观识别，四化质变与落宫配宫细则待补"),
    _t("compare_periods", "比较两个或多个时间区间",
       (("run", "区间 id"), ("kind", "报告类型"), ("day", "基准日"), ("day2", "对照日，可空")),
       "区间对照报告", ("shared",), ("decadal", "year", "month"), True, "implemented",
       "仅比较已缓存区间内的结构命中与依赖，不输出吉凶评分。"),
    _t("get_evidence", "获取某结论的完整规则证明",
       (("run", "区间 id"), ("topic", "专题 id"), ("date", "日期，可空")), "证据节点与超边",
       ("shared", "liang", "xu"), ("natal", "year", "month", "day"), True, "implemented"),
    _t("get_counterevidence", "获取反向证据与未满足条件",
       (("run", "区间 id"), ("topic", "专题 id"), ("date", "日期，可空")), "反证与 why_not",
       ("shared", "liang", "xu"), ("natal", "year", "month", "day"), True, "implemented"),
    _t("search_cases", "查找相似历史命例",
       (("topic", "专题 id"), ("event_id", "事件编号，可空")), "本地案例条目编号与摘要",
       ("shared",), ("natal",), False, "partial", "案例库条目有限，仅返回已收录案例"),
    _t("search_doctrine", "检索传统技法及原典",
       (("query", "关键词/规则编号"),), "规则表条目与来源编号",
       ("shared", "liang", "xu", "qintu", "zhongzhou"), ("natal",), False, "partial"),
    _t("get_rule_coverage", "查询规则实际实现程度",
       ((),), "技法覆盖与状态统计", ("shared",), ("natal",), False, "implemented"),
    _t("render_chart", "绘制命盘（返回渲染所需数据）",
       (("run", "区间 id"),), "盘体数据", ("shared",), ("natal",), True, "implemented"),
    _t("render_graph", "绘制递归飞化证明图",
       (("run", "区间 id"), ("topic", "专题 id")), "图节点与边", ("liang", "xu"),
       ("natal", "year"), True, "implemented"),
    _t("render_timeline", "绘制完整事件时间轴",
       (("run", "区间 id"), ("topic", "专题 id")), "时间轴节点", ("shared",),
       ("decadal", "year", "month", "day"), True, "implemented"),
    _t("export_report", "输出本地分析报告（无需大模型）",
       (("result", "协议结果对象"),), "结构化报告文本", ("shared",), ("natal",), False, "implemented"),
    _t("verify_result", "校验报告与原始计算的一致性",
       (("result", "协议结果对象"),), "违规项列表（空为通过）", ("shared",), ("natal",), False, "implemented"),
)

TOOL_BY_NAME = {t.name: t for t in TOOLS}


def list_capabilities() -> list[dict]:
    return [_spec_dict(t) for t in TOOLS]


def describe_tool(name: str) -> dict:
    if name not in TOOL_BY_NAME:
        raise ValueError(f"未知工具：{name!r}；可选 {sorted(TOOL_BY_NAME)}")
    return _spec_dict(TOOL_BY_NAME[name])


def _spec_dict(t: ToolSpec) -> dict:
    return {
        "name": t.name, "summary": t.summary, "params": [
            {"name": p[0], "description": p[1]} for p in t.params
            if isinstance(p, tuple) and len(p) == 2],
        "returns": t.returns, "schools": list(t.schools),
        "precision": list(t.precision), "needs_run": t.needs_run,
        "status": t.status, "limit": t.limit,
    }
