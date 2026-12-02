# 技法覆盖矩阵（自动生成，唯一数据源 rules/techniques.json）

版本：2026.11.29.1 ｜ 技法总数：**114** ｜ 已实现：**105** ｜ 部分实现：**6** ｜ 仅知识库：**2** ｜ 资料不足：**1**

## 按流派分布

| 流派 | 已实现 | 部分 | 仅知识库 | 资料不足 |
|---|---|---|---|---|
| 通用 | 23 | 0 | 0 | 0 |
| xu | 18 | 1 | 0 | 0 |
| beipai | 3 | 0 | 0 | 0 |
| qipu | 10 | 2 | 0 | 0 |
| cai | 5 | 0 | 0 | 1 |
| liang | 2 | 1 | 2 | 0 |
| he_luo | 0 | 2 | 0 | 0 |
| engine | 42 | 0 | 0 | 0 |
| zhongzhou | 2 | 0 | 0 | 0 |

## 全量清单

| ID | 技法 | 流派 | 状态 | 实现位置 | 出处/说明 |
|---|---|---|---|---|---|
| T001 | 命宫/身宫定位 | 通用 | 已实现 | `chart.build_chart` | 安身命诀（iztro 源码核对） |
| T002 | 宫干五虎遁 | 通用 | 已实现 | `chart.build_chart` | 五虎遁诀 |
| T003 | 五行局（纳音） | 通用 | 已实现 | `chart.build_chart` | 六十甲子纳音 |
| T004 | 紫微/天府定位（求商借数） | 通用 | 已实现 | `chart._ziwei_branch` | 紫微安星诀 |
| T005 | 十四主星安星 | 通用 | 已实现 | `chart.build_chart` | 紫微星系/天府星系诀 |
| T006 | 十四辅星安星（辅弼昌曲魁钺禄马羊陀火铃空劫） | 通用 | 已实现 | `chart.build_chart` | 诸辅星诀 |
| T007 | 年曜/月曜（鸾喜刑姚华盖咸池孤寡哭虚破碎蜚廉龙池凤阁官福厨德空旬截） | 通用 | 已实现 | `chart.build_chart` | 年曜诸诀 |
| T008 | 庙旺利陷亮度表 | 通用 | 已实现 | `constants.BRIGHTNESS` | iztro stars.ts（MIT） |
| T009 | 生年四化（四流派可配置） | 通用 | 已实现 | `constants.sihua_table` | horosa ziweiSchools.js 表值 + 传统口诀 |
| T010 | 大限（阳男阴女顺/阴男阳女逆） | 通用 | 已实现 | `chart.build_chart` | 大限诀；阴阳基准可配置(年支/年干) |
| T011 | 小限（寅午戌起辰/申子辰起戌/巳酉丑起未/亥卯未起丑） | 通用 | 已实现 | `chart.build_chart` | 小限诀 |
| T012 | 斗君（流月定位） | 通用 | 已实现 | `layers.build_horoscope` | 斗君诀；逐年顺推校验 |
| T013 | 流年/流月/流日/流时四化 | 通用 | 已实现 | `layers.Layer` | 四化层叠 |
| T014 | 流日两派定位（日支法/传统法） | 通用 | 已实现 | `layers.build_horoscope` | 05 §3 |
| T015 | 流曜（流禄羊陀马魁钺昌曲鸾喜） | 通用 | 已实现 | `pipeline.Pipeline._year_stars` | 流曜表 |
| T016 | 岁前十二神/将前十二神 | 通用 | 已实现 | `pipeline.Pipeline._year_stars` | 岁前/将前起法 |
| T017 | 十二宫四十八条宫干飞化 | xu | 已实现 | `feixing.FlyingGraph.all_flights` | 飞宫四化 |
| T018 | 生年四化入宫（体） | xu | 已实现 | `chart.Chart.sihua_landing` | 生年四化为体 |
| T019 | 自化（宫干化回本宫） | beipai | 已实现 | `feixing.FlyingGraph.self_hua` | 北派自化 |
| T020 | 视同自化（化入对宫） | beipai | 已实现 | `feixing.FlyingGraph.vis_self_hua` | 许铨仁视同自化 |
| T021 | 向心/离心自化判定 | beipai | 已实现 | `feixing.FlyingGraph.centripetal` | 北派向心离心 |
| T022 | 禄转忌（果） | xu | 已实现 | `feixing.FlyingGraph.zhuan_ji` | 转忌不多算一忌 |
| T023 | 忌转忌（含二度/三度） | xu | 已实现 | `feixing.FlyingGraph.zhui_ji` | 连环追忌 |
| T024 | 追禄（同星曜严格口径） | xu | 已实现 | `feixing.FlyingGraph.zhui_lu` | 追禄须同星曜 |
| T025 | 转化链终止（自化/闭环/星不在盘/深度） | xu | 已实现 | `feixing.FlyingGraph.trace` | 引擎不变量 |
| T026 | 禄忌交会（同星同宫） | xu | 已实现 | `feixing.FlyingGraph.lu_ji_jiaohui` | 禄随忌走 |
| T027 | 同宫双象结构检测 | xu | 已实现 | `feixing.FlyingGraph.dual_palace_hua` | 双象六组（结构层） |
| T028 | 双象六组语义归类 | xu | 已实现 | `xiang.dual_pairs` | 双象六组语义表（族属/财官/婚恋）+6 成立场景 |
| T029 | 理则一（互为阴阳 A+B=象） | xu | 已实现 | `xiang.principle_one` | A+B=象 结构式计算（48 条全量） |
| T030 | 理则二（各为阴阳：忌入B冲C） | xu | 已实现 | `feixing.FlyingGraph.principle_checks` | 冲照自动推导 |
| T031 | 理则三（十一宫忌冲本命命宫） | xu | 已实现 | `feixing.FlyingGraph.principle_checks` | 一忌走天涯 |
| T032 | 理则四（大限同名宫冲本命同名宫） | xu | 已实现 | `feixing.FlyingGraph.principle_checks` | 用冲体 |
| T033 | 理则五（元太极不可冲） | xu | 已实现 | `daily.Static.evaluate` | 元太极对宫结构；日、月、年层作独立核对 |
| T034 | 理则六（宫职由小归大） | xu | 已实现 | `xiang.principle_six` | 宫职由小归大：按层时间跨度解析主名 |
| T035 | 理则七（交易象逢伏象） | xu | 已实现 | `daily.Static.evaluate` | 象象碰撞 |
| T036 | 理则八（交易象逢自化象） | xu | 已实现 | `daily.Static.evaluate` | 自化碰撞 |
| T037 | 忌星棋谱·流出忌 | qipu | 已实现 | `feixing.FlyingGraph.patterns` | 06 §1 |
| T038 | 忌星棋谱·流水忌 | qipu | 已实现 | `feixing.FlyingGraph.patterns` | 06 §2 |
| T039 | 忌星棋谱·循环忌 | qipu | 已实现 | `feixing.FlyingGraph.patterns` | 06 §3 |
| T040 | 忌星棋谱·反弓忌 | qipu | 已实现 | `feixing.FlyingGraph.patterns` | 06 §4（需大限） |
| T041 | 忌星棋谱·是非忌 | qipu | 已实现 | `feixing.FlyingGraph.patterns` | 06 §5 |
| T042 | 忌星棋谱·纠缠忌 | qipu | 已实现 | `feixing.FlyingGraph.patterns` | 06 §6 |
| T043 | 忌星棋谱·逆水忌 | qipu | 已实现 | `feixing.FlyingGraph.patterns` | 06 §7 |
| T044 | 忌星棋谱·水泄忌 | qipu | 已实现 | `feixing.FlyingGraph.patterns` | 06 §8 |
| T045 | 忌星棋谱·拆马忌 | qipu | 已实现 | `feixing.FlyingGraph.patterns` | 06 §9 |
| T046 | 忌星棋谱·入库忌/泄库忌 | qipu | 已实现 | `feixing.FlyingGraph.patterns` | 06 §10 |
| T047 | 忌星棋谱·绝命忌 | qipu | 部分实现 | `feixing.FlyingGraph.patterns` | 棋谱二手资料 §11，可计算子集。完整校勘和救应强弱待原典。 |
| T048 | 忌星棋谱·一气生死诀 | qipu | 部分实现 | `feixing.FlyingGraph.patterns` | 棋谱二手资料 §12，可计算子集。完整校勘待原典。 |
| T049 | 来因宫判定（宫干=生年干且不取子丑） | cai | 已实现 | `chart.build_chart` | horosa isLaiyinPalace 源码级核对 |
| T050 | 宫位重叠读法（大限/流年叠本命） | cai | 已实现 | `xiang.taiji_overlap` | 大限/流年/流月/流日命宫=太极点，输出本命宫职×层宫职重叠 |
| T051 | 六内六外分类 | cai | 已实现 | `feixing.FlyingGraph.patterns` | 六内六外分类供是非忌的六亲宫前提使用 |
| T052 | 法象归宗 | cai | 已实现 | `xiang.faxiang_guizong` | 自化/视同自化归还同类生年四化宫 |
| T053 | 立太极/太极转换/回归太极 | cai | 已实现 | `xiang.huigui_taiji` | 回归太极=用归于体（梁若瑜 hot_161865 原文）；立太极/六亲转换/重排三式齐备 |
| T054 | 三象缘起 | xu | 已实现 | `xiang.triple_palaces` | 三象结构检测+选象规则（09 §4：须含忌、分禄忌/权科两组） |
| T055 | 象数平衡/组合 | xu | 部分实现 | `feixing.FlyingGraph.lu_ji_jiaohui` | 同星禄忌交会由 T026 和 D15 独立记录，象数平衡缺计算定义。 |
| T056 | 十二宫六七二象（梁派取象） | liang | 仅知识库 | `interpret.PALACE_DOMAIN` | 语义词库已入；完整六七二象判读需人工 |
| T057 | 人/事/物三解 | liang | 仅知识库 | `interpret.three_axis_candidates` | 知识库层：仅提供人/事/物抽象候选槽位；逐条落宫与转化条件未取得，不作自动判定。 |
| T058 | 天/地/人三盘对应 | liang | 已实现 | `xiang.sanpan` | 天地人三盘：梁氏(本命/大限/流年)、蔡氏(四正/四库/四马)、王亭之(身宫/福德重排)三传承并列 |
| T059 | 河图洛书理数在飞星的应用 | he_luo | 部分实现 | `advanced.add_verified` | 河图宫位等号五组已算法化（一六共宗…五十同途，并入双象输出）；理数运算缺原文 |
| T060 | 十字真诀 | he_luo | 部分实现 | `advanced.add_verified` | 许铨仁高级班公开笔记及索引有术语与示例。完整规则、例外与停止条件待原章校勘。 |
| T061 | 飞星秘仪（高阶功法） | cai | 资料不足 | `-` | 《华山钦天四化飞星秘仪》正文未取得 |
| T062 | 道藏飞秘的逻辑与功法 | liang | 部分实现 | `daily.Static._build_transfer_cache` | 《斗数一得》4 与独门心法第 5–6 节支持逐次检查独立会合前提；整部功法待证 |
| T063 | 连续时间逐日推演 | engine | 已实现 | `scan.scan` | 本引擎核心功能 |
| T064 | 时序差分（缘起、转折、归结） | engine | 已实现 | `temporal.compare` | 本引擎核心功能 |
| T065 | 象义模板生成（无大模型） | engine | 已实现 | `interpret.render_signal` | 本引擎核心功能 |
| T066 | 流派冲突登记（四化三变体） | engine | 已实现 | `constants.SIHUA_VARIANTS` | 流派差异不暗混 |
| T067 | 中州派命主/身主异说 | zhongzhou | 已实现 | `chart.build_chart` | 中州派命主按生年年支查表（两独立源一致）；天伤天使阴男阳女互换 |
| T068 | 闰月修正（前后半月） | 通用 | 已实现 | `calendar.BirthData` | 通行两派，本引擎取精细派 |
| T069 | 真太阳时校正 | 通用 | 已实现 | `calendar.true_solar_time` | 经度时差+均时差 |
| T070 | 子时换日（23点/0点可配） | 通用 | 已实现 | `calendar.BirthData` | 通行两派 |
| T071 | 本地 JSON API（chart/fly/patterns/scan/graph） | engine | 已实现 | `api.dispatch` | stdlib http.server |
| T072 | 飞化有向图导出（可视化数据接口） | engine | 已实现 | `feixing.FlyingGraph.export_graph` | 48 边+节点+自化标记 |
| T073 | 杂曜补遗（天伤/天使/年解/天巫） | 通用 | 已实现 | `chart.build_chart` | 宫职定位+年支/生月诀 |
| T074 | 大限流曜（禄羊陀马魁钺昌曲+博士十二神） | 通用 | 已实现 | `pipeline.Pipeline._decadal_stars` | 博士十二神起法 |
| T075 | 小限×大限互涉 | engine | 已实现 | `pipeline.Pipeline._minor_limit` | 小限宫/大限宫职/关系 |
| T076 | 统一规则执行引擎（条件/破格/证明路径/测试映射） | engine | 已实现 | `rule_engine.RuleEngine` | 任务书第六阶段 |
| T077 | 80年快速预计算（农历月表+日干支算术+O(1)日索引） | engine | 已实现 | `fastscan.FastScan` | 实测 0.22s/80年 |
| T078 | 本地 Web 工作台（命盘/飞化/时间轴/证据/规则） | engine | 已实现 | `api.dispatch` | web/index.html 离线单页 |
| T079 | 388 盘差分测试（闰月/年界/早晚子时/十干十二时覆盖） | engine | 已实现 | `tools/xcheck.py` | 与 iztro 逐字段 0 不一致 |
| T080 | 流月三种定位 | 通用 | 已实现 | `pipeline.Pipeline.layer_facts` | 流月三法：斗君/流年支正月/梁氏寅方定正月（hot_117577） |
| T081 | 流月/流日/流时流曜 + 小限四化 | 通用 | 已实现 | `pipeline.Pipeline._short_stars` | 各层干起禄羊陀马魁钺昌曲；小限宫干四化 |
| T082 | 每日规则 D01 引动生年四化 | engine | 已实现 | `daily.Static.evaluate` | daily.py D01；强度按 04 §1 分级，附证明路径 |
| T083 | 每日规则 D02 同位忌 | engine | 已实现 | `daily.Static.evaluate` | daily.py D02；强度按 04 §1 分级，附证明路径 |
| T084 | 每日规则 D03 多层同星共振 | engine | 已实现 | `daily.Static.evaluate` | daily.py D03；强度按 04 §1 分级，附证明路径 |
| T085 | 每日规则 D04 忌入交会忌宫 | engine | 已实现 | `daily.Static.evaluate` | daily.py D04；强度按 04 §1 分级，附证明路径 |
| T086 | 每日规则 D05 忌冲生年忌坐宫 | engine | 已实现 | `daily.Static.evaluate` | daily.py D05；强度按 04 §1 分级，附证明路径 |
| T087 | 每日规则 D06 飞化位应期 | engine | 已实现 | `daily.Static.evaluate` | daily.py D06；强度按 04 §1 分级，附证明路径 |
| T088 | 每日规则 D07 流羊陀会流日忌 | engine | 已实现 | `daily.Static.evaluate` | daily.py D07；强度按 04 §1 分级，附证明路径 |
| T089 | 每日规则 D08 交易象逢自化象(日层) | engine | 已实现 | `daily.Static.evaluate` | daily.py D08；强度按 04 §1 分级，附证明路径 |
| T090 | 每日规则 D09 交易象逢伏象(日层) | engine | 已实现 | `daily.Static.evaluate` | daily.py D09；强度按 04 §1 分级，附证明路径 |
| T091 | 每日规则 D10 各层忌冲本命命宫 | engine | 已实现 | `daily.Static.evaluate` | daily.py D10；强度按 04 §1 分级，附证明路径 |
| T092 | 每日规则 D11 大限同名宫冲本命(常驻) | engine | 已实现 | `daily.Static.evaluate` | daily.py D11；强度按 04 §1 分级，附证明路径 |
| T093 | 每日规则 D12 应期漏斗·月日同指 | engine | 已实现 | `daily.Static.evaluate` | daily.py D12；强度按 04 §1 分级，附证明路径 |
| T094 | 每日规则 D13 日命冲核心宫 | engine | 已实现 | `daily.Static.evaluate` | daily.py D13；强度按 04 §1 分级，附证明路径 |
| T095 | 全量时间域推演（80年逐日+流式逐时辰） | engine | 已实现 | `horizon.Horizon.compute` | 每日执行全部规则+事件链+可回溯查询 |
| T096 | 全时间域反查（规则/星/宫位）与前后关联 | engine | 已实现 | `horizon.Horizon.search` | SQLite 位掩码索引；同一 D06 边的期间继承和重现 |
| T097 | 王亭之三盘重排（以身宫/福德宫为命宫从头安星） | zhongzhou | 已实现 | `chart.rebase_chart` | 五行局按新命宫纳音重算→紫微重定位→主星重安 |
| T098 | 四化表自定义覆盖（登记未定之争，如中州庚科） | engine | 已实现 | `constants.sihua_table` | 两源冲突并列，缓存键隔离 |
| T099 | 高阶组合推理（类型化证据与依赖） | engine | 已实现 | `compose.evaluate` | 第四轮新增 |
| T100 | 十段式纯算法叙述 | engine | 已实现 | `narrative.build` | 第四轮新增 |
| T101 | 全书/中州星曜结构格局（独立流派层） | engine | 已实现 | `patterns_quanshu.evaluate` | 第四轮新增 |
| T102 | 每日规则 D14 流日忌追链 | engine | 已实现 | `daily.Static.evaluate` | 第四轮集成追化/交会到批量推演 |
| T103 | 每日规则 D15 禄忌交会 | engine | 已实现 | `daily.Static.evaluate` | 第四轮集成追化/交会到批量推演 |
| T104 | 每日规则 D16 流日禄转忌 | engine | 已实现 | `daily.Static.evaluate` | 第五轮集成进统一执行链 |
| T105 | 每日规则 D17 流日追禄（同星口径可配置） | engine | 已实现 | `daily.Static.evaluate` | 第五轮集成进统一执行链 |
| T106 | 每日规则 D18 向心自化（流日落宫） | engine | 已实现 | `daily.Static.evaluate` | 第五轮集成进统一执行链 |
| T107 | 每日规则 D19 同宫双象结构（流日层） | engine | 已实现 | `daily.Static.evaluate` | 第五轮集成进统一执行链 |
| T108 | 主题透镜：选题立太极、中太极与体用宫归类 | engine | 已实现 | `topics.resolve_topic` | qintian 02-taiji；verified-supplements §四；梁 hot_195757 |
| T109 | 主题约束多路径推理：独立来源/去重/对宫/反向聚合/续转终止 | liang | 已实现 | `topic_reason.TopicReasoner` | 梁若瑜 hot_195757（十二字訣/串连四型/忌出/停止条件） |
| T110 | 符号核：类型化证据超边、兼容组合、反证与正反证明 | engine | 已实现 | `kernel.KernelBuilder` | 梁 hot_195757；qintian 09-dual-symbol；流派隔离 config.permits |
| T111 | 时序家族分类与主题定向时间线（前向/后向） | engine | 已实现 | `temporal/horizon.topic_timeline` | 既有 D06/D12 教材；本任务家族分类（不新增未证因果） |
| T112 | 主题引擎：本命不变量缓存与时序事实增量激活 | engine | 已实现 | `topic_engine.TopicEngine` | 本命透镜/多路径/符号核按主题缓存；当期信号只做主题域激活匹配，不重算本命图 |
| T113 | 主题区间查询：分页、时辰锚点与精确区间约束 | engine | 已实现 | `horizon.Horizon.topic_query` | SQLite 位掩码索引；offset/limit 分页；索引命中标注为主题激活，不等同完整时序推断 |
| T114 | 主题能力接入 API / CLI / Web 入口 | engine | 已实现 | `api.Workbench.handle / cli / web/app.js` | /workbench/topics、/workbench/topic、/workbench/topic_query；CLI topics/topic；Web 主题面板 |

> 纪律：`已实现` 必须能在代码中定位且被测试覆盖；`仅知识库` 与 `资料不足` 不得在输出中伪装为实现；部分实现须在 GAPS.md 写清缺哪一步。
