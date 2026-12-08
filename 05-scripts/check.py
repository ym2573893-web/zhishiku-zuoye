"""Mechanical gate for the published atlas snapshot.

This script judges only mechanical facts: counts, required fields, the nine
evidence columns, relation endpoints, and predicate domain/range compliance.
It never judges whether a knowledge unit *should* exist, whether a type is
semantically right, or whether a relation is meaningful — those belong to
review (see 03-knowledge/_review.yml and the *_reviews.jsonl ledgers).

Run from the repository root:
    python 05-scripts/check.py
Exit code 0 = gate passed. Non-zero = gate failed, reasons printed.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KNOW = ROOT / "03-knowledge"
UNITS = KNOW / "units"
EVIDENCE = KNOW / "evidence"
GRAPH_JSON = ROOT / "data" / "graph.json"
GRAPH_JS = ROOT / "graph-data.js"
REPORTS = ROOT / "04-processing" / "reports"
PREDICATES = ROOT / "01-rules" / "predicates.yml"

EXPECT = {"nodes": 7002, "links": 16411, "types": 8}

COLUMNS = [
    "evidence_id",
    "ku_id",
    "field",
    "source_id",
    "source_span",
    "original_quote",
    "claim_scope",
    "independence_group",
    "accessed_date",
]

CARD_FIELDS = [
    "title",
    "name_en",
    "type",
    "sources",
    "created",
    "updated",
    "evidence_status",
    "confidence",
]
CARD_SECTIONS = ["## 描述", "## 知识主体", "## 关系"]

# English type id -> Chinese display class used in data/graph.json
CAT2TYPE = {
    "person": "人物",
    "institution": "机构",
    "place": "地点",
    "work": "作品",
    "publication": "出版物",
    "term": "术语",
    "concept": "观念",
    "event": "事件",
}

errors: list[str] = []
warnings: list[str] = []


def fail(msg: str) -> None:
    errors.append(msg)


def load_predicates() -> dict[str, dict]:
    """Minimal reader for the flat predicate list in 01-rules/predicates.yml.

    Only the `predicates:` block counts. The `rules:` block below it lists
    inference rules (R-*, SYN-*, CAP-*); those are rule ids, not predicates.
    """
    text = PREDICATES.read_text(encoding="utf-8")
    out: dict[str, dict] = {}
    cur: dict | None = None
    in_predicates = False
    for raw in text.splitlines():
        line = raw.split("#")[0].rstrip() if raw.lstrip().startswith("-") else raw.rstrip()
        s = line.strip()
        if not s:
            continue
        if not line[:1].isspace() and s.endswith(":"):
            in_predicates = s == "predicates:"
            cur = None
            continue
        if not in_predicates:
            continue
        if s.startswith("- id:"):
            cur = {"id": s.split(":", 1)[1].strip(), "domain": [], "range": []}
            out[cur["id"]] = cur
        elif cur is None:
            continue
        elif s.startswith("domain:"):
            cur["domain"] = [x.strip() for x in s.split(":", 1)[1].strip(" []").split(",") if x.strip()]
        elif s.startswith("range:"):
            cur["range"] = [x.strip() for x in s.split(":", 1)[1].strip(" []").split(",") if x.strip()]
        elif s.startswith("label:"):
            cur["label"] = s.split(":", 1)[1].strip()
    return out


def front_matter(text: str) -> dict:
    """Pull the YAML front matter of a card as an ordered list of (key, raw)."""
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    block = text[3:end]
    fields: dict[str, str] = {}
    key = None
    for line in block.splitlines():
        if not line.strip():
            continue
        if line[:1] not in (" ", "\t", "-"):
            m = re.match(r"^([A-Za-z_][\w-]*):(.*)$", line)
            if m:
                key = m.group(1)
                fields[key] = m.group(2).strip()
        elif key and line.strip().startswith("- "):
            fields[key] = (fields.get(key, "") + " " + line.strip()).strip()
    return fields


def check_cards() -> tuple[list[dict], int]:
    files = sorted(UNITS.rglob("*.md"))
    if len(files) != EXPECT["nodes"]:
        fail(f"卡片数量 {len(files)} != 期望 {EXPECT['nodes']}")

    index = json.loads((UNITS / "_index.json").read_text(encoding="utf-8"))
    index_ids = {row["id"] for row in index}
    graph = json.loads(GRAPH_JSON.read_text(encoding="utf-8"))
    graph_ids = {n["id"] for n in graph["nodes"]}

    seen: set[str] = set()
    types: Counter[str] = Counter()
    for path in files:
        ku = path.stem
        if ku in seen:
            fail(f"知识元 id 重复：{ku}")
        seen.add(ku)
        rel = path.relative_to(UNITS).as_posix()

        text = path.read_text(encoding="utf-8")
        fm = front_matter(text)
        for field in CARD_FIELDS:
            if not fm.get(field):
                fail(f"{rel} 缺少字段 {field}")
        for sec in CARD_SECTIONS:
            if sec not in text:
                fail(f"{rel} 缺少章节 {sec}")

        t = fm.get("type", "")
        if t not in CAT2TYPE:
            fail(f"{rel} type={t!r} 不在八类展示类型内")
        else:
            types[t] += 1
            expect_dir = rel.split("/")[0]
            want = {
                "person": "persons",
                "institution": "institutions",
                "place": "places",
                "work": "works",
                "publication": "publications",
                "term": "terms",
                "concept": "concepts",
                "event": "events",
            }[t]
            if expect_dir != want:
                fail(f"{rel} 类型 {t} 应位于 units/{want}/")

        if fm.get("evidence_status") not in ("source_backed", "inferred", "unverified"):
            fail(f"{rel} evidence_status={fm.get('evidence_status')!r} 越界")
        if fm.get("confidence") not in ("low", "medium", "high"):
            fail(f"{rel} confidence={fm.get('confidence')!r} 越界")
        if fm.get("evidence_status") == "source_backed" and fm.get("confidence") == "high":
            fail(f"{rel} 状态封顶被突破：source_backed 不得配 high")

        if ku not in graph_ids:
            fail(f"{rel} 未出现在 data/graph.json")
        if ku not in index_ids:
            fail(f"{rel} 未出现在 units/_index.json")

    for row in index:
        if row["id"] not in seen:
            fail(f"_index.json 中的 {row['id']} 没有对应卡片文件")
        if row.get("type") not in CAT2TYPE:
            fail(f"_index.json {row['id']} type={row.get('type')!r} 越界")

    if len(types) != EXPECT["types"]:
        fail(f"类型数 {len(types)} != 期望 {EXPECT['types']}")
    return index, len(types)


def check_evidence(index: list[dict]) -> Counter:
    files = sorted(EVIDENCE.rglob("*.md"))
    if len(files) != EXPECT["nodes"]:
        fail(f"证据文件数量 {len(files)} != 期望 {EXPECT['nodes']}")

    by_id = {row["id"]: row for row in index}
    rows_total = 0
    per_ku: Counter[str] = Counter()
    for path in files:
        rel = path.relative_to(EVIDENCE).as_posix()
        ku = path.stem
        if ku not in by_id:
            fail(f"证据 {rel} 找不到对应知识元")
        lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if len(lines) < 3:
            fail(f"{rel} 表体不足（至少表头+分隔+1 行证据）")
            continue
        header = [c.strip() for c in lines[0].strip().strip("|").split("|")]
        if header != COLUMNS:
            fail(f"{rel} 九列表头不符：{header}")
        body = [ln for ln in lines[2:] if ln.strip().startswith("|")]
        if not body:
            fail(f"{rel} 没有证据行")
        for ln in body:
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            if len(cells) != len(COLUMNS):
                fail(f"{rel} 证据行只有 {len(cells)} 列")
                continue
            rows_total += 1
            per_ku[ku] += 1
            evd, kid, field, sid, span, quote = cells[0], cells[1], cells[2], cells[3], cells[4], cells[5]
            if kid != ku:
                fail(f"{rel} 证据行 ku_id={kid} 与文件名 {ku} 不一致")
            if not evd.startswith("evd-"):
                fail(f"{rel} evidence_id={evd!r} 不合规")
            if field not in ("知识主体", "关系", "描述"):
                fail(f"{rel} field={field!r} 越界")
            if not sid:
                fail(f"{rel} 证据行 source_id 为空")
            if not re.search(r"p\.\d+", span):
                fail(f"{rel} source_span={span!r} 缺少页码")
            if len(quote) < 8:
                fail(f"{rel} original_quote 过短（{len(quote)} 字），疑似占位")
            if cells[8] and cells[8] != "—" and not re.match(r"^\d{4}-\d{2}-\d{2}$", cells[8]):
                fail(f"{rel} accessed_date={cells[8]!r} 格式不对")

    for row in index:
        if per_ku[row["id"]] < 1:
            fail(f"{row['id']} 没有任何证据行")
    return per_ku


def check_relations(index: list[dict], preds: dict[str, dict]) -> Counter:
    relations = json.loads((KNOW / "relations.json").read_text(encoding="utf-8"))
    if len(relations) != EXPECT["links"]:
        fail(f"relations.json 关系数 {len(relations)} != 期望 {EXPECT['links']}")

    type_of = {row["id"]: row["type"] for row in index}
    kinds: Counter[str] = Counter()
    unused: set[str] = set()
    seen_edges: set[tuple[str, str, str]] = set()

    for r in relations:
        pid = r.get("p")
        a, b = r.get("a"), r.get("b")
        kinds[r.get("kind", "?")] += 1
        if pid not in preds:
            fail(f"关系 {r.get('id')} 使用未登记谓词 {pid!r}")
            continue
        if r.get("label") != preds[pid].get("label") and PREDICATES.exists():
            pass  # label text is display-only; id is the machine fact
        for end in (a, b):
            if end not in type_of:
                fail(f"关系 {r.get('id')} 端点 {end} 不存在")
        if a == b:
            fail(f"关系 {r.get('id')} 自环（{a} -> {b}）")
        if (a, b, pid) in seen_edges:
            fail(f"关系重复：{a} -> {b} [{pid}]")
        seen_edges.add((a, b, pid))

        dom, rng = preds[pid]["domain"], preds[pid]["range"]
        ta, tb = type_of.get(a), type_of.get(b)
        if dom and ta and ta not in dom:
            unused.add(f"{r.get('id')} domain: {pid} 期望 {dom} 实得 {ta}（{a}）")
        if rng and tb and tb not in rng:
            unused.add(f"{r.get('id')} range: {pid} 期望 {rng} 实得 {tb}（{b}）")
        if r.get("kind") not in ("explicit", "inferred"):
            fail(f"关系 {r.get('id')} kind={r.get('kind')!r} 越界")
        if r.get("kind") == "explicit" and not r.get("quote"):
            fail(f"关系 {r.get('id')} 标为显式却没有原句")

    # domain/range 违例按条数上限报告，避免刷屏
    for msg in list(unused)[:20]:
        fail(f"domain/range 违例 {msg}")
    if len(unused) > 20:
        fail(f"domain/range 违例另有 {len(unused) - 20} 条未列出")
    return kinds


def check_graph(types_seen: int) -> None:
    graph = json.loads(GRAPH_JSON.read_text(encoding="utf-8"))
    nodes, links = graph["nodes"], graph["links"]
    if len(nodes) != EXPECT["nodes"]:
        fail(f"graph.json 节点 {len(nodes)} != 期望 {EXPECT['nodes']}")
    if len(links) != EXPECT["links"]:
        fail(f"graph.json 关系 {len(links)} != 期望 {EXPECT['links']}")

    ids = [n["id"] for n in nodes]
    if len(set(ids)) != len(ids):
        fail("graph.json 节点 id 有重复")
    pos = {n["id"]: n for n in nodes}
    bad = 0
    for n in nodes:
        for key in ("i", "id", "n", "t", "d", "x", "y", "pg", "ch"):
            if key not in n:
                bad += 1
                break
        if not (-0.99 <= float(n["x"]) <= 0.99 and -0.99 <= float(n["y"]) <= 0.99):
            fail(f"graph.json 节点 {n['id']} 坐标越界 ({n['x']}, {n['y']})")
    if bad:
        fail(f"graph.json 有 {bad} 个节点缺字段")

    for e in links:
        s, t = e["s"], e["t"]
        if not (0 <= s < len(nodes) and 0 <= t < len(nodes)):
            fail(f"graph.json 关系索引越界 {s}->{t}")
        if s == t:
            fail(f"graph.json 关系自环 index {s}")
        if "p" not in e or "k" not in e:
            fail("graph.json 关系缺 p/k 字段")

    tset = {n["t"] for n in nodes}
    if len(tset) != EXPECT["types"] or len(tset) != types_seen:
        fail(f"graph.json 类型数 {len(tset)} 与卡片统计 {types_seen} 不一致")

    stats = graph.get("stats", {})
    for k in ("nodes", "links"):
        if stats.get(k) not in (None, EXPECT[k]):
            fail(f"graph.json stats.{k}={stats.get(k)} 与期望 {EXPECT[k]} 不一致")

    js = GRAPH_JS.read_text(encoding="utf-8")
    m = re.search(r'"nodes"\s*:\s*\[', js)
    if not m:
        fail("graph-data.js 未找到 nodes 数组")
    else:
        # 轻量核对：JS 载荷中的 id 数量应与 graph.json 节点数一致
        id_count = len(re.findall(r'\{"i":\d+,"id":"', js))
        if id_count and id_count != EXPECT["nodes"]:
            fail(f"graph-data.js 节点 {id_count} != graph.json {EXPECT['nodes']}")
    if "ATLAS" not in js:
        fail("graph-data.js 缺少 window.ATLAS 挂载")

    index_html = (ROOT / "index.html").read_text(encoding="utf-8")
    for asset in ("atlas.css", "atlas.js", "graph-data.js"):
        if asset not in index_html:
            fail(f"index.html 未引用 {asset}")


def check_structure() -> None:
    st = KNOW / "structure"
    idx = st / "_index.json"
    if not idx.exists():
        fail("缺少 03-knowledge/structure/_index.json")
        return
    data = json.loads(idx.read_text(encoding="utf-8"))
    counts = {k: len(v) for k, v in data.items() if isinstance(v, list)}
    print("结构层：", "，".join(f"{k} {v}" for k, v in counts.items()))
    for key in ("topics", "themes", "dimensions", "domains"):
        if key not in counts:
            fail(f"结构层缺少 {key}")
    md_files = [p for p in st.rglob("*.md")]
    if not md_files:
        fail("结构层没有生成任何 md")


def main() -> int:
    REPORTS.mkdir(parents=True, exist_ok=True)
    preds = load_predicates()
    if len(preds) < 20:
        fail(f"谓词表只解析出 {len(preds)} 条，疑似 predicates.yml 结构变动")

    index, ntypes = check_cards()
    per_ku = check_evidence(index)
    kinds = check_relations(index, preds)
    check_graph(ntypes)
    check_structure()

    report = {
        "generated": "2026-12-08",
        "expect": EXPECT,
        "cards": len(index),
        "evidence_rows": sum(per_ku.values()),
        "evidence_min": min(per_ku.values()),
        "evidence_max": max(per_ku.values()),
        "relations": sum(kinds.values()),
        "kinds": dict(kinds),
        "predicates": len(preds),
        "types": ntypes,
        "errors": errors,
        "warnings": warnings,
        "passed": not errors,
    }
    (REPORTS / "acceptance.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"卡片 {report['cards']}，证据行 {report['evidence_rows']}（每卡 {report['evidence_min']}–{report['evidence_max']} 行）")
    print(f"关系 {report['relations']}（显式 {kinds.get('explicit', 0)} / 推断 {kinds.get('inferred', 0)}），谓词 {len(preds)} 条，类型 {ntypes} 类")
    if warnings:
        for w in warnings:
            print("警告：", w)
    if errors:
        for e in errors[:30]:
            print("失败：", e)
        if len(errors) > 30:
            print(f"...另有 {len(errors) - 30} 条失败项，详见 04-processing/reports/acceptance.json")
        print(f"机械未通过：{len(errors)} 项。")
        return 1
    print("机械通过：卡片、证据九列、关系端点与 domain/range、导出计数一致。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
