import json,csv,sys
from pathlib import Path
ROOT=Path.cwd()
OUT=ROOT/"设计史知识库/04-processing/semantic-early"
C=json.loads((ROOT/".kds-local-cache/corpus.json").read_text(encoding="utf8"))
G={n["id"]:n for n in json.loads((ROOT/"设计史知识库/03-knowledge/graph.json").read_text(encoding="utf8"))["nodes"]}
def append(rows, ranges, relations=()):
    with (OUT/"units.tsv").open("a",encoding="utf8",newline="") as f:
        w=csv.writer(f,delimiter="\t",lineterminator="\n",quoting=csv.QUOTE_MINIMAL)
        for sid,bid,uid,title,en,kind,zh,english in rows:
            if uid in G:
                title,en,kind=G[uid]["title"],G[uid]["en"],G[uid]["type"]
            q=C[sid]["blocks"][str(bid)]["text"].replace("\t"," ")
            if "\n" in q:q=q.split("\n版权信息")[0]
            w.writerow([sid,bid,q,uid,title,en,kind,zh,english])
    with (OUT/"block-reviews.jsonl").open("a",encoding="utf8") as f:
        for sid,start,end in ranges:
            for bid,b in C[sid]["blocks"].items():
                if start<=int(bid)<=end:
                    ids=[r[2] for r in rows if r[0]==sid and r[1]==int(bid)]
                    f.write(json.dumps(dict(source_id=sid,block=int(bid),page=b["page"],reviewed=True,selected_ids=ids,
                        outcome="admit_or_supplement" if ids else "read_no_new_admission",
                        note="语义阅读；无新增准入不等同于穷尽所有潜在对象。"),ensure_ascii=False)+"\n")
    if relations:
        with (OUT/"relations.tsv").open("a",encoding="utf8",newline="") as f:
            w=csv.writer(f,delimiter="\t",lineterminator="\n")
            for a,p,b,sid,bid in relations:
                w.writerow([a,p,b,sid,bid,C[sid]["blocks"][str(bid)]["text"].split("\n版权信息")[0]])
    print("written",len(rows),"assertions",len(set(r[2] for r in rows)),"entities",len(relations),"relations")
