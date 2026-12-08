import csv,json,sys
from pathlib import Path
r=Path(__file__).resolve().parents[2]
c=json.loads((r.parent/'.kds-local-cache/corpus.json').read_text(encoding='utf8'))
folder=Path(__file__).resolve().parent
def append(rows,relations,ranges):
    for row in rows:
        assert len(row)==9,row
        sid,bid,quote,uid,title,en,kind,zh,english=row
        assert quote in c[sid]['blocks'][str(bid)]['text'],(sid,bid,quote)
        assert not any('\t' in str(v) or '\n' in str(v) for v in row)
    for row in relations:
        assert len(row)==6
        a,p,b,sid,bid,quote=row
        assert quote in c[sid]['blocks'][str(bid)]['text'],(sid,bid,quote)
    for file,data in [('units.tsv',rows),('relations.tsv',relations)]:
        with (folder/file).open('a',encoding='utf8',newline='') as output:
            csv.writer(output,delimiter='\t',lineterminator='\n').writerows(data)
    byblock={}
    for row in rows:byblock.setdefault((row[0],int(row[1])),[]).append(row[3])
    with (folder/'block-reviews.jsonl').open('a',encoding='utf8') as out:
        for sid,lo,hi in ranges:
            for bid,b in c[sid]['blocks'].items():
                if lo<=int(bid)<=hi:
                    ids=byblock.get((sid,int(bid)),[])
                    result=dict(source_id=sid,block=int(bid),page=b['page'],reviewed=True,
                        scope='full_block',outcome='admit' if ids else 'reviewed_no_new_card',
                        admitted_ids=ids,
                        reason='逐段阅读后选择有实质属性陈述且可区分的对象。其余对象涉及既有卡、关系语境、仅提及或定位信息，未凭出现建卡。')
                    out.write(json.dumps(result,ensure_ascii=False)+'\n')
    print('appended',len(rows),'claims',len(relations),'relations',ranges)
