"""Verify the published snapshot using the Python standard library."""
from collections import Counter
import json
import re
from pathlib import Path
from urllib.parse import unquote
from sources import PROJECT

def load(p): return json.loads((PROJECT/p).read_text(encoding="utf8"))
def lines(p): return [json.loads(s) for s in (PROJECT/p).read_text(encoding="utf8").splitlines() if s]
def check():
    k=PROJECT/"03-knowledge"
    d=load("03-knowledge/graph.json")
    assert d["sources"]==load("02-sources/registry.yml")["sources"]
    assert d["nodes"]==load("03-knowledge/units/_index.json")
    assert d["topics"]==load("03-knowledge/structure/_index.json")
    assert d["edges"]==load("03-knowledge/relations.json")
    assert d["structure"]==load("03-knowledge/structure/hierarchy.json")
    site=(PROJECT/"graph-data.js").read_text(encoding="utf8")
    assert json.loads(site.removeprefix("window.ATLAS=").strip().removesuffix(";"))==d
    single=(k/"graph.html").read_text(encoding="utf8")
    assert site.strip() in single and '<script defer src=' not in single
    claims={c["claim_id"]:c for c in lines("03-knowledge/evidence/_claim_reviews.jsonl")}
    reviews=load("03-knowledge/evidence/_review.yml")
    signed=load("04-processing/reviewed-signatures.json")
    edge_reviews={x["id"]:x for x in lines("03-knowledge/evidence/_relation_reviews.jsonl")}
    cards={n["id"]:n for n in d["nodes"]}
    ids=set()
    for n in cards.values():
        path=k/n["path"];text=path.read_text(encoding="utf8")
        for c in n["claims"]:
            assert c["ev"] not in ids and c["zh"] in text
            ids.add(c["ev"])
            assert claims[c["id"]]["outcome"]=="supported" and reviews[c["ev"]]["reviewed"]
            assert c["signature"]==signed[c["ev"]] and c["quote"]
            assert 1<=c["page"]<=d["sources"][c["source"]]["pages"]
        for path in [path,k/"evidence"/path.parent.name/path.name]:
            assert path.is_file()
    assert len(ids)==len(reviews)==len(claims)
    for e in d["edges"]:
        assert e["a"] in cards and e["b"] in cards and e["quote"]
        assert edge_reviews[e["id"]]["verdict"]=="supported" and signed[e["id"]]==e["signature"]
    assert len(signed)==len(ids)+len(edge_reviews)
    for path in k.rglob("*.md"):
        for url in re.findall(r"\]\(([^)]+)\)",path.read_text(encoding="utf8")):
            assert (path.parent/unquote(url)).resolve().is_file(),(str(path),url)
    for t in d["topics"]:
        assert len(t["members"])>=2 and all(t["id"] in cards[m["id"]]["topics"] for m in t["members"])
    assert len(set(s["sha256"] for s in d["sources"].values()))==len(d["sources"])
    print("来源、卡片、证据、判读、关系、主题、Markdown 链接、单文件图谱一致")
    print("PDF",len(d["sources"]),"页",sum(s["pages"] for s in d["sources"].values()),"知识元",len(cards),"陈述",len(claims),"正式关系",len(edge_reviews),"主题",len(d["topics"]))
if __name__=="__main__":
    check()
