"""Summarize recorded reading coverage without deciding semantic admission."""
import json
from pathlib import Path
from collections import defaultdict
from sources import PROJECT

def progress(corpus):
    seen=defaultdict(set)
    for path in sorted((PROJECT/"04-processing").glob("semantic-*/block-reviews.jsonl")):
        with path.open(encoding="utf-8") as handle:
            for raw in handle:
                if not raw.strip():
                    continue
                row=json.loads(raw)
                sid=row["source_id"]
                block=int(row["block"])
                if sid not in corpus or str(block) not in corpus[sid]["blocks"]:
                    raise ValueError(f"{path.name} 引用了不存在的来源段块 {sid} B{block}")
                seen[sid].add(block)
    sources={}
    for sid,source in corpus.items():
        total=len(source["blocks"])
        count=len(seen[sid])
        sources[sid]={"title":source["title"],"text_blocks":total,"reading_records":count,
                      "remaining_blocks":total-count,"reading_coverage_complete":count==total}
    result={"text_blocks":sum(x["text_blocks"] for x in sources.values()),
            "recorded_blocks":sum(x["reading_records"] for x in sources.values()),
            "sources":sources,
            "scope":"阅读覆盖按段块台账计算；知识元准入及关系放行另行核对"}
    destination=PROJECT/"04-processing/reports/reading-progress.json"
    destination.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(result["recorded_blocks"],"/",result["text_blocks"],"个段块已登记阅读",
          sum(s["reading_coverage_complete"] for s in sources.values()),"份来源登记完整")

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("corpus",type=Path)
    args=parser.parse_args()
    progress(json.loads(args.corpus.read_text(encoding="utf-8")))
