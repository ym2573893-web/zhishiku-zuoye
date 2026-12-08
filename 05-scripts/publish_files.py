"""Generate portable HTML and a human-readable source coverage table."""
import json
from pathlib import Path
from sources import PROJECT

def generate():
    root=PROJECT
    graph=root/"03-knowledge"
    data=json.loads((graph/"graph.json").read_text(encoding="utf8"))
    src=(root/"index.html").read_text(encoding="utf8")
    src=src.replace('<html lang="zh-CN">','<html lang="zh-CN" data-single="yes">')
    css=(root/"atlas.css").read_text(encoding="utf8")
    src=src.replace('<link rel="stylesheet" href="atlas.css">','<base href="../"><style>'+css+'</style>')
    for file in ["vendor/d3.min.js","graph-data.js","atlas.js"]:
        src=src.replace(f'<script defer src="{file}"></script>',"")
        code=(root/file).read_text(encoding="utf8").replace("</script","<\\/script")
        src=src.replace("</body>","<script>"+code+"</script></body>")
    (graph/"graph.html").write_text(src,encoding="utf8")
    rows=["# 来源与覆盖","","页码为分章 PDF 内页序。B 为解析数组段块号。目录只承担导航功能。卡数按来源分别计算，一张卡可引用多份 PDF。","",
          "|原始 PDF|页数|解析根目录|含文字的段块|知识卡|正式关系|","|---|---:|---|---:|---:|---:|"]
    for sid,s in data["sources"].items():
        count=sum(any(c["source"]==sid for c in n["claims"]) for n in data["nodes"])
        edges=sum(e["source"]==sid for e in data["edges"])
        rows.append(f'|{s["pdf"]}|{s["pages"]}|{s["base"]}|{s["blocks"]}|{count}|{edges}|')
    (root/"02-sources/README.md").write_text("\n".join(rows)+"\n",encoding="utf8")
if __name__=="__main__":
    generate()
