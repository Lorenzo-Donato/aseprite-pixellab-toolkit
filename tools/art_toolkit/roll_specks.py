"""Pixels soltos do rolamento: devolve cada um a peca vizinha do mesmo conjunto.

O corte por regiao deixou, em alguns quadros, um ou dois pixels da perna ou da luva na folha do peito.
Com o conjunto completo ninguem nota; misturando conjuntos, sobra um ponto de outra cor na borda.
Aqui o pixel muda de folha, entao o conjunto completo continua identico."""
import json
from pathlib import Path

import numpy as np
from PIL import Image

PARTS = ("chest", "legs", "gloves", "boots")
CELL = 80
AROUND = [(y, x) for y in (-1, 0, 1) for x in (-1, 0, 1) if y or x]


def specks(mask, limit=2):
    """Grupos isolados de ate `limit` pixels."""
    left = {(int(y), int(x)) for y, x in zip(*np.nonzero(mask))}
    out = []
    while left:
        todo, group = [left.pop()], []
        while todo:
            p = todo.pop()
            group.append(p)
            for dy, dx in AROUND:
                q = (p[0] + dy, p[1] + dx)
                if q in left:
                    left.remove(q)
                    todo.append(q)
        if len(group) <= limit:
            out.append(group)
    return out


def touches(mask, group):
    return sum(bool(mask[y + dy, x + dx]) for y, x in group for dy, dx in AROUND if 0 <= y + dy < CELL and 0 <= x + dx < CELL)


def clean(root, write=True):
    rig = json.loads((Path(root) / "data/rig.json").read_text(encoding="utf8"))
    moved = 0
    for char in ("human", "human_f"):
        base = Path(root) / "assets/characters" / char
        start, count = (int(v) for v in rig["chars"][char]["anims"]["roll"][:2])
        for name in sorted({f.stem.rsplit("_", 1)[0] for f in base.glob("*_chest.png")}):
            art = {p: np.array(Image.open(base / f"{name}_{p}.png").convert("RGBA")) for p in PARTS if (base / f"{name}_{p}.png").exists()}
            dirty = set()
            for d in range(8):
                for k in range(start, start + count):
                    box = (slice(d * CELL, (d + 1) * CELL), slice(k * CELL, (k + 1) * CELL))
                    for part, sheet in art.items():
                        for group in specks(sheet[box][..., 3] > 0):
                            near = {p: touches(a[box][..., 3] > 0, group) for p, a in art.items() if p != part}
                            to = max(near, key=near.get, default=None)
                            if to is None or not near[to]:
                                continue
                            for y, x in group:
                                art[to][box][y, x] = sheet[box][y, x]
                                sheet[box][y, x] = 0
                            dirty |= {part, to}
                            moved += len(group)
            if write:
                for p in dirty:
                    Image.fromarray(art[p]).save(base / f"{name}_{p}.png")
    return moved
