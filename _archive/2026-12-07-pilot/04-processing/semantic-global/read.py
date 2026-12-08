import json,sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf8')
r=Path(__file__).resolve().parents[2]
c=json.loads((r.parent/'.kds-local-cache/corpus.json').read_text(encoding='utf8'))
g=json.loads((r/'03-knowledge/graph.json').read_text(encoding='utf8'))
if sys.argv[1]=='existing':
 for n in g['nodes']: print(n['id'],n['title'],n['en'],n['type'],sep=' | ')
elif sys.argv[1]=='stats':
 for sid in ['ch22','ch23','ch26','ch30','ch33','ch34','ch35','ch36','v2-导论','v2-参考文献']: print(sid,len(c[sid]['blocks']),sum(len(b['text']) for b in c[sid]['blocks'].values()))
else:
 sid=sys.argv[1];lo=int(sys.argv[2]);hi=int(sys.argv[3])
 for bid,b in c[sid]['blocks'].items():
  if lo<=int(bid)<=hi: print(f"[{sid} B{bid} p{b['page']} {b['kind']}] {b['text']}")