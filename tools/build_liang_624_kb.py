"""构建完整梁派一手课程知识库（624宫位组合化象 + 18星性病灶 + 独门心法/小教室专论）至 liang_primary_data.json。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent

IDS_15066 = [
    "118540", "118648", "119122", "119856", "120162", "120965", "120990", "123816", "123848",
    "124300", "124436", "125101", "126516", "126538", "132292", "132700", "132706", "132712",
    "132986", "133695", "134376", "134391", "134503", "135262", "136264", "139396", "139674",
    "140738", "144750", "146091", "146897", "148291", "149963", "155481", "157731", "162461",
    "163604", "164315", "164476", "165521", "166224", "167273", "167867", "168921", "170112",
    "170116", "170156", "170707", "171780", "172544", "173335", "175515", "251925", "252006",
]

PAL_MAP = {
    "命": "命宫", "命宫": "命宫",
    "兄弟": "兄弟", "兄弟宫": "兄弟",
    "夫妻": "夫妻", "夫妻宫": "夫妻",
    "子女": "子女", "子女宫": "子女",
    "财帛": "财帛", "财帛宫": "财帛",
    "疾厄": "疾厄", "疾厄宫": "疾厄",
    "迁移": "迁移", "迁移宫": "迁移",
    "交友": "仆役", "交友宫": "仆役", "仆役": "仆役", "奴仆": "仆役",
    "事业": "官禄", "事业宫": "官禄", "官禄": "官禄", "官禄宫": "官禄",
    "田宅": "田宅", "田宅宫": "田宅",
    "福德": "福德", "福德宫": "福德",
    "父母": "父母", "父母宫": "父母",
}
PAL_PAT = r"(命宫|兄弟宫|夫妻宫|子女宫|财帛宫|疾厄宫|迁移宫|交友宫|事业宫|官禄宫|田宅宫|福德宫|父母宫|命|兄弟|夫妻|子女|财帛|疾厄|迁移|交友|事业|官禄|田宅|福德|父母)"


def get_article(lines: list[str]) -> tuple[str, list[str]]:
    start, title = 0, "?"
    for i in range(len(lines) - 3):
        if lines[i] == "留言板" and lines[i + 1] == "首页":
            for j in range(i + 2, min(len(lines), i + 12)):
                if re.match(r"^20\d{2}-\d{2}-\d{2}$", lines[j]):
                    title = lines[j - 1]
                    start = j + 1
                    break
            break
    end = len(lines)
    for k in range(start, len(lines)):
        if lines[k] in ("上一个", "回列表", "下一个"):
            end = k
            break
    return title, lines[start:end]


def stitch_lines(raw_lines: list[str]) -> list[str]:
    out: list[str] = []
    i = 0
    while i < len(raw_lines):
        s = raw_lines[i].replace("\xa0", " ").strip()
        while i + 1 < len(raw_lines) and (
            re.match(r"^[（\(]?[一二三四五六七八九十0-9]+[\.、）\)]?$", s)
            or s.endswith(("化禄", "化权", "化科", "化忌", "禄入", "权入", "科入", "忌入", "坐生年", "生年", "自化"))
            or (len(s) <= 8 and any(s.endswith(p) for p in PAL_MAP) and raw_lines[i + 1].strip().startswith(("化", "自化", "坐生年", "禄入", "权入", "科入", "忌入")))
        ):
            i += 1
            s = s + raw_lines[i].replace("\xa0", " ").strip()
        out.append(s)
        i += 1
    return out


SPECIAL_COURSE_DOCTRINES = {
    "health_4_levels": {
        "source_url": "https://www.transtar-csft-liang.url.tw/hot_118520-cn.html",
        "levels": {
            "1忌": "一忌为劳：劳碌付出，红尘常有，仅看表现在何宫何事。",
            "2忌": "二忌为病：偏离中道、阴阳失调，出现疲劳酸痛或小病灶，门诊调养休息即可；论财为手头偏紧未空。",
            "3忌": "三忌为破：病症确实显现，影响日常作息，须住院治疗；论财已现空虚耗破；论家道为果报伤田宅、损丁损财。",
            "4忌以上": "四忌以上为败：病症极重危急，须进加护病房（ICU）或大型手术，命悬一线；论财主破产负债跑路；论家道为果报破田宅、丁财凋零。",
        },
    },
    "family_decline_and_male_heirs": {
        "source_url": "https://www.transtar-csft-liang.url.tw/hot_118650-cn.html",
        "shang_tianzai_3ji": "家道串联3忌：果报伤田宅，家道中落，损丁损财，关联男丁必经挫折、财务空虚紧张。",
        "po_tianzai_4ji": "家道串联4忌以上：果报破田宅，严重家道中落、丁财凋零；若串联【太阴、巨门、文昌、文曲、廉贞、贪狼】，易有双姓祖先或祖先牌位文书问题。",
        "male_heir_regrets": "家道>=3忌且男丁宫【父母、兄弟、子女、女命夫妻】>=4忌，男丁三大遗憾：(1)有出息者易早夭、意气风发时突重病卧床、或远方渺无音讯；(2)无出息者平庸需接济、个性扭曲染吃喝嫖赌烟毒酒恶习、或长年体弱卧病拖累；(3)兄弟子息不出丁。",
        "han_he_yu_ting": "田宅化禄入迁移或父母（形于表）：含和于庭，家人常相聚首，家庭和乐展现于社会。",
    },
    "marriage_peach_blossom_and_affair": {
        "source_url": "https://www.transtar-csft-liang.url.tw/hot_119162-cn.html",
        "related_urls": [
            "https://www.transtar-csft-liang.url.tw/hot_120673-cn.html",
            "https://www.transtar-csft-liang.url.tw/hot_120674-cn.html",
        ],
        "lifetime_marriage_palace": "夫妻宫统管一辈子婚姻（一婚、二婚、三婚皆归夫妻宫管辖）；离婚至少须夫妻与田宅、父母串联汇4忌之破；若再逢迁移或福德果报宫化忌共破，为独对夕阳无夫/无妻格（非生离即死别，二婚亦难成或再离）。子女宫仅看二婚对象性格契合度。",
        "zinv_not_blind_peach": "子女宫绝非绝对桃花宫！唯子女宫化出或化入串联【廉贞、贪狼】两桃花曜时方论桃花（未离婚者为婚外情，已离婚者为再婚正配）。",
        "peach_5_patterns": [
            "1. 命疾福三性格宫化廉贪禄主多情，化廉贪忌主执情；两性格宫化同星廉贪禄忌同宫主多情欲、劈腿（逢生年/命桃花禄忌串联防沉迷纵欲）。",
            "2. 命疾福化廉贪禄入迁移、父母、财帛三表象宫：桃花形于表、散发费洛蒙。",
            "3. 迁移或父母化廉贪禄入命疾福（尤疾福）：招手成婚、遍地花开；自化桃花禄出或互化桃花禄主天生异性魅力招蜂引蝶。",
            "4. 命疾福夫子友坐生年/命桃花禄或本宫自化桃花禄出：易生春风情缘。",
            "5. 迁移、父母坐廉贪忌或化廉贪忌入命疾福夫子友官：宅男宅女拙于表达异性感情，双忌以上须靠相亲或异国姻缘。",
        ],
        "illicit_love_and_homosexuality": "不伦恋（同性恋、有夫之妇、有妇之夫、近亲、悬殊老少恋）：(1)命疾福化忌串联【(廉贞or贪狼)+(太阴or巨门)】>=3忌且忌出（本宫自化忌出/入对宫/入父母迁移）；或(2)命疾福化忌串联(廉贪)>=2忌再串联父母迁移(阴巨)>=3忌。",
        "two_timing_split": "脚踏两条船（劈腿）：先验非「命忌入迁父串联>=3忌之耿直厚道人」，性格三宫有二宫化同星廉贪一禄一忌成双即成立；逢忌出则为短暂劈腿、旧人哭新人笑。",
        "polygyny_multi_spouse": "双妻/多妻命：无离婚格，且夫妻坐生年禄转忌入田宅（或夫妻禄入田宅）逢福德、迁移、命宫、疾厄交多禄（一屋多妻）。",
        "secret_crush": "暗恋：命疾福化忌转忌串联(廉贪)+(阴巨)入命疾福，无忌出亦未入父母迁移（2忌暗恋、3忌苦暗恋）；命忌入夫妻转忌入迁父为爱在心里口难开。",
        "extramarital_affair": "外遇：(1)婚后之情以子女宫出发化禄串联廉贞或贪狼；(2)婚外之情以官禄（事业）宫出发化禄串联廉贞或贪狼。",
    },
    "career_promotion_and_entrepreneurship_8x2": {
        "source_url": "https://www.transtar-csft-liang.url.tw/hot_120543-cn.html",
        "core_axiom": "兄弟宫为事业成就体宫（事业之疾厄=规模，财帛之田宅=经济实力）；迁移为社会地位（迁移坐生年忌或命忌，耿直不善钻营，迁移坐忌不发少年人）。",
        "promotion_8_tiers": {
            "式1(迁坐忌+3忌破兄)": "基层小主管（耿直不善钻营、际遇受限）。",
            "式2(迁无坐忌+迁化忌串3忌破兄)": "副手格局（视化禄高低定副手层级）。",
            "式3(迁坐忌+4忌破兄)": "无主管与幕僚格，宜基层技术独善己身。",
            "式4(迁无坐忌+迁化忌串4忌破兄)": "无主管格，仅可任幕僚格。",
            "式5(迁坐禄权串才华曜+遇式1)": "可达中级主管。",
            "式6(迁坐禄权串才华曜+遇式2)": "高阶副手格或地方级主管。",
            "式7(迁坐禄权串才华曜+遇式3)": "待大限业力减轻后可任基层主管或幕僚。",
            "式8(迁坐禄权串才华曜+遇式4)": "高阶幕僚格。",
        },
        "entrepreneurship_8_tiers": {
            "式1(迁坐忌+3忌破兄)": "仅宜微企业、小商家或摊商，校长兼撞钟，常追三点半。",
            "式2(迁无坐忌+3忌破兄)": "小企业规模，须待业力运过方渐入佳境。",
            "式3(迁坐忌+4忌破兄)": "切忌创业（必败），宜上班安定或专技谋生。",
            "式4(迁无坐忌+4忌破兄)": "切忌盲目创业；唯禄链远大于忌且具专技者，须待凶限过后方可施展，绝无冒险本钱。",
            "式5(迁坐禄权串才华偏财曜+遇式1)": "可为好商人，但易吃亏，严禁高风险扩张。",
            "式6(迁坐禄权串才华偏财曜+遇式2)": "适合创业，可达中型以上企业，须重风险控管。",
            "式7(迁坐禄权串才华偏财曜+遇式3)": "待业力减轻后可一步一脚印由小做大，禁冒任何风险。",
            "式8(迁坐禄权串才华曜+遇式4)": "待业力减轻后可稳健创业，由小做大，禁冒风险。",
        },
    },
    "leap_month_and_twins_calibration": {
        "leap_month_url": "https://www.transtar-csft-liang.url.tw/hot_487191-cn.html",
        "leap_month_rule": "正常排盘：闰月1~15日用当月月令，16~30日用下月月令；精校实务：上旬1~10日用当月，下旬21~30日用下月，中旬11~20日须双盘比对既往百分百显像之生命事件定盘。",
        "twins_url": "https://www.transtar-csft-liang.url.tw/hot_495045-cn.html",
        "twins_rule": "双胞胎借盘论六亲：先验明本盘归属何人；另一人若为男双胞胎（无兄借兄弟宫，已有一兄借夫妻宫），若为女双胞胎（无姊借父母宫，已有一姊借福德宫），龙凤胎互借兄弟/姊妹位。",
    },
    "special_syndromes": {
        "sleepwalking": {
            "url": "https://www.transtar-csft-liang.url.tw/hot_495022-cn.html",
            "rule": "梦游症：命宫、福德化忌且有忌出之象，串联【天机/文昌/文曲】+【太阴/巨门】（迁移化阴巨忌来会主外来阴邪干扰心神；福德自化/化阴巨忌主果报业力引动）。",
        },
        "shopaholic": {
            "url": "https://www.transtar-csft-liang.url.tw/hot_117965-cn.html",
            "rule": "失控购物狂：疾厄化忌入财帛转忌入交友（或串联多忌忌出），金钱管控失衡。",
        },
        "stuttering_lisp": {
            "url": "https://www.transtar-csft-liang.url.tw/hot_118076-cn.html",
            "rule": "大舌头与口吃：疾厄、迁移形于表之宫串联【巨门（说话星）+文昌（声带）】达3~4忌破相（若有巨门生年禄/命禄可减轻）。",
        },
        "elite_master_patronage": {
            "url": "https://www.transtar-csft-liang.url.tw/hot_511473-cn.html",
            "rule": "顶级名流富豪御用名师格：交友宫与官禄宫同步强力串联「命、福、迁、疾」多禄多权，且「福、子、迁」根器三宫串联廉贞或贪狼才华曜。",
        },
    },
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path, help="存放两份研究输入 JSON 的目录")
    source_dir = parser.parse_args().source_dir
    fetched = json.loads((source_dir / "liang_courses_parsed.json").read_text(encoding="utf-8"))
    raw_primary = json.loads((source_dir / "research_liang_primary.json").read_text(encoding="utf-8"))

    kb: dict[str, dict[str, str]] = {}
    re_num = re.compile(r"^[（\(]?[一二三四五六七八九十0-9]+[\.、）\)\s]*")
    re_birth_1 = re.compile(rf"^{PAL_PAT}\s*坐\s*生年\s*([禄权科忌])")
    re_birth_2 = re.compile(rf"^生年\s*([禄权科忌])\s*坐\s*{PAL_PAT}")
    re_self = re.compile(rf"^{PAL_PAT}\s*自化\s*([禄权科忌])")
    re_flight = re.compile(rf"^{PAL_PAT}(?:宫)?\s*(?:化)?\s*([禄权科忌])(?:\s*\([^)]*\))?\s*[入於于]\s*{PAL_PAT}")
    re_chap = re.compile(rf"{PAL_PAT}(?:宫)?\s*化\s*([禄权科忌])\s*入\s*12")
    re_short_target = re.compile(rf"^{PAL_PAT}\s*[：:]\s*(.*)$")

    for aid in IDS_15066:
        title, raw_body = get_article(fetched[aid]["lines"])
        body = stitch_lines(raw_body)
        url = f"https://www.transtar-csft-liang.url.tw/hot_{aid}-cn.html"

        chap_src, chap_hua = None, None
        m_ch = re_chap.search(title)
        if m_ch:
            chap_src, chap_hua = PAL_MAP[m_ch.group(1)], m_ch.group(2)

        cur_key: str | None = None
        cur_buf: list[str] = []

        def flush() -> None:
            nonlocal cur_key, cur_buf
            if cur_key and cur_buf:
                joined = re.sub(r"\s+", " ", " ".join(cur_buf)).strip()
                if joined:
                    if cur_key in kb and kb[cur_key]["article_id"] == aid:
                        if joined[:80] not in kb[cur_key]["points"]:
                            kb[cur_key]["points"] = (kb[cur_key]["points"] + " ｜ " + joined)[:680]
                    elif cur_key not in kb or len(joined) > len(kb[cur_key]["points"]):
                        kb[cur_key] = {"key": cur_key, "points": joined[:680], "source_url": url, "article_id": aid}
            cur_buf = []

        for ln in body:
            stripped = re_num.sub("", ln).strip()
            if any(x in stripped for x in ("的命宫", "的疾厄", "的财帛", "的田宅", "的福德", "的事业", "的夫妻", "的父母", "的兄弟")):
                if cur_key:
                    cur_buf.append(ln)
                continue
            m_f = re_flight.match(stripped)
            m_s = re_self.match(stripped)
            m_b1 = re_birth_1.match(stripped)
            m_b2 = re_birth_2.match(stripped)
            m_st = re_short_target.match(stripped) if (chap_src and chap_hua) else None

            if m_f and m_f.end() <= 28:
                flush()
                p1, h, p2 = PAL_MAP[m_f.group(1)], m_f.group(2), PAL_MAP[m_f.group(3)]
                cur_key = f"self:{p1}:{h}" if p1 == p2 else f"flight:{p1}:{p2}:{h}"
                rest = stripped[m_f.end():].lstrip("：:〈<（( ")
                if rest:
                    cur_buf.append(rest)
            elif m_s and m_s.end() <= 20:
                flush()
                p1, h = PAL_MAP[m_s.group(1)], m_s.group(2)
                cur_key = f"self:{p1}:{h}"
                rest = stripped[m_s.end():].lstrip("：:〈<（( ")
                if rest:
                    cur_buf.append(rest)
            elif m_b1 and m_b1.end() <= 20:
                flush()
                p1, h = PAL_MAP[m_b1.group(1)], m_b1.group(2)
                cur_key = f"birth:{p1}:{h}"
                rest = stripped[m_b1.end():].lstrip("：: ")
                if rest:
                    cur_buf.append(rest)
            elif m_b2 and m_b2.end() <= 20:
                flush()
                h, p1 = m_b2.group(1), PAL_MAP[m_b2.group(2)]
                cur_key = f"birth:{p1}:{h}"
                rest = stripped[m_b2.end():].lstrip("：: ")
                if rest:
                    cur_buf.append(rest)
            elif m_st and cur_key is not None:
                flush()
                p2 = PAL_MAP[m_st.group(1)]
                cur_key = f"self:{chap_src}:{chap_hua}" if chap_src == p2 else f"flight:{chap_src}:{p2}:{chap_hua}"
                if m_st.group(2):
                    cur_buf.append(m_st.group(2))
            elif cur_key:
                cur_buf.append(ln)
        flush()

    pdata_path = ROOT / "ziwei_e" / "data" / "liang_primary_data.json"
    pdata = json.loads(pdata_path.read_text(encoding="utf-8"))
    pdata["star_definitions"] = raw_primary["h_624_symbols_and_18_stars"]["eighteen_stars_summary"]
    pdata["exact_624_course_kb"] = kb
    pdata["special_course_doctrines"] = SPECIAL_COURSE_DOCTRINES
    pdata_path.write_text(json.dumps(pdata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved liang_primary_data.json: exact_624_course_kb={len(kb)}/624, stars={len(pdata['star_definitions'])}, doctrines={len(SPECIAL_COURSE_DOCTRINES)}")


if __name__ == "__main__":
    main()
