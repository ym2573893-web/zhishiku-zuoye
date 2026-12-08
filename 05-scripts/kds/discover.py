"""Discover knowledge units from the corpus: names, mentions, classification."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from .corpus import build_corpus
from .names import (COUNTRIES, GENERIC, clean_name, en_ok, zh_len_ok)

BUILD = Path(__file__).resolve().parents[2] / "build"

SENT_SPLIT = re.compile(r"(?<=[。！？；])")

PAIR = re.compile(
    r"([\u4e00-\u9fa5·\-－’']{2,26})[（(]\s*([A-Za-z][A-Za-z .'\-&]{1,45}?)\s*"
    r"(?:[，,]\s*(?:约\s*)?(\d{3,4})\s*[—\-–~至]\s*(\d{3,4})?\s*年?)?\s*[）)]"
)
BOOK = re.compile(r"《([^》]{1,40})》")
CAPTION = re.compile(r"^\s*图\s?(\d+)\.(\d+)\s*[：:]\s*(.+)$")
ORG = re.compile(
    r"([\u4e00-\u9fa5·\-]{2,18}(?:公司|大学|学院|博物馆|美术馆|协会|联盟|学会|事务所|工厂|"
    r"研究所|研究院|工作室|出版社|银行|基金会|委员会|剧院|乐团|学派|学校|书院|教堂|"
    r"修道院|行会|工会|合作社|百货公司|制造厂|设计中心|展览馆|图书馆|档案馆|画廊|"
    r"沙龙|俱乐部|日报|杂志|周刊|学报|期刊|设计院|实验室))"
)
PLACE = re.compile(
    r"([\u4e00-\u9fa5·\-]{2,8}(?:市|城|国|州|省|地区|岛|河|山|海|湾|港|镇|村|洲|郡|县|"
    r"广场|公园|半岛|山脉|湖区|高地|平原|谷地))"
)
EVENT = re.compile(
    r"([\u4e00-\u9fa5·\-]{2,20}(?:战争|革命|起义|博览会|展览会|会议|大会|危机|条约|"
    r"协定|法案|宣言|罢工|政变|奥运会|世博会|竞赛|比赛|展销会|拍卖会|演讲|讲座|"
    r"改革|新政|浪潮|论战|协定))"
)
CONCEPT = re.compile(
    r"([\u4e00-\u9fa5·\-]{3,14}(?:主义|思想|学说|精神|观念|意识形态|思潮|信条))"
)
BUILDING = re.compile(
    r"([\u4e00-\u9fa5·\-]{3,16}(?:教堂|宫殿|大厦|大楼|塔楼|铁塔|城堡|住宅|别墅|公寓|"
    r"车站|纪念碑|陵墓|神庙|清真寺|修道院|剧院|音乐厅|体育馆|桥梁|大桥|园林|花园))"
)
WORK = re.compile(
    r"([\u4e00-\u9fa5A-Za-z0-9·\-]{3,26}(?:椅|桌|凳|床|柜|书架|沙发|吊灯|台灯|"
    r"壶|瓶|罐|碗|杯|盘|餐具|茶具|咖啡具|挂毯|地毯|壁纸|招贴|标志|字体|"
    r"汽车|赛车|飞机|火车|机车|自行车|摩托车|相机|收音机|电视机|打字机|电话|"
    r"发动机|引擎|缝纫机|钟表|座钟|钢琴|首饰|珠宝|服装|连衣裙|和服|织物|陶瓷器|"
    r"银器|玻璃器|家具|器物|雕像|雕塑|壁画|版画|插图|邮票|钞票|海报))"
)
TERM = re.compile(
    r"([\u4e00-\u9fa5·\-]{3,16}(?:设计|工艺|技法|风格|式样|形式|结构|功能|材料|"
    r"原则|体系|模式|类型|理论|方法|美学|构图|比例|纹样|色彩|标准化|批量生产|"
    r"流水线|机械化|手工艺|装饰艺术|视觉传达|艺术运动))"
)

OCC_CHARS = "师家者员匠商人士官手"
PERSON_CUE = (
    "设计师", "建筑师", "画家", "雕塑家", "作家", "理论家", "创始人", "创办人", "发明家",
    "工程师", "艺术家", "摄影师", "陶艺家", "工匠", "制造商", "出版商", "编辑", "记者",
    "收藏家", "学者", "教授", "生于", "出生于", "卒于", "逝世", "去世", "毕业于", "任教",
    "先生", "女士", "爵士", "伯爵", "公爵", "国王", "女王", "总统", "首相", "院长", "校长",
    "馆长", "主席", "会长", "委托", "设计者", "作者",
)
ORG_EN = (
    "university", "college", "museum", "institute", "association", "company", "corp",
    "ltd", "school", "academy", "foundation", "gallery", "bank", "press", "publishing",
    "studio", "workshop", "society", "union", "league", "bauhaus", "werbebund", "inc",
    "gmbh", "verlag", "stiftung", "kreis", "bund", "office", "bureau", "co.", "factory",
    "werke", "werkstätte", "werkstaette", "school",
)
DESIGN_EN = {
    "design", "art", "arts", "style", "architecture", "architectural", "industry",
    "industrial", "craft", "crafts", "production", "modern", "modernism", "movement",
    "theory", "technique", "material", "materials", "form", "function", "decoration",
    "ornament", "typography", "graphic", "interior", "landscape", "furniture", "ceramic",
    "ceramics", "glass", "textile", "metal", "printing", "exhibition", "exhibitions",
    "education", "aesthetic", "aesthetics", "colour", "color", "pattern", "poster",
    "advertising", "housing", "urban", "planning", "engineering", "manufacture",
    "standardisation", "standardization", "mass", "machine", "revival", "gothic",
    "classical", "baroque", "rococo", "renaissance", "romantic", "realism", "symbolism",
    "impressionism", "expressionism", "futurism", "cubism", "constructivism",
    "functional", "functionalist", "rational", "organic", "minimal", "international",
    "domestic", "daily", "everyday", "commercial", "fine", "applied", "decorative",
    "car", "cars", "automobile", "automobiles", "motor", "aircraft", "aeroplane",
    "airplane", "train", "locomotive", "bicycle", "motorcycle", "camera", "radio",
    "television", "typewriter", "telephone", "engine", "machine", "sewing", "clock",
    "piano", "jewellery", "jewelry", "dress", "kimono", "tapestry", "carpet",
    "wallpaper", "poster", "signage", "lettering", "logo", "fair", "publicity",
    "publication", "magazine", "journal", "newspaper", "book", "catalogue", "manual",
    "standard", "guild", "factory", "chair", "table", "lamp", "vase", "teapot",
    "plate", "bowl", "cup", "glassware", "silver", "porcelain", "mural", "painting",
    "sculpture", "print", "illustration", "drawing", "photograph", "film", "building",
    "house", "church", "tower", "bridge", "station", "monument", "palace", "garden",
    "park", "theatre", "theater", "shop", "store", "hotel", "office",
}
ORG_SUFFIX = ("公司", "大学", "学院", "博物馆", "美术馆", "协会", "联盟", "学会", "事务所",
              "工厂", "研究所", "研究院", "工作室", "出版社", "银行", "基金会", "委员会",
              "剧院", "乐团", "学派", "学校", "书院", "教堂", "修道院", "行会", "工会",
              "合作社", "百货公司", "制造厂", "设计中心", "展览馆", "图书馆", "档案馆",
              "画廊", "沙龙", "俱乐部", "日报", "杂志", "周刊", "学报", "期刊", "设计院",
              "实验室")
EVENT_SUFFIX = ("战争", "革命", "起义", "博览会", "展览会", "会议", "大会", "危机", "条约",
                "协定", "法案", "宣言", "罢工", "政变", "奥运会", "世博会", "竞赛", "比赛",
                "展销会", "拍卖会", "演讲", "讲座", "改革", "新政", "浪潮", "论战")
CONCEPT_SUFFIX = ("主义", "思想", "学说", "精神", "观念", "意识形态", "思潮", "信条")
TERM_SUFFIX = ("设计", "工艺", "技法", "风格", "式样", "形式", "结构", "功能", "材料",
               "原则", "体系", "模式", "类型", "理论", "方法", "美学", "构图", "比例",
               "纹样", "色彩", "标准化", "批量生产", "流水线", "机械化", "手工艺",
               "装饰艺术", "视觉传达", "艺术运动", "运动", "技术", "艺术")
PLACE_SUFFIX = ("市", "城", "国", "州", "省", "地区", "岛", "河", "山", "海", "湾", "港",
                "镇", "村", "洲", "郡", "县", "广场", "公园", "半岛", "山脉", "湖区",
                "高地", "平原", "谷地")
BAD_NAMES = {
    "设计", "艺术", "建筑", "工业", "海报", "家具", "陶瓷", "玻璃", "纺织", "印刷",
    "装饰", "工艺", "材料", "技术", "产品", "作品", "城市", "国家", "地区", "世界",
    "历史", "社会", "文化", "经济", "风格", "形式", "结构", "功能", "方法", "思想",
    "理论", "公司", "大学", "学院", "博物馆", "协会", "联盟", "学会", "工厂", "研究所",
    "出版社", "学校", "教堂", "剧院", "杂志", "周刊", "日报", "世纪", "现代", "工作",
    "生活", "生产", "制造", "建筑学", "设计史", "现代主义", "工业化", "艺术家",
    "设计师", "建筑师", "人们", "时期", "时代", "广场", "公园", "市场", "欧洲", "亚洲",
    "非洲", "美洲", "西方", "东方", "中国", "美国", "英国", "法国", "德国", "日本",
    "广告", "汽车", "世纪初", "在国", "他国", "本国", "各国", "家公司", "本杂志",
    "委员会", "工作室", "艺术学校", "设计学校", "广告公司", "家具", "书籍", "报纸",
    "航空公司", "铁路公司", "轮船公司", "汽车公司", "保险公司", "电报公司", "电话公司",
    "出版公司", "印刷公司", "建筑公司", "贸易公司", "分公司", "总公司", "子公司",
    "出版社", "印刷厂", "制造厂", "银行", "报馆", "日报社", "杂志社", "广播公司",
    "手工艺", "装饰艺术", "室内设计", "工业设计", "商业艺术", "工艺美术", "未来主义",
}


def load_known_places() -> set[str]:
    path = Path(__file__).with_name("places.txt")
    if not path.exists():
        return set()
    return {ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()}


class Automaton:
    def __init__(self, words: dict[str, str]):
        self.goto: list[dict[str, int]] = [{}]
        self.fail: list[int] = [0]
        self.out: list[list[str]] = [[]]
        for word, key in words.items():
            node = 0
            for ch in word:
                nxt = self.goto[node].get(ch)
                if nxt is None:
                    self.goto.append({})
                    self.fail.append(0)
                    self.out.append([])
                    nxt = len(self.goto) - 1
                    self.goto[node][ch] = nxt
                node = nxt
            self.out[node].append((key, len(word)))
        queue = list(self.goto[0].values())
        while queue:
            node = queue.pop(0)
            for ch, nxt in self.goto[node].items():
                f = self.fail[node]
                while f and ch not in self.goto[f]:
                    f = self.fail[f]
                self.fail[nxt] = self.goto[f].get(ch, 0)
                if self.fail[nxt] == nxt:
                    self.fail[nxt] = 0
                self.out[nxt] = self.out[nxt] + self.out[self.fail[nxt]]
                queue.append(nxt)

    def find(self, text: str):
        node = 0
        hits = []
        for i, ch in enumerate(text):
            while node and ch not in self.goto[node]:
                node = self.fail[node]
            node = self.goto[node].get(ch, 0)
            if self.out[node]:
                for key, length in self.out[node]:
                    hits.append((i, key, length))
        return hits


def sentences(text: str) -> list[str]:
    return [s for s in (x.strip() for x in SENT_SPLIT.split(text)) if len(s) >= 6]


def en_tokens(en: str) -> list[str]:
    return re.findall(r"[A-Za-z][A-Za-z'\-]+", en)


def classify_pair(zh: str, en: str, sent: str, born: str, died: str, known: set[str]) -> str:
    low = en.lower()
    toks = en_tokens(en)
    if born and died:
        return "person"
    if zh.endswith(ORG_SUFFIX) or any(w in low for w in ORG_EN):
        return "institution"
    if zh.endswith(EVENT_SUFFIX):
        return "event"
    if zh.endswith(CONCEPT_SUFFIX):
        return "concept"
    if zh.endswith(TERM_SUFFIX):
        return "term"
    if zh in known or (zh.endswith(PLACE_SUFFIX) and zh not in BAD_NAMES):
        return "place"
    if any(t.lower() in DESIGN_EN for t in toks):
        return "term"
    if any(c in zh for c in ("主义", "思想", "学说", "精神", "观念")):
        return "concept"
    if "·" in zh:
        return "person"
    if any(cue in sent for cue in PERSON_CUE):
        return "person"
    if len(toks) >= 2 and all(t[0].isupper() for t in toks) and 2 <= len(zh) <= 12:
        return "person"
    if 2 <= len(zh) <= 4 and not any(w in zh for w in ("设计", "艺术", "工艺", "建筑")):
        return "person"
    return "term"


def discover() -> dict:
    corpus = build_corpus()
    known = load_known_places()
    cand: dict[str, dict] = {}

    def add(key, zh, en, kind, sid, blk, sent, born="", died="", bonus=0):
        rec = cand.get(key)
        if rec is None:
            rec = cand[key] = {"key": key, "zh": zh, "en": en, "kind": kind, "born": born,
                               "died": died, "mentions": [], "bonus": bonus, "kind_votes": Counter()}
        rec["bonus"] += bonus
        rec["kind_votes"][kind] += 1
        if len(rec["mentions"]) < 48:
            rec["mentions"].append({"sid": sid, "page": blk["page"], "block": blk["block"],
                                    "line": blk.get("line"), "sent": sent[:400]})

    captions: dict[str, dict] = {}

    for sid, doc in corpus.items():
        is_bib = sid == "bibliography"
        for blk in doc["blocks"]:
            text = blk["text"]
            cap = CAPTION.match(text.strip())
            if cap:
                segs = [s.strip(" 。.，,") for s in re.split(r"[，,；;]", cap.group(3)) if s.strip()]
                if len(segs) >= 2:
                    creator = clean_name(segs[0])
                    works = [s for s in segs[1:] if not re.match(r"^\d{4}", s)
                             and "版权" not in s and 2 <= len(s) <= 30]
                    if zh_len_ok(creator) and works:
                        # 只取图注首段作作品名：跨逗号拼接会造出「蜻蜓桌灯蒂芙尼工作室」
                        # 这类伪名；第二段起的分量交给机构/地点/人物各自的抽取规则
                        title = clean_name(works[0])
                        if zh_len_ok(title) and len(title) >= 3 and title not in BAD_NAMES:
                            add("w:" + title, title, "", "work", sid, blk, cap.group(3), bonus=3)
                            captions.setdefault(title, {"creator": creator, "sid": sid,
                                                        "page": blk["page"], "block": blk["block"],
                                                        "line": blk.get("line"),
                                                        "caption": cap.group(3)})
                            add("c:" + creator, creator, "", "person", sid, blk, cap.group(3), bonus=2)
            for sent in sentences(text):
                for m in PAIR.finditer(sent):
                    zh = clean_name(m.group(1))
                    en = m.group(2).strip(" .")
                    if not (zh_len_ok(zh) and en_ok(en)) or zh in BAD_NAMES:
                        continue
                    kind = classify_pair(zh, en, sent, m.group(3) or "", m.group(4) or "", known)
                    add("p:" + en.lower(), zh, en, kind, sid, blk, sent,
                        m.group(3) or "", m.group(4) or "",
                        bonus=3 if (m.group(3) and m.group(4)) else 0)
                for m in BOOK.finditer(sent):
                    title = m.group(1).strip()
                    if not (3 <= len(title) <= 34) or title in BAD_NAMES:
                        continue
                    kind = "publication"
                    if any(c in title for c in ("画", "像", "雕塑", "壁", "招贴", "版画",
                                                "素描", "水彩", "插图")) and not any(
                            c in title for c in ("史", "论", "集", "选", "读本", "杂志")):
                        kind = "work"
                    add("b:" + title, title, "", kind, sid, blk, sent,
                        bonus=1 if is_bib else 0)
                for regex, kind in ((ORG, "institution"), (EVENT, "event"),
                                    (CONCEPT, "concept"), (BUILDING, "building"),
                                    (WORK, "work"), (TERM, "term")):
                    for m in regex.finditer(sent):
                        zh = clean_name(m.group(1))
                        if not zh_len_ok(zh) or len(zh) < 3 or zh in BAD_NAMES:
                            continue
                        if kind == "event" and zh.endswith("运动"):
                            kind2 = "culture"
                        else:
                            kind2 = kind
                        add("n:" + zh, zh, "", kind2, sid, blk, sent)
                for m in PLACE.finditer(sent):
                    zh = clean_name(m.group(1))
                    if len(zh) < 2 or zh in BAD_NAMES or not zh_len_ok(zh):
                        continue
                    if zh in ("城市", "国家", "地区", "广场", "公园", "市场", "河", "山", "海"):
                        continue
                    add("n:" + zh, zh, "", "place", sid, blk, sent,
                        bonus=3 if zh in known else 0)

    # --- mention sweep ----------------------------------------------------
    surface: dict[str, str] = {}
    for rec in cand.values():
        zh = rec["zh"]
        if zh and (len(zh) >= 3 or rec["kind"] in ("person", "place")) and len(zh) >= 2:
            surface.setdefault(zh, rec["key"])
    ac = Automaton(surface)

    for sid, doc in corpus.items():
        for blk in doc["blocks"]:
            text = blk["text"]
            hits = ac.find(text)
            if not hits:
                continue
            spans, pos = [], 0
            for s in SENT_SPLIT.split(text):
                spans.append((pos, pos + len(s), s))
                pos += len(s)
            seen = set()
            for end, key, length in hits:
                rec = cand.get(key)
                if rec is None or (key, blk["block"]) in seen:
                    continue
                seen.add((key, blk["block"]))
                start = end - length + 1
                seg = next((s for a, b, s in spans if a <= start < b), text)
                rec["mentions"].append({"sid": sid, "page": blk["page"],
                                        "block": blk["block"], "line": blk.get("line"),
                                        "sent": seg.strip()[:400]})

    # --- merge duplicates by display name ---------------------------------
    store: dict[str, dict] = {}
    priority = {"person": 0, "institution": 1, "work": 2, "building": 3, "publication": 4,
                "place": 5, "event": 6, "concept": 7, "culture": 8, "term": 9}
    ranked = []
    for rec in cand.values():
        rec["hits"] = len(rec["mentions"])
        if rec["hits"] == 0:
            continue
        rec["kind"] = rec["kind_votes"].most_common(1)[0][0] if rec["kind_votes"] else rec["kind"]
        ranked.append(rec)
    ranked.sort(key=lambda r: (-r["hits"], priority.get(r["kind"], 9)))
    for rec in ranked:
        name = rec["zh"]
        prev = store.get(name)
        if prev is None:
            store[name] = rec
            continue
        prev["mentions"] += rec["mentions"]
        prev["hits"] = len(prev["mentions"])
        prev["en"] = prev["en"] or rec["en"]
        prev["born"] = prev["born"] or rec["born"]
        prev["died"] = prev["died"] or rec["died"]
        prev["bonus"] += rec["bonus"]

    # attach caption creator relations
    for title, cap in captions.items():
        rec = store.get(title)
        if rec:
            rec.setdefault("caption", cap)
        creator = store.get(cap["creator"])
        if creator:
            creator.setdefault("works", []).append(title)

    entities = [dict(key=r["key"], zh=r["zh"], en=r["en"], kind=r["kind"], hits=r["hits"],
                     bonus=r["bonus"], born=r["born"], died=r["died"],
                     caption=r.get("caption"), works=r.get("works", []),
                     mentions=r["mentions"][:24])
                for r in store.values()]
    data = {"entities": entities, "captions": captions}
    BUILD.mkdir(parents=True, exist_ok=True)
    (BUILD / "discovered.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


if __name__ == "__main__":
    data = discover()
    ents = data["entities"]
    print("entities", len(ents), "captions", len(data["captions"]))
    for k, v in Counter(e["kind"] for e in ents).most_common():
        strong = [e for e in ents if e["kind"] == k and e["hits"] >= 2]
        print(f"  {k:12s} all {v:6d}  hits>=2 {len(strong):6d}")
    print("--- samples")
    for kind in ("person", "institution", "place", "work", "publication", "term", "concept", "event"):
        rows = sorted([e for e in ents if e["kind"] == kind], key=lambda x: -x["hits"])[:8]
        print(kind, "|", " ; ".join(f'{r["zh"]}({r["hits"]})' for r in rows))
