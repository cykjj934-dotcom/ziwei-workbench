"""梁派飞星《一生全传》深度具体推演引擎（一生感情正缘与双向桃花全传 · 一生财富大限流年流月全传 · 八十年命运大事年表）。

核心目标：
- 彻底解决传统排盘软件「只有抽象吉凶标签、没有一生连贯剧本、不够具体深入」的痛点；
- 100% 基于梁若瑜飞星紫微斗数（宫位体用、52边四化、同星追禄追权、单干互斥多忌串连、624象、十八星性、天地人三盘叠影）确定性生成，0 大模型幻觉：
  1. 《一生感情经历 · 正缘配偶全息画像 · 双向桃花应期全传》
  2. 《一生财富格局 · 具体搞钱赛道 · 八大限与流年流月发财全传》
  3. 《一生八十年命运拐点与大事编年表》
"""
from __future__ import annotations

from datetime import date as Date
from typing import Any

from .. import constants as C
from ..chart import Chart
from .inference import LiangInferenceEngine
from .provenance import lookup_624_symbol
from .temporal import LiangTemporalEngine, TemporalConfig

# ---------------------------------------------------------------------------
# 十四主星具体配偶外貌、气质、性格、职业象义表（梁派十八星性 + 传统夫妻星象实务细化）
# ---------------------------------------------------------------------------
SPOUSE_STAR_PORTRAITS: dict[str, dict[str, str]] = {
    "紫微": {
        "look": "面容端庄大气、眉宇自带贵气与威仪，鼻梁挺直、眼神定而有神，身形匀称挺拔（中年后略显丰隆），穿衣重质感与品牌格调",
        "temper": "自尊心极强、有主见与统御感，外人面前雍容识大体，私下喜被尊重顺毛哄，不喜被居高临下指使",
        "career": "大型政企管理、金融投行、高端商业主理、公共事务、高校行政或家族实业核心岗位",
        "age_hint": "多为同龄或对方心智气场偏成熟稳重（男命易娶有大女人独立气场之妻，女命易嫁掌权稳重之夫）",
    },
    "天机": {
        "look": "五官灵秀清瘦、额头饱满、眼神灵动转盼快，身材偏修长轻盈或中等偏瘦，气质书卷机敏",
        "temper": "聪明绝顶、反应极快、洞察力强且心地善良，但思虑极重、夜间易多想失眠，情绪敏感易钻牛角尖",
        "career": "算法软件研发、策划咨询、教育科研、财务精算、设计传媒、精密技术或专业幕僚",
        "age_hint": "梁派与古法皆主年龄差较明显（常见差 3 岁以上，或一方极显年轻机灵）",
    },
    "太阳": {
        "look": "面庞饱满阳光、双目明亮有神、声线清朗，身形健美挺拔，行事落落大方不扭捏",
        "temper": "热情慷慨、正义感强、极讲义气面子，对外人极热心助人，在家偶有急脾气或直来直去、刀子嘴豆腐心",
        "career": "公职司法、跨国贸易、新闻传播、能源电力、外交公关、互联网大厂或公开露面之管理岗",
        "age_hint": "倾向异地/远方结缘，或对方性格外向开朗、在圈内颇具知名度",
    },
    "武曲": {
        "look": "轮廓分明立体、鼻翼有力、眼神坚毅干练，骨架结实匀称、动作利落，穿搭简约干练",
        "temper": "重诺守信、执行力极强、务实精明懂管钱，刚毅果断但略欠甜言蜜语之风花雪月，遇事讲规矩原则",
        "career": "金融银行证券、注册会计审计、实业制造、外科医护、军警法务、商业财务总监",
        "age_hint": "多在职场业务往来或专业圈层相识，晚婚更利琴瑟和鸣",
    },
    "天同": {
        "look": "脸型圆润柔和、眉眼弯弯带笑意、皮肤白皙细腻、唇红齿白（多有酒窝或少年感），身形微丰有福相",
        "temper": "温柔随和、重生活情调与美食享受、富有同理心不记仇，软语温存，唯遇大事偶有依赖心或小懒散情绪化",
        "career": "文化教育、心理医养、餐饮美学、艺术设计、社会服务、公务员或福利稳定型机构",
        "age_hint": "常见男大女小（宠溺妹妹型伴侣）或对方长相心态极显年轻童颜",
    },
    "廉贞": {
        "look": "眉骨清晰、眼神深邃带电（极具个人魅力与辨识度），颧骨微露而气质冷艳/雅痞兼具，极懂时尚审美",
        "temper": "爱憎分明、敢爱敢恨、外冷内热，精神洁癖与占有欲并存，既懂浪漫风情又极守底线规矩",
        "career": "法务行政监管、时尚艺术设计、电子精密科技、公关演艺经纪、医美或创意商业",
        "age_hint": "多由社交场合、文艺才艺活动或行业公关合作一见倾心",
    },
    "天府": {
        "look": "天庭饱满、地阁方圆、肤白清秀稳重，体态丰匀端庄（自带富态书香感），举止从容优雅",
        "temper": "外柔内刚、包容大度、极善理财持家与统筹全局，重生活品质与安全感，是标准旺家守库型伴侣",
        "career": "国央企核心岗、商业银行资管、不动产运营、高校教职、高端行政管理或稳健家族企业",
        "age_hint": "多由同学同门、世交长辈或体面平台结识，门当户对稳健成婚",
    },
    "太阴": {
        "look": "面容清丽白净、五官精致柔美、眼神温润如水，气质静雅古典、书卷温柔感极浓，身材修长匀称",
        "temper": "细腻体贴、温柔顾家、极重精神共鸣与家庭氛围，善积蓄置产，唯内心敏感含蓄、受委屈易暗自生闷气内耗",
        "career": "财务金融投资、不动产商业、护理医药、文学艺术、高校教育、高端服务或居家自由创作者",
        "age_hint": "男命得太阴妻象主得温柔旺财贤妻，多在静雅学习、夜间社交或房产财会相关机缘结识",
    },
    "贪狼": {
        "look": "五官深邃艳丽/俊朗、桃花眼迷人、身材凹凸有致或健美有型，气场鲜活灵动、人群中一眼吸睛",
        "temper": "八面玲珑、幽默风趣、多才多艺、极懂生活情趣与社交手腕，好奇心旺盛，婚后需共同培养高阶志趣（如玄学、养生、艺术）",
        "career": "市场营销公关、娱乐传媒直播、餐饮美学贸易、外语跨文化交流、医美健康或新消费创业",
        "age_hint": "桃花吸引力极强，多于聚会宴饮、兴趣社群或合作业务中擦出强烈火花",
    },
    "巨门": {
        "look": "五官清秀深邃、嘴型有特色、目光锐利专注，气质沉静知性",
        "temper": "口才思辨力极强、研究心深、观察入微，认死理讲逻辑，爱之深则责之切（易有刀子嘴或反复求证安全感之习性）",
        "career": "律师法务、金牌讲师教授、医学诊断、外语翻译、深度调查传媒、咨询顾问或技术专家",
        "age_hint": "最佳相处之道在于坦诚深度沟通、少逞口舌之快，亦利跨地域/跨文化结缘",
    },
    "天相": {
        "look": "五官周正清秀、眉清目秀、肤色白净柔和，气质斯文体面、衣品极佳（讲究得体仪式感），身材匀称修长",
        "temper": "温和知礼、处事公道周全、极顾全伴侣体面与社交礼仪，重契约承诺，是极佳的对外门面与贤内助",
        "career": "人事行政总监、法务合规契约、公务秘书、财税审计、时尚审美设计、教育医疗协调",
        "age_hint": "多为同圈层、校友同事或亲友引荐之知根知底良缘（亲上加亲或旧识重逢）",
    },
    "天梁": {
        "look": "面相清朗端正、眉寿清疏、眼神慈和沉稳，自带书卷长者之清贵气度",
        "temper": "正直清高、极富责任感与照顾欲（像长辈兄姐般庇护伴侣），原则性强，偶好讲道理说教",
        "career": "临床名医医药、司法纪检审计、科研高校教授、慈善公益、资深技术顾问或传统文化玄学",
        "age_hint": "典型带有成熟照顾感（常见对方年龄稍长，或虽同龄/略小却极懂事持重）",
    },
    "七杀": {
        "look": "眉骨英挺、眼神锐利清冷、轮廓骨感分明，身形矫健挺拔，自带独立飒爽之酷感",
        "temper": "性格刚烈果决、独立自主不粘人、敢作敢当，讨厌拖泥带水与欺瞒，一旦认定伴侣则极度护短忠诚",
        "career": "工程硬科技、外科军警、独立创业主理、竞技体育、量化交易或开拓型业务高管",
        "age_hint": "易一见钟情闪电升温，宜晚婚或各自保有独立事业疆域",
    },
    "破军": {
        "look": "眉眼极具张力与个性美、身形健美有爆发力，穿搭前卫独特不随大流",
        "temper": "真性情、敢闯敢拼、爱恨浓烈不计代价，厌恶一成不变的沉闷日常，需要共同折腾闯荡的灵魂战友",
        "career": "前沿创新创业、先锋设计建筑、跨界贸易、特种工程、自媒体内容开创或重整并购",
        "age_hint": "感情起落戏剧性强，宜先同甘共苦立业、晚婚定型最稳",
    },
}

CAREER_INDUSTRY_MAP: dict[str, tuple[str, ...]] = {
    "紫微": ("大型政企集团统御管理", "高端品牌与奢侈品主理", "金融资本运作与董事会治理"),
    "天机": ("人工智能/软件算法架构", "商业战略咨询与策划", "精密自动化与数据分析"),
    "太阳": ("跨国远洋贸易与新能源", "公共传播/互联网平台", "涉外法务公职与大众服务"),
    "武曲": ("银行证券量化金融", "高端实业制造与供应链", "注册会计财税与硬核商业变现"),
    "天同": ("文旅餐饮与生活美学", "心理医养与大健康服务", "文化创意与数字内容"),
    "廉贞": ("精密电子半导体芯片", "行政法务合规风控", "时尚设计公关与创意商业"),
    "天府": ("资产管理与商业地产运营", "稳健型国央企核心管理", "平台型供应链总控"),
    "太阴": ("不动产投资与长线资管", "美妆母婴大消费品牌", "财务审计与高净值财富管理"),
    "贪狼": ("新消费营销与社交商业", "泛娱乐传媒演艺公关", "教育培训与跨界资源撮合"),
    "巨门": ("知识产权与诉讼律师", "医学检验与专科诊疗", "知识付费讲师与深度咨询"),
    "天相": ("高端人力资源与猎头", "政商公关协调与法务契约", "品牌视觉设计与认证机构"),
    "天梁": ("医药生物研发与临床医疗", "审计风控纪检监察", "高教科研与资深专家顾问"),
    "七杀": ("硬科技硬件研发制造", "独立铁血创业与开疆拓土", "危机重整与特种工程"),
    "破军": ("颠覆式新赛道创业", "产品研发革新与先锋建筑", "跨境电商爆品与流量破局"),
}


class LiangLifeChronicleEngine:
    """生成《一生感情正缘全传》《一生财富大限流年流月全传》《八十年命运拐点总表》的确定性引擎。"""

    def __init__(
        self,
        chart: Chart,
        inference_result: dict[str, Any] | None = None,
        temporal_cfg: TemporalConfig | None = None,
    ):
        self.chart = chart
        self.inf_eng = LiangInferenceEngine(chart)
        self.inf = inference_result or self.inf_eng.run_all()
        self.tcfg = temporal_cfg or TemporalConfig()
        self.temp_eng = LiangTemporalEngine(chart, self.inf_eng, self.tcfg)
        self.pw = self.inf["calibration"]["palace_weights"]
        self.gender = chart.birth.gender
        self.spouse_term = "妻子" if self.gender == "男" else "丈夫"

    # ------------------------------------------------------------------
    # 辅助：获取某宫主星（含空宫借对宫）与辅煞桃花星
    # ------------------------------------------------------------------
    def _palace_star_bundle(self, branch: str) -> dict[str, Any]:
        pal = self.chart.palaces[branch]
        majors = [s.name for s in pal.stars if s.kind == "major"]
        borrowed = False
        if not majors:
            opp = C.opposite(branch)
            majors = [s.name for s in self.chart.palaces[opp].stars if s.kind == "major"]
            borrowed = True
        all_names = [s.name for s in pal.stars]
        peach = [x for x in all_names if x in ("红鸾", "天喜", "天姚", "咸池", "文昌", "文曲", "贪狼", "廉贞")]
        ausp = [x for x in all_names if x in ("左辅", "右弼", "天魁", "天钺", "文昌", "文曲", "禄存", "天官", "天福")]
        sha = [x for x in all_names if x in ("擎羊", "陀罗", "火星", "铃星", "地空", "地劫", "天刑", "孤辰", "寡宿")]
        return {
            "majors": majors,
            "borrowed": borrowed,
            "all_stars": all_names,
            "peach_stars": peach,
            "ausp_stars": ausp,
            "sha_stars": sha,
            "stem": pal.stem,
        }

    # ==================================================================
    # 第一大卷：《一生感情经历 · 正缘配偶全息画像 · 双向桃花应期全传》
    # ==================================================================
    def build_love_chronicle(self, start_year: int | None = None, years_span: int = 15) -> dict[str, Any]:
        base_year = int(start_year or Date.today().year)
        fu_b = self.inf_eng.branch_of["夫妻"]
        ming_b = self.chart.soul
        fude_b = self.inf_eng.branch_of["福德"]
        zi_b = self.inf_eng.branch_of["子女"]
        qian_b = self.inf_eng.branch_of["迁移"]
        guan_b = self.inf_eng.branch_of["官禄"]

        fu_bundle = self._palace_star_bundle(fu_b)
        opp_bundle = self._palace_star_bundle(guan_b)
        primary_stars = fu_bundle["majors"] or ["天相"]

        # 1. 正缘配偶六维全息画像
        looks, tempers, careers, ages = [], [], [], []
        for st in primary_stars:
            meta = SPOUSE_STAR_PORTRAITS.get(st, SPOUSE_STAR_PORTRAITS["天相"])
            looks.append(f"【{st}{'（借对宫官禄星象）' if fu_bundle['borrowed'] else ''}】{meta['look']}")
            tempers.append(f"【{st}】{meta['temper']}")
            careers.append(meta["career"])
            ages.append(meta["age_hint"])

        extra_look = []
        if "文昌" in fu_bundle["all_stars"] or "文曲" in fu_bundle["all_stars"]:
            extra_look.append("夫妻宫同坐昌曲文星，更添书卷才气、眉目清秀、谈吐文雅讲究")
        if "红鸾" in fu_bundle["all_stars"] or "天喜" in fu_bundle["all_stars"] or "天喜" in opp_bundle["all_stars"]:
            extra_look.append("夫妻线逢红鸾天喜交会，正缘颜值出众、笑容甜美讨喜、极具正统姻缘仪式感")
        if fu_bundle["sha_stars"]:
            extra_look.append(f"宫内兼见{'/'.join(fu_bundle['sha_stars'])}，眉眼带几分英气或倔强棱角")

        # 夫妻宫四化飞星（配偶心向） vs 命宫/福德四化飞星（命主心向）
        fu_fl = {h: self.inf_eng.palace_edges[(fu_b, h)] for h in ("禄", "权", "科", "忌")}
        ming_fl = {h: self.inf_eng.palace_edges[(ming_b, h)] for h in ("禄", "权", "科", "忌")}
        fude_fl = {h: self.inf_eng.palace_edges[(fude_b, h)] for h in ("禄", "权", "科", "忌")}

        dynamics_parts = [
            f"① {self.spouse_term}宫【{fu_bundle['stem']}{fu_b}】飞【{fu_fl['禄'].star}禄】入本命【{fu_fl['禄'].target_palace}】、飞【{fu_fl['权'].star}权】入【{fu_fl['权'].target_palace}】、飞【{fu_fl['科'].star}科】入【{fu_fl['科'].target_palace}】、飞【{fu_fl['忌'].star}忌】入【{fu_fl['忌'].target_palace}】。"
        ]
        if fu_fl["禄"].target_palace in ("命宫", "疾厄", "福德", "田宅", "财帛") or fu_fl["科"].target_palace in ("命宫", "疾厄", "福德"):
            dynamics_parts.append(
                f"② 【配偶真心向我之铁证】：{self.spouse_term}干化吉（{fu_fl['禄'].star}禄/{fu_fl['科'].star}科）入我命福疾财核心宫，代表正缘真心欣赏你的才干气度，对外极给足你面子，是能旺家助运的体面伴侣。"
            )
        if fu_fl["忌"].target_palace == "疾厄":
            dynamics_parts.append(
                f"③ 【粘人入体之忌】：{self.spouse_term}飞{fu_fl['忌'].star}忌入你疾厄身体位，代表对方极度在乎并依恋你的身体与日常起居，占有欲与管束心藏在温柔之下；"
                + (
                    f"妙在你命宫丁/本干恰好飞{ming_fl['禄'].star}禄入疾厄迎接此忌，主你对{self.spouse_term}极宠溺包容，唯同居日久须防生活细节唠叨磨心。"
                    if ming_fl["禄"].target_palace == "疾厄"
                    else "相处久了宜给彼此留出独立透气空间，勿因起居小事较真。"
                )
            )
        elif fu_fl["忌"].target_palace in ("命宫", "福德"):
            dynamics_parts.append(
                f"③ 【深情执着之忌】：{self.spouse_term}化忌入你{fu_fl['忌'].target_palace}，属「欠债式深缘」，对方把你看得极重、爱恨皆深，切忌冷暴力敷衍。"
            )
        elif fu_fl["忌"].target_branch in (C.opposite(ming_b), C.opposite(fu_b), C.opposite(fude_b)):
            dynamics_parts.append(
                f"③ 【冲体摩擦警示】：{self.spouse_term}化{fu_fl['忌'].star}忌落{fu_fl['忌'].target_palace}形成对冲，婚后核心摩擦集中在事业忙碌冷落或价值观碰撞，宜聚少离多、财务契约分明以化煞。"
            )

        # 检查官禄或外宫是否化忌入夫妻
        guan_ji = self.inf_eng.palace_edges[(guan_b, "忌")]
        if guan_ji.target_branch == fu_b:
            dynamics_parts.append(
                f"④ 【事业文书忌入夫妻】：官禄宫飞【{guan_ji.star}忌】直入夫妻宫，年轻求学立业期极易因学业/工作繁忙、异地调动或一纸契约误会冲击感情，务必先立业后成家！"
            )

        m_topic = self.inf["topics"]["marriage"]
        m_sf = self.inf["special_formulas"].get("marriage_and_peach_blossom", [])
        late_marriage_needed = m_topic["inauspicious"]["max_ji_count"] >= 3 or guan_ji.target_branch == fu_b

        spouse_portrait = {
            "palace_header": f"夫妻宫坐【{fu_bundle['stem']}{fu_b}】 · 主星：{'、'.join(primary_stars)} · 同宫辅曜：{'、'.join(fu_bundle['all_stars']) or '清纯少杂'}",
            "appearance_and_figure": "；".join(looks + extra_look) + "。",
            "personality_and_temperament": "；".join(tempers) + f"。且夫妻宫禄链串达 {self.inf_eng.solve_lu_chain('palace:夫妻')['lu_count']} 禄，内心具备福泽厚道底色。",
            "family_and_career": (
                f"家世教养端正（{'见天官天福/昌曲魁钺吉星加持，书香或殷实清白门第' if fu_bundle['ausp_stars'] else '自立自强实干家庭'}）；"
                f"最契合职业方向：{'；'.join(careers)}。"
            ),
            "age_gap_and_origin": (
                f"{'；'.join(ages)}。结识渠道以【{'校友同窗/文书考试/专业职场协作' if ('文昌' in fu_bundle['all_stars'] or fu_fl['科'].target_palace == '命宫') else '行业社交圈/异地差旅/朋友引荐'}】最为应验。"
            ),
            "interaction_dynamics": " ".join(dynamics_parts),
            "marriage_timing_rule": (
                f"婚姻总格【{m_topic['pattern_grade']}】（吉化最高 {m_topic['auspicious']['max_lu_chain']} 禄 / 凶化最高 {m_topic['inauspicious']['max_ji_count']} 忌）。"
                + (
                    "铁律定断：【必须晚婚（建议 27–31 岁思想与事业成熟后再领证成家）+ 婚后各自保有独立事业差旅空间（应掉聚少离多缓冲象）】，切忌 24 岁前冲动早婚，晚婚则四禄厚福救应、偕老稳固！"
                    if late_marriage_needed
                    else "先天夫妻宫气机平和顺遂，25–30 岁逢流年红鸾或流夫化禄科入命即可顺势成家。"
                )
            ),
        }

        # 2. 先天桃花基因剖析
        zi_bundle = self._palace_star_bundle(zi_b)
        qian_bundle = self._palace_star_bundle(qian_b)
        zi_lu_chain = self.inf_eng.solve_lu_chain("palace:子女")
        peach_notes = [
            f"【外在异性磁力（迁移/官禄）】：迁移宫坐{'、'.join(qian_bundle['all_stars'])}，官禄宫坐{'、'.join(opp_bundle['all_stars'])}——"
            + (
                "命带天姚/咸池/文曲/红鸾天喜星群，属于典型『外冷内热、出门自带高阶异性吸引力』体质，一生不缺主动示好或暗生情愫之桃花。"
                if (qian_bundle["peach_stars"] or opp_bundle["peach_stars"] or fu_bundle["peach_stars"])
                else "气质端方清朗，桃花重质不重量，多在深度共事相知后日久生情。"
            ),
            f"【恋爱与露水桃花位（子女宫 {zi_bundle['stem']}{zi_b}）】：坐{'、'.join(zi_bundle['majors'])}，飞化串连 {zi_lu_chain['lu_count']} 禄"
            + (
                f"，且子女宫自化忌出（{self.inf_eng.palace_edges[(zi_b, '忌')].star}忌）——婚前易有热烈但来去匆匆之阶段性恋情；婚后三十岁事业起飞后极易遭遇职场/社交主动贴靠之外缘桃花，务必守住边界以护正缘财库！"
                if self.pw[zi_b]["self_ji"]
                else "，恋爱互动真诚投入，重实质陪伴。"
            ),
        ]
        for item in m_sf:
            peach_notes.append(f"【原典专论命中 · {item['code']}】：{item['verdict']}")

        # 3. 一生八大限感情经历剧本（从第1大限到第8大限）
        decadal_love: list[dict[str, Any]] = []
        birth_y = self.chart.birth.lunar_year
        for idx, (lo, hi, bi) in enumerate(self.temp_eng.decadal_ranges[:8], start=1):
            db = C.BRANCHES[bi]
            dstem = self.chart.palaces[db].stem
            pmap = {C.shift(db, -i): C.PALACE_NAMES[i] for i in range(12)}
            da_fu_b = C.shift(db, -C.PALACE_NAMES.index("夫妻"))
            da_pu_b = C.shift(db, -C.PALACE_NAMES.index("仆役"))
            da_tian_b = C.shift(db, -C.PALACE_NAMES.index("田宅"))

            d_fl = {h: self.inf_eng.palace_edges[(db, h)] for h in ("禄", "权", "科", "忌")}
            df_fl = {h: self.inf_eng.palace_edges[(da_fu_b, h)] for h in ("禄", "权", "科", "忌")}
            d_ji_in_dafu = (d_fl["忌"].target_branch == da_fu_b) or (d_fl["忌"].target_branch == C.opposite(da_fu_b))
            dafu_sit_birth_ji = self.pw[da_fu_b]["sit_ji_sources"] >= 1
            dafu_lu_to_me = df_fl["禄"].target_branch in (db, ming_b, fude_b, da_pu_b) or df_fl["科"].target_branch in (db, ming_b)

            y0, y1 = birth_y + lo - 1, birth_y + hi - 1
            d_lu_qu_desc = (
                f"飞【{d_fl['禄'].star}禄+{d_fl['权'].star}权】同入【本命{d_fl['禄'].target_palace}】"
                if d_fl["禄"].target_branch == d_fl["权"].target_branch
                else f"飞【{d_fl['禄'].star}禄】入【本命{d_fl['禄'].target_palace}】、飞【{d_fl['权'].star}权】入【本命{d_fl['权'].target_palace}】"
            )
            if idx == 1:
                fu_stem = self.chart.palaces[fu_b].stem
                fu_lu = self.inf_eng.palace_edges[(fu_b, "禄")]
                fu_ji = self.inf_eng.palace_edges[(fu_b, "忌")]
                stage = "少小限寄夫妻宫 · 家庭学业为主"
                script = (
                    f"原盘标第一大限【{dstem}{db}（命宫）】，依梁派『少小限寄夫妻宫、立父母宫为太极』铁律，实寄【夫妻宫 {fu_stem}{fu_b}】"
                    f"（飞{fu_lu.star}禄入本命{fu_lu.target_palace}、飞{fu_ji.star}忌入本命{fu_ji.target_palace}）。"
                    f"尚处童年求学成长期，感情仅为同窗纯谊，重心全在读书启蒙与性格塑形。"
                )
            elif hi <= 16:
                stage = "青涩少年 · 家庭学业为主"
                script = (
                    f"本限行【{dstem}{db}（本命{self.inf_eng.name_of[db]}）】，尚处求学成长期。"
                    f"感情仅为懵懂好感或同窗纯谊，重心全在读书启蒙与性格塑形。"
                )
            elif lo <= 24 and (d_ji_in_dafu or dafu_sit_birth_ji):
                stage = "青春磨砺限 · 易遇单向/异地/拧巴恋情（严忌早婚）"
                script = (
                    f"本限行【{dstem}{db}（本命{self.inf_eng.name_of[db]}）】，大限夫妻宫落【{self.chart.palaces[da_fu_b].stem}{da_fu_b}（本命{self.inf_eng.name_of[da_fu_b]}）】。"
                    f"大命{dstem}干飞【{d_fl['忌'].star}忌】直入【本命{d_fl['忌'].target_palace}/大限{pmap[d_fl['忌'].target_branch]}】"
                    f"{'（正中大限夫妻线且叠原局忌星！）' if d_ji_in_dafu else ''}，大夫飞【{df_fl['忌'].star}忌】入大限{pmap[df_fl['忌'].target_branch]}。"
                    f"这十年虽有校园/社交心动桃花（尤其大命权科照动之年），但极易出现『喜欢的人时机不对、异地求学分隔、嘴硬内耗或谈谈分分』之成长痛，属历练心智之阶段性恋情，绝不可在此限冲动领证早婚！"
                )
            elif 22 <= lo <= 36 and (da_fu_b in (ming_b, fu_b, fude_b, self.inf_eng.branch_of["财帛"]) or dafu_lu_to_me):
                stage = "正缘成家黄金大限 · 双向同频共筑家业"
                script = (
                    f"本限行【{dstem}{db}（本命{self.inf_eng.name_of[db]}）】，大限夫妻宫踏【{self.chart.palaces[da_fu_b].stem}{da_fu_b}（本命{self.inf_eng.name_of[da_fu_b]}）】，"
                    f"大限田宅踏【本命{self.inf_eng.name_of[da_tian_b]}】！大命{d_lu_qu_desc}，"
                    f"大夫飞【{df_fl['禄'].star}禄】入大限{pmap[df_fl['禄'].target_branch]}、飞【{df_fl['科'].star}科】入大限{pmap[df_fl['科'].target_branch]}。"
                    f"『大夫叠命福夫妻核心线』，摆脱早年青涩拧巴，遇到真正三观契合、能彼此成就事业与家庭的正缘{self.spouse_term}，是谈婚论嫁、置产成家、生儿育女之人生黄金十年！"
                )
            elif 35 <= lo <= 55:
                stage = "中年婚姻深耕限 · 事业家庭双挑与外缘定力考验"
                script = (
                    f"本限行【{dstem}{db}（本命{self.inf_eng.name_of[db]}）】，大限夫妻坐【{self.chart.palaces[da_fu_b].stem}{da_fu_b}（本命{self.inf_eng.name_of[da_fu_b]}）】。"
                    f"大命飞{d_fl['禄'].star}禄入本命{d_fl['禄'].target_palace}、飞{d_fl['忌'].star}忌入本命{d_fl['忌'].target_palace}；"
                    f"大夫飞{df_fl['禄'].star}禄入大限{pmap[df_fl['禄'].target_branch]}、飞{df_fl['忌'].star}忌入大限{pmap[df_fl['忌'].target_branch]}。"
                    f"此十年事业社交达高峰，外在应酬与异性欣赏增多，务须防范因工作忙碌冷落伴侣或外缘干扰，宜多共同置产旅行稳固夫妻同心。"
                )
            else:
                stage = "晚景偕老 · 天伦安养限"
                script = (
                    f"本限行【{dstem}{db}（本命{self.inf_eng.name_of[db]}）】，大夫坐【本命{self.inf_eng.name_of[da_fu_b]}】。"
                    f"夫妻重心转向健康互助、含饴弄孙与精神清修陪伴，宜温和宽容、少翻旧账。"
                )

            decadal_love.append({
                "decade_index": idx,
                "age_range": f"{lo}–{hi}岁",
                "year_range": f"{y0}–{y1}年",
                "decadal_palace": f"{dstem}{db}（叠本命{self.inf_eng.name_of[db]}）",
                "decadal_spouse_palace": f"{self.chart.palaces[da_fu_b].stem}{da_fu_b}（叠本命{self.inf_eng.name_of[da_fu_b]}）",
                "stage_label": stage,
                "narrative": script,
            })

        # 4. 逐年（15年）双向感情 vs 单向拉扯精准雷达 + 最佳流月定位
        annual_radar: list[dict[str, Any]] = []
        for yr in range(base_year, base_year + years_span):
            snap = self.temp_eng.analyze_date(Date(yr, 6, 15))
            pos = snap["positions"]
            dec = pos["decadal"]
            ann = pos["annual"]
            ab = ann["soul_branch"]
            db = dec["soul_branch"]
            age = snap["virtual_age"]
            ygz = snap["calendar"]["year_ganzhi"]
            ann_pmap = ann["palace_map"]
            dec_pmap = dec["palace_map"]

            liu_fu_b = C.shift(ab, -C.PALACE_NAMES.index("夫妻"))
            liu_pu_b = C.shift(ab, -C.PALACE_NAMES.index("仆役"))
            liu_zi_b = C.shift(ab, -C.PALACE_NAMES.index("子女"))
            liu_tian_b = C.shift(ab, -C.PALACE_NAMES.index("田宅"))
            liu_fude_b = C.shift(ab, -C.PALACE_NAMES.index("福德"))
            da_fu_b = C.shift(db, -C.PALACE_NAMES.index("夫妻"))

            lm_fl = {h: self.inf_eng.palace_edges[(ab, h)] for h in ("禄", "权", "科", "忌")}
            lf_fl = {h: self.inf_eng.palace_edges[(liu_fu_b, h)] for h in ("禄", "权", "科", "忌")}
            lp_fl = {h: self.inf_eng.palace_edges[(liu_pu_b, h)] for h in ("禄", "权", "科", "忌")}
            lfd_fl = {h: self.inf_eng.palace_edges[(liu_fude_b, h)] for h in ("禄", "权", "科", "忌")}

            # 计算【我向对方（Out）】与【对方向我（In）】双向吉化互飞证据
            me_to_partner_signals: list[str] = []
            partner_to_me_signals: list[str] = []
            marriage_lock_signals: list[str] = []
            friction_signals: list[str] = []

            partner_targets = {liu_fu_b, liu_pu_b, liu_zi_b, fu_b, da_fu_b}
            me_targets = {ab, liu_fude_b, C.shift(ab, -C.PALACE_NAMES.index("疾厄")), ming_b, fude_b, db}

            for h in ("禄", "权", "科"):
                e = lm_fl[h]
                if e.target_branch in partner_targets:
                    me_to_partner_signals.append(f"流命飞{e.star}{h}入流{ann_pmap[e.target_branch]}(本{e.target_palace})")
                e_fd = lfd_fl[h]
                if e_fd.target_branch in {liu_fu_b, fu_b, da_fu_b}:
                    me_to_partner_signals.append(f"流福飞{e_fd.star}{h}入流{ann_pmap[e_fd.target_branch]}")

            for src_label, fl_map in (("流夫", lf_fl), ("流交", lp_fl)):
                for h in ("禄", "权", "科"):
                    e = fl_map[h]
                    if e.target_branch in me_targets:
                        partner_to_me_signals.append(f"{src_label}飞{e.star}{h}入流{ann_pmap[e.target_branch]}(本{e.target_palace})")

            # 严格区分本命红鸾/天喜与流年红鸾/天喜三种独立判定（《紫微斗数捷览》卯起子年逆行红鸾，对宫天喜）
            natal_luan_b = C.BRANCHES[(3 - C.BRANCHES.index(self.chart.year_ganzhi[1])) % 12]
            natal_xi_b = C.opposite(natal_luan_b)
            ann_luan_b = C.BRANCHES[(3 - C.BRANCHES.index(ygz[1])) % 12]
            ann_xi_b = C.opposite(ann_luan_b)

            if ann_luan_b == natal_luan_b:
                marriage_lock_signals.append(f"流年红鸾与本命红鸾双鸾重合于【{natal_luan_b}】")
            if ab == natal_luan_b:
                marriage_lock_signals.append(f"流命踏本命红鸾【{natal_luan_b}】（当年流年红鸾在{ann_luan_b}）")
            elif ab == natal_xi_b:
                marriage_lock_signals.append(f"流命踏本命天喜【{natal_xi_b}】对冲本命红鸾【{natal_luan_b}】（当年流年红鸾在{ann_luan_b}）")
            if ab == fu_b or liu_fu_b == fu_b or liu_tian_b == fu_b:
                marriage_lock_signals.append(f"流年命/夫/田叠本命夫妻宫【{fu_b}】")
            if ann_luan_b in (ab, liu_fu_b) or ann_xi_b in (ab, liu_fu_b):
                marriage_lock_signals.append(f"流年红鸾({ann_luan_b})/天喜({ann_xi_b})飞临流命或流夫")
            if liu_fu_b == da_fu_b or (ab == ming_b and liu_fu_b == fu_b):
                marriage_lock_signals.append("本命·大限·流年夫妻宫天地人叠影同频")
            if lf_fl["禄"].target_branch == C.shift(ab, -C.PALACE_NAMES.index("父母")) or lf_fl["权"].target_branch == C.shift(ab, -C.PALACE_NAMES.index("父母")):
                marriage_lock_signals.append("流夫化禄权入流年父母（双方见家长、订婚领证之正统喜讯象）")

            # 单向执念/冲克检测
            if lm_fl["忌"].target_branch in {liu_fu_b, da_fu_b, fu_b}:
                friction_signals.append(f"流命飞{lm_fl['忌'].star}忌直入流{ann_pmap[lm_fl['忌'].target_branch]}(大{dec_pmap[lm_fl['忌'].target_branch]})")
            if lf_fl["忌"].target_branch in {C.opposite(ab), C.opposite(ming_b), ab}:
                friction_signals.append(f"流夫飞{lf_fl['忌'].star}忌冲克流命/本命")
            if self.pw[liu_fu_b]["sit_ji_sources"] >= 2:
                friction_signals.append(f"流年夫妻宫踏原盘多忌高压位【{liu_fu_b}】")

            is_early_blocked_decade = age <= 24 and (self.pw[da_fu_b]["sit_ji_sources"] >= 1)
            bi_score = len(me_to_partner_signals) * 1.6 + len(partner_to_me_signals) * 1.8 + len(marriage_lock_signals) * 2.0 - len(friction_signals) * 1.7

            if age >= 25 and marriage_lock_signals and partner_to_me_signals and len(friction_signals) <= 1:
                rel_tag = "🌟 顶级双向正缘 · 谈婚论嫁/成家锁定年"
                mode_code = "MARRIAGE_LOCK"
            elif me_to_partner_signals and partner_to_me_signals and bi_score >= 2.2:
                rel_tag = "💞 强双向奔赴 · 情投意合热恋脱单年"
                mode_code = "STRONG_BIDIRECTIONAL"
            elif partner_to_me_signals and bi_score >= 0.8:
                rel_tag = "🌸 双向好感升温 · 社交心动结缘年"
                mode_code = "MILD_BIDIRECTIONAL"
            elif friction_signals and (not partner_to_me_signals or bi_score < 0):
                rel_tag = "⚡ 单向执念/现实受阻 · 宜专心学业事业年"
                mode_code = "ONE_SIDED_OR_FRICTION"
            else:
                rel_tag = "🌿 细水长流 · 随缘社交沉淀年"
                mode_code = "NEUTRAL_STEADY"

            # 当年流夫星象 -> 当年所遇对象具体特质
            lf_bundle = self._palace_star_bundle(liu_fu_b)
            lf_main = lf_bundle["majors"][0] if lf_bundle["majors"] else "天相"
            lf_meta = SPOUSE_STAR_PORTRAITS.get(lf_main, SPOUSE_STAR_PORTRAITS["天相"])
            this_year_partner = f"流夫坐【{lf_bundle['stem']}{liu_fu_b}（{'/'.join(lf_bundle['majors'])}）】：当年有缘接触的异性多具「{lf_meta['look'][:28]}，性格{lf_meta['temper'][:28]}」之特质。"

            # O(12) 快速扫描当年最旺感情/双向互动的 Top 3 流月窗口
            m_candidates: list[tuple[float, str]] = []
            seen_lmonths: set[tuple[int, int]] = set()
            for sol_m in range(1, 13):
                msnap = self.temp_eng.analyze_date(Date(yr, sol_m, 15))
                mcal = msnap["calendar"]
                lm_key = (int(mcal["lunar_year"]), int(mcal["lunar_month"]))
                if lm_key in seen_lmonths:
                    continue
                seen_lmonths.add(lm_key)
                mp = msnap["positions"]["monthly"]
                mb = mp.get("soul_branch")
                if not mb or not mp.get("available"):
                    continue
                m_lu = self.inf_eng.palace_edges[(mb, "禄")]
                m_ke = self.inf_eng.palace_edges[(mb, "科")]
                m_ji = self.inf_eng.palace_edges[(mb, "忌")]
                ms = 0.0
                if mb in (fu_b, liu_fu_b, liu_pu_b, liu_zi_b, ming_b):
                    ms += 1.8
                if m_lu.target_branch in (fu_b, liu_fu_b, ming_b, ab, liu_pu_b):
                    ms += 2.2
                if m_ke.target_branch in (fu_b, liu_fu_b, ming_b, ab):
                    ms += 1.2
                if m_ji.target_branch in (fu_b, liu_fu_b, C.opposite(fu_b), C.opposite(liu_fu_b)):
                    ms -= 2.0
                m_candidates.append((ms, f"农历{mcal['lunar_month']:02d}月（约公历{yr}-{sol_m:02d}月，流月踏{mb}飞{m_lu.star}禄入本{m_lu.target_palace}）"))
            m_candidates.sort(key=lambda x: x[0], reverse=True)
            best_months = [x[1] for x in m_candidates[:3]]

            concrete_summary = (
                f"{yr}年（{ygz} · 虚岁{age}岁，行{db}宫大限）：{rel_tag}。"
                f"【我方心向】：{'；'.join(me_to_partner_signals) if me_to_partner_signals else '本年心思偏重个人学业事业，主动出击欲不强'}；"
                f"【对方回应】：{'；'.join(partner_to_me_signals) if partner_to_me_signals else '对方态度偏慢热含蓄或受现实距离牵制'}。"
                + (f"【成家喜讯】：{'；'.join(marriage_lock_signals)}！" if marriage_lock_signals else "")
                + (f"【阻力提醒】：{'；'.join(friction_signals)}（{'尚在早限磨砺期，重在恋爱体验与共同成长，勿急谈婚嫁' if is_early_blocked_decade else '相处忌逞口舌意气'}）。" if friction_signals else "")
            )

            annual_radar.append({
                "year": yr,
                "ganzhi": ygz,
                "virtual_age": age,
                "decadal_branch": db,
                "annual_branch": ab,
                "annual_spouse_branch": liu_fu_b,
                "mode_code": mode_code,
                "relationship_tag": rel_tag,
                "bidirectional_score": round(bi_score, 2),
                "me_to_partner": me_to_partner_signals,
                "partner_to_me": partner_to_me_signals,
                "marriage_signals": marriage_lock_signals,
                "friction_signals": friction_signals,
                "partner_traits_this_year": this_year_partner,
                "best_lunar_months": best_months,
                "concrete_verdict": concrete_summary,
            })

        strong_bi_years = [r["year"] for r in annual_radar if r["mode_code"] in ("STRONG_BIDIRECTIONAL", "MARRIAGE_LOCK")]
        marriage_years = [r["year"] for r in annual_radar if r["mode_code"] == "MARRIAGE_LOCK"]

        return {
            "spouse_term": self.spouse_term,
            "spouse_portrait": spouse_portrait,
            "peach_blossom_dna": peach_notes,
            "decadal_love_chapters": decadal_love,
            "annual_love_radar": annual_radar,
            "key_bidirectional_years": strong_bi_years,
            "key_marriage_lock_years": marriage_years,
        }

    # ==================================================================
    # 第二大卷：《一生财富格局 · 具体搞钱赛道 · 大限流年流月发财全传》
    # ==================================================================
    def build_wealth_chronicle(self, focus_year: int | None = None, years_span: int = 12) -> dict[str, Any]:
        f_year = int(focus_year or Date.today().year)
        cai_b = self.inf_eng.branch_of["财帛"]
        tian_b = self.inf_eng.branch_of["田宅"]
        xiong_b = self.inf_eng.branch_of["兄弟"]
        guan_b = self.inf_eng.branch_of["官禄"]
        fude_b = self.inf_eng.branch_of["福德"]
        zi_b = self.inf_eng.branch_of["子女"]
        ming_b = self.chart.soul

        cai_bundle = self._palace_star_bundle(cai_b)
        guan_bundle = self._palace_star_bundle(guan_b)
        ming_bundle = self._palace_star_bundle(ming_b)

        w_topic = self.inf["topics"]["wealth"]
        c_topic = self.inf["topics"]["career"]
        birth_lu_chain = self.inf_eng.solve_lu_chain("birth")
        cai_lu_chain = self.inf_eng.solve_lu_chain("palace:财帛")

        # 1. 具体适配行业与搞钱模式推导
        industries: list[str] = []
        for st in dict.fromkeys(cai_bundle["majors"] + guan_bundle["majors"] + ming_bundle["majors"]):
            for ind in CAREER_INDUSTRY_MAP.get(st, ()):
                if ind not in industries:
                    industries.append(ind)

        has_wutan = set(cai_bundle["majors"]) == {"武曲", "贪狼"} or set(ming_bundle["majors"]) == {"武曲", "贪狼"}
        max_lu = max(w_topic["auspicious"]["max_lu_chain"], c_topic["auspicious"]["max_lu_chain"], birth_lu_chain["lu_count"])
        max_ji = w_topic["inauspicious"]["max_ji_count"]

        if max_lu >= 4 and c_topic["inauspicious"]["max_ji_count"] <= 2:
            ceiling = "【大富实业/高阶掌权格（先天 4 禄贯通财官，三十岁后财富层级跃升显著）】"
        elif max_lu >= 3 and max_ji <= 2:
            ceiling = "【富裕厚实格（三禄催财入库，稳步晋升中高层或独立殷实致富）】"
        elif max_lu >= 3 and max_ji >= 3:
            ceiling = "【大开大合·先破后立富格（赚钱爆发力极强，唯现金库曾逢多忌冲击，必须靠买房锁库守财）】"
        else:
            ceiling = "【稳健专业小康格（凭硬核一技之长与正职深耕稳步积富）】"

        # 合伙与漏财黑洞检测
        xiong_vuln = self.pw[xiong_b]["vulnerability_index"]
        zi_self_ji = self.pw[zi_b]["self_ji"]
        leak_traps = []
        if xiong_vuln >= 5.0:
            leak_traps.append(f"兄弟现金库位【{xiong_b}】脆弱度高达 {xiong_vuln}（坐忌或受冲）：终身严禁大额现金外借、严禁替亲友作担保，账面不宜留过多流动闲钱，一赚到大钱立即转为不动产或稳健硬资产锁库")
        if zi_self_ji:
            leak_traps.append(f"子女合伙交际位【{zi_b}】见自化忌出：切忌与朋友平股盲目合伙开店投资，防下属/合伙人损耗或因桃花娱乐破财")
        if not leak_traps:
            leak_traps.append("财库结构相对严密，唯流年逢忌冲财帛/田宅之年忌加杠杆投机")

        yz = self.inf["calibration"]["yangzhai_layout"]
        d3_start = self.temp_eng.decadal_ranges[2][0] if len(self.temp_eng.decadal_ranges) >= 3 else 25
        d4_start = self.temp_eng.decadal_ranges[3][0] if len(self.temp_eng.decadal_ranges) >= 4 else 35
        wutan_lu_tag = "化禄" if self.chart.sihua.get("禄") in ("贪狼", "武曲") else "同度"
        wealth_blueprint = {
            "wealth_ceiling_grade": ceiling,
            "core_wealth_stars": (
                f"命坐{'/'.join(ming_bundle['majors'])}，财帛坐{'/'.join(cai_bundle['majors'])}，官禄坐{'/'.join(guan_bundle['majors'])}"
                + (f"（成『武贪墓库{wutan_lu_tag}』三合富格，{d3_start}岁第三大限蓄势、{d4_start}岁第四大限后实业商业大发！）" if has_wutan else "")
            ),
            "money_making_mode": (
                f"【前期凭硬核专业/名校大平台立身，{d3_start}岁入第三大限筑基、{d4_start}岁入第四大限后转入独资掌权或高客单价实业变现】。"
                if w_topic["auspicious"]["strict_ti_yong_max_lu"] >= 3 or c_topic["auspicious"]["max_lu_chain"] >= 3
                else "【深耕体制/大型机构核心技术与管理岗，辅以稳健长线资产配置】。"
            ),
            "best_industries": industries[:8],
            "partnership_verdict": (
                "【严禁平股合伙 · 只宜独资控股或纯业务分润】：子女/兄弟合伙线带忌，合作只可签明晰项目分账合同，绝不可把公司公章与财务大权交给外人。"
                if (zi_self_ji or xiong_vuln >= 5.0)
                else "【可择贵人良伴协同创业】：交友兄弟线气机清正，适合优势互补合作。"
            ),
            "wealth_leak_traps": leak_traps,
            "asset_storage_strategy": (
                "锁库策略：每逢大笔进账即购置核心城市优质房产/商铺或长期国债金条（以置产应掉田宅耗动）；"
                + "办公桌与阳宅立向催财首选【"
                + ("、".join((yz.get("yang_facing_recommendations") or [])[:3]) or f"{self.chart.soul}方(命禄旺位)、{self.chart.palace_of_star(self.chart.sihua['禄']) or self.chart.soul}方(生年禄财位)")
                + "】，避开【"
                + ("、".join((yz.get("taboo_facing_warnings") or [])[:2]) or "生年忌冲方")
                + "】。"
            ),
        }

        # 2. 一生八大限财富与事业阶梯全传
        decadal_wealth: list[dict[str, Any]] = []
        birth_y = self.chart.birth.lunar_year
        for idx, (lo, hi, bi) in enumerate(self.temp_eng.decadal_ranges[:8], start=1):
            db = C.BRANCHES[bi]
            dstem = self.chart.palaces[db].stem
            pmap = {C.shift(db, -i): C.PALACE_NAMES[i] for i in range(12)}
            da_cai_b = C.shift(db, -C.PALACE_NAMES.index("财帛"))
            da_guan_b = C.shift(db, -C.PALACE_NAMES.index("官禄"))
            da_tian_b = C.shift(db, -C.PALACE_NAMES.index("田宅"))

            d_fl = {h: self.inf_eng.palace_edges[(db, h)] for h in ("禄", "权", "科", "忌")}
            dc_fl = {h: self.inf_eng.palace_edges[(da_cai_b, h)] for h in ("禄", "权", "科", "忌")}
            dg_fl = {h: self.inf_eng.palace_edges[(da_guan_b, h)] for h in ("禄", "权", "科", "忌")}
            y0, y1 = birth_y + lo - 1, birth_y + hi - 1

            lu_in_wealth = d_fl["禄"].target_palace in ("财帛", "田宅", "官禄", "兄弟", "命宫") or dc_fl["禄"].target_palace in ("命宫", "财帛", "田宅", "兄弟")
            d_lu_qu_w = (
                f"飞【{d_fl['禄'].star}禄+{d_fl['权'].star}权】同入【本命{d_fl['禄'].target_palace}（大限{pmap[d_fl['禄'].target_branch]}）】"
                if d_fl["禄"].target_branch == d_fl["权"].target_branch
                else f"飞【{d_fl['禄'].star}禄】入【本命{d_fl['禄'].target_palace}（大限{pmap[d_fl['禄'].target_branch]}）】、飞【{d_fl['权'].star}权】入【本命{d_fl['权'].target_palace}（大限{pmap[d_fl['权'].target_branch]}）】"
            )
            if idx == 1:
                fu_b_w = self.inf_eng.branch_of["夫妻"]
                fu_stem_w = self.chart.palaces[fu_b_w].stem
                fu_lu_w = self.inf_eng.palace_edges[(fu_b_w, "禄")]
                fu_ji_w = self.inf_eng.palace_edges[(fu_b_w, "忌")]
                w_stage = "少小限寄夫妻宫 · 童年家境与启蒙筑基期"
                w_text = (
                    f"原盘标【{dstem}{db}（命宫）】，依梁派少小限铁律实寄【夫妻宫 {fu_stem_w}{fu_b_w}】并立父母宫为太极："
                    f"少小限飞{fu_lu_w.star}禄入本命{fu_lu_w.target_palace}、飞{fu_ji_w.star}忌入本命{fu_ji_w.target_palace}，童年物质供给与学业启蒙以此参断。"
                )
            elif hi <= 22:
                w_stage = "学历镀金与认知筑基期"
                w_text = (
                    f"大限坐【{dstem}{db}（本命{self.inf_eng.name_of[db]}）】，大官坐【本命{self.inf_eng.name_of[da_guan_b]}】。"
                    f"此阶段最大财富即学业文凭与底层专业壁垒；大命飞{d_fl['禄'].star}禄入本命{d_fl['禄'].target_palace}，家庭供给无虞，专注考学深造即可。"
                )
            elif 23 <= lo <= 34:
                w_stage = "第一桶金爆发与事业立身黄金十年" if lu_in_wealth else "职场扎根与原始资本积累十年"
                w_text = (
                    f"大限坐【{dstem}{db}（本命{self.inf_eng.name_of[db]}）】，大财踏【本命{self.inf_eng.name_of[da_cai_b]}】，大官踏【本命{self.inf_eng.name_of[da_guan_b]}】。"
                    f"大命{d_lu_qu_w}，"
                    f"大财飞【{dc_fl['禄'].star}禄】入本命{dc_fl['禄'].target_palace}、大官飞【{dg_fl['禄'].star}禄】入本命{dg_fl['禄'].target_palace}！"
                    f"财官禄权全面点火，出社会或向外拓展极易拿到高薪offer、技术分红或掘得人生第一桶大金！唯大命忌落{d_fl['忌'].target_palace}，签约文书细节须严谨。"
                )
            elif 35 <= lo <= 54:
                w_stage = "资产入库 · 掌权统御与财富巅峰期"
                w_text = (
                    f"大限踏【{dstem}{db}（本命{self.inf_eng.name_of[db]}）】，大财踏【本命{self.inf_eng.name_of[da_cai_b]}】，大田踏【本命{self.inf_eng.name_of[da_tian_b]}】。"
                    f"大命飞{d_fl['禄'].star}禄入本命{d_fl['禄'].target_palace}、飞{d_fl['权'].star}权入本命{d_fl['权'].target_palace}；"
                    f"大财飞{dc_fl['禄'].star}禄入大限{pmap[dc_fl['禄'].target_branch]}。"
                    f"人生事业话语权与不动产规模在此二十年达到顶峰，最利购置核心资产、执掌团队或扩大商业版图；但须严守现金流底线，忌盲目跨界担保。"
                )
            else:
                w_stage = "守库收租 · 稳健传承退养期"
                w_text = (
                    f"大限行【{dstem}{db}（本命{self.inf_eng.name_of[db]}）】，大财飞{dc_fl['禄'].star}禄入本命{dc_fl['禄'].target_palace}、飞{dc_fl['忌'].star}忌入本命{dc_fl['忌'].target_palace}。"
                    f"宜全面收缩高风险实业杠杆，转为租金、分红、稳健票息收入，切忌晚年替晚辈或他人大额背债投资。"
                )

            decadal_wealth.append({
                "decade_index": idx,
                "age_range": f"{lo}–{hi}岁",
                "year_range": f"{y0}–{y1}年",
                "decadal_palace": f"{dstem}{db}（叠本命{self.inf_eng.name_of[db]}）",
                "decadal_wealth_palace": f"{self.chart.palaces[da_cai_b].stem}{da_cai_b}（叠本命{self.inf_eng.name_of[da_cai_b]}）",
                "decadal_career_palace": f"{self.chart.palaces[da_guan_b].stem}{da_guan_b}（叠本命{self.inf_eng.name_of[da_guan_b]}）",
                "stage_label": w_stage,
                "narrative": w_text,
            })

        # 3. 未来 12 年逐年财运详批
        annual_wealth: list[dict[str, Any]] = []
        for yr in range(f_year, f_year + years_span):
            snap = self.temp_eng.analyze_date(Date(yr, 6, 15))
            ann = snap["positions"]["annual"]
            dec = snap["positions"]["decadal"]
            ab = ann["soul_branch"]
            age = snap["virtual_age"]
            ygz = snap["calendar"]["year_ganzhi"]
            liu_cai_b = C.shift(ab, -C.PALACE_NAMES.index("财帛"))
            liu_guan_b = C.shift(ab, -C.PALACE_NAMES.index("官禄"))
            liu_tian_b = C.shift(ab, -C.PALACE_NAMES.index("田宅"))

            lm_fl = {h: self.inf_eng.palace_edges[(ab, h)] for h in ("禄", "权", "科", "忌")}
            lc_fl = {h: self.inf_eng.palace_edges[(liu_cai_b, h)] for h in ("禄", "权", "科", "忌")}
            lg_fl = {h: self.inf_eng.palace_edges[(liu_guan_b, h)] for h in ("禄", "权", "科", "忌")}

            w_score = round(
                self.pw[liu_cai_b]["prosperity_index"] * 0.35
                + self.pw[ab]["prosperity_index"] * 0.25
                - self.pw[liu_cai_b]["vulnerability_index"] * 0.30
                + (2.0 if lm_fl["禄"].target_palace in ("财帛", "田宅", "官禄", "兄弟", "命宫") else 0.0)
                + (1.5 if lc_fl["禄"].target_palace in ("命宫", "财帛", "田宅", "兄弟") else 0.0)
                - (2.2 if lm_fl["忌"].target_palace in ("财帛", "田宅", "兄弟") or lc_fl["忌"].target_branch == C.opposite(ab) else 0.0),
                2,
            )
            if w_score >= 3.2:
                w_grade = "💰 财星高照 · 进财跃升大年"
            elif w_score >= 1.2:
                w_grade = "📈 正财稳增 · 顺势拓展年"
            elif w_score <= -1.2:
                w_grade = "🛡️ 严控开支 · 防破锁库年"
            else:
                w_grade = "⚖️ 收支平衡 · 深耕蓄力年"

            annual_wealth.append({
                "year": yr,
                "ganzhi": ygz,
                "virtual_age": age,
                "wealth_grade": w_grade,
                "wealth_score": w_score,
                "annual_wealth_branch": f"{liu_cai_b}(本{self.inf_eng.name_of[liu_cai_b]})",
                "annual_career_branch": f"{liu_guan_b}(本{self.inf_eng.name_of[liu_guan_b]})",
                "concrete_action": (
                    f"流命[{ab}]飞{lm_fl['禄'].star}禄入本命{lm_fl['禄'].target_palace}，流财[{liu_cai_b}]飞{lc_fl['禄'].star}禄入本命{lc_fl['禄'].target_palace}、"
                    f"飞{lc_fl['忌'].star}忌入本命{lc_fl['忌'].target_palace}；流官[{liu_guan_b}]飞{lg_fl['禄'].star}禄入本命{lg_fl['禄'].target_palace}。"
                    f"{'本年流财/流命踏入生年禄权旺地，极利争取升职加薪、项目奖金、业务扩盘或置产锁库！' if w_score >= 1.2 else '本年宜以守代攻、精算现金流，严禁盲目借贷扩张或冲动大额消费。'}"
                ),
            })

        # 4. 选定年份 12 个农历流月逐月具体搞钱与避坑指南
        scan_f = self.temp_eng.scan_year_daily(f_year)
        m_buckets: dict[str, list[dict[str, Any]]] = {}
        for r in scan_f["days"]:
            lp = str(r.get("lunar", "")).split("-")
            mk = f"{lp[0]}-{lp[1]}" if len(lp) >= 2 else r["date"][:7]
            m_buckets.setdefault(mk, []).append(r)

        monthly_wealth: list[dict[str, Any]] = []
        for mk, mdays in m_buckets.items():
            mb = mdays[0].get("monthly_branch")
            if not mb:
                monthly_wealth.append({
                    "lunar_month": mk,
                    "solar_range": f"{mdays[0]['date']} ~ {mdays[-1]['date']}",
                    "monthly_soul": "闰月留白",
                    "monthly_wealth": "—",
                    "verdict": "闰月稳守期",
                    "action_detail": "原典闰月保留双盘边界，本月宜复盘账目、回收旧款，忌新开高风险盘子。",
                })
                continue
            m_cai_b = C.shift(mb, -C.PALACE_NAMES.index("财帛"))
            m_guan_b = C.shift(mb, -C.PALACE_NAMES.index("官禄"))
            m_lu = self.inf_eng.palace_edges[(mb, "禄")]
            m_ji = self.inf_eng.palace_edges[(mb, "忌")]
            mc_lu = self.inf_eng.palace_edges[(m_cai_b, "禄")]
            mc_ji = self.inf_eng.palace_edges[(m_cai_b, "忌")]

            ms = round(
                self.pw[m_cai_b]["prosperity_index"] * 0.30
                - self.pw[m_cai_b]["vulnerability_index"] * 0.28
                + (1.6 if m_lu.target_palace in ("财帛", "田宅", "官禄", "命宫") else 0.0)
                - (1.8 if m_ji.target_palace in ("财帛", "田宅", "兄弟") else 0.0),
                2,
            )
            m_tag = "🔥 进财旺月" if ms >= 1.2 else ("⚠️ 防耗守月" if ms <= -0.8 else "📋 平稳推进月")
            monthly_wealth.append({
                "lunar_month": mk,
                "solar_range": f"{mdays[0]['date']} ~ {mdays[-1]['date']}",
                "monthly_soul": f"{mb}(本{self.inf_eng.name_of[mb]})",
                "monthly_wealth": f"{m_cai_b}(本{self.inf_eng.name_of[m_cai_b]})",
                "score": ms,
                "verdict": m_tag,
                "action_detail": (
                    f"流月命飞{m_lu.star}禄入本{m_lu.target_palace}、飞{m_ji.star}忌入本{m_ji.target_palace}；"
                    f"流月财帛飞{mc_lu.star}禄入本{mc_lu.target_palace}、飞{mc_ji.star}忌入本{mc_ji.target_palace}。"
                    + ("宜集中签约促成回款、推进核心项目变现。" if ms >= 1.2 else ("严防人情往来超支、电子器械损耗或文书疏漏破财。" if ms <= -0.8 else "按既定节奏稳步交付积累。"))
                ),
            })

        return {
            "focus_year": f_year,
            "wealth_blueprint": wealth_blueprint,
            "decadal_wealth_chapters": decadal_wealth,
            "annual_wealth_roadmap": annual_wealth,
            "monthly_wealth_guide": monthly_wealth,
        }

    # ==================================================================
    # 第三大卷：《一生八十年关键拐点与大事编年总表》
    # ==================================================================
    def build_full_chronicle(self, focus_year: int | None = None) -> dict[str, Any]:
        fy = int(focus_year or Date.today().year)
        love = self.build_love_chronicle(start_year=fy, years_span=15)
        wealth = self.build_wealth_chronicle(focus_year=fy, years_span=12)

        milestones: list[dict[str, Any]] = []
        for dl, dw in zip(love["decadal_love_chapters"], wealth["decadal_wealth_chapters"]):
            milestones.append({
                "period": f"第{dl['decade_index']}大限 · {dl['age_range']}（{dl['year_range']}）",
                "palace": dl["decadal_palace"],
                "wealth_career_theme": dw["stage_label"],
                "love_family_theme": dl["stage_label"],
                "core_summary": f"【事业财富】{dw['narrative'][:95]}… ｜ 【感情家室】{dl['narrative'][:95]}…",
            })

        return {
            "focus_year": fy,
            "love_chronicle": love,
            "wealth_chronicle": wealth,
            "lifelong_milestones": milestones,
        }
