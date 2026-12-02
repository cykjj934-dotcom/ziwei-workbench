# 规则与运行覆盖

样本为合成命盘的一套 80 年逐日推演、五套四化表的 540 个时辰及存盘查询。
声明状态来自注册表。运行次数只反映本次样本经过的埋点。D/C 规则分开记录条件、证据、组合引用与叙述。
旧套件的私有盘输入换为合成样本，保留测试标识。21 项专项运行回执见 coverage.json 及 LEGACY_COVERAGE.md。

注册 114 项，声明完整 105 项，主运行样本覆盖 101 个注册埋点，另逐项核对 21 个历史零调用条目。

| ID | 技法 | 状态 | 来源 | 调用 | 判定 | 不适用 | 成立 | 证据 | 组合引用 | 跨期 | 叙述 | 测试 |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| T001 | 命宫/身宫定位 | implemented | 安身命诀（iztro 源码核对） | 10 | 10 | 0 | 10 | 0 | 0 | 0 | 0 | test_chart_golden.py::test_soul_body_ju |
| T002 | 宫干五虎遁 | implemented | 五虎遁诀 | 10 | 10 | 0 | 10 | 0 | 0 | 0 | 0 | test_chart_golden.py::test_palace_stems |
| T003 | 五行局（纳音） | implemented | 六十甲子纳音 | 10 | 10 | 0 | 10 | 0 | 0 | 0 | 0 | test_chart_golden.py::test_soul_body_ju |
| T004 | 紫微/天府定位（求商借数） | implemented | 紫微安星诀 | 10 | 10 | 0 | 10 | 0 | 0 | 0 | 0 | test_layers.py::test_layer_mapping |
| T005 | 十四主星安星 | implemented | 紫微星系/天府星系诀 | 10 | 10 | 0 | 10 | 0 | 0 | 0 | 0 | test_chart_golden.py::test_major_stars |
| T006 | 十四辅星安星（辅弼昌曲魁钺禄马羊陀火铃空劫） | implemented | 诸辅星诀 | 10 | 10 | 0 | 10 | 0 | 0 | 0 | 0 | test_chart_golden.py::test_major_stars |
| T007 | 年曜/月曜（鸾喜刑姚华盖咸池孤寡哭虚破碎蜚廉龙池凤阁官福厨德空旬截） | implemented | 年曜诸诀 | 10 | 10 | 0 | 10 | 0 | 0 | 0 | 0 | test_chart_golden.py::test_major_stars |
| T008 | 庙旺利陷亮度表 | implemented | iztro stars.ts（MIT） | 10 | 10 | 0 | 10 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T009 | 生年四化（四流派可配置） | implemented | horosa ziweiSchools.js 表值 + 传统口诀 | 10 | 10 | 0 | 10 | 0 | 0 | 0 | 0 | test_chart_golden.py::test_sihua |
| T010 | 大限（阳男阴女顺/阴男阳女逆） | implemented | 大限诀；阴阳基准可配置(年支/年干) | 10 | 10 | 0 | 10 | 0 | 0 | 0 | 0 | test_layers.py::test_age_and_decadal |
| T011 | 小限（寅午戌起辰/申子辰起戌/巳酉丑起未/亥卯未起丑） | implemented | 小限诀 | 10 | 10 | 0 | 10 | 0 | 0 | 0 | 0 | test_layers.py::test_minor_limit_mutagen |
| T012 | 斗君（流月定位） | implemented | 斗君诀；逐年顺推校验 | 29401 | 29401 | 0 | 29401 | 0 | 0 | 0 | 0 | test_layers.py::test_doujun_progression |
| T013 | 流年/流月/流日/流时四化 | implemented | 四化层叠 | 29401 | 29401 | 0 | 29401 | 0 | 0 | 0 | 0 | test_layers.py::test_layer_stars_present |
| T014 | 流日两派定位（日支法/传统法） | implemented | 05 §3 | 29401 | 29401 | 0 | 29401 | 0 | 0 | 0 | 0 | test_layers.py::test_hour_gan_wushudun |
| T015 | 流曜（流禄羊陀马魁钺昌曲鸾喜） | implemented | 流曜表 | 124 | 124 | 0 | 124 | 0 | 0 | 0 | 0 | test_layers.py::test_relations |
| T016 | 岁前十二神/将前十二神 | implemented | 岁前/将前起法 | 124 | 124 | 0 | 124 | 0 | 0 | 0 | 0 | test_layers.py::test_relations |
| T017 | 十二宫四十八条宫干飞化 | implemented | 飞宫四化 | 549 | 549 | 0 | 549 | 549 | 0 | 0 | 0 | test_chart_golden.py::test_48_flights |
| T018 | 生年四化入宫（体） | implemented | 生年四化为体 | 23 | 23 | 0 | 23 | 0 | 0 | 0 | 0 | test_chart_golden.py::test_sihua |
| T019 | 自化（宫干化回本宫） | implemented | 北派自化 | 8772 | 8772 | 0 | 8772 | 8772 | 0 | 0 | 0 | test_feixing.py::test_ji_zhuan_ji_self_stop |
| T020 | 视同自化（化入对宫） | implemented | 许铨仁视同自化 | 3072 | 3072 | 0 | 3072 | 3072 | 0 | 0 | 0 | test_reference_rules.py::test_reference_vis_self_hua_not_self |
| T021 | 向心/离心自化判定 | implemented | 北派向心离心 | 264 | 264 | 0 | 264 | 264 | 0 | 0 | 0 | test_feixing.py::test_ji_zhuan_ji_self_stop |
| T022 | 禄转忌（果） | implemented | 转忌不多算一忌 | 47 | 47 | 0 | 47 | 47 | 0 | 0 | 0 | test_feixing.py::test_zhuan_ji_terminates |
| T023 | 忌转忌（含二度/三度） | implemented | 连环追忌 | 47 | 47 | 0 | 47 | 47 | 0 | 0 | 0 | test_feixing.py::test_no_infinite_loop |
| T024 | 追禄（同星曜严格口径） | implemented | 追禄须同星曜 | 47 | 47 | 0 | 47 | 47 | 0 | 0 | 0 | test_feixing.py::test_zhui_lu_same_star_rule |
| T025 | 转化链终止（自化/闭环/星不在盘/深度） | implemented | 引擎不变量 | 1219 | 1219 | 0 | 1219 | 1219 | 0 | 0 | 0 | test_fastscan.py::test_property_flights |
| T026 | 禄忌交会（同星同宫） | implemented | 禄随忌走 | 22 | 22 | 0 | 22 | 22 | 0 | 0 | 0 | test_feixing.py::test_lu_ji_jiaohui_structure |
| T027 | 同宫双象结构检测 | implemented | 双象六组（结构层） | 22 | 22 | 0 | 22 | 22 | 0 | 0 | 0 | test_xiang.py::test_dual_pairs |
| T028 | 双象六组语义归类 | implemented | 双象六组语义表（族属/财官/婚恋）+6 成立场景 | 78 | 78 | 0 | 78 | 78 | 0 | 0 | 0 | test_xiang.py::test_dual_table_completeness |
| T029 | 理则一（互为阴阳 A+B=象） | implemented | A+B=象 结构式计算（48 条全量） | 22 | 22 | 0 | 22 | 22 | 0 | 0 | 0 | test_xiang.py::test_principle_one |
| T030 | 理则二（各为阴阳：忌入B冲C） | implemented | 冲照自动推导 | 78 | 78 | 0 | 78 | 78 | 0 | 0 | 0 | test_feixing.py::test_principles |
| T031 | 理则三（十一宫忌冲本命命宫） | implemented | 一忌走天涯 | 78 | 78 | 0 | 62 | 62 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T032 | 理则四（大限同名宫冲本命同名宫） | implemented | 用冲体 | 25 | 25 | 0 | 25 | 25 | 0 | 0 | 0 | test_feixing.py::test_principles |
| T033 | 理则五（元太极不可冲） | implemented | 元太极对宫结构；日、月、年层作独立核对 | 30684 | 30684 | 0 | 360 | 360 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T034 | 理则六（宫职由小归大） | implemented | 宫职由小归大：按层时间跨度解析主名 | 30685 | 30685 | 0 | 30685 | 30685 | 0 | 0 | 0 | test_xiang.py::test_principle_six |
| T035 | 理则七（交易象逢伏象） | implemented | 象象碰撞 | 30684 | 30684 | 0 | 30684 | 30684 | 0 | 0 | 0 | test_workbench_regression.py::test_coverage_does_not_borrow_counts |
| T036 | 理则八（交易象逢自化象） | implemented | 自化碰撞 | 30684 | 30684 | 0 | 30684 | 30684 | 0 | 0 | 0 | test_workbench_regression.py::test_coverage_does_not_borrow_counts |
| T037 | 忌星棋谱·流出忌 | implemented | 06 §1 | 78 | 78 | 0 | 3 | 0 | 0 | 0 | 0 | test_feixing.py::test_patterns_hit_shape |
| T038 | 忌星棋谱·流水忌 | implemented | 06 §2 | 78 | 78 | 0 | 78 | 0 | 0 | 0 | 0 | test_feixing.py::test_patterns_hit_shape |
| T039 | 忌星棋谱·循环忌 | implemented | 06 §3 | 78 | 78 | 0 | 0 | 0 | 0 | 0 | 0 | test_feixing.py::test_cycles_exclude_self |
| T040 | 忌星棋谱·反弓忌 | implemented | 06 §4（需大限） | 78 | 56 | 22 | 3 | 0 | 0 | 0 | 0 | test_feixing.py::test_patterns_hit_shape |
| T041 | 忌星棋谱·是非忌 | implemented | 06 §5 | 78 | 78 | 0 | 62 | 0 | 0 | 0 | 0 | test_feixing.py::test_patterns_hit_shape |
| T042 | 忌星棋谱·纠缠忌 | implemented | 06 §6 | 78 | 78 | 0 | 78 | 0 | 0 | 0 | 0 | test_feixing.py::test_patterns_hit_shape |
| T043 | 忌星棋谱·逆水忌 | implemented | 06 §7 | 78 | 78 | 0 | 0 | 0 | 0 | 0 | 0 | test_feixing.py::test_patterns_hit_shape |
| T044 | 忌星棋谱·水泄忌 | implemented | 06 §8 | 78 | 78 | 0 | 0 | 0 | 0 | 0 | 0 | test_feixing.py::test_patterns_hit_shape |
| T045 | 忌星棋谱·拆马忌 | implemented | 06 §9 | 78 | 78 | 0 | 3 | 0 | 0 | 0 | 0 | test_feixing.py::test_patterns_hit_shape |
| T046 | 忌星棋谱·入库忌/泄库忌 | implemented | 06 §10 | 156 | 156 | 0 | 62 | 0 | 0 | 0 | 0 | test_feixing.py::test_patterns_hit_shape |
| T047 | 忌星棋谱·绝命忌 | partial | 棋谱二手资料 §11，可计算子集。完整校勘和救应强弱待原典。 | 78 | 56 | 22 | 0 | 0 | 0 | 0 | 0 | test_research3.py::test_jueming_has_rescue_field |
| T048 | 忌星棋谱·一气生死诀 | partial | 棋谱二手资料 §12，可计算子集。完整校勘待原典。 | 78 | 56 | 22 | 55 | 0 | 0 | 0 | 0 | test_feixing.py::test_patterns_hit_shape |
| T049 | 来因宫判定（宫干=生年干且不取子丑） | implemented | horosa isLaiyinPalace 源码级核对 | 10 | 10 | 0 | 10 | 0 | 0 | 0 | 0 | test_feixing.py::test_principles |
| T050 | 宫位重叠读法（大限/流年叠本命） | implemented | 大限/流年/流月/流日命宫=太极点，输出本命宫职×层宫职重叠 | 56 | 56 | 0 | 56 | 56 | 0 | 0 | 0 | test_xiang.py::test_taiji |
| T051 | 六内六外分类 | implemented | 六内六外分类供是非忌的六亲宫前提使用 | 167 | 167 | 0 | 0 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T052 | 法象归宗 | implemented | 自化/视同自化归还同类生年四化宫 | 78 | 78 | 0 | 78 | 78 | 0 | 0 | 0 | test_xiang.py::test_faxiang |
| T053 | 立太极/太极转换/回归太极 | implemented | 回归太极=用归于体（梁若瑜 hot_161865 原文）；立太极/六亲转换/重排三式齐备 | 855 | 855 | 0 | 855 | 855 | 0 | 0 | 0 | test_research3.py::test_huigui_taiji_uses_natal_name |
| T054 | 三象缘起 | implemented | 三象结构检测+选象规则（09 §4：须含忌、分禄忌/权科两组） | 78 | 78 | 0 | 78 | 78 | 0 | 0 | 0 | test_research3.py::test_helo_and_triple_selection |
| T055 | 象数平衡/组合 | partial | 同星禄忌交会由 T026 和 D15 独立记录，象数平衡缺计算定义。 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | test_feixing.py::test_lu_ji_jiaohui_structure |
| T056 | 十二宫六七二象（梁派取象） | documented | 语义词库已入；完整六七二象判读需人工 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | test_xiang.py::test_dual_table_completeness |
| T057 | 人/事/物三解 | documented | 知识库层：仅提供人/事/物抽象候选槽位；逐条落宫与转化条件未取得，不作自动判定。 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | test_workbench_07.py::test_three_axis_candidates_are_abstract |
| T058 | 天/地/人三盘对应 | implemented | 天地人三盘：梁氏(本命/大限/流年)、蔡氏(四正/四库/四马)、王亭之(身宫/福德重排)三传承并列 | 30707 | 30707 | 0 | 30707 | 30707 | 0 | 0 | 0 | test_research3.py::test_sanpan_three_traditions |
| T059 | 河图洛书理数在飞星的应用 | partial | 河图宫位等号五组已算法化（一六共宗…五十同途，并入双象输出）；理数运算缺原文 | 803 | 803 | 0 | 803 | 803 | 0 | 0 | 0 | test_advanced_pass.py::test_source_pairings_require_liang_setting |
| T060 | 十字真诀 | partial | 许铨仁高级班公开笔记及索引有术语与示例。完整规则、例外与停止条件待原章校勘。 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | test_advanced_pass.py::test_both_recognition_conditions |
| T061 | 飞星秘仪（高阶功法） | blocked | 《华山钦天四化飞星秘仪》正文未取得 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| T062 | 道藏飞秘的逻辑与功法 | partial | 《斗数一得》4 与独门心法第 5–6 节支持逐次检查独立会合前提；整部功法待证 | 30686 | 30686 | 0 | 3091 | 3091 | 0 | 0 | 0 | test_workbench_06.py::test_transfer_premises |
| T063 | 连续时间逐日推演 | implemented | 本引擎核心功能 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T064 | 时序差分（缘起、转折、归结） | implemented | 本引擎核心功能 | 30685 | 30685 | 0 | 30685 | 30685 | 0 | 0 | 0 | test_workbench_regression.py::test_temporal_turn_keeps_prior_state |
| T065 | 象义模板生成（无大模型） | implemented | 本引擎核心功能 | 30685 | 30685 | 0 | 30685 | 30685 | 0 | 0 | 0 | test_chart_golden.py::test_brightness |
| T066 | 流派冲突登记（四化三变体） | implemented | 流派差异不暗混 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T067 | 中州派命主/身主异说 | implemented | 中州派命主按生年年支查表（两独立源一致）；天伤天使阴男阳女互换 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T068 | 闰月修正（前后半月） | implemented | 通行两派，本引擎取精细派 | 5 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T069 | 真太阳时校正 | implemented | 经度时差+均时差 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T070 | 子时换日（23点/0点可配） | implemented | 通行两派 | 5 | 5 | 0 | 5 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T071 | 本地 JSON API（chart/fly/patterns/scan/graph） | implemented | stdlib http.server | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T072 | 飞化有向图导出（可视化数据接口） | implemented | 48 边+节点+自化标记 | 1 | 1 | 0 | 1 | 1 | 0 | 0 | 0 | test_api.py::test_fly_and_graph |
| T073 | 杂曜补遗（天伤/天使/年解/天巫） | implemented | 宫职定位+年支/生月诀 | 10 | 10 | 0 | 10 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T074 | 大限流曜（禄羊陀马魁钺昌曲+博士十二神） | implemented | 博士十二神起法 | 56 | 56 | 0 | 56 | 0 | 0 | 0 | 0 | test_layers.py::test_layer_stars_present |
| T075 | 小限×大限互涉 | implemented | 小限宫/大限宫职/关系 | 29401 | 29401 | 0 | 29401 | 0 | 0 | 0 | 0 | test_layers.py::test_minor_limit_mutagen |
| T076 | 统一规则执行引擎（条件/破格/证明路径/测试映射） | implemented | 任务书第六阶段 | 78 | 78 | 0 | 78 | 78 | 0 | 0 | 0 | test_xiang.py::test_rule_engine |
| T077 | 80年快速预计算（农历月表+日干支算术+O(1)日索引） | implemented | 实测 0.22s/80年 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T078 | 本地 Web 工作台（命盘/飞化/时间轴/证据/规则） | implemented | web/index.html 离线单页 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T079 | 388 盘差分测试（闰月/年界/早晚子时/十干十二时覆盖） | implemented | 与 iztro 逐字段 0 不一致 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T080 | 流月三种定位 | implemented | 流月三法：斗君/流年支正月/梁氏寅方定正月（hot_117577） | 29401 | 29401 | 0 | 29401 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T081 | 流月/流日/流时流曜 + 小限四化 | implemented | 各层干起禄羊陀马魁钺昌曲；小限宫干四化 | 806 | 806 | 0 | 806 | 0 | 0 | 0 | 0 | test_layers.py::test_layer_stars_present |
| T082/D01 | 每日规则 D01 引动生年四化 | implemented | daily.py D01；强度按 04 §1 分级，附证明路径 | 30685 | 30684 | 1 | 26613 | 26613 | 0 | 0 | 26613 | test_fullscan.py::test_rules_have_proof_and_conditions |
| T083/D02 | 每日规则 D02 同位忌 | implemented | daily.py D02；强度按 04 §1 分级，附证明路径 | 30685 | 30684 | 1 | 6225 | 6225 | 6207 | 0 | 6225 | test_reference_rules.py::test_reference_d02_same_position_ji |
| T084/D03 | 每日规则 D03 多层同星共振 | implemented | daily.py D03；强度按 04 §1 分级，附证明路径 | 30685 | 30685 | 0 | 20919 | 20919 | 2686 | 0 | 20919 | test_fullscan.py::test_rules_have_proof_and_conditions |
| T085/D04 | 每日规则 D04 忌入交会忌宫 | implemented | daily.py D04；强度按 04 §1 分级，附证明路径 | 30685 | 30684 | 1 | 11395 | 11395 | 0 | 0 | 11395 | test_fullscan.py::test_rules_have_proof_and_conditions |
| T086/D05 | 每日规则 D05 忌冲生年忌坐宫 | implemented | daily.py D05；强度按 04 §1 分级，附证明路径 | 30685 | 30684 | 1 | 8457 | 8457 | 0 | 0 | 8457 | test_reference_rules.py::test_reference_level_l4_chong_birth_ji |
| T087/D06 | 每日规则 D06 飞化位应期 | implemented | daily.py D06；强度按 04 §1 分级，附证明路径 | 30685 | 28984 | 1701 | 19719 | 19719 | 22857 | 13 | 19719 | test_reference_rules.py::test_reference_d06_yingqi_position |
| T088/D07 | 每日规则 D07 流羊陀会流日忌 | implemented | daily.py D07；强度按 04 §1 分级，附证明路径 | 30685 | 30684 | 1 | 5753 | 5753 | 0 | 0 | 5753 | test_fullscan.py::test_rules_have_proof_and_conditions |
| T089/D08 | 每日规则 D08 交易象逢自化象(日层) | implemented | daily.py D08；强度按 04 §1 分级，附证明路径 | 30685 | 30684 | 1 | 30684 | 30684 | 0 | 0 | 30684 | test_fullscan.py::test_rules_have_proof_and_conditions |
| T090/D09 | 每日规则 D09 交易象逢伏象(日层) | implemented | daily.py D09；强度按 04 §1 分级，附证明路径 | 30685 | 30684 | 1 | 30684 | 30684 | 0 | 0 | 30684 | test_fullscan.py::test_rules_have_proof_and_conditions |
| T091/D10 | 每日规则 D10 各层忌冲本命命宫 | implemented | daily.py D10；强度按 04 §1 分级，附证明路径 | 30685 | 30684 | 1 | 360 | 360 | 0 | 0 | 360 | test_fullscan.py::test_rules_have_proof_and_conditions |
| T092/D11 | 每日规则 D11 大限同名宫冲本命(常驻) | implemented | daily.py D11；强度按 04 §1 分级，附证明路径 | 30685 | 28984 | 1701 | 18340 | 18340 | 1477 | 0 | 18340 | test_fullscan.py::test_rules_have_proof_and_conditions |
| T093/D12 | 每日规则 D12 应期漏斗·月日同指 | implemented | daily.py D12；强度按 04 §1 分级，附证明路径 | 30685 | 30685 | 0 | 8884 | 8884 | 0 | 0 | 8884 | test_fullscan.py::test_diff_fastscan_echo_equals_fullscan_formed |
| T094/D13 | 每日规则 D13 日命冲核心宫 | implemented | daily.py D13；强度按 04 §1 分级，附证明路径 | 30685 | 30685 | 0 | 15259 | 15259 | 0 | 0 | 15259 | test_fullscan.py::test_rules_have_proof_and_conditions |
| T095 | 全量时间域推演（80年逐日+流式逐时辰） | implemented | 每日执行全部规则+事件链+可回溯查询 | 2 | 2 | 0 | 1 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T096 | 全时间域反查（规则/星/宫位）与前后关联 | implemented | SQLite 位掩码索引；同一 D06 边的期间继承和重现 | 1 | 1 | 0 | 1 | 1 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T097 | 王亭之三盘重排（以身宫/福德宫为命宫从头安星） | implemented | 五行局按新命宫纳音重算→紫微重定位→主星重安 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T098 | 四化表自定义覆盖（登记未定之争，如中州庚科） | implemented | 两源冲突并列，缓存键隔离 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T099 | 高阶组合推理（类型化证据与依赖） | implemented | 第四轮新增 | 30685 | 30685 | 0 | 30684 | 30684 | 0 | 0 | 0 | test_workbench_regression.py::test_compositions_require_structured_premises |
| T100 | 十段式纯算法叙述 | implemented | 第四轮新增 | 30685 | 30685 | 0 | 30685 | 30685 | 0 | 0 | 0 | test_narrative.py::test_narrative_ten_sections |
| T101 | 全书/中州星曜结构格局（独立流派层） | implemented | 第四轮新增 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | test_workbench_06.py::test_registered_path_receipt |
| T102/D14 | 每日规则 D14 流日忌追链 | implemented | 第四轮集成追化/交会到批量推演 | 30685 | 30685 | 0 | 30685 | 30685 | 0 | 0 | 30685 | test_fullscan.py::test_rules_have_proof_and_conditions |
| T103/D15 | 每日规则 D15 禄忌交会 | implemented | 第四轮集成追化/交会到批量推演 | 30685 | 30684 | 1 | 30684 | 30684 | 30684 | 0 | 30684 | test_fullscan.py::test_rules_have_proof_and_conditions |
| T104/D16 | 每日规则 D16 流日禄转忌 | implemented | 第五轮集成进统一执行链 | 30685 | 30685 | 0 | 30685 | 30685 | 0 | 0 | 30685 | test_fullscan.py::test_rules_have_proof_and_conditions |
| T105/D17 | 每日规则 D17 流日追禄（同星口径可配置） | implemented | 第五轮集成进统一执行链 | 30685 | 30685 | 0 | 3091 | 3091 | 0 | 0 | 3091 | test_fullscan.py::test_rules_have_proof_and_conditions |
| T106/D18 | 每日规则 D18 向心自化（流日落宫） | implemented | 第五轮集成进统一执行链 | 30685 | 30684 | 1 | 27748 | 27748 | 0 | 0 | 27748 | test_fullscan.py::test_rules_have_proof_and_conditions |
| T107/D19 | 每日规则 D19 同宫双象结构（流日层） | implemented | 第五轮集成进统一执行链 | 30685 | 30684 | 1 | 30684 | 30684 | 0 | 0 | 30684 | test_fullscan.py::test_rules_have_proof_and_conditions |
| T108/TOPIC | 主题透镜：选题立太极、中太极与体用宫归类 | implemented | qintian 02-taiji；verified-supplements §四；梁 hot_195757 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | test_topic_lens.py::test_resolve_wealth_taiji_and_body_use |
| T109/TOPIC_PATH | 主题约束多路径推理：独立来源/去重/对宫/反向聚合/续转终止 | implemented | 梁若瑜 hot_195757（十二字訣/串连四型/忌出/停止条件） | 14 | 0 | 0 | 0 | 14 | 0 | 0 | 0 | test_topic_reason.py::test_relevant_hops_dedup_and_in_domain |
| T110/KERNEL | 符号核：类型化证据超边、兼容组合、反证与正反证明 | implemented | 梁 hot_195757；qintian 09-dual-symbol；流派隔离 config.permits | 14 | 0 | 0 | 0 | 14 | 0 | 0 | 0 | test_kernel.py::test_positive_proofs_carry_premises_paths_sources |
| T111/TOPIC_TIME | 时序家族分类与主题定向时间线（前向/后向） | implemented | 既有 D06/D12 教材；本任务家族分类（不新增未证因果） | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | test_topic_temporal.py::test_topic_timeline_forward_and_backward |
| T112/TOPIC_ENGINE | 主题引擎：本命不变量缓存与时序事实增量激活 | implemented | 本命透镜/多路径/符号核按主题缓存；当期信号只做主题域激活匹配，不重算本命图 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | test_workbench_09.py::test_topic_record_activation_and_persistent_conditions |
| T113/TOPIC_QUERY | 主题区间查询：分页、时辰锚点与精确区间约束 | implemented | SQLite 位掩码索引；offset/limit 分页；索引命中标注为主题激活，不等同完整时序推断 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | test_workbench_09.py::test_topic_query_pagination_and_range_constraints |
| T114/TOPIC_ENTRY | 主题能力接入 API / CLI / Web 入口 | implemented | /workbench/topics、/workbench/topic、/workbench/topic_query；CLI topics/topic；Web 主题面板 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | test_workbench_09.py::test_workbench_api_topic_routes |
| C01 | 同位双忌 | implemented | 04 §1 同位忌 | 30685 | 6225 | 24460 | 6207 | 6207 | 0 | 0 | 0 | — |
| C02 | 同星禄忌交会 | implemented | 07 §8；D15 | 30685 | 30684 | 1 | 30684 | 30684 | 0 | 0 | 0 | — |
| C03 | 反弓时位 | implemented | 理则四；09 §5 | 30685 | 12525 | 18160 | 1477 | 1477 | 0 | 0 | 0 | — |
| C04 | 应期收窄链 | implemented | 09 §5 第 5 条 | 30685 | 19719 | 10966 | 1530 | 1530 | 131 | 0 | 0 | — |
| C05 | 回归太极 | implemented | 梁若瑜 hot_161865 | 30685 | 19719 | 10966 | 19719 | 19719 | 0 | 0 | 0 | — |
| C06 | 冲忌与生年禄科 | blocked | 06 棋谱救应条；结构部分 | 30685 | 0 | 30685 | 0 | 0 | 0 | 0 | 0 | — |
| C07 | 三层同星引动 | implemented | 01 §4 三层同星共振 | 30685 | 20919 | 9766 | 2686 | 2686 | 0 | 0 | 0 | — |
| C08 | 背景忌与流日同宫 | implemented | 04 §1 背景与当日引动 | 30685 | 1307 | 29378 | 0 | 0 | 0 | 0 | 0 | — |
| C09 | 应期三段俱备 | implemented | 09 §5 第 5 条 | 30685 | 1530 | 29155 | 131 | 131 | 0 | 0 | 0 | — |
| D20 | 共宗双宫参照 | implemented | 梁若瑜公开原文 | 1 | 1 | 0 | 1 | 1 | 0 | 0 | 1 | test_advanced_pass.py::test_source_pairings_require_liang_setting |
| D21 | 生年科与来因宫双条件 | implemented | 许铨仁公开讲课整理 | 30685 | 1 | 30684 | 1 | 1 | 0 | 0 | 1 | test_advanced_pass.py::test_both_recognition_conditions |
