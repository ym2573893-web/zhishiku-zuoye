"""Corpus layer: align full.md lines with parser blocks (page + block id).

Each chapter directory under the parse results contains:
  full.md                      reading-order markdown
  *_content_list_v2.json       page -> blocks (page_idx, bbox)
A block is the unit of evidence; the line number gives the human locator.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = Path(r"C:/Users/Lenovo/Desktop/copys/02解析结果/02解析结果")

BLOCK_TYPES = {"paragraph", "title", "text", "list", "image", "table", "figure"}


def norm(text: str) -> str:
    return re.sub(r"[\s\u3000]+", "", text)


def chapter_meta(dirname: str) -> dict:
    name = re.sub(r"_解析$", "", dirname)
    m = re.search(r"第\s*(\d+)\s*章", name)
    no = int(m.group(1)) if m else None
    if no:
        sid = "ch%02d" % no
        volume = 1 if no <= 19 else 2
    else:
        key = {
            "目录": "toc", "1目录": "toc", "导论": "intro", "3总论": "survey",
            "2主编序作者序": "preface", "4个人附记": "postscript",
            "参考文献": "bibliography", "译后记": "translator",
        }
        slug = next((v for k, v in key.items() if name.startswith(k) or name.endswith(k)), None)
        if slug is None:
            slug = re.sub(r"[^\w\u4e00-\u9fa5]+", "-", name)[:24]
        sid = slug
        volume = 2 if slug in {"intro", "bibliography"} else 1
    return {"sid": sid, "no": no, "volume": volume, "title": name}


def block_text(raw: dict) -> str:
    btype = raw.get("type")
    content = raw.get("content") or {}
    parts: list[str] = []
    if btype == "paragraph":
        for item in content.get("paragraph_content", []):
            parts.append(item.get("content", ""))
    elif btype == "title":
        for item in content.get("title_content", []):
            parts.append(item.get("content", ""))
    elif btype == "image":
        for item in content.get("image_caption", []) or []:
            parts.append(item.get("content", ""))
        if not parts and raw.get("image_caption"):
            parts.append(str(raw["image_caption"]))
    elif btype == "table":
        body = raw.get("table_body") or ""
        parts.append(re.sub(r"<[^>]+>", " ", body))
        for item in content.get("table_caption", []) or []:
            parts.append(item.get("content", ""))
    elif btype == "list":
        for item in content.get("list_items", []) or []:
            parts.append(item.get("content", "") if isinstance(item, dict) else str(item))
    else:
        for key in ("paragraph_content", "title_content"):
            for item in content.get(key, []) or []:
                parts.append(item.get("content", ""))
    text = "".join(p for p in parts if p)
    return re.sub(r"[ \t\u3000]+", " ", text).strip()


def load_blocks(path: Path) -> list[dict]:
    pages = json.loads(path.read_text(encoding="utf-8"))
    out: list[dict] = []
    for page_idx, page in enumerate(pages):
        for block_idx, raw in enumerate(page):
            text = block_text(raw)
            if not text:
                continue
            out.append({
                "page": page_idx + 1,
                "block": block_idx,
                "type": raw.get("type"),
                "heading": raw.get("type") == "title",
                "text": text,
            })
    return out


def load_markdown(path: Path) -> tuple[list[str], list[dict]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    paras: list[dict] = []
    buf: list[str] = []
    start = 0
    for i, line in enumerate(lines, 1):
        s = line.strip()
        if not s or s.startswith("!["):
            if buf:
                paras.append({"line": start, "text": " ".join(buf)})
                buf = []
            continue
        if not buf:
            start = i
        buf.append(s)
    if buf:
        paras.append({"line": start, "text": " ".join(buf)})
    return lines, paras


def align(blocks: list[dict], paras: list[dict]) -> list[dict]:
    """Give every block a line number by walking paragraphs in reading order."""
    keys = [(norm(p["text"])[:40], p["line"]) for p in paras if len(norm(p["text"])) >= 8]
    cursor = 0
    for b in blocks:
        probe = norm(b["text"])[:40]
        line = None
        for j in range(cursor, min(cursor + 12, len(keys))):
            k, ln = keys[j]
            if not k:
                continue
            head = probe[:16]
            if head and (head == k[:16] or head in k or k.startswith(head[:10])):
                line = ln
                cursor = j + 1
                break
        if line is None:
            for j, (k, ln) in enumerate(keys):
                head = probe[:16]
                if head and (head in k):
                    line = ln
                    cursor = j + 1
                    break
        b["line"] = line
    return blocks


def build_corpus() -> dict:
    docs = {}
    for d in sorted(RESULTS.iterdir()):
        if not d.is_dir():
            continue
        md = d / "full.md"
        lists = list(d.glob("*_content_list_v2.json"))
        pdfs = list(d.glob("*_origin.pdf"))
        if not md.exists() or not lists:
            continue
        meta = chapter_meta(d.name)
        blocks = load_blocks(lists[0])
        _, paras = load_markdown(md)
        blocks = align(blocks, paras)
        pages = len(json.loads(lists[0].read_text(encoding="utf-8")))
        docs[meta["sid"]] = {
            **meta,
            "dir": d.name,
            "pdf": pdfs[0].name if pdfs else "",
            "pages": pages,
            "chars": sum(len(b["text"]) for b in blocks),
            "blocks": blocks,
        }
    return docs


if __name__ == "__main__":
    docs = build_corpus()
    total_blocks = sum(len(d["blocks"]) for d in docs.values())
    total_chars = sum(d["chars"] for d in docs.values())
    lined = sum(1 for d in docs.values() for b in d["blocks"] if b.get("line"))
    print(f"{len(docs)} docs  {total_blocks} blocks  {total_chars} chars  lines-aligned {lined}")
    for sid, d in docs.items():
        print(f'{sid:14s} p{d["pages"]:>4} b{len(d["blocks"]):>4} {d["title"][:26]}')
