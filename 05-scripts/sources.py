"""Match original PDF bytes to local parser exports and expose stable block locators."""
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
DEFAULT_PDFS = PROJECT.parent
DEFAULT_RESULTS = [DEFAULT_PDFS.parent / "02-识别结果", Path.home() / "Desktop/copys/02解析结果"]
def sha(path):
    return hashlib.file_digest(path.open("rb"), "sha256").hexdigest()

def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

class TableText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[]
    def handle_data(self, text):
        self.parts.append(text)
    def handle_endtag(self, tag):
        if tag in ("td","th"):
            self.parts.append("\t")
        if tag=="tr":
            self.parts.append("\n")
    def text(self):
        return "\n".join(line.rstrip("\t") for line in "".join(self.parts).splitlines()).strip()

def library(pdf_root=DEFAULT_PDFS, result_roots=DEFAULT_RESULTS):
    exports = {}
    names = {}
    for base in result_roots:
        for md in sorted(base.rglob("full.md")):
            originals = list(md.parent.glob("*.pdf"))
            content = list(md.parent.glob("*_content_list.json"))
            if len(originals) == len(content) == 1:
                key = re.sub(r"^.*__|_解析$|^6(?=第2章)", "", md.parent.name)
                key = re.sub(r"^6(?=第2章)", "", key)
                names.setdefault(key, (md,content[0],base.name,originals[0]))
                exports.setdefault(sha(originals[0]), (md, content[0], base.name))
    docs = {}
    for pdf in sorted(pdf_root.glob("*章节切分/*.pdf")):
        digest = sha(pdf)
        if digest in exports:
            md, content, base = exports[digest]
            match = "PDF SHA-256 一致"
        else:
            import pypdfium2 as pdfium
            md, content, base, parsed_pdf = names[re.sub(r"^6(?=第2章)", "", pdf.stem)]
            cache = PROJECT.parent/".kds-local-cache"/(digest+"-"+sha(parsed_pdf))
            if not cache.exists():
                with pdfium.PdfDocument(pdf) as a, pdfium.PdfDocument(parsed_pdf) as b:
                    if len(a)!=len(b): raise ValueError(f"{pdf.name} 页数不一致")
                    for i in range(len(a)):
                        p,q=a[i],b[i]
                        try:
                            im=p.render(scale=0.35); jm=q.render(scale=0.35)
                            if (im.width,im.height,bytes(im.buffer))!=(jm.width,jm.height,bytes(jm.buffer)):
                                raise ValueError(f"{pdf.name} 第{i+1}页图像不同")
                        finally:
                            p.close(); q.close()
                cache.parent.mkdir(exist_ok=True)
                cache.touch()
            match = "逐页渲染像素一致（0.35 倍）"
        raw = json.loads(content.read_text(encoding="utf-8"))
        volume = 2 if "II_" in pdf.parent.name else 1
        ch = re.search(r"第(\d+)章",pdf.stem)
        sid = "ch%02d" % int(ch[1]) if ch else "v%d-" % volume + re.sub(r"^\d+","",pdf.stem)
        blocks = {}
        pages = max(i["page_idx"] for i in raw)+1
        layout = json.loads((md.parent/"layout.json").read_text(encoding="utf-8"))
        pages = max(len(layout.get("pdf_info",[])), pages)
        for idx,b in enumerate(raw,1):
            s = b.get("text") or b.get("list_items") or b.get("image_caption") or b.get("table_caption") or ""
            if isinstance(s,list):
                s = " ".join(s)
            if b.get("type")=="table" and b.get("table_body"):
                parser=TableText()
                parser.feed(b["table_body"])
                s="\n".join(part for part in [s,parser.text()] if part)
            if s.strip():
                blocks[idx] = dict(page=b["page_idx"]+1, text=s, kind=b.get("type"), heading=bool(b.get("text_level")), bbox=b.get("bbox"))
        docs[sid] = dict(match=match,title=pdf.stem, volume=volume, pdf=pdf.relative_to(pdf_root).as_posix(),sha256=digest,
            markdown_sha256=sha(md),content_sha256=sha(content),markdown_file=md.parent.name+"/full.md",content_file=content.name, base=base,
            pages=pages, blocks=blocks)
    return dict(sorted(docs.items()))

if __name__=="__main__":
    import sys
    docs=library()
    for sid,d in docs.items():
        if len(sys.argv)>1 and sid not in sys.argv[1:]: continue
        print(sid,d["title"],d["pages"],len(d["blocks"]),d["base"])
        if len(sys.argv)>1:
            for k,b in d["blocks"].items():
                if b["heading"] or b["kind"]=="image":
                    print(k, b["text"][:125])
