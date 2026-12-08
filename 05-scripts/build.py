"""Build the offline catalogue from the reading ledger. No semantic classification is automated."""
import argparse
import hashlib
import json
import os
import re
from collections import defaultdict
from pathlib import Path
from sources import PROJECT as ROOT, DEFAULT_PDFS, DEFAULT_RESULTS, library, dump

K = ROOT / "03-knowledge"
P = ROOT / "04-processing"
TYPES = {k:(d,z) for k,d,z in [
    ("person","persons","人物"),("institution","institutions","机构"),("place","places","地点"),
    ("building","buildings","建筑"),("work","works","作品"),("publication","publications","出版物"),
    ("term","terms","术语"),("concept","concepts","观念"),("procedure","procedures","工序"),
    ("event","events","事件"),("culture","cultures","文化"),("civilization","civilizations","文明"),
    ("family","families","家族"),("political-entity","political-entities","政治主体"),("archive","archives","档案")]}
PRED = {"creator":("创作者",{"work","publication"},{"person"}),"located_in":("位于",{"building","place"},{"place"}),
        "member_of":("成员属于",{"person"},{"institution","family"}),"proposed":("提出",{"person"},{"concept"})}
def write(path,txt):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(txt,encoding="utf-8")
def rows(file):
    return [s.split("|") for s in (P/file).read_text(encoding="utf-8").splitlines() if s and not s.startswith("#")]
def semantic_rows(path, width):
    import csv
    result=[]
    with path.open(encoding="utf-8-sig",newline="") as handle:
        for line, row in enumerate(csv.reader(handle,delimiter="\t"),1):
            if not row or not row[0].strip() or row[0].startswith("#"):
                continue
            if row[0] in ("source_id","subject"):
                continue
            if len(row)!=width:
                raise ValueError(f"{path.name} 第{line}行需要{width}列，实际{len(row)}列")
            result.append(row)
    return result

def fingerprint(*values):
    return hashlib.sha256(json.dumps(values,ensure_ascii=False).encode()).hexdigest()
def jsonlines(path,rows):
    write(path,"".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows))
def quoted(doc,bid,phrase):
    b=doc["blocks"][int(bid)]
    if phrase=="@图":
        phrase=re.split(r"版权信息|© 2014|私人收藏|Merrill C\.|瑞典国家图书馆|嘉士伯档案|丹麦设计博物馆",b["text"].splitlines()[0])[0].strip()
    if not phrase or phrase not in b["text"]:
        raise ValueError(f'{doc["title"]} B{bid} 引文不匹配 {phrase}')
    return phrase,b["page"]
def build(pdf_root, results, draft=False):
    docs=library(pdf_root,results)
    refs={}
    for sid,d in docs.items():
        refs[sid]={k:v for k,v in d.items() if k!="blocks"}
        refs[sid]["group"]="book_world-design-history"
        refs[sid]["blocks"]=len(d["blocks"])
        refs[sid]["sections"]=[{"title":b["text"].strip("# ·\n")[:110],"p":b["page"],"b":i}
            for i,b in d["blocks"].items() if b["heading"] and len(b["text"].strip())<115]
    if not refs: raise ValueError("原始 PDF 目录为空")
    dump(ROOT/"02-sources/registry.yml",{"sources":refs})
    cards={}; edges=[]; topics=[]; decisions={}; statements=[]
    source_rows=rows("reading.tsv")+rows("reading-reviewed-02.tsv")
    edge_rows=rows("relations.tsv")+rows("relations-reviewed-02.tsv")
    for work,uid,cn,en,sid,bid,q,c,e in rows("attributions.tsv")+rows("attributions-reviewed-02.tsv"):
        source_rows.append([sid,bid,q,uid,cn,en,"person",c,e])
        s,i,cap=next(row[:3] for row in source_rows if row[3]==work)
        edge_rows.append([work,"creator",uid,s,i,cap])
    for ledger in sorted(P.glob("semantic-*/units.tsv")):
        source_rows.extend(semantic_rows(ledger,9))
    for ledger in sorted(P.glob("semantic-*/relations.tsv")):
        edge_rows.extend(semantic_rows(ledger,6))
    identity=json.loads((P/"identity-reviews.json").read_text(encoding="utf-8"))
    aliases=identity["aliases"]
    assert all(r.get("reviewed") for r in identity["reviews"])
    assert {r["from"]:r["to"] for r in identity["reviews"]}==aliases
    assert not set(aliases.values()) & set(aliases)
    for row in source_rows:
        row[3]=aliases.get(row[3],row[3])
    for row in edge_rows:
        row[0]=aliases.get(row[0],row[0])
        row[2]=aliases.get(row[2],row[2])
    issues=[]
    for sid,bid,q,uid,cn,en,kind,c,e in source_rows:
        try: quote,page=quoted(docs[sid],bid,q)
        except (KeyError,ValueError) as err:
            issues.append(str(err));continue
        card=cards.setdefault(uid,dict(id=uid,title=cn,en=en,type=kind,claims=[],topics=[]))
        assert (cn,en,kind)==(card["title"],card["en"],card["type"])
        evid=f'evd-{uid}-{len(card["claims"])+1:03}'
        sig=fingerprint(sid,bid,docs[sid]["blocks"][int(bid)]["text"],cn,en,kind,c,e,quote)
        decisions[evid]=sig
        claim=dict(id="claim-"+sig[:16],ev=evid,source=sid,page=page,block=int(bid),quote=quote,zh=c,en=e,signature=sig)
        card["claims"].append(claim)
    for a,p,b,sid,bid,q in edge_rows:
        if a not in cards or b not in cards:
            issues.append(f"关系端点不存在 {a} {p} {b}"); continue
        assert cards[a]["type"] in PRED[p][1] and cards[b]["type"] in PRED[p][2]
        try: quote,page=quoted(docs[sid],bid,q)
        except (KeyError,ValueError) as err: issues.append(str(err));continue
        eid=f"{a}.{p}.{b}"
        sig=fingerprint(a,p,b,sid,bid,quote,docs[sid]["blocks"][int(bid)]["text"])
        if eid in decisions:
            previous=next(e for e in edges if e["id"]==eid)
            if previous["signature"]!=sig:
                previous.setdefault("additional_evidence",[]).append(
                    dict(source=sid,page=page,block=int(bid),quote=quote,signature=sig))
            continue
        decisions[eid]=sig
        edges.append(dict(id=eid,a=a,b=b,p=p,label=PRED[p][0],source=sid,page=page,block=int(bid),quote=quote,signature=sig))
    if issues: raise ValueError("\n".join(issues))
    frozen=P/"reviewed-signatures.json"
    if draft:
        dump(ROOT/"local-sources/review-input.json",decisions)
        print("已导出待核对的内容指纹",len(decisions))
        return
    approved=json.loads(frozen.read_text(encoding="utf-8"))
    if approved!=decisions: raise ValueError("内容或来源已有改动，需重新判读后再发布")
    for tid,title,question,boundary,members in rows("topics.tsv"):
        links=[]
        for group in members.split("；"):
            role,ids=group.split("/")
            for uid in ids.split():
                assert uid in cards and tid not in cards[uid]["topics"]
                cards[uid]["topics"].append(tid); links.append(dict(id=uid,role=role))
        assert len(links)>=2
        topic=dict(id=tid,title=title,question=question,boundary=boundary,members=links)
        topics.append(topic)
        write(K/"structure/topics"/(tid+".md"),f"# {title}\n\n{question}\n\n{boundary}\n\n"+"\n".join(
            f'- {l["role"]} · [{cards[l["id"]]["title"]}](../../{unit_path(cards[l["id"]]).as_posix()})' for l in links)+"\n")
    levels={t["id"]:("topics",t["title"]) for t in topics}
    structure=[]
    for lev,key,title,question,children,reason in rows("structures.tsv"):
        folder={"theme":"themes","dimension":"dimensions","domain":"domains"}[lev]
        members=children.split()
        assert len(members)>=2 and all(m in levels for m in members)
        links=[f"- [{levels[m][1]}](../{levels[m][0]}/{m}.md)" for m in members]
        write(K/"structure"/folder/(key+".md"),f"# {title}\n\n{question}\n\n{reason}\n\n"+"\n".join(links)+"\n")
        levels[key]=(folder,title)
        structure.append(dict(id=key,level=lev,title=title,question=question,members=members,reason=reason))
    dump(K/"structure/hierarchy.json",structure)
    evrows={}; catalog=[]
    for uid,node in cards.items():
        claims=node["claims"]; citations=claims+[e for e in edges if uid in (e["a"],e["b"])]; cited=list(dict.fromkeys(c["source"] for c in citations))
        node["path"]=unit_path(node).as_posix(); node["status"]="source_backed" if all(approved.get(c["ev"])==c["signature"] for c in claims) else "unverified"
        node["confidence"]="medium" if node["status"]=="source_backed" else "low"
        meta=dict(title=f'{node["title"]}（{node["en"]}）',name_en=node["en"],type=node["type"],
                  sources=[dict(doc_id=s,citation=refs[s]["title"],location="、".join(dict.fromkeys(span(c) for c in citations if c["source"]==s))) for s in cited],
                  created="2026-12-07",updated=[dict(date="2026-12-08",note="核对原书转写及图注，重建卡片和关系")],status="active",
                  evidence_status=node["status"],confidence=node["confidence"])
        def ref(c): return f'[S{cited.index(c["source"])+1}，{span(c)}]'
        sections=["---",*(k+": "+json.dumps(v,ensure_ascii=False) for k,v in meta.items()),"---","",f'# {node["title"]}',"", "## 描述","",
                  claims[0]["zh"]+" "+ref(claims[0]),"",claims[0]["en"]+" "+ref(claims[0]),"","## 知识主体",""]
        for c in claims: sections.extend([c["zh"]+" "+ref(c),""])
        sections+=["## 来源语境",""]+[f'S{i} · 《世界设计史》卷 {refs[s]["volume"]} · {refs[s]["title"]}' for i,s in enumerate(cited,1)]
        sections+=["","## 关系",""]
        for edge in edges:
            if uid not in (edge["a"],edge["b"]):continue
            other=cards[edge["b"] if uid==edge["a"] else edge["a"]]
            direction=edge["label"] if uid==edge["a"] else {"creator":"创作","located_in":"包含地点或建筑","member_of":"成员","proposed":"提出者"}[edge["p"]]
            link=os.path.relpath(unit_path(other),unit_path(node).parent).replace("\\","/")
            sections.append(f'- {TYPES[other["type"]][1]} · {direction} · [{other["title"]}]({link}) · {refs[edge["source"]]["title"]} {span(edge)}')
        evidence=Path("evidence")/TYPES[node["type"]][0]/(uid+".md")
        sections+=["",f'[逐字证据](../../{evidence.as_posix()})']
        write(K/unit_path(node),"\n".join(sections)+"\n")
        table=["| evidence_id | ku_id | field | source_id | source_span | original_quote | claim_scope | independence_group | accessed_date |","|---|---|---|---|---|---|---|---|---|"]
        for c in claims:
            table.append("| "+" | ".join([c["ev"],uid,"知识主体",c["source"],span(c),c["quote"].replace("|","\\|"),"source_claim","book_world-design-history","—"])+" |")
            evrows[c["ev"]]=dict(claim_ids=[c["id"]],stance="supports",support_review="confirmed",reviewed=True,method="LLM_semantic_reading",signature=c["signature"])
            statements.append(dict(claim_id=c["id"],claim=c["zh"],translation=c["en"],ku_id=uid,field="知识主体",outcome="supported",source_reviews=[dict(source_id=c["source"],evidence=c["ev"],verdict="supported",reason=f'{span(c)} · {c["quote"]}')]))
        write(K/evidence,"\n".join(table)+"\n")
        catalog.append(dict(id=uid,outcome="admit",role="actor" if node["type"]=="person" else "subject",basis=[c["id"] for c in claims]))
    jsonlines(P/"catalog/admission.jsonl",catalog)
    dump(K/"evidence/_review.yml",evrows)
    jsonlines(K/"evidence/_claim_reviews.jsonl",statements)
    jsonlines(K/"evidence/_relation_reviews.jsonl",[{**e,"verdict":"supported","reviewed":True,"method":"LLM_semantic_reading","reason":f'{cards[e["a"]]["title"]} → {e["label"]} → {cards[e["b"]]["title"]}。判读依据为引文及其所在段落。'} for e in edges])
    dump(K/"structure/_index.json",topics);dump(K/"relations.json",edges);dump(K/"units/_index.json",list(cards.values()))
    data=dict(nodes=list(cards.values()),edges=edges,topics=topics,sources=refs,structure=structure,types={k:v[1] for k,v in TYPES.items()})
    dump(K/"graph.json",data)
    js=json.dumps(data,ensure_ascii=False,separators=(",",":"))
    write(ROOT/"graph-data.js","window.ATLAS="+js+";\n")
    local={s:[dict(p=b["page"],b=i,t=b["text"]) for i,b in d["blocks"].items()] for s,d in docs.items()}
    write(ROOT/"local-sources/fulltext.js","window.PAGES="+json.dumps(local,ensure_ascii=False)+";")
    report={s:{"pages":d["pages"],"match":d["match"],"cards":sum(any(c["source"]==s for c in n["claims"]) for n in cards.values()),
              "sections":len(refs[s]["sections"])} for s,d in docs.items()}
    dump(P/"reports/coverage.json",report)
    print(len(refs),"份 PDF",sum(d["pages"] for d in refs.values()),"页",len(cards),"张卡",len(statements),"条陈述",len(edges),"条关系",len(topics),"个研究主题")
def unit_path(node):
    return Path("units",TYPES[node["type"]][0],node["id"]+".md")
def span(item):
    return f'PDF p.{item["page"]}，B{item["block"]}'
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--pdf-root",type=Path,default=DEFAULT_PDFS)
    ap.add_argument("--results",type=Path,nargs="+",default=DEFAULT_RESULTS)
    ap.add_argument("--review-input",action="store_true")
    args=ap.parse_args()
    build(args.pdf_root,args.results,args.review_input)
