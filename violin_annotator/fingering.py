"""Motor de dedilhado / corda / posição por Beam Search.

Procura a melhor *sequência* de estados da mão esquerda — nunca escolhe
cada dedo isoladamente. Cada transição é avaliada com custos explícitos e
registados, para que o explicador nunca tenha de inventar razões.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .violin import Candidate, candidates, position_number

DEFAULT_BEAM = 50


@dataclass(frozen=True)
class Profile:
    name: str
    shift_fixed: float
    shift_dist: float
    pos_height: float
    open_string: float
    open_long: float          # corda solta em nota longa (> 0.6 s)
    fourth: float
    cross: float
    cross_skip: float
    cross_in_slur: float
    stretch: float
    slide_same_finger: float
    ref_weight: float
    description: str = ""


PROFILES = {
    "pedagogico": Profile("pedagogico", shift_fixed=5.0, shift_dist=0.4, pos_height=1.5, open_string=0.0,
                          open_long=0.0, fourth=0.15, cross=0.45, cross_skip=1.5, cross_in_slur=0.2,
                          stretch=2.5, slide_same_finger=4.0, ref_weight=6.0,
                          description="Mais seguro e estável: 1.ª posição, cordas soltas aceites, poucas mudanças."),
    "tecnico": Profile("tecnico", shift_fixed=2.6, shift_dist=0.25, pos_height=0.3, open_string=0.15,
                       open_long=0.2, fourth=0.1, cross=0.9, cross_skip=2.0, cross_in_slur=0.4,
                       stretch=1.0, slide_same_finger=1.6, ref_weight=5.0,
                       description="Mais económico e rápido: minimiza cruzamentos e movimentos."),
    "cantabile": Profile("cantabile", shift_fixed=2.2, shift_dist=0.2, pos_height=0.3, open_string=1.0,
                         open_long=1.5, fourth=0.0, cross=1.2, cross_skip=2.5, cross_in_slur=1.2,
                         stretch=1.0, slide_same_finger=1.2, ref_weight=4.0,
                         description="Homogéneo e expressivo: evita cordas soltas, mantém o timbre de uma corda."),
    "concerto": Profile("concerto", shift_fixed=2.0, shift_dist=0.2, pos_height=0.3, open_string=0.6,
                        open_long=1.0, fourth=0.0, cross=0.8, cross_skip=2.0, cross_in_slur=0.8,
                        stretch=0.9, slide_same_finger=1.2, ref_weight=4.0,
                        description="Projecção e performance: aceita posições altas e mudanças."),
    # --- propostas do HERMES ---------------------------------------------------------------
    "confortavel": Profile("confortavel", shift_fixed=4.5, shift_dist=0.45, pos_height=0.7, open_string=0.0,
                           open_long=0.3, fourth=0.35, cross=0.7, cross_skip=2.2, cross_in_slur=0.5,
                           stretch=3.0, slide_same_finger=4.0, ref_weight=2.0,
                           description="Mais confortável: menos mudanças, sem extensões, mão estável; "
                                       "a referência é só uma sugestão."),
    # Época: regras técnicas gerais (não citações de uma escola concreta); a referência pesa muito.
    "barroco": Profile("barroco", shift_fixed=3.0, shift_dist=0.35, pos_height=0.9, open_string=0.05,
                       open_long=0.2, fourth=0.1, cross=0.4, cross_skip=1.4, cross_in_slur=0.3,
                       stretch=1.8, slide_same_finger=8.0, ref_weight=12.0,
                       description="Barroco: posições baixas (1.ª–3.ª), cordas soltas e cruzamentos aceites, "
                                   "mudanças raras."),
    "classico": Profile("classico", shift_fixed=3.2, shift_dist=0.3, pos_height=0.6, open_string=0.35,
                        open_long=0.6, fourth=0.1, cross=0.7, cross_skip=1.8, cross_in_slur=0.6,
                        stretch=1.4, slide_same_finger=3.0, ref_weight=12.0,
                        description="Clássico: clareza e articulação; mudanças nas mudanças de arco, "
                                    "cordas soltas moderadas."),
    "romantico": Profile("romantico", shift_fixed=2.0, shift_dist=0.2, pos_height=0.25, open_string=1.0,
                         open_long=1.5, fourth=0.0, cross=1.2, cross_skip=2.5, cross_in_slur=1.3,
                         stretch=1.0, slide_same_finger=2.5, ref_weight=12.0,
                         description="Romântico: timbre homogéneo numa corda, evita cordas soltas, "
                                     "mudanças expressivas aceites."),
}

VARIANT_LABELS = {
    "confortavel": "Mais confortável",
    "escola": "Escola / época",
}
ERA_PROFILES = ("barroco", "classico", "romantico")


@dataclass
class NoteEvent:
    """Nota vista pelo motor (independente da origem: OMR ou referência)."""
    id: int
    midi: int
    seconds: float
    slurred_from_prev: bool = False   # mesma arcada que a nota anterior
    after_rest: bool = False


@dataclass
class RefPrior:
    finger: Optional[int] = None
    string: Optional[int] = None
    strength: float = 1.0          # 0..1 (consenso/qualidade da referência)
    source: str = ""


@dataclass
class Step:
    note_id: int
    cand: Candidate
    hand: Optional[int]            # posição da mão (base) depois desta nota
    costs: dict[str, float]

    @property
    def total(self) -> float:
        return sum(self.costs.values())


@dataclass
class _Node:
    parent: Optional["_Node"]
    step: Step
    cost: float


@dataclass
class Solution:
    steps: list[Step]
    cost: float
    profile: str
    component_totals: dict[str, float] = field(default_factory=dict)

    def shifts(self) -> int:
        return sum(1 for s in self.steps if s.costs.get("mudança", 0) > 0)


def _transition(prev: Optional[Step], prev_ev: Optional[NoteEvent], ev: NoteEvent, c: Candidate,
                prof: Profile, prior: Optional[RefPrior]) -> tuple[dict[str, float], Optional[int]]:
    costs: dict[str, float] = {}
    hand_before = prev.hand if prev else None
    hand_after = hand_before if c.is_open else c.base

    # --- mudança de posição ---
    if not c.is_open and hand_before is not None and c.base != hand_before:
        dist = abs(c.base - hand_before)
        sc = prof.shift_fixed + prof.shift_dist * dist
        if dist > 7:
            sc += 0.4 * (dist - 7)
        if prev is not None and prev.cand.is_open:
            sc *= 0.5        # a mão desloca-se livremente enquanto soa a corda solta
        elif prev is not None and prev.cand.finger == c.finger:
            sc *= 0.8        # dedo-guia
        t = prev_ev.seconds if prev_ev else 1.0
        if t < 0.3:
            sc *= 1.0 + 2.0 * (0.3 - t) / 0.3   # pouco tempo para mudar
        if not ev.slurred_from_prev or ev.after_rest:
            sc *= 0.85       # mudança escondida na mudança de arco
        costs["mudança"] = sc

    # --- altura da posição ---
    if not c.is_open:
        p = position_number(c.base)
        if p > 1:
            costs["posição_alta"] = prof.pos_height * (p - 1)

    # --- extensão / contracção ---
    if c.stretch:
        costs["extensão"] = prof.stretch * c.stretch

    # --- corda solta / 4.º dedo ---
    if c.is_open:
        oc = prof.open_string + (prof.open_long if ev.seconds > 0.6 else 0.0)
        if oc:
            costs["corda_solta"] = oc
    if c.finger == 4:
        if prof.fourth:
            costs["quarto_dedo"] = prof.fourth

    if prev is not None:
        ds = abs(c.string - prev.cand.string)
        # --- cruzamento de cordas ---
        if ds:
            cc = prof.cross * ds
            if ds >= 2:
                cc += prof.cross_skip * (ds - 1)
            if ev.slurred_from_prev:
                cc += prof.cross_in_slur * ds
            if prev_ev and prev_ev.seconds < 0.2:
                cc *= 1.3
            costs["cruzamento"] = cc
        # --- mesmo dedo em notas diferentes ---
        if prev_ev and c.finger and c.finger == prev.cand.finger and ev.midi != prev_ev.midi \
                and "mudança" not in costs:
            if c.string == prev.cand.string:
                # deslizar o mesmo dedo: aceitável para meio-tom, quase proibido para mais
                step = abs(ev.midi - prev_ev.midi)
                costs["deslize_mesmo_dedo"] = prof.slide_same_finger if step == 1 else 12.0
            else:
                costs["mesmo_dedo_cordas"] = 0.6
        # --- nota repetida deve manter a mesma digitação ---
        if prev_ev and ev.midi == prev_ev.midi and (c.string, c.finger) != (prev.cand.string, prev.cand.finger):
            costs["nota_repetida"] = 1.5

    # --- referência (hipótese forte, não ordem) ---
    if prior is not None:
        rc = 0.0
        if prior.finger is not None and c.finger != prior.finger:
            rc += prof.ref_weight * prior.strength
        if prior.string is not None and c.string != prior.string:
            rc += prof.ref_weight * prior.strength
        if rc:
            costs["desvio_referência"] = rc
    return costs, hand_after


def optimize(events: list[NoteEvent], profile: str = "pedagogico", beam: int = DEFAULT_BEAM,
             priors: Optional[dict[int, RefPrior]] = None, n_solutions: int = 3,
             forced: Optional[dict[int, tuple[int, int]]] = None,
             forbid: Optional[dict[int, tuple[int, int, Optional[int]]]] = None) -> list[Solution]:
    """Beam Search. ``forced``: note_id -> (corda, dedo) obrigatórios (usado para avaliar referências)."""
    prof = PROFILES[profile]
    priors = priors or {}
    frontier: list[_Node] = [None]  # type: ignore[list-item]
    prev_ev: Optional[NoteEvent] = None
    for ev in events:
        cands = candidates(ev.midi)
        if forced and ev.id in forced:
            fs, ff = forced[ev.id]
            cands = [c for c in cands if c.string == fs and c.finger == ff] or cands
        if forbid and ev.id in forbid:
            bs, bf, bb = forbid[ev.id]
            cands = [c for c in cands if not (c.string == bs and c.finger == bf and (bb is None or c.base == bb))]
        if not cands:
            raise ValueError(f"nota {ev.id} (midi {ev.midi}) fora da tessitura do violino")
        best_by_key: dict[tuple, _Node] = {}
        for node in frontier:
            prev = node.step if node else None
            base_cost = node.cost if node else 0.0
            for c in cands:
                costs, hand = _transition(prev, prev_ev, ev, c, prof, priors.get(ev.id))
                total = base_cost + sum(costs.values())
                key = (c.string, c.finger, hand)
                cur = best_by_key.get(key)
                if cur is None or total < cur.cost:
                    best_by_key[key] = _Node(node, Step(ev.id, c, hand, costs), total)
        frontier = sorted(best_by_key.values(), key=lambda n: n.cost)[:beam]
        prev_ev = ev

    sols: list[Solution] = []
    for node in frontier[:n_solutions]:
        steps = []
        n = node
        while n is not None:
            steps.append(n.step)
            n = n.parent
        steps.reverse()
        comp: dict[str, float] = {}
        for s in steps:
            for k, v in s.costs.items():
                comp[k] = comp.get(k, 0.0) + v
        sols.append(Solution(steps=steps, cost=node.cost, profile=profile, component_totals=comp))
    return sols


def solution_cost(events: list[NoteEvent], states: dict[int, tuple[int, int]], profile: str) -> Optional[Solution]:
    """Custo de uma solução imposta (ex.: a da referência), se for fisicamente possível."""
    try:
        sols = optimize(events, profile, beam=DEFAULT_BEAM, forced=states, n_solutions=1)
    except ValueError:
        return None
    return sols[0] if sols else None
