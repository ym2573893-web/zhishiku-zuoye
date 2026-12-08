"""Structure layer: KU -> Topic -> Theme -> Dimension -> Domain, derived by hand-written
groupings over chapter co-membership (semantic discovery, not clustering)."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
K = ROOT / "03-knowledge"

TOPICS = [
    ("prehistoric-craft", "史前与早期文明的造物", "在没有文字的社会里，器物如何承担象征与实用两种功能？",
     ["ch01", "ch02", "ch03"], "史前工具、早期城市与古典工艺"),
    ("medieval-exchange", "中世纪的技术流动", "宗教与贸易网络如何把工艺技术跨文明传递？",
     ["ch04", "ch05", "ch06", "ch07"], "伊斯兰世界、亚洲与欧洲文艺复兴之间的技术流动"),
    ("industry-and-exhibition", "工业革命与博览会", "机械化生产如何重塑产品的形式与流通？",
     ["ch08", "ch09", "ch10", "ch11"], "英国工业革命、水晶宫与欧陆博览会"),
    ("art-nouveau", "新艺术与装饰的冲动", "装饰传统如何在工业化条件下被重新发明？",
     ["ch12", "ch13", "ch14", "ch15", "ch16"], "新艺术运动、美国与边缘地区的工业化"),
    ("modern-movement", "现代主义设计的确立", "标准化、功能主义与先锋派如何合成现代设计语言？",
     ["ch17", "ch18", "ch19"], "欧美现代设计、先锋派艺术与第一次世界大战"),
    ("weimar-and-bauhaus", "魏玛、包豪斯与苏联", "设计教育如何成为国家现代化的一部分？",
     ["ch20", "ch21"], "苏联构成主义与魏玛德国包豪斯"),
    ("interwar-europe", "两次大战之间的欧洲", "民族市场与出口竞争如何塑造各国设计风格？",
     ["ch22", "ch23", "ch24", "ch25", "ch26", "ch27"], "法国、英国、西欧南欧、中欧东欧、斯堪的纳维亚、南欧威权国家"),
    ("american-streamline", "美国的大众与流线型", "大众消费与广告如何把设计变成销售工具？",
     ["ch28"], "美国工业设计、流线型与广告"),
    ("latin-america", "拉丁美洲的设计现代化", "依附型工业化国家如何建立自己的设计机构？",
     ["ch29", "ch30"], "古巴、墨西哥、巴西、智利与阿根廷"),
    ("commonwealth", "英联邦国家的设计", "移民社会如何在英国传统与本土条件之间取舍？",
     ["ch31"], "加拿大、澳大利亚与新西兰"),
    ("near-east-africa", "近东、中东与非洲", "石油、殖民与独立如何改变设计生产？",
     ["ch32", "ch33"], "近东中东与非洲"),
    ("asia-modern", "亚洲的设计现代化", "手工业传统与进口替代如何并存？",
     ["ch34", "ch35", "ch36"], "印度、缅甸、中国、暹罗与日本"),
    ("war-and-after", "二战时期与战后重建", "总体战如何重组材料、生产与设计机构？",
     ["ch37"], "第二次世界大战时期的设计"),
    ("historiography", "设计史的写法", "一部世界设计史如何处理欧洲中心主义与全球叙事？",
     ["preface", "survey", "intro", "bibliography", "postscript", "translator", "toc"],
     "主编序、总论、导论、参考文献与译后记"),
]

THEMES = [
    ("theme-production", "生产与技术", "机械化、标准化与材料如何改变造物方式",
     ["industry-and-exhibition", "modern-movement", "weimar-and-bauhaus", "war-and-after"]),
    ("theme-exchange", "交流与移植", "技术、风格与制度在文明之间的流动",
     ["prehistoric-craft", "medieval-exchange", "asia-modern", "near-east-africa"]),
    ("theme-market", "市场与日常生活", "消费、广告与家居如何把设计带入日常",
     ["american-streamline", "interwar-europe", "latin-america", "commonwealth"]),
    ("theme-discipline", "学科与书写", "设计教育、职业身份与历史书写的建构",
     ["art-nouveau", "historiography"]),
]

DIMENSIONS = [
    ("dim-material", "造物条件轴", "材料、能源与生产组织如何限定形式可能",
     ["theme-production", "theme-market"]),
    ("dim-meaning", "意义与流通轴", "象征、身份与跨文化流通如何赋予器物意义",
     ["theme-exchange", "theme-discipline"]),
]

DOMAINS = [
    ("domain-world-design", "世界设计史", "以全球视野解释设计作为造物实践的制度化过程",
     ["dim-material", "dim-meaning"]),
]


def main() -> dict:
    from .corpus import build_corpus

    units = json.loads((K / "units" / "_index.json").read_text(encoding="utf-8"))
    corpus = build_corpus()
    title_to_sid = {doc["title"]: sid for sid, doc in corpus.items()}
    by_chapter = defaultdict(list)
    for u in units:
        sid = title_to_sid.get(u["chapter"])
        if sid:
            by_chapter[sid].append(u)

    def pick(sids, n=18):
        pool = []
        for sid in sids:
            pool.extend(by_chapter.get(sid, []))
        pool.sort(key=lambda u: -u["degree"])
        return pool[:n]

    topics = []
    for tid, title, question, sids, boundary in TOPICS:
        members = []
        for sid in sids:
            members.extend(by_chapter.get(sid, []))
        members.sort(key=lambda u: -u["degree"])
        if len(members) < 2:
            continue
        keep = members[:24]
        lines = [f"# {title}", "", f"**研究问题：** {question}", "",
                 f"**边界：** {boundary}", "",
                 f"**成员知识元：** {len(members)} 个（列前 {len(keep)} 个）", ""]
        for u in keep:
            lines.append(f'- [{u["title"]}](../../units/{u["path"].split("/", 1)[1]})'
                         f'（{u["category"]}，度 {u["degree"]}）')
        (K / "structure" / "topics" / f"{tid}.md").parent.mkdir(parents=True, exist_ok=True)
        (K / "structure" / "topics" / f"{tid}.md").write_text("\n".join(lines) + "\n",
                                                              encoding="utf-8")
        topics.append({"id": tid, "title": title, "question": question, "boundary": boundary,
                       "chapters": sids, "members": [u["id"] for u in keep],
                       "size": len(members)})

    tmap = {t["id"]: t for t in topics}

    def write_level(folder, rows, level, child_map):
        out = []
        for rid, title, question, children in rows:
            rows_md = [f"# {title}", "", f"**问题：** {question}", ""]
            for c in children:
                if c in child_map:
                    rows_md.append(f'- [{child_map[c]}](../{folder_of(c)}/{c}.md)')
            (K / "structure" / folder / f"{rid}.md").parent.mkdir(parents=True, exist_ok=True)
            (K / "structure" / folder / f"{rid}.md").write_text("\n".join(rows_md) + "\n",
                                                                encoding="utf-8")
            out.append({"id": rid, "level": level, "title": title, "question": question,
                        "children": children})
        return out

    def folder_of(cid):
        if cid.startswith("theme-"):
            return "themes"
        if cid.startswith("dim-"):
            return "dimensions"
        if cid.startswith("domain-"):
            return "domains"
        return "topics"

    themes = write_level("themes", THEMES, "theme",
                         {t["id"]: t["title"] for t in topics})
    dims = write_level("dimensions", DIMENSIONS, "dimension",
                       {t["id"]: t["title"] for t in themes})
    domains = write_level("domains", DOMAINS, "domain",
                          {d["id"]: d["title"] for d in dims})

    hierarchy = {"topics": topics, "themes": themes, "dimensions": dims, "domains": domains}
    (K / "structure" / "_index.json").write_text(json.dumps(hierarchy, ensure_ascii=False),
                                                 encoding="utf-8")
    (K / "structure" / "hierarchy.json").write_text(
        json.dumps({"levels": {"topic": len(topics), "theme": len(themes),
                               "dimension": len(dims), "domain": len(domains)},
                    **hierarchy}, ensure_ascii=False, indent=1), encoding="utf-8")
    print({"topics": len(topics), "themes": len(themes), "dimensions": len(dims),
           "domains": len(domains)})
    return hierarchy


if __name__ == "__main__":
    main()
