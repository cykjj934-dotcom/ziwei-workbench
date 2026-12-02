# 庙旺表逐字段核对（一手原文）

- 底本：维基文库《紫微斗數全書》卷二「廟旺表」（实取原文表格）
- 转录：`ziwei_e/brightness_quanshu.py`，12 宫 × 7 栏，共 240 个（星,宫,亮度）字段
- 对照：坊本/iztro `constants.BRIGHTNESS`（MIT 工程实现）
- 比对函数：`brightness_quanshu.brightness_diff()`
- **比对结果（维基文库底本 vs iztro `constants.BRIGHTNESS`）：0 处差异**（两表在 240 个字段上完全一致）
- **与第三方 `horosa`（`ziweistarlight_quanshu_full.json`）对照披露**：`horosa` 所录全书表在酉宫【太阳、太阴、七杀】共 3 格与维基文库《紫微斗数全书》卷二原表不同；本引擎严格采信维基文库卷二原表（与 `iztro` 一致）。
- 差异说明：全书另有「祿權科忌圖」与部分星性篇说法与表不同，按原书校勘说明以卷二庙旺表为准；本引擎不把该图混入四化强度计算。
