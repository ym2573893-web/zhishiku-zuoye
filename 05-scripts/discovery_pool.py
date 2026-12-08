"""Record literal name matches for later reading. Admission remains a semantic review."""
import hashlib
import json
import re
from pathlib import Path
from collections import Counter
from sources import PROJECT

PATTERNS = {
    "bilingual_form": re.compile(r"([\u4e00-\u9fff·]{2,26})[（(]([A-Za-z][A-Za-z .,’'&–-]{2,90})[，,）)]"),
    "bracketed_title": re.compile(r"《([^》\n]{2,90})》")
}

def discover(corpus):
    candidates = {}
    for sid,source in corpus.items():
        for bid,block in source["blocks"].items():
            for form,pattern in PATTERNS.items():
                for match in pattern.finditer(block["text"]):
                    forms = list(match.groups())
                    key = form + "\0" + "\0".join(forms)
                    item = candidates.setdefault(key, {
                        "id": "candidate-" + hashlib.sha256(key.encode()).hexdigest()[:16],
                        "name_forms": forms, "pattern": form, "outcome": "pending",
                        "reason": "字面检索命中，尚需逐段判定身份、类型、角色和实质陈述。",
                        "occurrences": []
                    })
                    span = {"source_id": sid, "page": block["page"], "block": int(bid),
                            "matched_text": match.group(0), "start": match.start(), "end": match.end()}
                    item["occurrences"].append(span)
    folder = PROJECT / "04-processing/pools"
    folder.mkdir(exist_ok=True, parents=True)
    with (folder / "discovery.jsonl").open("w", encoding="utf-8") as output:
        for item in candidates.values():
            output.write(json.dumps(item, ensure_ascii=False) + "\n")
    counts = Counter(x["pattern"] for x in candidates.values())
    print(json.dumps({"pending_candidates":len(candidates), "patterns":dict(counts)},ensure_ascii=False))

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("corpus", type=Path, help="由 sources.library 导出的带段块定位的本地文本 JSON")
    args = parser.parse_args()
    discover(json.loads(args.corpus.read_text(encoding="utf-8")))
