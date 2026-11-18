"""Explicador: só diz aquilo que foi realmente calculado.

Para explicar uma decisão, o motor é corrido de novo *proibindo* a escolha
feita nessa nota. A diferença de custos entre as duas soluções completas é a
única matéria-prima da explicação — nenhuma razão é inventada.
"""
from __future__ import annotations

from typing import Optional

from .fingering import NoteEvent, RefPrior, Solution, optimize
from .violin import STRING_PT, position_label

COMPONENT_PT = {
    "mudança": "mudanças de posição",
    "posição_alta": "uso de posições altas",
    "extensão": "extensões/contracções da mão",
    "corda_solta": "cordas soltas",
    "quarto_dedo": "uso do 4.º dedo",
    "cruzamento": "cruzamentos de corda",
    "deslize_mesmo_dedo": "deslizes do mesmo dedo",
    "mesmo_dedo_cordas": "mesmo dedo em cordas vizinhas",
    "nota_repetida": "troca de digitação em nota repetida",
    "desvio_referência": "afastamento da referência",
}


def describe_step(step) -> str:
    c = step.cand
    if c.finger == 0:
        return f"corda solta {STRING_PT[c.string]}"
    return f"dedo {c.finger} na corda {STRING_PT[c.string]}, {position_label(step.hand)} posição"


def _count(sol: Solution, key: str) -> int:
    return sum(1 for s in sol.steps if s.costs.get(key, 0) > 0)


def explain_note(events: list[NoteEvent], chosen: Solution, note_id: int, profile: str,
                 priors: Optional[dict[int, RefPrior]] = None, beam: int = 50) -> dict:
    idx = next(i for i, s in enumerate(chosen.steps) if s.note_id == note_id)
    st = chosen.steps[idx]
    forbid = {note_id: (st.cand.string, st.cand.finger, st.cand.base if st.cand.finger else None)}
    try:
        alt = optimize(events, profile, beam=beam, priors=priors, n_solutions=1, forbid=forbid)[0]
    except ValueError:
        return {"note_id": note_id, "chosen": describe_step(st), "alternative": None,
                "text": f"{describe_step(st)}: é a única forma fisicamente possível de tocar esta nota."}
    alt_step = alt.steps[idx]
    delta = alt.cost - chosen.cost
    comp_delta = {}
    for k in set(chosen.component_totals) | set(alt.component_totals):
        d = alt.component_totals.get(k, 0.0) - chosen.component_totals.get(k, 0.0)
        if abs(d) > 1e-6:
            comp_delta[k] = round(d, 3)
    counts = {}
    for k in ("mudança", "cruzamento", "extensão", "corda_solta", "quarto_dedo"):
        a, b = _count(alt, k), _count(chosen, k)
        if a != b:
            counts[k] = b - a
    saves = sorted([(k, v) for k, v in comp_delta.items() if v > 0], key=lambda kv: -kv[1])
    costs = sorted([(k, -v) for k, v in comp_delta.items() if v < 0], key=lambda kv: -kv[1])
    parts = [f"Escolhido: {describe_step(st)}."]
    parts.append(f"Melhor alternativa calculada: {describe_step(alt_step)} (custo total +{delta:.2f}).")
    if saves:
        parts.append("A escolha reduz: " + "; ".join(f"{COMPONENT_PT.get(k, k)} (−{v:.2f})" for k, v in saves) + ".")
    if costs:
        parts.append("Em troca aceita: " + "; ".join(f"{COMPONENT_PT.get(k, k)} (+{v:.2f})" for k, v in costs) + ".")
    if counts:
        parts.append("Contagens na peça (escolha − alternativa): " +
                     ", ".join(f"{COMPONENT_PT.get(k, k)} {v:+d}" for k, v in counts.items()) + ".")
    return {"note_id": note_id, "chosen": describe_step(st), "alternative": describe_step(alt_step),
            "total_cost_delta": round(delta, 3), "component_delta": comp_delta, "count_delta": counts,
            "text": " ".join(parts)}
