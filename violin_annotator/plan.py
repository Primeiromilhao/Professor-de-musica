"""Plano de estudo a partir da partitura (música inteira ou só o trecho seleccionado).

Regras:
* Com trecho, SÓ o trecho é analisado (o resto da música é excluído).
* Cada recomendação diz ONDE (compasso/nota) e PORQUÊ (o que foi detectado) e aponta para uma lição
  VERIFICADA da base (página exacta). Sem material indexado, a necessidade fica «PENDENTE», sem exercício
  genérico inventado.
* Postura/ombro: só orientações gerais ligadas ao que foi detectado — o HERMES não vê o aluno.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Optional

from .bowing import tempo_from_text
from .fingering import NoteEvent, optimize
from .omr import extract_score
from .pipeline import ERA_NAMES, _selection_filter, midi_name  # noqa: F401
from .violin import STRING_PT, STRING_ROMAN, candidates, position_number

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "08_DADOS" / "hermes_training_database_v2.json"
SHARP_KEYS = ["C", "G", "D", "A", "E", "B", "F#", "C#"]
FLAT_KEYS = ["C", "F", "Bb", "Eb", "Ab", "Db", "Gb", "Cb"]
MINOR_OF = {"C": "A", "G": "E", "D": "B", "A": "F#", "E": "C#", "B": "G#", "F#": "D#", "C#": "A#",
            "F": "D", "Bb": "G", "Eb": "C", "Ab": "F", "Db": "Bb", "Gb": "Eb", "Cb": "Ab"}
PC = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8,
      "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11, "Cb": 11}
PT_NOTE = {"C": "Dó", "D": "Ré", "E": "Mi", "F": "Fá", "G": "Sol", "A": "Lá", "B": "Si"}

# necessidade técnica -> lições (ids da base), por ordem de prioridade (Ševčík primeiro)
POSITION_LESSON = {2: "OP1B2_POS1_2", 3: "OP1B2_POS1_3", 4: "OP1B2_POS1_4", 5: "OP1B2_POS5", 6: "OP1B2_POS6", 7: "OP1B2_POS7"}
DOUBLE_STOP_BOOK = {3: "HSEV_TERCAS", 4: "HSEV_TERCAS", 5: "HSEV_QUARTAS", 8: "HSEV_SEXTAS", 9: "HSEV_SEXTAS",
                    12: "HSEV_OITAVAS", 15: "HSEV_DECIMAS", 16: "HSEV_DECIMAS"}


def _pt_key(name: str) -> str:
    base = PT_NOTE[name[0]]
    return base + ("♯" if "#" in name else "♭" if "b" in name[1:] else "")


def _db() -> dict:
    return json.loads(DB_PATH.read_text(encoding="utf-8"))


ZONES_PATH = DB_PATH.parent / "exercise_zones.json"


def _first_exercise(source: str, page, page_end):
    """Primeiro exercício numerado (zona confirmada por OCR) dentro das páginas da lição, ou None."""
    try:
        zones = json.loads(ZONES_PATH.read_text(encoding="utf-8"))["pdfs"].get(source.lstrip("/"), [])
    except (OSError, ValueError, KeyError):
        return None
    if not page:
        return None
    # só quando é mesmo o 1.º da secção: começa no topo da 1.ª página da lição (senão há exercícios antes não lidos)
    first = [z for z in zones if z["page"] == page and z["y0"] < 0.1]
    return first[0] if first else None


def _lesson_index(db: dict) -> dict:
    out = {}
    for mid, info in db["methodLessons"].items():
        for l in info["lessons"]:
            out[l["id"]] = {"method": mid, "methodLabel": info.get("label", mid), "source": info["source"],
                            "fileAvailable": info.get("fileAvailable", True), **l}
    for b in db.get("sevcikPersonalizedBooks", {}).get("books", []):
        out[b["id"]] = {"method": "HERMES_SEVCIK", "methodLabel": b["sourceMethod"], "source": b["pdf"],
                        "fileAvailable": True, "exercise": b["title"], "pdfPage": 1, "pageEnd": None,
                        "verified": b.get("verified", False), "book": True}
    return out


def _rec(idx: dict, lesson_id: str, area: str, why: str, where: str) -> dict:
    l = idx.get(lesson_id)
    if not l or not l.get("verified") or not l.get("fileAvailable", True):
        return {"area": area, "status": "PENDENTE", "why": why, "where": where,
                "note": "Sem exercício verificado no acervo para esta necessidade."}
    return {"area": area, "status": "OK", "lessonId": lesson_id, "method": l["method"], "methodLabel": l["methodLabel"],
            "exercise": l["exercise"], "source": l["source"].lstrip("/"), "page": l.get("pdfPage"),
            "pageEnd": l.get("pageEnd"), "why": why, "where": where,
            "verification": (l.get("verification") or {}).get("status", "LIVRO_HERMES" if l.get("book") else None),
            "how": l.get("study"), "zone": None if l.get("book") else _first_exercise(l["source"], l.get("pdfPage"),
                                                                                     l.get("pageEnd"))}


def _where(notes) -> str:
    ms = sorted({n.measure + 1 for n in notes})
    if not ms:
        return ""
    return f"compasso {ms[0]}" if len(ms) == 1 else f"compassos {ms[0]}–{ms[-1]}"


def analyze(pdf_path: str, selection: Optional[list[dict]] = None, tempo_bpm: Optional[int] = None,
            score=None, mode_hint: Optional[str] = None) -> dict:
    score = score or extract_score(pdf_path)      # «score» já lido evita repetir o OMR (vários trechos da mesma obra)
    melody, chords = [], {}
    for n in score.notes:
        if n.chord_id is not None:
            chords.setdefault(n.chord_id, []).append(n)
        if n.chord_id is not None and melody and melody[-1].chord_id == n.chord_id:
            continue
        melody.append(n)
    melody = [n for n in melody if candidates(n.midi)]
    if selection:
        inside = _selection_filter(melody, score, selection)
        melody = [n for n in melody if inside(n)]               # o resto da música é EXCLUÍDO
        chords = {k: v for k, v in chords.items() if any(inside(n) for n in v)}
    if not melody:
        raise RuntimeError("Não encontrei notas de violino " + ("no trecho seleccionado." if selection else "na partitura."))

    bpm, tempo_src = (tempo_bpm, "indicado") if tempo_bpm else tempo_from_text(score.text)
    spq = 60.0 / bpm
    events = [NoteEvent(id=n.id, midi=n.midi, seconds=n.duration * spq,
                        slurred_from_prev=k > 0 and n.slur_id is not None and melody[k - 1].slur_id == n.slur_id)
              for k, n in enumerate(melody)]
    sol = optimize(events, "confortavel")[0]
    step = {s.note_id: s for s in sol.steps}
    by_id = {n.id: n for n in melody}

    db = _db()
    idx = _lesson_index(db)
    recs: list[dict] = []
    left, right, posture = [], [], []

    # --- tonalidade e escala ---
    f = score.key_fifths
    major = (SHARP_KEYS[f] if f >= 0 else FLAT_KEYS[-f]) if -7 <= f <= 7 else "C"
    minor = MINOR_OF[major]
    last_pc = melody[-1].midi % 12
    is_minor = (mode_hint == "menor") if mode_hint in ("maior", "menor") else (last_pc == PC[minor] and last_pc != PC[major])
    tonic = minor if is_minor else major
    lo, hi = min(n.midi for n in melody), max(n.midi for n in melody)
    octaves = max(1, min(4, round((hi - lo) / 12 + 0.49)))
    key_label = f"{_pt_key(tonic)} {'menor' if is_minor else 'maior'}"
    scale = {"label": key_label, "tonic": tonic, "mode": "menor" if is_minor else "maior", "octaves": octaves,
             "range": f"{midi_name(lo, f)}–{midi_name(hi, f)}",
             "link": f"escalas.html?aba=completa&tonica={major}&oitavas={octaves}",
             "why": ("tonalidade da obra" if mode_hint else f"armação {f:+d}; última nota {midi_name(melody[-1].midi, f)}") + f"; âmbito de {hi - lo} meios-tons",
             "note": "«Escala completa»: escala maior + arpejo + relativa menor (3 formas) + arpejos."}

    # --- mão esquerda: posições e mudanças ---
    pos_notes: dict[int, list] = {}
    shifts = []
    for s in sol.steps:
        if s.cand.finger and s.hand:
            pos_notes.setdefault(min(position_number(s.hand), 7), []).append(by_id[s.note_id])
        if s.costs.get("mudança", 0) > 0:
            shifts.append(by_id[s.note_id])
    max_pos = max(pos_notes) if pos_notes else 1
    if max_pos >= 2:
        where_n = [n for p, ns in pos_notes.items() if p == max_pos for n in ns]
        left.append(f"Posições até à {max_pos}.ª ({_where(where_n)}).")
        recs.append(_rec(idx, POSITION_LESSON[max_pos], "mão esquerda", f"a passagem chega à {max_pos}.ª posição",
                         _where(where_n)))
    if shifts:
        left.append(f"{len(shifts)} mudança(s) de posição ({_where(shifts)}): preparar o dedo-guia e chegar afinado.")
        recs.append(_rec(idx, "OP1B3_MUDANCAS", "mão esquerda", f"{len(shifts)} mudança(s) de posição", _where(shifts)))
        same_string = sum(1 for k in range(1, len(sol.steps)) if sol.steps[k].costs.get("mudança", 0) > 0
                          and sol.steps[k].cand.string == sol.steps[k - 1].cand.string)
        if same_string:
            recs.append(_rec(idx, "OP1B3_ESC1CORDA", "mão esquerda", f"{same_string} mudança(s) na mesma corda", _where(shifts)))
    stretches = [by_id[s.note_id] for s in sol.steps if s.costs.get("extensão", 0) > 0]
    if stretches:
        left.append(f"Extensões da mão em {len(stretches)} nota(s) ({_where(stretches)}).")

    # arpejos (saltos de terça/quarta seguidos) e cromatismos (meios-tons seguidos)
    ints = [melody[k + 1].midi - melody[k].midi for k in range(len(melody) - 1)]
    arp_runs = sum(1 for k in range(len(ints) - 1) if abs(ints[k]) in (3, 4, 5) and abs(ints[k + 1]) in (3, 4, 5)
                   and ints[k] * ints[k + 1] > 0)
    chrom_runs = [melody[k] for k in range(len(ints) - 2) if abs(ints[k]) == abs(ints[k + 1]) == abs(ints[k + 2]) == 1
                  and ints[k] == ints[k + 1] == ints[k + 2]]
    if arp_runs >= 2:
        left.append(f"Arpejos ({arp_runs} grupos de saltos de terça/quarta no mesmo sentido).")
        recs.append(_rec(idx, "OP1B3_ARP3OIT" if hi - lo > 19 else "OP1B3_ARP1CORDA", "mão esquerda",
                         "passagens em arpejo", _where(melody)))
    if chrom_runs:
        left.append(f"Passagens cromáticas ({_where(chrom_runs)}): dedos que deslizam vs dedos novos, afinação dos meios-tons.")
        recs.append(_rec(idx, "OP1B3_CROMATICA", "mão esquerda", "meios-tons seguidos", _where(chrom_runs)))

    # cordas dobradas / acordes
    if chords:
        ivs = Counter()
        for ns in chords.values():
            m = sorted(x.midi for x in ns)
            if len(m) >= 2:
                ivs[m[-1] - m[-2]] += 1
        for iv, cnt in ivs.most_common(3):
            book = DOUBLE_STOP_BOOK.get(iv)
            name = {3: "terças", 4: "terças", 5: "quartas", 8: "sextas", 9: "sextas", 12: "oitavas", 15: "décimas",
                    16: "décimas"}.get(iv, f"intervalos de {iv} meios-tons")
            left.append(f"Cordas dobradas: {cnt}× {name}.")
            recs.append(_rec(idx, book or "", "mão esquerda", f"cordas dobradas em {name}", ""))
        if any(len(ns) >= 3 for ns in chords.values()):
            left.append("Acordes de 3–4 notas: a mão e o pulso acompanham o acorde (não fixar o pulso).")

    # --- mão direita / arco ---
    secs = [e.seconds for e in events]
    fast_sep = [by_id[e.id] for e in events if e.seconds < 0.2 and not e.slurred_from_prev]
    slur_len: dict[int, float] = {}
    for n, e in zip(melody, events):
        if n.slur_id is not None:
            slur_len[n.slur_id] = slur_len.get(n.slur_id, 0) + e.seconds
    long_slurs = [k for k, v in slur_len.items() if v > 2.0]
    crossings = sum(1 for k in range(1, len(sol.steps)) if sol.steps[k].cand.string != sol.steps[k - 1].cand.string)
    if fast_sep:
        right.append(f"Notas rápidas separadas ({len(fast_sep)}; {_where(fast_sep)}): golpe curto e leve no meio do arco.")
        recs.append(_rec(idx, "OP2P1_06", "arco", "notas rápidas separadas", _where(fast_sep)))
    elif len(events) >= 8:
        recs.append(_rec(idx, "OP2P1_05", "arco", "détaché e articulação das notas", _where(melody)))
    if long_slurs:
        right.append(f"{len(long_slurs)} ligadura(s) longa(s) (> 2 s): distribuir o arco desde o início.")
        recs.append(_rec(idx, "OP2P1_04", "arco", "ligaduras longas — sustentação e distribuição", ""))
    if crossings > len(events) * 0.3:
        right.append(f"Muitos cruzamentos de corda ({crossings}): movimento do braço por níveis, não do pulso apenas.")

    # --- postura / ombro: orientações gerais ligadas ao detectado ---
    if max_pos >= 5:
        posture.append("Posições altas: o polegar e o cotovelo acompanham a mão por baixo do violino; ombro livre.")
    if chords and any(len(ns) >= 3 for ns in chords.values()):
        posture.append("Acordes: braço do arco com peso e rotação; pulso esquerdo flexível.")
    if len(fast_sep) > 8:
        posture.append("Velocidade: ombro direito baixo e solto; o movimento curto vem do antebraço e dos dedos.")

    # ordem do plano: escala → mão esquerda → arco → retorno
    seen, ordered = set(), []
    for r in recs:
        key = r.get("lessonId") or r["why"]
        if key in seen:
            continue
        seen.add(key)
        ordered.append(r)
    plan = [{"step": 1, "kind": "escala", "title": f"Escala e arpejos de {key_label} ({octaves} oitava(s))",
             "link": scale["link"], "why": scale["why"]}]
    for r in ordered:
        plan.append({"step": len(plan) + 1, "kind": "exercicio", **r})
    plan.append({"step": len(plan) + 1, "kind": "retorno", "title": "Voltar ao trecho",
                 "why": "aplicar devagar o que foi trabalhado; depois no andamento"})

    return {
        "mode": "trecho" if selection else "inteira",
        "notes_analysed": len(melody), "measures": _where(melody), "tempo_bpm": bpm, "tempo_source": tempo_src,
        "key": key_label, "scale": scale,
        "report": {"mao_esquerda": left, "mao_direita_arco": right,
                   "postura_ombro": posture or ["Sem indicações específicas para este trecho."],
                   "nota_postura": "Orientações gerais; o HERMES não vê o aluno."},
        "plan": plan,
        "pending": [r for r in ordered if r["status"] == "PENDENTE"],
        "expected": [{"midi": n.midi, "name": midi_name(n.midi, f), "seconds": round(n.duration * spq, 3),
                      "measure": n.measure + 1, "string": STRING_ROMAN[step[n.id].cand.string],
                      "finger": step[n.id].cand.finger, "shift": step[n.id].costs.get("mudança", 0) > 0}
                     for n in melody],
        "warnings": score.warnings,
    }
