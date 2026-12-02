"""外围大模型层的模式与开关（本地确定性内核之外的可关闭层）。

三种模式（对应用户架构规范）：
- ``algorithm_only``：纯算法。禁止任何外部大模型调用；报告完全由本地模板生成。
- ``algorithm_controlled``：算法出结构化结论，外部 AI 只允许在已挂证据的结果上做
  语言润色，不得新增事实、规则、人物细节或把候选窗口改写成必然事件。
- ``hybrid``：混合模式（预留）。当前版本不开放外部推理接入，请求该模式会回落并标注。

纪律：
- 本构建所有实质判断均来自本地内核；``llm_used_for_reasoning`` 恒为 False，
  除非未来真正接入受控润色通道并在此显式登记。
- 模式选择与 provider 只做配置记录，不触发任何联网请求。
"""
from __future__ import annotations

from dataclasses import dataclass

MODES = ("algorithm_only", "algorithm_controlled", "hybrid")

MODE_LABELS = {
    "algorithm_only": "纯算法（禁用外部大模型）",
    "algorithm_controlled": "算法结论 + 受控外部润色",
    "hybrid": "混合（预留，当前回落纯算法）",
}


@dataclass(frozen=True, slots=True)
class LLMPolicy:
    mode: str
    allow_external_calls: bool
    polish_only: bool
    allow_new_facts: bool
    provider: str | None
    note: str

    def describe(self) -> dict:
        return {
            "mode": self.mode,
            "label": MODE_LABELS[self.mode],
            "allow_external_calls": self.allow_external_calls,
            "polish_only": self.polish_only,
            "allow_new_facts": self.allow_new_facts,
            "provider": self.provider,
            "note": self.note,
        }


def from_settings(settings: dict | None) -> LLMPolicy:
    """从请求/配置字典构造策略；缺省纯算法。

    可识别字段：``llm_mode``、``llm_provider``；其余字段由模式派生，不接受外部放开。
    """
    settings = settings or {}
    mode = settings.get("llm_mode", "algorithm_only")
    if mode not in MODES:
        raise ValueError(f"未知 LLM 模式：{mode!r}；可选 {MODES}")
    provider = settings.get("llm_provider")

    if mode == "algorithm_only":
        return LLMPolicy(mode, False, False, False, None,
                          "禁止外部调用；本地模板生成报告。")
    if mode == "algorithm_controlled":
        return LLMPolicy(mode, True, True, False, provider,
                         "外部 AI 仅可润色已挂证据的结构化结果，不得新增事实或规则。")
    # hybrid 预留：当前回落纯算法，记录原请求模式
    return LLMPolicy("algorithm_only", False, False, False, provider,
                     "混合模式尚未开放，已回落纯算法；原请求模式 hybrid。")


def default_policy() -> LLMPolicy:
    return from_settings(None)
