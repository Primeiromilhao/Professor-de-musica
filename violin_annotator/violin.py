"""Modelo físico/ergonómico mínimo do violino (mão esquerda).

Convenções
----------
* cordas: 0=Sol (IV), 1=Ré (III), 2=Lá (II), 3=Mi (I)
* ``offset``: semitons acima da corda solta
* ``base``: semitom onde assenta o 1.º dedo (a "posição" da mão, independente da corda)
* dedo 0: corda solta
"""
from __future__ import annotations

from dataclasses import dataclass

OPEN_MIDI = [55, 62, 69, 76]
STRING_LETTER = ["G", "D", "A", "E"]
STRING_PT = ["Sol", "Ré", "Lá", "Mi"]
STRING_ROMAN = ["IV", "III", "II", "I"]

MAX_BASE = 17          # ~ 9.ª/10.ª posição
MAX_OFFSET = 24        # duas oitavas acima da corda solta (Mi: E7)

# Distância (semitons) de cada dedo ao 1.º dedo e custo ergonómico associado.
# 0 = colocação natural; valores > 0 = extensão/contracção.
FINGER_SPAN = {
    1: {0: 0.0, -1: 0.2, -2: 1.8},   # -1: 1.º dedo baixo (ex.: Fá natural na corda Mi); -2: extensão para trás
    2: {1: 0.0, 2: 0.0, 3: 1.4},
    3: {3: 0.0, 4: 0.0, 2: 0.8, 5: 1.5},
    4: {5: 0.0, 4: 0.25, 6: 1.3, 7: 2.6},
}

# base (semitom do 1.º dedo) -> número da posição (nomenclatura tradicional)
_BASE_TO_POS = {1: 1, 2: 1, 3: 2, 4: 2, 5: 3, 6: 3, 7: 4, 8: 5, 9: 5, 10: 6, 11: 6,
                12: 7, 13: 7, 14: 8, 15: 8, 16: 9, 17: 9}


def position_number(base: int) -> int:
    return _BASE_TO_POS.get(base, 10)


def position_label(base: int) -> str:
    if base == 1:
        return "½"
    return f"{position_number(base)}ª"


@dataclass(frozen=True)
class Candidate:
    string: int
    finger: int
    base: int          # para corda solta: -1 (mão livre; herda a posição anterior)
    stretch: float     # custo ergonómico do afastamento dentro da mão
    offset: int

    @property
    def is_open(self) -> bool:
        return self.finger == 0


def candidates(midi: int) -> list[Candidate]:
    """Todas as formas fisicamente possíveis de tocar uma nota."""
    out: list[Candidate] = []
    for s, open_m in enumerate(OPEN_MIDI):
        off = midi - open_m
        if off < 0 or off > MAX_OFFSET:
            continue
        if off == 0:
            out.append(Candidate(s, 0, -1, 0.0, 0))
            continue
        for f, spans in FINGER_SPAN.items():
            for d, cost in spans.items():
                b = off - d
                if 1 <= b <= MAX_BASE:
                    out.append(Candidate(s, f, b, cost, off))
    return out


def finger_offset_in_base(finger: int, base: int, offset: int) -> bool:
    """Verifica se ``offset`` é alcançável com ``finger`` na mão ``base``."""
    if finger == 0:
        return offset == 0
    return (offset - base) in FINGER_SPAN.get(finger, {})


def is_playable(midi: int, string: int, finger: int | None = None) -> bool:
    off = midi - OPEN_MIDI[string]
    if off < 0 or off > MAX_OFFSET:
        return False
    if finger is None:
        return True
    if finger == 0:
        return off == 0
    return any(c.string == string and c.finger == finger for c in candidates(midi))
