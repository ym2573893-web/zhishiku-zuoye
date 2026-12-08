exec((__import__('pathlib').Path(__file__).parent/'compile.py').read_text(encoding='utf8'))
from collections import defaultdict
byblock=defaultdict(list)
for r in rows:byblock[(r[0],r[1])].append(r[3])
ranges={'ch14':[(1,80)],'ch15':[(1,64)],'ch16':[(1,60)],'ch17':[(1,75)],'ch18':[(1,79)],'ch19':[(1,83)],'ch20':[(1,85)],'ch21':[(1,66)]}
reviews=[]
for sid,spans in ranges.items():
 for bid,b in corpus[sid]['blocks'].items():
  if not any(a<=int(bid)<=z for a,z in spans):continue
  admitted=byblock[(sid,bid)]
  note='逐段阅读，所选陈述为原书明确给出的日期、身份、组织职能、技术定义或产品属性。' if admitted else '逐段阅读，本批未从此块建卡；页眉、版面信息、仅提及对象或需要更多证据者保留在来源层。'
  outcome='admit' if admitted else 'read_no_admission'
  if sid=='ch17' and bid=='10':outcome='reject';note='块内容是OCR评判说明，属于解析器产生的元文本，不作为原书知识证据。'
  reviews.append(dict(source_id=sid,block=int(bid),page=b['page'],outcome=outcome,ku_ids=admitted,note=note,review_method='LLM_semantic_reading'))
with (p/'block-reviews.tmp.jsonl').open('w',encoding='utf8') as f:
 for r in reviews:f.write(json.dumps(r,ensure_ascii=False)+'\n')
(p/'block-reviews.tmp.jsonl').replace(p/'block-reviews.jsonl')
rr=[]
for line in ((p/'relations-input.txt').read_text(encoding='utf8')+'\n'+(p/'relations-next.txt').read_text(encoding='utf8')).splitlines():
 if not line or line.startswith('#'):continue
 r=line.split('|');assert len(r)==6,r
 a,pred,b,sid,bid,q=r
 assert q in corpus[sid]['blocks'][bid]['text'],r
 assert a in existing or any(x[3]==a for x in rows),r
 assert b in existing or any(x[3]==b for x in rows),r
 rr.append(r)
with (p/'relations.tmp.tsv').open('w',encoding='utf8',newline='') as f:csv.writer(f,delimiter='\t',lineterminator='\n').writerows(rr)
(p/'relations.tmp.tsv').replace(p/'relations.tsv')
print('reviewed_blocks',len(reviews),'relations',len(rr))