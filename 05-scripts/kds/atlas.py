"""Write the browser payload: data/graph.json plus graph-data.js (file:// friendly)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
K = ROOT / "03-knowledge"
COLOR = {"人物": "#4a9eff", "机构": "#a855f7", "地点": "#22d3ee", "作品": "#f59e0b",
         "出版物": "#c4b5fd", "术语": "#34d399", "观念": "#f472b6", "事件": "#f87171"}
ORDER = ["人物", "机构", "地点", "作品", "出版物", "术语", "观念", "事件"]


def main() -> dict:
    units = json.loads((K / "units" / "_index.json").read_text(encoding="utf-8"))
    layout_path = ROOT / "build" / "layout.json"
    if layout_path.exists():
        pos = {n["id"]: (n["x"], n["y"]) for n in
               json.loads(layout_path.read_text(encoding="utf-8"))["nodes"]}
        for u in units:
            if u["id"] in pos:
                u["x"], u["y"] = pos[u["id"]]
    links = json.loads((K / "relations.json").read_text(encoding="utf-8"))
    stats = json.loads((K / "graph.json").read_text(encoding="utf-8"))["stats"]

    idx = {u["id"]: i for i, u in enumerate(units)}
    chapters = sorted({u.get("chapter") or "" for u in units})
    ch_index = {c: i for i, c in enumerate(chapters)}
    nodes = []
    for i, u in enumerate(units):
        rec = {"i": i, "id": u["id"], "n": u["title"], "t": u["category"],
               "d": u["degree"], "x": round(u["x"], 4), "y": round(u["y"], 4),
               "q": (u.get("quote") or "")[:62], "pg": u.get("page"),
               "ch": ch_index.get(u.get("chapter") or "", 0)}
        if u["name_en"]:
            rec["e"] = u["name_en"]
        nodes.append(rec)
    data_links = []
    for e in links:
        a, b = idx.get(e["a"]), idx.get(e["b"])
        if a is None or b is None:
            continue
        data_links.append({"s": a, "t": b, "p": e["label"],
                           "k": 1 if e["kind"] == "explicit" else 2})
    types = []
    for key in ORDER:
        types.append({"key": key, "count": sum(1 for u in units if u["category"] == key),
                      "color": COLOR[key]})
    payload = {"stats": {"nodes": len(nodes), "links": len(data_links), "types": len(ORDER)},
               "types": types, "chapters": chapters, "nodes": nodes, "links": data_links}
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "graph.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (ROOT / "graph-data.js").write_text(
        "window.ATLAS=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n",
        encoding="utf-8")
    print(payload["stats"], "bytes", (ROOT / "graph-data.js").stat().st_size)
    return payload["stats"]


if __name__ == "__main__":
    main()
