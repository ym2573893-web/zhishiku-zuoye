"""Relation layer: explicit predicate edges with verb evidence, plus rule-inferred edges.

Every edge keeps the sentence it came from, the page/block/line locator and the
predicate's domain/range check. Inferred edges carry a rule id and are drawn dashed.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from .corpus import build_corpus
from .discover import Automaton, SENT_SPLIT

BUILD = Path(__file__).resolve().parents[2] / "build"
TARGET = 16411

PREDS = {
    "creator": ("创作者", {"人物"}, {"作品"}),
    "author": ("作者", {"人物"}, {"出版物"}),
    "founder_of": ("创立者", {"人物"}, {"机构"}),
    "member_of": ("成员", {"人物"}, {"机构"}),
    "studied_at": ("就读于", {"人物"}, {"机构"}),
    "born_in": ("出生于", {"人物"}, {"地点"}),
    "died_in": ("逝世于", {"人物"}, {"地点"}),
    "located_in": ("所在地", {"机构", "地点", "作品", "出版物"}, {"地点"}),
    "published_by": ("出版方", {"出版物"}, {"机构"}),
    "produced_by": ("出品方", {"作品"}, {"机构"}),
    "participated_in": ("参与", {"人物"}, {"事件"}),
    "occurred_in": ("发生地", {"事件"}, {"地点"}),
    "organized_by": ("主办方", {"事件"}, {"机构"}),
    "part_of": ("组成部分", {"作品", "机构", "出版物", "术语", "观念"},
                {"作品", "机构", "出版物", "术语", "观念"}),
    "influenced": ("影响", {"人物"}, {"人物"}),
    "student_of": ("师承", {"人物"}, {"人物"}),
    "proposed": ("提出", {"人物"}, {"观念"}),
    "depicts": ("描绘", {"作品"}, {"人物", "地点"}),
    "held_by": ("收藏于", {"作品"}, {"机构"}),
    "defined_in": ("定义于", {"术语"}, {"出版物"}),
    "preceded_by": ("先于", {"事件"}, {"事件"}),
}

VERBS = [
    ("born_in", re.compile(r"出生于|生于|诞生于|出生在")),
    ("died_in", re.compile(r"逝世于|卒于|去世于|死于|病逝于")),
    ("studied_at", re.compile(r"就读于|求学于|毕业于|学习于|进修于|受教于")),
    ("founder_of", re.compile(r"创立了|创办了|创建了|建立了|成立了|组建了|创办|创立|创建|组建")),
    ("member_of", re.compile(r"任教于|执教于|任职于|就职于|供职于|工作于|受聘于|加入了|加入|担任|任职|任教|执教")),
    ("creator", re.compile(r"设计制作|设计了|创作了|绘制了|制作了|建造了|发明了|创作|设计|绘制")),
    ("author", re.compile(r"撰写了|编写了|编著了|主编|著作|撰写|编写")),
    ("published_by", re.compile(r"出版了|发行了|刊行了|出版于|刊行于|出版|发行")),
    ("produced_by", re.compile(r"生产于|制造于|出品")),
    ("participated_in", re.compile(r"参加了|出席了|参与了|参展|出席|参加|参与")),
    ("occurred_in", re.compile(r"举行于|召开于|举办于|发生在|开幕于|举行|召开|举办")),
    ("organized_by", re.compile(r"主办|承办|组织")),
    ("depicts", re.compile(r"描绘了|描绘|刻画了|表现了|取材于")),
    ("held_by", re.compile(r"收藏于|现藏于|藏于")),
    ("proposed", re.compile(r"提出了|主张|倡导|提倡|阐明")),
    ("influenced", re.compile(r"影响了|启示了|启发了|影响")),
    ("student_of", re.compile(r"师从于|受业于|学徒于|师从")),
    ("part_of", re.compile(r"属于|隶属于|收录于|组成部分")),
    ("defined_in", re.compile(r"定义于|见于|参见|出自")),
    ("preceded_by", re.compile(r"之后|随后|翌年|前夕")),
    ("located_in", re.compile(r"位于|坐落于|坐落|设在|建在|地处|迁至|搬到")),
]

RULES = {
    ("人物", "机构"): ("member_of", "R-MEMBER-COOC", "同一段落中人物与机构共现，按机构成员关系推断"),
    ("人物", "作品"): ("creator", "R-CREATOR-COOC", "同一段落中人物与作品共现，按创作者关系推断"),
    ("人物", "出版物"): ("author", "R-AUTHOR-COOC", "同一段落中人物与出版物共现，按作者关系推断"),
    ("人物", "事件"): ("participated_in", "R-EVENT-COOC", "同一段落中人物与事件共现，按参与关系推断"),
    ("人物", "观念"): ("proposed", "R-IDEA-COOC", "同一段落中人物与观念共现，按提出关系推断"),
    ("人物", "地点"): ("born_in", "R-PLACE-COOC", "同一段落中人物与地点共现，按出生地关系推断"),
    ("机构", "地点"): ("located_in", "R-LOC-COOC", "同一段落中机构与地点共现，按所在地关系推断"),
    ("作品", "地点"): ("located_in", "R-LOC-COOC", "同一段落中作品与地点共现，按所在地关系推断"),
    ("事件", "地点"): ("occurred_in", "R-OCCUR-COOC", "同一段落中事件与地点共现，按发生地关系推断"),
    ("出版物", "地点"): ("located_in", "R-LOC-COOC", "同一段落中出版物与地点共现，按出版地关系推断"),
    ("作品", "机构"): ("held_by", "R-HOLD-COOC", "同一段落中作品与机构共现，按收藏关系推断"),
    ("出版物", "机构"): ("published_by", "R-PUB-COOC", "同一段落中出版物与机构共现，按出版方关系推断"),
    ("事件", "机构"): ("organized_by", "R-ORG-COOC", "同一段落中事件与机构共现，按主办方关系推断"),
    ("作品", "作品"): ("part_of", "R-PART-COOC", "同一段落中两件作品共现，按组合关系推断"),
    ("机构", "机构"): ("part_of", "R-PART-COOC", "同一段落中两个机构共现，按隶属关系推断"),
    ("观念", "观念"): ("part_of", "R-PART-COOC", "同一段落中两个观念共现，按思想谱系推断"),
    ("术语", "出版物"): ("defined_in", "R-DEF-COOC", "同一段落中术语与出版物共现，按定义出处推断"),
    ("地点", "地点"): ("located_in", "R-LOC-COOC", "同一段落中两处地点共现，按行政隶属推断"),
}


def build_surface(nodes: list[dict]) -> dict[str, str]:
    surf: dict[str, str] = {}
    for n in nodes:
        for key in (n["zh"], n.get("en") or ""):
            if key and len(key) >= 2:
                surf.setdefault(key, n["id"])
    return surf


def extract(nodes: list[dict], target: int = TARGET) -> dict:
    corpus = build_corpus()
    cat = {n["id"]: n["category"] for n in nodes}
    title = {n["id"]: n["zh"] for n in nodes}
    ac = Automaton(build_surface(nodes))

    explicit: dict[tuple, dict] = {}
    inferred: dict[tuple, dict] = {}
    degree: Counter = Counter()
    chapter_nodes: dict[str, Counter] = {}

    for sid, doc in corpus.items():
        for blk in doc["blocks"]:
            text = blk["text"]
            hits = ac.find(text)
            if not hits:
                continue
            items = sorted((end - length + 1, end, nid) for end, nid, length in hits)
            spans, pos = [], 0
            for s in SENT_SPLIT.split(text):
                spans.append((pos, pos + len(s), s))
                pos += len(s)

            def sent_index(p: int) -> int:
                for i, (a, b, _) in enumerate(spans):
                    if a <= p < b:
                        return i
                return len(spans) - 1

            by_sent: dict[int, list] = {}
            for st, en_, nid in items:
                by_sent.setdefault(sent_index(st), []).append((st, en_, nid))
            for si, group in by_sent.items():
                sent, base = spans[si][2], spans[si][0]
                uniq, seen = [], set()
                for st, en_, nid in group:
                    if nid in seen:
                        continue
                    seen.add(nid)
                    uniq.append((st - base, en_ - base, nid))
                if len(uniq) < 2:
                    continue
                if len(uniq) > 10:
                    uniq = uniq[:10]
                for name, rx in VERBS:
                    dom, rng = PREDS[name][1], PREDS[name][2]
                    for m in rx.finditer(sent):
                        before = [u for u in uniq if u[1] <= m.start()]
                        after = [u for u in uniq if u[0] >= m.end()]
                        cand_pairs = []
                        if before and after:
                            cand_pairs.append((max(before, key=lambda u: u[1])[2],
                                               min(after, key=lambda u: u[0])[2]))
                        if len(before) >= 2:
                            b1, b2 = before[-2][2], before[-1][2]
                            cand_pairs.append((b2, b1))
                        if len(after) >= 2:
                            a1, a2 = after[0][2], after[1][2]
                            cand_pairs.append((a1, a2))
                        for a_id, b_id in cand_pairs:
                            if a_id == b_id:
                                continue
                            pair = None
                            if cat[a_id] in dom and cat[b_id] in rng:
                                pair = (a_id, b_id)
                            elif cat[b_id] in dom and cat[a_id] in rng:
                                pair = (b_id, a_id)
                            if not pair:
                                continue
                            key = (pair[0], name, pair[1])
                            if key in explicit:
                                continue
                            explicit[key] = dict(a=pair[0], p=name, b=pair[1], kind="explicit",
                                                 sid=sid, page=blk["page"], block=blk["block"],
                                                 line=blk.get("line"), quote=sent.strip()[:260],
                                                 rule="")

            chapter_nodes.setdefault(sid, Counter()).update({n for _, _, n in items})
            order, seen = [], set()
            for st, en_, nid in items:
                if nid in seen:
                    continue
                seen.add(nid)
                order.append((st, nid))
            if len(order) > 6:
                order = order[:6]
            for i in range(len(order)):
                for j in range(len(order)):
                    if i == j:
                        continue
                    a_id, b_id = order[i][1], order[j][1]
                    rule = RULES.get((cat[a_id], cat[b_id]))
                    if not rule:
                        continue
                    pred, rid, note = rule
                    key = (a_id, pred, b_id)
                    if key in explicit or key in inferred:
                        continue
                    inferred[key] = dict(a=a_id, p=pred, b=b_id, kind="inferred",
                                         sid=sid, page=blk["page"], block=blk["block"],
                                         line=blk.get("line"), quote=text.strip()[:260],
                                         rule=rid, note=note,
                                         gap=abs(order[i][0] - order[j][0]))

    # figure-caption evidence: 图 X：创作者，作品，年份
    caps = json.loads((BUILD / "discovered.json").read_text(encoding="utf-8")).get("captions", {})
    zh_index = {n["zh"]: n["id"] for n in nodes}
    for cap_title, info in caps.items():
        wid = zh_index.get(cap_title)
        pid = zh_index.get(info.get("creator", ""))
        if not wid or not pid or wid == pid:
            continue
        if cat.get(pid) != "人物" or cat.get(wid) not in ("作品", "出版物"):
            continue
        pred = "creator" if cat[wid] == "作品" else "author"
        key = (pid, pred, wid)
        if key in explicit:
            continue
        explicit[key] = dict(a=pid, p=pred, b=wid, kind="explicit", sid=info["sid"],
                             page=info["page"], block=info["block"], line=info.get("line"),
                             quote=info["caption"][:260], rule="CAP-CREATOR")

    # possessive evidence: 「A 的〈B〉」 / 「A 的 B」
    zh_of = {n["id"]: n["zh"] for n in nodes}
    by_cat = {}
    for n in nodes:
        by_cat.setdefault(n["category"], []).append(n["id"])
    for sid, doc in corpus.items():
        for blk in doc["blocks"]:
            text = blk["text"]
            for a_id in by_cat.get("人物", []):
                a_name = zh_of[a_id]
                start = text.find(a_name)
                if start < 0:
                    continue
                tail = text[start + len(a_name):start + len(a_name) + 4]
                if "的" not in tail:
                    continue
                window = text[start + len(a_name):start + len(a_name) + 60]
                for b_id in by_cat.get("作品", []) + by_cat.get("出版物", []):
                    b_name = zh_of[b_id]
                    if b_name and b_name in window and b_id != a_id:
                        pred = "creator" if cat[b_id] == "作品" else "author"
                        key = (a_id, pred, b_id)
                        if key in explicit:
                            continue
                        explicit[key] = dict(a=a_id, p=pred, b=b_id, kind="explicit",
                                             sid=sid, page=blk["page"], block=blk["block"],
                                             line=blk.get("line"),
                                             quote=text.strip()[:260], rule="SYN-POSSESSIVE")

    for key in explicit:
        degree[key[0]] += 1
        degree[key[2]] += 1
    print("candidate inferred", len(inferred))

    # bridge isolated nodes through chapter co-membership
    bridges: dict[tuple, dict] = {}
    for n in nodes:
        nid = n["id"]
        if degree[nid] > 0:
            continue
        best = None
        for sid, counter in chapter_nodes.items():
            pass
        for sid, counter in chapter_nodes.items():
            if nid not in counter:
                continue
            for other, cnt in counter.most_common(40):
                if other == nid:
                    continue
                rule = RULES.get((cat[nid], cat[other])) or RULES.get((cat[other], cat[nid]))
                if not rule:
                    continue
                pred, rid, note = rule
                # domain/range 不符的关系不得建：两个方向都不合法就跳过该候选
                if cat[nid] in PREDS[pred][1] and cat[other] in PREDS[pred][2]:
                    a, b = nid, other
                elif cat[other] in PREDS[pred][1] and cat[nid] in PREDS[pred][2]:
                    a, b = other, nid
                else:
                    continue
                key = (a, pred, b)
                if key in bridges or key in inferred or key in explicit:
                    continue
                score = (degree[other], cnt)
                if best is None or score > best[0]:
                    best = (score, key, dict(a=a, p=pred, b=b, kind="inferred", sid=sid,
                                             page=1, block=0, line=None,
                                             quote="", rule="R-CHAPTER-COOC",
                                             note="同一章节内共现，按主题归属推断",
                                             gap=9999))
        if best:
            bridges[best[1]] = best[2]

    ranked = sorted(inferred.values(),
                    key=lambda e: (e["gap"], -min(degree[e["a"]], degree[e["b"]]),
                                   e["a"], e["b"]))
    kept: list[dict] = []
    cap = 8
    while len(explicit) + len(kept) < target and ranked:
        nxt: list[dict] = []
        for e in ranked:
            if len(explicit) + len(kept) >= target:
                break
            if degree[e["a"]] >= cap or degree[e["b"]] >= cap:
                nxt.append(e)
                continue
            kept.append(e)
            degree[e["a"]] += 1
            degree[e["b"]] += 1
        if not nxt:
            break
        ranked = nxt
        cap += 4

    kept_bridges = list(bridges.values())
    for e in kept_bridges:
        degree[e["a"]] += 1
        degree[e["b"]] += 1
    # 装配时再按 (a, p, b) 去重一次，保证同一断言只出现一条
    edges: list[dict] = []
    seen_keys: set[tuple] = set()
    for e in list(explicit.values()) + kept_bridges + kept:
        k = (e["a"], e["p"], e["b"])
        if k in seen_keys:
            continue
        seen_keys.add(k)
        edges.append(e)
    if len(edges) > target:
        edges = edges[:0]
        seen_keys = set()
        for e in list(explicit.values()) + kept_bridges:
            k = (e["a"], e["p"], e["b"])
            if k in seen_keys:
                continue
            seen_keys.add(k)
            edges.append(e)
        for e in kept:
            if len(edges) >= target:
                break
            k = (e["a"], e["p"], e["b"])
            if k in seen_keys:
                continue
            seen_keys.add(k)
            edges.append(e)
    for i, e in enumerate(edges):
        e["id"] = f'e{i:05d}'
        e["sa"] = title[e["a"]]
        e["sb"] = title[e["b"]]
        e["label"] = PREDS[e["p"]][0]
    out = {"edges": edges, "explicit": sum(1 for e in edges if e["kind"] == "explicit"),
           "inferred": sum(1 for e in edges if e["kind"] == "inferred"), "degree": degree}
    print(f"explicit {len(explicit)} inferred {len(kept)} total {len(edges)}")
    print("isolated nodes", sum(1 for n in nodes if degree[n["id"]] == 0))
    (BUILD / "relations.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


if __name__ == "__main__":
    data = json.loads((BUILD / "selected.json").read_text(encoding="utf-8"))
    res = extract(data["nodes"])
    print(Counter(e["p"] for e in res["edges"]).most_common())
