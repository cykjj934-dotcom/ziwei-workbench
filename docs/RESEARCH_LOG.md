# 研究日志（本轮）

日期：2026-11-27 ｜ 原则：书目页只作发现入口；未取得全文者登记缺失，不据书名编造技法。

## 一、新增/复审的 GitHub 源码（全部本地克隆并读源码）

| 仓库 | commit | 读取的关键文件 | 产出 |
|---|---|---|---|
| SylarLong/iztro | 本地审查版 | `src/star/location.ts`（899 行）、`majorStar.ts`、`minorStar.ts`、`src/data/stars.ts`、`src/astro/palace.ts`（大限/小限） | 安星算法与亮度表核对基准；24 盘对拍 |
| hhszzzz/taibu | `4b2a51a` | `packages/core/src/domains/ziwei-flying-star/calculate.ts` | 真太阳时起盘确认；查询式飞星对照 |
| Horace-Maxwell/horosa-skill | `efca1a3` | `vendor/ziwei/ziweiSchools.js`（SIHUA_BASE/OVERRIDES）、`vendor/bazi/ZWConst.js` | 四化流派全表（含 beipai 同名异义陷阱） |
| Seanding1998/ziwei-doushu-skill | `250ce7e` | `references/review-gate.md`、`docs/ziwei-03-verification.md` | 盲审协议（只审判断不审事实） |
| Czerror/ziwei-iztro-mcp | `c2f3ee8` | `src/tools/analyze-palace.ts` 等 | 薄封装，无算法增量 |
| Renhuai123/ziwei-doushu | `a857a4fc`（前轮） | `lib/ziwei/sihua.ts` | 六层四化同构确认 |
| Kico-Tachagemofet/ziwei-feixing-skills | `7a1b309`（前轮） | `rules/deep/flying-palace-rules.full.md` | 飞宫理则八条原文（已入 09） |
| qianye-wuyu/qintian-sihua | `ce449c0`（前轮） | `02-taiji.md`、`05-self-transform.md`、`09-dual-symbol.md` | 立太极/视同自化/双象六组 |
| Linden-TR/ziwei-doushu-skill | `a842dd6`（前轮） | `references/sihua.md` | 四化生克闭环/解厄表 |
| xuanfu-web/dsh-metaphysics | `af747ec`（前轮） | `engine/ziwei.js`、四化变体表 | 5 变体机制 |

## 二、网站与文章（本轮引用）

| 来源 | 取得内容 | 用途 |
|---|---|---|
| ziweicn.com/yiyuxinshu/baijiazatan/4373.html（刘金府·宫职重叠辨识） | 大限重叠自化应用、应数三级收窄 | 01 自化段 |
| ziweicn.com/show/3849.html（许铨仁《正解(二)》林洋港例） | 视同自化权应数辰戌年、象法象位法位 | 01 自化段 |
| ziweiaz.com（来因宫 A-A/B-B 破格专文） | A-A/B-B 破格、化组连查、串连减凶、裁决三问 | 03 §2.5 |
| toutiao.com/article/7521742456158601767（许铨仁桃花案例） | 双忌成局三途径、权科同组成局 | 09 §3 |
| ziwei.yi958.com/zwds/3449（深造讲义十一） | 天刑+流羊=手术、鸾喜应期须正曜吉 | 05 流曜段 |
| howzan.com（红鸾天喜应期） | 婚期收窄组合 | 05 流曜段 |

## 三、尝试但未取得（登记缺失，不编造）

- 梁若瑜官网 `transtar-csft-liang.url.tw` 课程页：可访问但仅书目/课程介绍，**无讲义正文**。
- 《道藏飞秘的逻辑与功法》《十二宫六七二象》《华山钦天四化飞星秘仪》《紫微六玄经脉》
  《四化滴天髓》《河洛四化归元一四四决》：**未合法取得全文**（书目页/馆藏信息），
  相关技法在注册表标 `blocked`/`documented`。
- 许铨仁高级班课程、教学视频字幕：未取得；仅用公开章节与公开案例。
- 论坛类（专业论坛）多为登录可见或已失效，未纳入引用。

## 四、方法记录

1. 先用 GitHub 源码确认"可计算的算法部分"（安星/四化表/层叠），
   再用公开文章补"规则语义"，两者分开登记，避免把语义当作算法。
2. 所有引用带 commit 或 URL；同一技法多来源冲突时，写入 GAPS 或注册表 `partial`。
3. 对拍：随机 24 盘（1950–2010，随机性别/时辰）与本引擎逐字段比较，0 不一致；
   报告落盘 `docs/xcheck_iztro_report.json`，可复跑 `python3 tools/xcheck.py`。

---

## 五、第二轮定向复查（2026-11-27 下午）

| 来源 | 取得内容 | 用于 |
|---|---|---|
| iztro `docs/posts/horoscope.html`（官方文档，实取） | 六层运限定义；**虚岁公式=农历年差+1**；小限**无独立流曜**、四化以该宫宫干起；`horoscopeDivide`/`ageDivide` 配置语义；流月/流日/流时流曜自 v2.4.4 提供 | 校验 `age_at` 与 `minor_limit_context`（已补小限四化）；补流月/流日/流时流曜 |
| 香港天文台《公曆與農曆日期對照表 1901–2100》（实取） | 官方公农历对照，范围 1901–2100 | 作为历法外部权威参照（引擎用 lunar_python 天文算法，HKO 表可作人工抽查基准） |
| iztro `src/astro/palace.ts` / `location.ts`（前轮已读） | 大限/小限/安星 | 388 盘差分测试 |

**结论**：文档与源码一致；本引擎的虚岁、小限四化、层流曜已按官方口径补齐。

---

## 六、第三轮定向研究（2026-11-27，均实取原文）

| 技法 | 来源（URL） | 取得的定义 | 落地 |
|---|---|---|---|
| **回归太极** | 梁若瑜官网 `transtar-csft-liang.url.tw/hot_161865-cn.html`；taijiboyi.com/?p=552；yi958.com/ziwei/posts/8719 | 「借宫看六亲事，飞化的落点宫位必须归回本命盘的宫位解释，谓之回归太极」；用（化出宫）归于体（本命十二宫） | `xiang.huigui_taiji`；`explain()` 输出 |
| **天地人三盘** | 梁氏 `hot_117577.html`；易象乾坤 041 讲；kuai369 综述 | 三传承并列：梁氏=天(本命静盘)/地(大限)/人(流年)契应论时间；蔡明宏=子午卯酉天、丑未辰戌地、寅申巳亥人；王亭之=以身宫/福德宫为命宫重排 | `xiang.sanpan`（三式）、`chart.rebase_chart` |
| **梁氏流月法** | 同 hot_117577 第 5–7 条 | 天盘寅方所在宫的本命宫职=每流年正月；流月宫顺行下一宫为初一；流日宫起子时 | `monthly_method="liang"`；传统法初一偏移修正 |
| **中州命主** | shunshi.ai/zh-cn/wiki/ziwei/liupai/soul-star-methods；xingge.tw 词典 | 中州派按**生年年支**查命主（同表）；身主两派皆按年支。两独立源一致 | `soul_star_method`，中州派默认年支 |
| **中州其他差异** | bazilives.com/ziwei | 天伤天使阴男阳女互换；截空单星；岁前大耗称岁破 | 天伤天使互换已实现 |
| **中州庚科之争** | nhatnguyet.org 转述王亭之（天同科/太阴忌）vs horosa+深造讲义（天府科/天同忌） | **两源冲突** | `sihua_overrides` 并列，不择一 |
| 官方运限口径 | iztro docs horoscope.html | 虚岁=农历年差+1；小限无独立流曜、四化以宫干起 | 校验 `age_at`；补小限四化 |
| 历法外部权威 | 香港天文台公农历对照表 1901–2100 | 官方对照 | 人工抽查基准 |

---

## 七、第四轮定向研究（一手原文）

| 来源 | 取得内容 | 落地/决定 |
|---|---|---|
| 维基文库《紫微斗數全書》卷二（用户给定） | **安四化歌诀全文**：「甲廉破武阳为伴…庚日武阴同为首…壬梁紫府武宿是」 | 全书庚表修正为阳武阴同（此前 horosa 二手表阳武同阴为误） |
| 同上 | **庙旺表完整 12 宫 × 7 栏** | 转录 `brightness_quanshu.py`；与坊本 iztro 表逐字段比对 **0 差异** |
| 同上 | 禄权科忌图、殇使祸福紧慢图原文 | 登记为全书一家之说，未混入飞星分级 |
| 维基文库《紫微斗數全書》卷一 | 定贵局/女命骨髓赋格局原文（府相朝垣、石中隐玉、刑囚夹印等） | `patterns_quanshu.py` 12 条结构格局，独立流派层 |
| 王亭之谈星 03（xuanmen 1105） | 闰月上半/下半分法；**庚干四说**；**中州辅弼不化科、庚壬天府化科** | 中州配置取得一手依据；四说并列不择一 |
| 王亭之谈星 06（xuanmen 1111） | 廉贞清白三式、雄宿乾元格、天府空库/露库 | `patterns_quanshu.py` Q09–Q12 |
| 令东来四化（xuanmen 627） | **庚干五化**：太阴科＋天同忌＋天相忌；戊壬科分歧的口授成因 | `EXTRA_JI` 流派变体（lingdonglai） |
| 书目页（ncc/chinyuan） | 梁若瑜《道藏飞秘》、蔡明宏《飞星秘仪》出版信息 | 仅登记为目录证据，未取得正文，不编造 |
