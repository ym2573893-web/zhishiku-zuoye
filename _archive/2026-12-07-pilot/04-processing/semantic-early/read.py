import json,sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf8')
d=json.loads(Path('.kds-local-cache/corpus.json').read_text(encoding='utf8'))
sid=sys.argv[1];start=int(sys.argv[2]);end=int(sys.argv[3])
for bid,b in d[sid]['blocks'].items():
 if start<=int(bid)<=end:print(f'B{bid} p.{b["page"]} {b["kind"]}: {b["text"]}\n')
