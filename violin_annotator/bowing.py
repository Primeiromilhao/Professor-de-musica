"""Motor de arcadas com conservação espacial do arco.

O arco tem comprimento físico limitado (normalizado: 0 = talão, 1 = ponta).
O motor acompanha início, fim, comprimento e direcção de cada golpe e nunca
produz uma sequência que exija mais arco do que o disponível.

Uma ligadura (sobretudo Urtext) NÃO é automaticamente "tudo num arco": se a
execução mecânica num só arco for inviável, o grupo é dividido e o motivo
fica registado.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Optional

from .model import BowStroke

BOW_LEN = 1.0
MARGIN = 0.03
V_SLUR = 0.33          # fracção de arco por segundo em legato (mf)
V_DETACHE = 0.9        # fracção de arco por segundo em detaché (mf)
MIN_STROKE = 0.10
MAX_DETACHE = 0.5

TEMPO_WORDS = [
    ("allegro moderato", 112), ("allegretto", 108), ("allegro", 132), ("presto", 168), ("vivace", 144),
    ("andantino", 88), ("andante", 76), ("moderato", 100), ("adagio", 66), ("largo", 50), ("lento", 56),
]


def tempo_from_text(text: str, default: int = 100) -> tuple[int, str]:
    t = text.lower()
    m = re.search(r"[♩=]\s*=?\s*(\d{2,3})", t)
    if m:
        return int(m.group(1)), f"metrónomo {m.group(1)}"
    for word, bpm in TEMPO_WORDS:
        if word in t:
            return bpm, word
    return default, "por omissão"


@dataclass
class BowNote:
    id: int
    seconds: float
    onset_beats: float
    measure_start: bool
    slur_id: Optional[int]
    tie_from_prev: bool = False
    after_rest: bool = False


@dataclass
class _Group:
    notes: list[int]
    seconds: float
    downbeat: bool
    slurred: bool
    split: bool = False
    after_rest: bool = False


def _groups(notes: list[BowNote], max_len: float = BOW_LEN - 2 * MARGIN) -> tuple[list[_Group], list[str]]:
    raw: list[list[BowNote]] = []
    for n in notes:
        same = raw and ((n.slur_id is not None and raw[-1][-1].slur_id == n.slur_id) or n.tie_from_prev)
        if same and not n.after_rest:
            raw[-1].append(n)
        else:
            raw.append([n])
    out: list[_Group] = []
    log: list[str] = []
    for g in raw:
        secs = sum(n.seconds for n in g)
        slurred = len(g) > 1
        need = _need(secs, slurred, len(g))
        if slurred and need > max_len:
            # dividir a ligadura em partes que caibam num arco
            parts = max(2, math.ceil(need / max_len))
            size = math.ceil(len(g) / parts)
            log.append(f"ligadura de {len(g)} notas ({secs:.1f}s) exige {need:.2f} do arco: dividida em {parts} arcos")
            for k in range(0, len(g), size):
                sub = g[k:k + size]
                out.append(_Group([n.id for n in sub], sum(n.seconds for n in sub), sub[0].measure_start,
                                  len(sub) > 1, split=True, after_rest=sub[0].after_rest))
        else:
            out.append(_Group([n.id for n in g], secs, g[0].measure_start, slurred, after_rest=g[0].after_rest))
    return out, log


def _need(seconds: float, slurred: bool, n: int) -> float:
    if slurred:
        return max(MIN_STROKE, seconds * V_SLUR + 0.02 * n)
    return min(MAX_DETACHE, max(MIN_STROKE, seconds * V_DETACHE))


@dataclass
class _BNode:
    parent: Optional["_BNode"]
    stroke: BowStroke
    cost: float
    costs: dict[str, float] = field(default_factory=dict)


def optimize_bowing(notes: list[BowNote], anacrusis: bool = False, beam: int = 50) -> tuple[list[BowStroke], list[dict], list[str]]:
    groups, log = _groups(notes)
    frontier: list[Optional[_BNode]] = [None]
    for gi, g in enumerate(groups):
        base_need = _need(g.seconds, g.slurred, len(g.notes))
        nxt: dict[tuple, _BNode] = {}
        for node in frontier:
            prev = node.stroke if node else None
            for direction in ("down", "up"):
                for dist_factor in (0.7, 1.0, 1.4):
                    for retake in (False, True):
                        costs: dict[str, float] = {}
                        need = min(BOW_LEN - 2 * MARGIN, base_need * dist_factor)
                        if dist_factor != 1.0:
                            costs["distribuição"] = 0.4 * abs(math.log(dist_factor))
                        if prev is None:
                            if retake:
                                continue
                            x0 = MARGIN if direction == "down" else BOW_LEN - MARGIN
                            want = "up" if anacrusis else "down"
                            if direction != want:
                                costs["início"] = 2.0
                        else:
                            same = prev.direction == direction
                            if retake:
                                if not same:
                                    continue
                                # retomada: levantar e voltar ao talão/ponta
                                x0 = MARGIN if direction == "down" else BOW_LEN - MARGIN
                                costs["retomada"] = 0.8 if g.after_rest else (2.5 if prev.length >= 0.3 else 6.0)
                            else:
                                x0 = prev.x_end
                                if same:
                                    # arcada "enganchada" (mesma direcção sem levantar)
                                    costs["mesma_direcção"] = 3.5
                        x1 = x0 + need if direction == "down" else x0 - need
                        if x1 > BOW_LEN - MARGIN + 1e-9 or x1 < MARGIN - 1e-9:
                            continue   # restrição física: não há arco suficiente
                        if g.downbeat and direction != "down" and len(g.notes) >= 1:
                            costs["tempo_forte"] = 0.6
                        # ficar perto dos extremos é desconfortável e limita o golpe seguinte
                        mid = (x0 + x1) / 2
                        costs["zona_do_arco"] = 0.3 * abs(mid - 0.5)
                        st = BowStroke(notes=g.notes, direction=direction, x_start=x0,
                                       x_end=x1, length=need, retake=retake,
                                       split_from_slur=g.split)
                        total = (node.cost if node else 0.0) + sum(costs.values())
                        key = (direction, round(x1 / 0.05))
                        if key not in nxt or total < nxt[key].cost:
                            nxt[key] = _BNode(node, st, total, costs)
        if not nxt:
            raise RuntimeError("sem solução de arcada viável")
        frontier = sorted(nxt.values(), key=lambda n: n.cost)[:beam]
    best = frontier[0]
    strokes, audit = [], []
    n = best
    while n is not None:
        strokes.append(n.stroke)
        audit.append({"notes": n.stroke.notes, "direction": n.stroke.direction, "x_start": round(n.stroke.x_start, 3),
                      "x_end": round(n.stroke.x_end, 3), "length": round(n.stroke.length, 3), "retake": n.stroke.retake,
                      "split_from_slur": n.stroke.split_from_slur, "costs": {k: round(v, 3) for k, v in n.costs.items()}})
        n = n.parent
    strokes.reverse()
    audit.reverse()
    for st, a in zip(strokes, audit):
        st.reason = ", ".join(f"{k}={v}" for k, v in a["costs"].items())
    return strokes, audit, log
