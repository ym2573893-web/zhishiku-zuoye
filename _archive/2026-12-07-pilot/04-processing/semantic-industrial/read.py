import json,sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf8')
d=json.loads((Path(__file__).parents[3]/'.kds-local-cache/corpus.json').read_text(encoding='utf8'))
sid=sys.argv[1];start=int(sys.argv[2]);end=int(sys.argv[3])
for k,b in d[sid]['blocks'].items():
 if start<=int(k)<=end: print(f"B{k} p.{b['page']} {b['text']}\n")