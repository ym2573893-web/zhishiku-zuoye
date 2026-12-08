import json,csv
from pathlib import Path
p=Path(__file__).parent;root=p.parents[2]
corpus=json.loads((root/'.kds-local-cache/corpus.json').read_text(encoding='utf8'))
graph=json.loads((root/'设计史知识库/03-knowledge/graph.json').read_text(encoding='utf8'))
existing={n['id']:n for n in graph['nodes']}
rows=[];errors=[]
for batch in sorted(p.glob('batch*.txt')):
 for line in batch.read_text(encoding='utf8').splitlines():
  if not line or line.startswith('#'):continue
  r=line.split('|')
  if len(r)!=9:errors.append((batch.name,len(r),line[:60]));continue
  sid,bid,q,uid,title,en,kind,zh,eng=r
  if q not in corpus[sid]['blocks'][bid]['text']:errors.append((batch.name,sid,bid,'引文未命中',q))
  if uid in existing:
   n=existing[uid]
   if [title,en,kind]!=[n['title'],n['en'],n['type']]:errors.append((uid,'既有身份不一致'))
  rows.append(r)
if errors:raise ValueError(errors)
tmp=p/'units.tmp.tsv'
with tmp.open('w',encoding='utf8',newline='') as f:csv.writer(f,delimiter='\t',lineterminator='\n').writerows(rows)
tmp.replace(p/'units.tsv')
print('units',len(rows),len({r[3] for r in rows}))