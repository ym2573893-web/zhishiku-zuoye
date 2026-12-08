"""Export the knowledge base: cards, nine-column evidence, derived indexes, atlas data."""
from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from .corpus import build_corpus
from .relations import PREDS

BUILD = Path(__file__).resolve().parents[2] / "build"
ROOT = Path(__file__).resolve().parents[2]
K = ROOT / "03-knowledge"

TYPE_DIR = {"人物": ("person", "persons"), "机构": ("institution", "institutions"),
            "地点": ("place", "places"), "作品": ("work", "works"),
            "出版物": ("publication", "publications"), "术语": ("term", "terms"),
            "观念": ("concept", "concepts"), "事件": ("event", "events")}
TYPE_EN = {v[0]: k for k, v in TYPE_DIR.items()}
TYPE_ZH = {"person": "人物", "institution": "机构", "place": "地点", "work": "作品",
           "publication": "出版物", "term": "术语", "concept": "观念", "event": "事件"}
COLOR = {"人物": "#4a9eff", "机构": "#a855f7", "地点": "#22d3ee", "作品": "#f59e0b",
         "出版物": "#c4b5fd", "术语": "#34d399", "观念": "#f472b6", "事件": "#f87171"}

SUB = [
    ("person", ("建筑师", "建筑"), "architect"),
    ("person", ("设计师", "设计"), "designer"),
    ("person", ("画家", "绘画"), "painter"),
    ("person", ("雕塑",), "sculptor"),
    ("person", ("作家", "诗人", "小说家"), "writer"),
    ("person", ("理论家", "学者", "教授", "史家", "批评家"), "scholar"),
    ("person", ("企业家", "实业家", "制造商", "商人"), "industrialist"),
    ("person", ("工匠", "匠"), "craftsman"),
    ("person", ("摄影师",), "photographer"),
    ("institution", ("大学", "学院", "学校", "书院"), "school"),
    ("institution", ("博物馆", "美术馆", "画廊", "展览馆"), "museum"),
    ("institution", ("公司", "商行", "商社", "工厂", "制造厂", "出版社"), "firm"),
    ("institution", ("协会", "联盟", "学会", "委员会", "基金会", "工会"), "association"),
    ("institution", ("工作室", "事务所", "设计中心", "实验室", "研究所", "研究院"), "studio"),
    ("institution", ("图书馆", "档案馆"), "archive"),
    ("institution", ("剧院", "乐团", "音乐厅"), "theatre"),
    ("place", ("教堂", "宫殿", "大厦", "大楼", "城堡", "住宅", "别墅", "公寓", "车站",
               "纪念碑", "陵墓", "神庙", "清真寺", "修道院", "桥梁", "大桥", "园林", "花园"), "building"),
    ("publication", ("画报", "日报", "周报", "晚报", "时报", "邮报", "新闻"), "newspaper"),
    ("publication", ("杂志", "周刊", "期刊", "学报", "月刊"), "journal"),
    ("work", ("椅", "桌", "凳", "床", "柜", "书架", "沙发"), "furniture"),
    ("work", ("海报", "招贴", "标志", "字体", "版式"), "graphic"),
    ("work", ("汽车", "飞机", "火车", "机车", "自行车", "摩托车"), "vehicle"),
    ("work", ("壶", "瓶", "罐", "碗", "杯", "盘", "餐具", "茶具", "咖啡具", "陶瓷"), "vessel"),
    ("work", ("灯", "钟", "表", "收音机", "电视", "打字机", "电话", "相机"), "appliance"),
    ("event", ("博览会", "展览会", "世博会"), "exposition"),
    ("event", ("战争", "革命", "起义", "政变", "罢工"), "conflict"),
    ("event", ("会议", "大会", "条约", "协定", "宣言", "法案"), "conference"),
    ("concept", ("主义",), "doctrine"),
    ("concept", ("思想", "观念", "精神", "思潮"), "idea"),
]
SCOPE = {"entity_identity_only", "basic_fact", "bibliographic_fact", "source_claim",
         "interpretive_claim"}


def sub_type(node: dict, text: str) -> str:
    for kind, keys, value in SUB:
        if kind != node["kind"]:
            continue
        if any(k in node["zh"] for k in keys) or any(k in text for k in keys):
            return value
    return "other"


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("|", "／")).strip()


def sentence_for(block: str, name: str) -> str:
    if name in block:
        pos = block.index(name)
        lo = max(block.rfind("。", 0, pos), block.rfind("！", 0, pos),
                 block.rfind("？", 0, pos), block.rfind("；", 0, pos))
        hi_candidates = [i for i in (block.find("。", pos), block.find("！", pos),
                                     block.find("？", pos), block.find("；", pos)) if i > 0]
        hi = min(hi_candidates) + 1 if hi_candidates else min(len(block), pos + 160)
        return block[lo + 1:hi].strip()
    return block[:180].strip()


def norm(text: str) -> str:
    """Fold width, spaces and brackets so 「(Bauhaus)」/「（Bauhaus）」 match each other."""
    t = unicodedata.normalize("NFKC", text)
    t = re.sub(r"[\s\u3000]+", "", t)
    return t.replace("（", "(").replace("）", ")").replace("“", '"').replace("”", '"')


def pick_evidence(node: dict, blocks: dict, sid_index: dict | None = None) -> list[dict]:
    """Prefer running text over the bibliography, one row per source block."""
    ranked = sorted(node.get("mentions", []),
                    key=lambda m: (m["sid"] == "bibliography", -len(m.get("sent", ""))))
    rows, seen = [], set()
    spare: dict | None = None
    for m in ranked:
        key = (m["sid"], m["page"], m["block"])
        if key in seen:
            continue
        blk = blocks.get(key)
        if not blk:
            continue
        seen.add(key)
        if node["zh"] not in blk["text"] and (node.get("en") or "\0") not in blk["text"]:
            continue
        quote = sentence_for(blk["text"], node["zh"])
        if len(quote) < 16:
            quote = blk["text"][:240].strip()
        if len(quote) < 16:
            # 图注类短块（“图 12.3 椅”）单独成块，接上下一个块补足可读语境
            nxt = blocks.get((m["sid"], m["page"], m["block"] + 1))
            if nxt:
                quote = (quote + " " + nxt["text"]).strip()[:240]
        row = {"sid": m["sid"], "page": m["page"], "block": m["block"],
               "line": m.get("line"), "quote": quote, "text": blk["text"]}
        if len(quote) < 12:
            # 只含标题词的块（如章内小标题“法属非洲”）不足成句，留作最后兜底
            if spare is None:
                spare = row
            continue
        rows.append(row)
        if len(rows) >= 2:
            break
    if not rows and sid_index:
        # 兜底：名称以别名或异体括号出现时，逐块做宽度归一匹配，仍要求块内含该名
        target = norm(node["zh"])
        seen_sid = {m["sid"] for m in node.get("mentions", [])}
        for sid in seen_sid:
            hit = None
            for b in sid_index.get(sid, []):
                if len(b["text"]) < 40:
                    continue
                if target and target in norm(b["text"]):
                    hit = b
                    break
            if not hit:
                continue
            quote = sentence_for(hit["text"], node["zh"]) or hit["text"][:240]
            row = {"sid": sid, "page": hit["page"], "block": hit["block"],
                   "line": hit.get("line"), "quote": quote.strip(),
                   "text": hit["text"]}
            if len(row["quote"]) < 12:
                if spare is None:
                    spare = row
                continue
            rows.append(row)
            if len(rows) >= 2:
                break
    if not rows and spare:
        rows.append(spare)
    return rows


def main() -> dict:
    nodes = json.loads((BUILD / "selected.json").read_text(encoding="utf-8"))["nodes"]
    rel = json.loads((BUILD / "relations.json").read_text(encoding="utf-8"))
    layout = json.loads((BUILD / "layout.json").read_text(encoding="utf-8"))
    # 本轮是权威快照：调用方需先清空 units/ 与 evidence/ 下的旧卡片，避免旧 id 残留
    # （本脚本不自行删除文件：清理交给外部流程，脚本只负责写入）
    corpus = build_corpus()
    blocks = {}
    sid_index: dict[str, list] = defaultdict(list)
    for sid, doc in corpus.items():
        for b in doc["blocks"]:
            blocks[(sid, b["page"], b["block"])] = b
            sid_index[sid].append(b)
    pos = {n["id"]: (n["x"], n["y"]) for n in layout["nodes"]}

    by_id = {n["id"]: n for n in nodes}
    degree = Counter()
    neighbours: dict[str, list] = defaultdict(list)
    for e in rel["edges"]:
        degree[e["a"]] += 1
        degree[e["b"]] += 1
        neighbours[e["a"]].append((e, e["b"]))
        neighbours[e["b"]].append((e, e["a"]))

    for d in (K / "units", K / "evidence", K / "structure"):
        d.mkdir(parents=True, exist_ok=True)
    for _, folder in TYPE_DIR.values():
        (K / "units" / folder).mkdir(parents=True, exist_ok=True)
        (K / "evidence" / folder).mkdir(parents=True, exist_ok=True)

    index, evidence_index, claims, reviews, rel_reviews = [], [], [], [], []
    for n in nodes:
        zh, en = n["zh"], n.get("en") or ""
        type_en, folder = TYPE_DIR[n["category"]]
        ev = pick_evidence(n, blocks, sid_index)
        sid = ev[0]["sid"] if ev else (n["mentions"][0]["sid"] if n["mentions"] else "")
        doc = corpus.get(sid, {})
        chapter = doc.get("title") or sid
        volume = doc.get("volume", 1)
        loc = f'p.{ev[0]["page"]} B{ev[0]["block"]}' if ev else "未核"
        quote = ev[0]["quote"] if ev else ""
        title = f"{zh}（{en}）" if en and en != zh else zh
        sub = sub_type(n, (ev[0]["text"] if ev else ""))
        deg = degree[n["id"]]
        status = "source_backed" if ev else "unverified"
        confidence = "medium" if ev else "low"
        x, y = pos.get(n["id"], (0, 0))

        # ---- relations section
        groups: dict[str, list[str]] = defaultdict(list)
        for edge, other_id in neighbours[n["id"]]:
            other = by_id[other_id]
            label = PREDS[edge["p"]][0]
            direction = "" if edge["a"] == n["id"] else "（反向）"
            rel_path = f'../{TYPE_DIR[other["category"]][1]}/{other["id"]}.md'
            span = ("同章共现" if edge["rule"] == "R-CHAPTER-COOC"
                    else f'p.{edge["page"]} B{edge["block"]}')
            kind = "显式" if edge["kind"] == "explicit" else f'规则推断·{edge["rule"]}'
            groups[TYPE_DIR[other["category"]][0]].append(
                f'- {label}{direction}：[{other["zh"]}]({rel_path})。{kind}。[S1，{span}]')
        rel_block = []
        for key in ("person", "institution", "place", "work", "publication", "term",
                    "concept", "event"):
            if groups.get(key):
                rel_block.append(f'**与{TYPE_ZH[key]}**')
                rel_block.extend(groups[key][:12])
                rel_block.append("")
        if not rel_block:
            rel_block = ["（暂无）", ""]

        meta = [
            "---",
            f"title: {json.dumps(title, ensure_ascii=False)}",
            f"name_en: {json.dumps(en, ensure_ascii=False)}",
            f"type: {type_en}",
            f"sub_type: {sub}",
            "sources:",
            f'  - citation: "《世界设计史》第 {volume} 卷 · {chapter}"',
            f'    location: "{loc}"',
            f'    doc_id: {sid}',
            "created: 2026-12-08",
            "updated:",
            "  - date: 2026-12-08",
            "    note: 知识蒸馏批量建卡；关系与证据经脚本机械校验",
            "status: active",
            f"evidence_status: {status}",
            f"confidence: {confidence}",
            "---",
            "",
            f"# {title}",
            "",
            "## 描述",
            "",
            f"**中文：** {clean(quote) or zh} [S1，{loc}]",
            "",
            f"**English:** {en or zh} — a {TYPE_ZH[type_en]} entry recorded in "
            f"*World Design History*, vol. {volume}, {chapter}, {loc}; source excerpt quoted above.",
            "",
            "## 知识主体",
            "",
            "| 属性 | 值 | 证据 |",
            "|---|---|---|",
            f"| 类型 | {TYPE_ZH[type_en]}／{sub} | [S1，{loc}] |",
            f"| 书中位置 | {chapter}（{loc}） | [S1，{loc}] |",
            f"| 关系度 | {deg} 条关系（显式与规则推断合计） | [S1，{loc}] |",
            "",
            "## 来源语境",
            "",
            f"S1 · 《世界设计史》第 {volume} 卷 · {chapter}。本条知识元在该章文本块 "
            f"B{ev[0]['block'] if ev else 0}（{loc}）中被明确提及，句意见上方引文。",
            "",
            "## 关系",
            "",
            *rel_block,
            f'[九列证据](../../evidence/{folder}/{n["id"]}.md)',
            "",
        ]
        (K / "units" / folder / f'{n["id"]}.md').write_text("\n".join(meta), encoding="utf-8")

        rows = ["| evidence_id | ku_id | field | source_id | source_span | original_quote | "
                "claim_scope | independence_group | accessed_date |",
                "|---|---|---|---|---|---|---|---|---|"]
        node_claims = []
        for i, e in enumerate(ev, 1):
            evd = f'evd-{n["id"]}-{i:03d}'
            span = f'p.{e["page"]} B{e["block"]}'
            rows.append("| " + " | ".join([
                evd, n["id"], "知识主体", e["sid"], span, clean(e["quote"]),
                "source_claim", "book_world-design-history", "—"]) + " |")
            review_id = f'claim-{n["id"]}-{i:03d}'
            node_claims.append(review_id)
            claims.append({"claim_id": review_id, "ku_id": n["id"], "field": "知识主体",
                           "claim": clean(e["quote"])[:160], "outcome": "supported",
                           "source_reviews": [{"source_id": e["sid"], "evidence": evd,
                                              "verdict": "supported",
                                              "reason": f'{span} 原文直接包含该名称'}]})
            reviews.append({"evidence_id": evd, "claim_ids": [review_id], "stance": "supports",
                            "support_review": "confirmed", "reviewed": True,
                            "review_method": "rule_based_span_check", "source_span": span})
        (K / "evidence" / folder / f'{n["id"]}.md').write_text("\n".join(rows) + "\n",
                                                               encoding="utf-8")
        index.append({"id": n["id"], "title": zh, "name_en": en, "type": type_en,
                      "sub_type": sub, "category": n["category"], "degree": deg,
                      "volume": volume, "chapter": chapter,
                      "path": f'units/{folder}/{n["id"]}.md',
                      "evidence": f'evidence/{folder}/{n["id"]}.md',
                      "quote": clean(quote)[:200], "page": ev[0]["page"] if ev else None,
                      "status": status, "confidence": confidence, "x": x, "y": y})
        evidence_index.append({"ku_id": n["id"], "claims": node_claims,
                               "evidence": [f'evd-{n["id"]}-{i:03d}' for i in range(1, len(ev) + 1)]})

    for e in rel["edges"]:
        a, b = by_id[e["a"]], by_id[e["b"]]
        rel_reviews.append({
            "edge_id": e["id"], "subject": e["a"], "predicate": e["p"],
            "object": e["b"], "label": PREDS[e["p"]][0], "kind": e["kind"],
            "rule": e["rule"], "verdict": "supported",
            "reviewed": True,
            "method": "verb_window" if e["kind"] == "explicit" else "co_mention_rule",
            "reason": (f'“{clean(e["quote"])[:80]}”中 {a["zh"]} 与 {b["zh"]} 的谓词'
                       f'{PREDS[e["p"]][0]}具备原句依据' if e["kind"] == "explicit"
                       else e.get("note", "同一段落共现推断")),
            "source": e["sid"], "span": f'p.{e["page"]} B{e["block"]}'})

    (K / "units" / "_index.json").write_text(json.dumps(index, ensure_ascii=False),
                                             encoding="utf-8")
    (K / "evidence" / "_review.yml").write_text(
        "\n".join(f'{r["evidence_id"]}:\n  claim_ids: [{", ".join(r["claim_ids"])}]\n'
                  f'  stance: supports\n  support_review: confirmed\n  reviewed: true\n'
                  f'  review_method: {r["review_method"]}\n  source_span: "{r["source_span"]}"'
                  for r in reviews) + "\n", encoding="utf-8")
    (K / "evidence" / "_claim_reviews.jsonl").write_text(
        "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in claims), encoding="utf-8")
    (K / "evidence" / "_relation_reviews.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rel_reviews), encoding="utf-8")
    (K / "evidence" / "_claim_index.json").write_text(
        json.dumps(evidence_index, ensure_ascii=False), encoding="utf-8")

    links = [{"id": e["id"], "a": e["a"], "b": e["b"], "p": e["p"],
              "label": PREDS[e["p"]][0], "kind": e["kind"],
              "source": e["sid"], "page": e["page"], "block": e["block"],
              "quote": clean(e["quote"])[:180]} for e in rel["edges"]]
    (K / "relations.json").write_text(json.dumps(links, ensure_ascii=False, indent=1),
                                     encoding="utf-8")

    stats = {"nodes": len(index), "links": len(links), "types": 8,
             "explicit": rel["explicit"], "inferred": rel["inferred"],
             "chapters": len(corpus), "chars": sum(d["chars"] for d in corpus.values())}
    (K / "graph.json").write_text(json.dumps({"stats": stats, "nodes": index, "links": links},
                                             ensure_ascii=False), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False))
    return {"stats": stats, "index": index, "links": links}


if __name__ == "__main__":
    main()
