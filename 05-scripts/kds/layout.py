"""Offline force-directed layout so the browser only has to draw, never simulate.

Springs pull connected units together, sampled repulsion keeps them apart, and a
weak chapter anchor keeps the book's chapter clusters legible.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

BUILD = Path(__file__).resolve().parents[2] / "build"


def initial(nodes: list[dict]) -> np.ndarray:
    groups: dict[str, list[int]] = defaultdict(list)
    for i, n in enumerate(nodes):
        sid = n["mentions"][0]["sid"] if n.get("mentions") else "misc"
        groups[sid].append(i)
    rng = np.random.default_rng(20261208)
    pos = np.zeros((len(nodes), 2))
    keys = sorted(groups, key=lambda k: -len(groups[k]))
    for gi, key in enumerate(keys):
        ang = 2 * np.pi * gi / max(1, len(keys))
        radius = 0.42 + 0.18 * (gi % 3) / 2
        cx, cy = radius * np.cos(ang), radius * np.sin(ang)
        idx = groups[key]
        scale = 0.06 + 0.16 / np.sqrt(max(1, len(idx)) / 40)
        pos[idx] = rng.normal(0, scale, (len(idx), 2)) + np.array([cx, cy])
    return pos


def simulate(nodes, edges, iters: int = 520, seed: int = 11) -> np.ndarray:
    """Grid-repulsion force layout: local springs for locality, cell repulsion for spread."""
    rng = np.random.default_rng(seed)
    n = len(nodes)
    deg = np.zeros(n)
    src = np.array([e["ia"] for e in edges])
    dst = np.array([e["ib"] for e in edges])
    np.add.at(deg, src, 1)
    np.add.at(deg, dst, 1)

    ang = rng.random(n) * 2 * np.pi
    rad = np.sqrt(rng.random(n)) * 0.55
    pos = np.stack([rad * np.cos(ang), rad * np.sin(ang)], axis=1)

    G = 48
    span = 2.9
    rest = 0.100
    for it in range(iters):
        cool = 1.0 - 0.7 * it / iters
        d = pos[dst] - pos[src]
        dist = np.maximum(np.linalg.norm(d, axis=1), 1e-6)
        unit = d / dist[:, None]
        f = np.clip((dist - rest) * 0.95, -0.07, 0.07)[:, None] * cool
        step = np.zeros_like(pos)
        np.add.at(step, src, f * unit)
        np.add.at(step, dst, -f * unit)

        gi = np.clip(((pos + span / 2) / span * G).astype(int), 0, G - 1)
        cid = gi[:, 0] * G + gi[:, 1]
        cnt = np.bincount(cid, minlength=G * G).astype(float)
        cx = np.bincount(cid, weights=pos[:, 0], minlength=G * G)
        cy = np.bincount(cid, weights=pos[:, 1], minlength=G * G)
        safe = np.maximum(cnt, 1)
        ccx = cx / safe
        ccy = cy / safe
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                nx = np.clip(gi[:, 0] + dx, 0, G - 1)
                ny = np.clip(gi[:, 1] + dy, 0, G - 1)
                nid = nx * G + ny
                vx = pos[:, 0] - ccx[nid]
                vy = pos[:, 1] - ccy[nid]
                dd = np.maximum(np.hypot(vx, vy), 0.018)
                mag = np.minimum(0.0009 * cnt[nid] / (dd * dd), 0.032) * cool
                step[:, 0] += vx / dd * mag
                step[:, 1] += vy / dd * mag

        r = np.linalg.norm(pos, axis=1)
        step -= pos * (0.032 * np.clip(r, 0.15, 2.0))[:, None] * 0.6
        pos += np.clip(step, -0.02, 0.02)
        far = r > 1.6
        if far.any():
            pos[far] *= (1.6 / r[far])[:, None]

    pos += rng.normal(0, 0.0055, pos.shape)
    # 用包围盒中点定中心：尾部稀疏长链不会把视觉重心推偏
    lo, hi = pos.min(axis=0), pos.max(axis=0)
    pos -= (lo + hi) / 2
    r = np.linalg.norm(pos, axis=1) + 1e-9
    pos = pos / (np.percentile(r, 98) + 1e-9)
    # 温和软压缩：不裁边、不造圆环，保留力导向的自然轮廓
    r = np.linalg.norm(pos, axis=1) + 1e-9
    r2 = np.tanh(r / 1.25) * 1.25
    factor = np.where(r > 1e-9, r2 / r, 1.0)
    pos = pos * factor[:, None]
    # 收口到 [-0.98, 0.98]：前端 FIT 与校验脚本都按归一坐标工作
    extent = np.max(np.abs(pos)) + 1e-9
    if extent > 0.98:
        pos *= 0.98 / extent
    return pos


def main() -> dict:
    nodes = json.loads((BUILD / "selected.json").read_text(encoding="utf-8"))["nodes"]
    rel = json.loads((BUILD / "relations.json").read_text(encoding="utf-8"))
    index = {n["id"]: i for i, n in enumerate(nodes)}
    edges = []
    for e in rel["edges"]:
        if e["a"] in index and e["b"] in index:
            e["ia"], e["ib"] = index[e["a"]], index[e["b"]]
            edges.append(e)
    pos = simulate(nodes, edges)
    for n, p in zip(nodes, pos):
        n["x"] = round(float(p[0]), 4)
        n["y"] = round(float(p[1]), 4)
    (BUILD / "layout.json").write_text(json.dumps(
        {"nodes": [{"id": n["id"], "x": n["x"], "y": n["y"]} for n in nodes],
         "edges": [{"a": e["a"], "b": e["b"], "kind": e["kind"]} for e in edges]},
        ensure_ascii=False), encoding="utf-8")
    return {"nodes": len(nodes), "edges": len(edges)}


if __name__ == "__main__":
    print(main())
