"""Admission, scoring and quota selection: turn raw candidates into the atlas node set."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

BUILD = Path(__file__).resolve().parents[2] / "build"

CATEGORY = {
    "person": "人物", "institution": "机构", "family": "机构", "political-entity": "机构",
    "place": "地点", "building": "地点", "civilization": "地点",
    "work": "作品", "publication": "出版物", "archive": "出版物",
    "term": "术语", "culture": "术语", "procedure": "术语",
    "concept": "观念", "event": "事件",
}
CAT_ORDER = ["人物", "机构", "地点", "作品", "出版物", "术语", "观念", "事件"]
QUOTA = {"人物": 2783, "机构": 968, "地点": 624, "作品": 1045,
         "出版物": 465, "术语": 842, "观念": 64, "事件": 211}

BAD_START = "在但他本该这那些种家个其此各一两三四五六七八九十百千万多每几全所于由为是和与及或者我你您它她"
TIME_WORDS = ("世纪", "年代", "世纪中叶", "上半叶", "下半叶", "初年", "末年")


def load_names() -> set[str]:
    from .names import GENERIC
    return set(GENERIC)


def en_tokens(en: str) -> list[str]:
    return re.findall(r"[A-Za-z][A-Za-z'\-]+", en)


def has_time(zh: str) -> bool:
    if any(w in zh for w in TIME_WORDS) or re.search(r"\d", zh):
        return True
    return zh.endswith(("时期", "时代", "阶段", "年间", "年前", "年后"))


PUB_MARK = ("画报", "日报", "周报", "晚报", "时报", "杂志", "期刊", "学报", "周刊",
            "月报", "年鉴", "目录", "书目", "选集", "文集", "全集", "手册", "指南")
ORG_MARK = ("公司", "集团", "协会", "联盟", "学会", "事务所", "工厂", "研究所",
            "研究院", "工作室", "出版社", "银行", "基金会", "委员会", "剧院", "乐团",
            "学派", "学校", "书院", "大学", "学院", "博物馆", "美术馆", "图书馆",
            "档案馆", "画廊", "俱乐部", "商行", "商社", "制造厂", "印刷厂")
VEHICLE = ("汽车", "飞机", "火车", "摩托车", "自行车", "电话", "电视", "收音机",
           "打字机", "相机", "发动机", "引擎")


def refine_kind(e: dict, known: set[str]) -> str:
    zh, kind = e["zh"], e["kind"]
    if kind == "person":
        return kind
    if zh in known or (zh.endswith(("国", "市", "州", "省", "岛", "洲")) and len(zh) <= 8
                       and zh not in {"帝国", "王国", "共和国"}):
        if zh in known:
            return "place"
    if zh.endswith(PUB_MARK):
        return "publication"
    if zh.endswith(ORG_MARK):
        return "institution"
    if zh.endswith(VEHICLE) and not any(c in zh for c in "型号式牌"):
        return "institution" if any(c in zh for c in ("汽车", "飞机", "火车")) else kind
    if zh.endswith(("主义", "思潮", "派")):
        return "concept"
    return kind


FUNC = re.compile(r"[了的着过和与及在以对把将被从向给而并也都还又则就便才很更最所]")
STOP_PREFIX = ("具有", "包括", "进行", "制作", "统一", "基于", "不仅", "远离", "鼓励",
               "国内", "国外", "一部", "几款", "另有", "持有", "使用", "采用", "通过",
               "为了", "由于", "因此", "这些", "那些", "所有", "自己", "有些", "其他",
               "人们", "他们", "可以", "能够", "需要", "成为", "作为", "属于", "比如",
               "例如", "以及", "如果", "但是", "然而", "所以", "因为", "同时", "现在",
               "当时", "已经", "正在", "不断", "逐渐", "开始", "继续", "手持", "大量",
               "各种", "多种", "主要", "重要", "著名", "许多", "一些", "表示", "代表",
               "构成", "形成", "出现", "产生", "发展", "建立", "提供", "应用", "强调",
               "关注", "特殊", "复杂", "底盘", "后罩", "儿子", "关于", "首批", "战后",
               "方式", "出于", "地方", "第一个", "纺织品", "宽幅", "用", "城", "等",
               "有赖于", "人包括", "人", "据说", "任教于", "公司李", "自", "整个", "西方",
               "虽然", "保护", "动员", "宣称", "远离", "具有", "宗教出版社")
HARD_CHARS = set("的了着过和与及或在到为把被如使让有是")

# 图注/版式拼接产生的伪名（“封面圣保罗大学”“第一期星期六”），按图注脚手架词开头拒收。
# 只对非人物类生效：人物名不会以这些版式词开头。
JUNK_START = ("封面", "封底", "扉页", "跨页", "海报", "广告", "插图", "图版", "照片",
              "平面图", "示意图", "版式", "标志", "标签", "细部", "馆", "第一期",
              "第二期", "卷一", "卷二", "上卷", "下卷", "合订本", "目录页")
# 版式说明混入名称的痕迹：这些词出现在作品/机构名里即视为拼接残片。
JUNK_SUB = ("日期不详", "印制", "设计制作", "绘制", "校徽", "展厅", "封面", "封底",
            "跨页", "图版", "（续）", "(续)")
VERB_SUB = ("来", "去", "至", "往", "做", "造", "买", "卖", "选", "说", "看", "想", "要",
            "指出", "进入", "成为", "进行", "使用", "制作", "具有", "包括", "以及", "如果",
            "但是", "然而", "促进", "助力", "生产", "销售", "提供", "大多", "大多数",
            "大部分", "许多", "一些", "各种", "这种", "那种", "任何", "另一位", "迁移",
            "移民", "改善", "带领", "现存", "兼做", "权威", "名义", "数据", "商来")


def quality(e: dict, known: set[str]) -> int:
    from .discover import DESIGN_EN
    zh, en, kind = e["zh"], e["en"], e["kind"]
    hits = e["hits"]
    q = 0
    if e.get("born") and e.get("died"):
        q += 5
    elif e.get("born") or e.get("died"):
        q += 2
    if e.get("caption") or e.get("works"):
        q += 4
    toks = en_tokens(en)
    if len(toks) >= 2 and all(t[0].isupper() for t in toks) and not any(
            t.lower() in DESIGN_EN for t in toks):
        q += 3
    if 4 <= len(zh) <= 12:
        q += 2
    elif len(zh) == 2:
        q -= 2
    elif len(zh) > 12 and "·" not in zh:
        q -= 3
    if FUNC.search(zh) and "·" not in zh:
        q -= 8
    if hits >= 20:
        q += 4
    elif hits >= 5:
        q += 2
    elif hits >= 2:
        q += 1
    if zh in known:
        q += 4
    if has_time(zh):
        q -= 4
    if zh and zh[0] in BAD_START:
        q -= 4
    if kind == "person" and not (e.get("born") or "·" in zh or e.get("caption") or len(toks) >= 2):
        q -= 2
    return q


def acceptable(e: dict, known: set[str], bad: set[str]) -> bool:
    zh, en, kind = e["zh"], e["en"], e["kind"]
    if not zh or len(zh) < 2 or zh in bad or has_time(zh):
        return False
    if not re.search(r"[\u4e00-\u9fa5]", zh):
        return False
    if zh[0] in "“”《》‘’\"'（(【[·":
        return False
    if zh[-1] in "“”《》‘’\"'（(【[、，。·":
        return False
    if "《" in zh or "》" in zh:
        return False
    if zh[0] in BAD_START:
        return False
    if kind in ("institution", "place", "work") and len(zh) < 3 and zh not in known:
        return False
    if FUNC.search(zh) and "·" not in zh and kind not in ("term", "concept"):
        return False
    if zh.startswith(STOP_PREFIX):
        return False
    if "·" not in zh and len(zh) >= 2 and any(ch in HARD_CHARS for ch in zh):
        return False
    if "·" not in zh and any(v in zh for v in VERB_SUB):
        return False
    if kind in ("place", "work", "institution", "publication", "event") and len(zh) < 3 \
            and zh not in known:
        return False
    # 图注脚手架词开头或含版式说明痕迹：拒收，避免“封面圣保罗大学”这类拼接伪名进库
    if kind != "person":
        if zh.startswith(JUNK_START) and zh not in known:
            return False
        if any(bad in zh for bad in JUNK_SUB) and zh not in known:
            return False
    if kind == "place" and zh.endswith(("海", "河", "山", "湾", "港", "岛", "广场", "公园",
                                        "高地", "平原", "谷地")) and zh not in known:
        return False
    if kind == "place" and sum(zh.endswith(sfx) for sfx in
                               ("市", "城", "国", "州", "省", "地区", "镇", "村", "洲")) > 1:
        return False
    if e["hits"] < 1:
        return False
    if kind == "person":
        if len(zh) == 1:
            return False
        if not (e.get("born") or e.get("died") or "·" in zh or e.get("caption")
                or len(en_tokens(en)) >= 2 or e["hits"] >= 3):
            return False
    return True


def select(data: dict, known: set[str]) -> dict:
    bad = load_names()
    ents = [e for e in data["entities"] if acceptable(e, known, bad)]
    zh_all = {e["zh"] for e in ents}
    frag = set()
    for e in ents:
        zh = e["zh"]
        if len(zh) >= 3 and any(o != zh and o.startswith(zh) and len(o) - len(zh) >= 2
                               for o in zh_all):
            if e["hits"] < 20:
                frag.add(zh)
    ents = [e for e in ents if e["zh"] not in frag]
    print("fragments dropped", len(frag))
    for e in ents:
        e["kind"] = refine_kind(e, known)
        e["quality"] = quality(e, known)
        e["category"] = CATEGORY.get(e["kind"], "术语")
    buckets: dict[str, list[dict]] = {c: [] for c in CAT_ORDER}
    for e in ents:
        buckets[e["category"]].append(e)
    for c in buckets:
        buckets[c].sort(key=lambda x: (-x["quality"], -x["hits"], len(x["zh"])))
    chosen = []
    shortfall = {}
    for cat in CAT_ORDER:
        pool = [e for e in buckets[cat] if e["quality"] >= 0]
        take = pool[:QUOTA[cat]]
        if len(take) < QUOTA[cat]:
            extra = [e for e in buckets[cat] if e["quality"] < 0]
            take += extra[:QUOTA[cat] - len(take)]
        if len(take) < QUOTA[cat]:
            shortfall[cat] = QUOTA[cat] - len(take)
        for e in take:
            e["category"] = cat
        chosen.extend(take)
    return {"nodes": chosen, "shortfall": shortfall,
            "pool": {c: len(buckets[c]) for c in CAT_ORDER}}


def slugify(e: dict, used: set[str]) -> str:
    en = e.get("en") or ""
    base = re.sub(r"[^a-z0-9]+", "-", en.lower()).strip("-")
    if not base:
        base = "ku-" + re.sub(r"[^0-9a-z]", "", hex(abs(hash(e["zh"])))[2:])[:8]
    base = base[:48]
    cand, i = base, 2
    while cand in used:
        cand = f"{base}-{i}"
        i += 1
    used.add(cand)
    return cand


if __name__ == "__main__":
    from .discover import load_known_places
    data = json.loads((BUILD / "discovered.json").read_text(encoding="utf-8"))
    known = load_known_places()
    out = select(data, known)
    used: set[str] = set()
    for e in out["nodes"]:
        e["id"] = slugify(e, used)
    (BUILD / "selected.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print("selected", len(out["nodes"]), "shortfall", out["shortfall"])
    print("pool", out["pool"])
    print("by category", Counter(e["category"] for e in out["nodes"]))
    for cat in CAT_ORDER:
        rows = sorted([e for e in out["nodes"] if e["category"] == cat],
                      key=lambda x: -x["quality"])[:12]
        print(f"\n[{cat}] " + " ; ".join(f'{r["zh"]}({r["quality"]}/{r["hits"]})' for r in rows))
