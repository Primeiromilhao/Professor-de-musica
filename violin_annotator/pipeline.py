"""Fluxo completo: PDF -> leitura -> identificação -> referências -> cálculo -> PDF anotado."""
from __future__ import annotations

import json
import shutil
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .annotate import NoteAnnotation, annotate_pdf
from .bowing import BowNote, optimize_bowing, tempo_from_text
from .explain import explain_note
from .fingering import DEFAULT_BEAM, ERA_PROFILES, PROFILES, NoteEvent, RefPrior, optimize

ERA_NAMES = {"barroco": "barroco", "classico": "clássico", "romantico": "romântico"}
from .model import ExtractedScore, Note
from .omr import extract_score
from .references import (DEFAULT_LIBRARY, Alignment, RefNote, build_priors, identify, load_library,
                         printed_fingering_priors, write_canonical_musicxml)
from .violin import OPEN_MIDI, STRING_PT, STRING_ROMAN, candidates, position_label, position_number

SHARP_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
FLAT_NAMES = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]


def midi_name(m: int, key_fifths: int = 0) -> str:
    names = FLAT_NAMES if key_fifths < 0 else SHARP_NAMES
    return f"{names[m % 12]}{m // 12 - 1}"


@dataclass
class RunResult:
    original_pdf: str
    annotated_pdf: str
    audit_json: str
    musicxml: str
    summary: list[str]
    identified: Optional[str]
    agreement_with_reference: Optional[float]
    n_notes: int
    n_review: int
    audit: dict = field(default_factory=dict)
    validation: dict = field(default_factory=dict)
    variants: list = field(default_factory=list)


def _default_string(midi: int) -> Optional[int]:
    """Corda "natural" na 1.ª posição (a mais aguda onde a nota cabe na mão)."""
    best = None
    for s, o in enumerate(OPEN_MIDI):
        if 0 <= midi - o <= 7:
            best = s
    return best


def run(pdf_path: str, out_dir: str, profile: str = "pedagogico", beam: int = DEFAULT_BEAM,
        pages: Optional[list[int]] = None, key_fifths: Optional[int] = None, tempo_bpm: Optional[int] = None,
        library_path: str | Path = DEFAULT_LIBRARY, explain_limit: int = 12,
        variants: Optional[list[dict]] = None, selection: Optional[list[dict]] = None,
        string_mode: str = "mudancas") -> RunResult:
    """variants: [{"id": "confortavel", "label": "Mais confortável", "profile": "confortavel"}, …]
    selection: trecho a anotar (a análise usa sempre a música inteira).
    string_mode: "todas" (dedo + corda em numeração romana em cada nota) ou "mudancas"."""
    if profile not in PROFILES:
        raise ValueError(f"perfil desconhecido: {profile} (opções: {', '.join(PROFILES)})")
    t0 = time.time()
    pdf_path = str(pdf_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stem = Path(pdf_path).stem
    original_copy = out / f"{stem}_original.pdf"
    if Path(pdf_path).resolve() != original_copy.resolve():
        shutil.copyfile(pdf_path, original_copy)

    # 1-2. leitura e extracção
    score: ExtractedScore = extract_score(pdf_path, pages=pages, key_override=key_fifths)
    if not score.notes:
        raise RuntimeError("Não foi encontrada música legível no PDF: " + "; ".join(score.warnings))

    # melodia: em acordes, a nota mais aguda (V1 não trata cordas dobradas)
    melody: list[Note] = []
    chord_skipped = 0
    for n in score.notes:
        if n.chord_id is not None and melody and melody[-1].chord_id == n.chord_id:
            chord_skipped += 1
            continue
        melody.append(n)
    # notas impossíveis no violino (erro de leitura, pauta de outro instrumento) não abortam a análise:
    # ficam fora do cálculo e são assinaladas para revisão
    out_of_range = [n for n in melody if not candidates(n.midi)]
    for n in out_of_range:
        n.confidence = min(n.confidence, 0.2)
        n.confidence_notes.append("fora da tessitura do violino: sem dedilhado")
    melody = [n for n in melody if candidates(n.midi)]
    if not melody:
        raise RuntimeError("Nenhuma nota tocável no violino foi encontrada (a partitura é para violino em clave de sol?)")

    # 3-4. identificação + grelha canónica
    library = load_library(library_path)
    seq = [n.midi for n in melody]
    alignments: list[Alignment] = identify(seq, score.text, library)
    identified = alignments[0] if alignments else None
    # usar todas as referências da mesma obra (várias edições)
    work_alignments: list[Alignment] = []
    corrections = []
    if identified:
        wid = identified.ref.meta.get("work_id")
        work_alignments = [a for a in alignments if a.ref.meta.get("work_id") == wid]
        ref = identified.ref
        for i, j in identified.pairs:
            rn = ref.notes[j]
            n = melody[i]
            if n.midi != rn.midi and abs(n.midi - rn.midi) <= 2:
                corrections.append({"note_id": n.id, "omr": n.name, "canonical": midi_name(rn.midi, score.key_fifths)})
                n.midi = rn.midi
                n.confidence = min(n.confidence, 0.55)
                n.confidence_notes.append("altura corrigida pela grelha canónica da referência")
            if ref.meta.get("slurs_transcribed"):
                # a grelha canónica tem prioridade sobre ligaduras lidas pelo OMR
                n.slur_id = (10_000 + j) if (rn.slur_start or (j > 0 and _in_slur(ref.notes, j))) else None
            if abs(n.duration - rn.duration) > 1e-6:
                n.duration = rn.duration
        if ref.meta.get("slurs_transcribed"):
            _renumber_ref_slurs(melody, identified)
        seq = [n.midi for n in melody]

    # 5. tempo
    bpm, tempo_src = (tempo_bpm, "indicado pelo utilizador") if tempo_bpm else tempo_from_text(
        score.text + " " + (identified.ref.meta.get("tempo_text", "") if identified else ""))
    spq = 60.0 / bpm

    # 6-8. arcadas (independentes da proposta de dedilhado)
    first_measure = melody[0].measure
    meas_tot = Counter()
    for n in melody:
        meas_tot[n.measure] += n.duration
    modal = Counter(round(v, 3) for v in meas_tot.values()).most_common(1)[0][0]
    anacrusis = meas_tot[first_measure] < modal - 1e-6 and len(meas_tot) > 2
    if identified and identified.pairs[0][1] == 0 and identified.ref.notes:
        # a grelha canónica sabe se a obra começa em anacruse
        rn = identified.ref.notes
        first = sum(n.duration for n in rn if n.measure == rn[0].measure)
        num, den = (identified.ref.meta.get("time") or "4/4").split("/")
        anacrusis = first < int(num) * 4 / int(den) - 1e-6
    bow_notes = []
    for k, n in enumerate(melody):
        bow_notes.append(BowNote(id=n.id, seconds=n.duration * spq, onset_beats=n.onset,
                                 measure_start=(k == 0 or melody[k - 1].measure != n.measure),
                                 slur_id=n.slur_id, tie_from_prev=(k > 0 and melody[k - 1].tie_to_next)))
    phantoms = 0
    if identified:
        bow_notes, phantoms = _bow_with_canonical(bow_notes, identified, spq)
    strokes, bow_audit, bow_log = optimize_bowing(bow_notes, anacrusis=anacrusis, beam=beam)
    if phantoms:
        bow_log.append(f"{phantoms} notas da grelha canónica não lidas pelo OMR foram contadas na alternância do arco")
    for st in strokes:
        st.notes = [i for i in st.notes if i >= 0] or st.notes

    events = []
    for k, n in enumerate(melody):
        slurred = k > 0 and n.slur_id is not None and melody[k - 1].slur_id == n.slur_id
        events.append(NoteEvent(id=n.id, midi=n.midi, seconds=n.duration * spq, slurred_from_prev=slurred))
    printed = printed_fingering_priors(melody)

    # trecho seleccionado: a música inteira entra no cálculo, só o trecho é anotado
    in_scope = _selection_filter(melody, score, selection)
    scope_ids = {n.id for n in melody if in_scope(n)}
    if selection and not scope_ids:
        raise RuntimeError("Nenhuma nota foi encontrada dentro do trecho seleccionado. Seleccione as notas da pauta do violino.")

    plan = [dict(v) for v in variants] if variants else [{"id": None, "label": None, "profile": profile}]
    for v in plan:
        if v["profile"] == "auto_era":
            # época: a da referência identificada; sem referência, regras clássicas (indicado no rótulo)
            era = identified.ref.meta.get("period") if identified else None
            v["profile"] = era if era in ERA_PROFILES else "classico"
            v["label"] = f"{v.get('label') or 'Escola / época'} ({ERA_NAMES[v['profile']]}" + \
                         ("" if era in ERA_PROFILES else " — época não identificada, regras clássicas") + ")"
    results = []
    for vi, var in enumerate(plan):
        vprof = var["profile"]
        if vprof not in PROFILES:
            raise ValueError(f"perfil desconhecido: {vprof}")
        priors: dict[int, RefPrior] = {}
        consensus = None
        if work_alignments:
            priors, consensus = build_priors(work_alignments, [n.id for n in melody], seq, vprof, library)
        priors.update(printed)  # a edição do próprio utilizador prevalece

        # validação de viabilidade das referências
        ref_checks = []
        for nid, pr in list(priors.items()):
            n = next(m for m in melody if m.id == nid)
            ok = any((pr.finger is None or c.finger == pr.finger) and (pr.string is None or c.string == pr.string)
                     for c in candidates(n.midi))
            if not ok:
                ref_checks.append({"note_id": nid, "note": n.name, "finger": pr.finger, "string": pr.string,
                                   "source": pr.source, "verdict": "fisicamente impossível — ignorada"})
                del priors[nid]

        sols = optimize(events, vprof, beam=beam, priors=priors, n_solutions=3)
        final = sols[0]
        computed = optimize(events, vprof, beam=beam, priors=None, n_solutions=1)[0] if priors else final

        agreement = None
        deviations = []
        if priors:
            agree = tot = 0
            for st in final.steps:
                pr = priors.get(st.note_id)
                if pr is None or st.note_id not in scope_ids:
                    continue
                tot += 1
                if (pr.finger is None or st.cand.finger == pr.finger) and (pr.string is None or st.cand.string == pr.string):
                    agree += 1
                else:
                    deviations.append({"note_id": st.note_id, "reference_finger": pr.finger, "reference_string": pr.string,
                                       "source": pr.source, "chosen": f"{st.cand.finger}/{STRING_PT[st.cand.string]}"})
            agreement = agree / tot if tot else None
        comp_vs_final = sum(1 for a_, b_ in zip(computed.steps, final.steps)
                            if (a_.cand.string, a_.cand.finger) == (b_.cand.string, b_.cand.finger)) / len(final.steps)

        # anotações
        step_by_id = {st_.note_id: st_ for st_ in final.steps}
        stroke_start: dict[int, tuple] = {}
        prev_st = None
        for st in strokes:
            if st.notes[0] < 0:
                prev_st = st
                continue
            irregular = prev_st is not None and (st.direction == prev_st.direction or st.retake or st.split_from_slur)
            stroke_start[st.notes[0]] = (st, irregular)
            prev_st = st
        anns: list[NoteAnnotation] = []
        prev_note = None
        prev_step = None
        for k, n in enumerate(melody):
            stp = step_by_id[n.id]
            if n.id not in scope_ids:
                prev_note, prev_step = None, stp      # fora do trecho: sem anotação
                continue
            new_staff = prev_note is None or prev_note.staff != n.staff
            new_measure = prev_note is None or prev_note.measure != n.measure
            shift = stp.costs.get("mudança", 0) > 0
            show_pos = None
            if new_staff and stp.hand is not None and position_number(stp.hand) != 1 and not shift:
                show_pos = stp.hand
            changed_string = prev_step is not None and prev_step.cand.string != stp.cand.string
            if string_mode == "todas":
                show_string = True
            else:
                nonstandard_string = stp.cand.finger != 0 and _default_string(n.midi) not in (None, stp.cand.string)
                show_string = new_staff or changed_string and (nonstandard_string or (stp.hand or 1) >= 3)
            bow = None
            if n.id in stroke_start:
                st, irregular = stroke_start[n.id]
                if k == 0 or new_staff or irregular or (vprof in ("pedagogico", "confortavel") and new_measure):
                    bow = st.direction
            differs = n.printed_finger is not None and n.printed_finger != stp.cand.finger
            anns.append(NoteAnnotation(note=n, finger=stp.cand.finger, string=stp.cand.string,
                                       shift_to=stp.hand if shift else None, show_position=show_pos,
                                       show_string=show_string, bow=bow, differs_from_printed=differs,
                                       review=n.needs_review(), string_beside=string_mode == "todas"))
            prev_note, prev_step = n, stp

        # linhas de corda: «III ·········┐» enquanto a passagem fica na mesma corda (≥ MIN_STRING_RUN notas)
        string_lines = _string_lines(anns, melody, score)

        # auditoria de decisões (explicações só sobre custos realmente calculados)
        explanations = []
        reliable = {n.id for n in melody if not n.needs_review() and n.id in scope_ids}
        seen_kinds = set()
        decision_points = []
        for prio in ("mudança", "desvio_referência", "quarto"):
            for st_ in final.steps:
                if st_.note_id not in reliable:
                    continue
                hit = (prio == "quarto" and st_.cand.finger == 4) or (prio != "quarto" and st_.costs.get(prio, 0) > 0)
                kind = (prio, st_.cand.string, st_.cand.finger, st_.hand)
                if hit and kind not in seen_kinds:
                    seen_kinds.add(kind)
                    decision_points.append(st_)
        for st_ in decision_points[:explain_limit if vi == 0 else max(3, explain_limit // 3)]:
            explanations.append(explain_note(events, final, st_.note_id, vprof, priors=priors, beam=beam))

        notes_audit = []
        for n in melody:
            st_ = step_by_id[n.id]
            pr = priors.get(n.id)
            notes_audit.append({
                "note_id": n.id, "page": n.page + 1, "measure": n.measure + 1, "pitch": midi_name(n.midi, score.key_fifths),
                "in_selection": n.id in scope_ids,
                "duration_quarters": n.duration, "omr_confidence": round(n.confidence, 2),
                "confidence_notes": n.confidence_notes, "needs_review": n.needs_review(),
                "printed_finger": n.printed_finger,
                "reference": {"finger": pr.finger, "string": pr.string, "strength": round(pr.strength, 2),
                              "source": pr.source} if pr else None,
                "chosen": {"string": STRING_PT[st_.cand.string], "string_roman": STRING_ROMAN[st_.cand.string],
                           "finger": st_.cand.finger,
                           "position": position_label(st_.hand) if st_.hand else None,
                           "shift": st_.costs.get("mudança", 0) > 0},
                "costs": {k: round(v, 3) for k, v in st_.costs.items()},
            })

        vlabel = var.get("label") or profile
        summary = []
        if var.get("label"):
            summary.append(f"PROPOSTA: {var['label']} — {PROFILES[vprof].description}")
        summary += [
            f"Ficheiro: {Path(pdf_path).name}  |  perfil de cálculo: {vprof}",
            f"Notas lidas: {len(score.notes)} em {len(score.staves)} pentagramas; armação de clave: {score.key_fifths:+d} "
            f"(confiança {score.key_confidence:.2f}); tempo: {bpm} bpm ({tempo_src}).",
            f"Notas a rever (baixa confiança): {sum(1 for n in melody if n.needs_review())}.",
        ]
        if selection:
            summary.append(f"Trecho seleccionado: {len(scope_ids)} de {len(melody)} notas anotadas "
                           "(a música inteira foi analisada para dar contexto).")
        if identified:
            r = identified.ref
            summary.append(f"Obra identificada: {r.meta['composer']} — {r.meta['work']}, {r.meta.get('movement', '')} "
                           f"(alinhamento {identified.score:.2f}, {identified.coverage} notas, "
                           f"texto {identified.text_score:.2f}).")
            summary.append(f"Referência: {r.meta.get('source', {}).get('edition', '')} [{r.license_class}, {r.category}]; "
                           f"linhagens independentes: {consensus.independent_lineages if consensus else 1}.")
            if corrections:
                summary.append(f"Alturas corrigidas pela grelha canónica: {len(corrections)}.")
        else:
            summary.append("Nenhum dedilhado de referência encontrado na biblioteca do HERMES para esta música: "
                           "proposta calculada pelo motor a partir da técnica do violino.")
        if printed:
            summary.append(f"Dedilhados já impressos na partitura reconhecidos: {len(printed)} (usados como referência).")
        validation = build_validation(melody, final, sols, priors, agreement, identified, printed, ref_checks,
                                      chord_skipped, comp_vs_final, scope_ids=scope_ids)
        summary.insert(0, f"ESTADO DO DEDILHADO: {validation['label']}")
        if validation["referenced_notes"]:
            summary.append(f"Referência cobre {validation['referenced_notes']} de {validation['total_notes']} notas "
                           f"({validation['reference_coverage']:.0%}); nessas notas a proposta coincide em "
                           f"{validation['agreeing_notes']}. As restantes {validation['total_notes'] - validation['referenced_notes']} "
                           f"notas foram calculadas pelo motor.")
        if ref_checks:
            summary.append(f"Indicações de referência rejeitadas por inviabilidade física: {len(ref_checks)}.")
        summary.append(f"Mudanças de posição: {sum(1 for st_ in final.steps if st_.note_id in scope_ids and st_.costs.get('mudança', 0) > 0)}; "
                       f"golpes de arco: {len(strokes)}; retomadas: {sum(1 for st in strokes if st.retake)}; "
                       f"ligaduras divididas: {sum(1 for st in strokes if st.split_from_slur)}.")
        if out_of_range:
            summary.append(f"Notas fora da tessitura do violino ignoradas (provável erro de leitura): {len(out_of_range)}.")
        if chord_skipped:
            summary.append(f"Notas de acordes não tratadas na V1 (apenas a nota superior foi digitada): {chord_skipped}.")
        for w in score.warnings:
            summary.append("Leitura: " + w)
        for e in explanations[:6]:
            n = next(m for m in melody if m.id == e["note_id"])
            summary.append(f"Compasso {n.measure + 1}, {midi_name(n.midi, score.key_fifths)}: {e['text']}")

        audit = {
            "variant": {"id": var.get("id"), "label": var.get("label"), "profile": vprof},
            "validation": validation,
            "source_pdf": pdf_path, "profile": vprof, "beam": beam, "tempo_bpm": bpm, "tempo_source": tempo_src,
            "key_fifths": score.key_fifths, "key_confidence": score.key_confidence,
            "selection": selection or None,
            "identification": {
                "identified": identified.ref.id if identified else None,
                "candidates": [{"id": a_.ref.id, "score": round(a_.score, 3), "coverage": a_.coverage,
                                "text_score": a_.text_score} for a_ in alignments],
                "canonical_corrections": corrections,
            },
            "references": {"consensus": consensus.__dict__ if consensus else None, "rejected": ref_checks,
                           "deviations": deviations, "agreement": agreement,
                           "computed_vs_final_agreement": comp_vs_final},
            "fingering": {"total_cost": round(final.cost, 3),
                          "component_totals": {k: round(v, 3) for k, v in final.component_totals.items()},
                          "alternatives_total_cost": [round(x.cost, 3) for x in sols[1:]],
                          "computed_without_references_cost": round(computed.cost, 3)},
            "bowing": {"strokes": bow_audit, "log": bow_log, "anacrusis": anacrusis},
            "explanations": explanations,
            "notes": notes_audit,
            "omr_warnings": score.warnings,
            "elapsed_seconds": round(time.time() - t0, 2),
        }

        suffix = "anotado" if var.get("id") is None else var["id"]
        annotated = out / f"{stem}_{suffix}.pdf"
        notice = f"HERMES · {var['label'] + ' · ' if var.get('label') else ''}proposta automática · {validation['label']}"
        annotate_pdf(pdf_path, str(annotated), score.staves, anns, summary_lines=summary, notice=notice,
                     legend_title=f"Legenda e resumo — {var['label']}" if var.get("label") else None,
                     string_lines=string_lines)
        audit_path = out / f"{stem}_{suffix}_auditoria.json" if var.get("id") else out / f"{stem}_auditoria.json"
        audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=1, default=str), encoding="utf-8")

        # MusicXML com a solução (representação musical interna exportada)
        bow_by_note = {st.notes[0]: st.direction for st in strokes}
        rnotes = []
        for k, n in enumerate(melody):
            st_ = step_by_id[n.id]
            nxt = melody[k + 1] if k + 1 < len(melody) else None
            in_slur = n.slur_id is not None
            start = in_slur and (k == 0 or melody[k - 1].slur_id != n.slur_id)
            end = in_slur and (nxt is None or nxt.slur_id != n.slur_id)
            rnotes.append(RefNote(index=k, midi=n.midi, duration=n.duration, measure=n.measure, finger=st_.cand.finger,
                                  string=st_.cand.string, bow=bow_by_note.get(n.id), slur_start=start and not end,
                                  slur_end=end and not start))
        xml_path = out / (f"{stem}_{suffix}_solucao.musicxml" if var.get("id") else f"{stem}_solucao.musicxml")
        try:
            write_canonical_musicxml(rnotes, {"key": score.key_fifths}, xml_path, title=stem)
        except Exception as exc:  # o MusicXML é secundário ao PDF
            audit["musicxml_error"] = str(exc)
            xml_path = Path("")

        results.append({"id": var.get("id"), "label": var.get("label"), "profile": vprof,
                        "description": PROFILES[vprof].description, "annotated_pdf": str(annotated),
                        "audit_json": str(audit_path), "musicxml": str(xml_path), "summary": summary,
                        "validation": validation, "agreement": agreement, "audit": audit})

    first = results[0]
    return RunResult(original_pdf=str(original_copy), annotated_pdf=first["annotated_pdf"], audit_json=first["audit_json"],
                     musicxml=first["musicxml"], summary=first["summary"], identified=identified.ref.id if identified else None,
                     agreement_with_reference=first["agreement"], n_notes=len(melody),
                     n_review=sum(1 for n in melody if n.needs_review()), audit=first["audit"],
                     validation=first["validation"], variants=results)


MIN_STRING_RUN = 4


def _string_lines(anns, melody, score) -> list[dict]:
    """Passagens que ficam na mesma corda: uma linha por pauta, do 1.º ao último som nessa corda.

    As notas dentro de uma linha deixam de repetir o número romano (a linha já indica a corda)."""
    order = {n.id: i for i, n in enumerate(melody)}
    runs, cur = [], []
    for a in anns:
        if a.string is None:
            continue
        if cur and (a.string != cur[-1].string or order[a.note.id] != order[cur[-1].note.id] + 1):
            runs.append(cur)
            cur = []
        cur.append(a)
    if cur:
        runs.append(cur)
    lines = []
    for run in runs:
        if len(run) < MIN_STRING_RUN:
            continue
        seg = []
        for a in run + [None]:
            if a is not None and (not seg or (a.note.page, a.note.staff) == (seg[-1].note.page, seg[-1].note.staff)):
                seg.append(a)
                continue
            if len(seg) >= 2:
                lines.append({"page": seg[0].note.page, "staff": seg[0].note.staff, "string": seg[0].string,
                              "x0": seg[0].note.x, "x1": seg[-1].note.x, "note_ids": [x.note.id for x in seg],
                              "continues": bool(lines and lines[-1]["note_ids"][-1] in [r.note.id for r in run])})
                for x in seg:
                    x.in_string_line = True
            seg = [a] if a is not None else []
    return lines


def _selection_filter(melody, score, selection):
    """selection: rectângulos [{"pagina": 1, "x0":…, "y0":…, "x1":…, "y1":…}] e/ou NOTAS isoladas
    [{"pagina": 1, "x":…, "y":…}] (o aluno toca na nota: escolhe-se a cabeça de nota mais próxima), em fracções
    (0–1) da página. A música inteira é sempre analisada; isto só decide o que se anota."""
    if not selection:
        return lambda n: True
    scale = {st.index: st.scale for st in score.staves}

    def frac(n):
        w, h = score.page_sizes[n.page]
        sc = scale.get(n.staff, 1.0)
        return (n.x / sc) / w, (n.y / sc) / h

    rects, picked = [], set()
    for r in selection:
        try:
            pg = int(r["pagina"]) - 1
            if "x" in r and "y" in r:                       # nota isolada → a cabeça mais próxima (≤ 4 % da página)
                px, py = float(r["x"]), float(r["y"])
                best = None
                for n in melody:
                    if n.page != pg:
                        continue
                    fx, fy = frac(n)
                    w, h = score.page_sizes[n.page]
                    d = ((fx - px) * w) ** 2 + ((fy - py) * h) ** 2      # distância em pontos PDF
                    if best is None or d < best[0]:
                        best = (d, n.id, fx, fy)
                if best and abs(best[2] - px) < 0.04 and abs(best[3] - py) < 0.04:
                    picked.add(best[1])
                continue
            x0, x1 = sorted((float(r["x0"]), float(r["x1"])))
            y0, y1 = sorted((float(r["y0"]), float(r["y1"])))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("trecho inválido") from exc
        rects.append((pg, x0, y0, x1, y1))

    def inside(n) -> bool:
        if n.id in picked:
            return True
        fx, fy = frac(n)
        return any(pg == n.page and x0 <= fx <= x1 and y0 <= fy <= y1 for pg, x0, y0, x1, y1 in rects)
    return inside


VALIDATION_LABELS = {
    "NAO_VALIDADO": "DEDILHADO NÃO VALIDADO",
    "PARCIALMENTE_CORROBORADO": "DEDILHADO PARCIALMENTE CORROBORADO POR REFERÊNCIA (não validado por professor)",
}


def build_validation(melody, final, sols, priors, agreement, identified, printed, ref_checks, chord_skipped,
                     comp_vs_final, scope_ids=None) -> dict:
    """Separa IDENTIFICAÇÃO DA OBRA de VALIDAÇÃO DO DEDILHADO.

    O motor nunca declara um dedilhado "validado": isso cabe ao professor. No
    máximo diz que a proposta coincide com a referência nas notas em que a
    referência tem informação — e quantas são.
    """
    steps = [s for s in final.steps if scope_ids is None or s.note_id in scope_ids]
    total = len(steps)
    ref_ids = [s.note_id for s in steps if s.note_id in priors]
    agreeing = 0
    for s in steps:
        pr = priors.get(s.note_id)
        if pr and (pr.finger is None or s.cand.finger == pr.finger) and (pr.string is None or s.cand.string == pr.string):
            agreeing += 1
    status = "PARCIALMENTE_CORROBORADO" if ref_ids and agreeing else "NAO_VALIDADO"
    alt = None
    if len(sols) > 1:
        diff = sum(1 for a, b in zip(final.steps, sols[1].steps)
                   if (a.cand.string, a.cand.finger, a.hand) != (b.cand.string, b.cand.finger, b.hand))
        alt = {"cost_delta": round(sols[1].cost - final.cost, 3), "notes_different": diff}
    review = sum(1 for n in melody if n.needs_review())
    limits = ["Proposta automática: deve ser revista pelo professor antes de ser considerada validada."]
    if not ref_ids:
        limits.append("Sem referência de dedilhado para esta partitura: todas as notas foram calculadas.")
    elif len(ref_ids) < total:
        limits.append(f"A referência só indica dedilhado em {len(ref_ids)} notas; as outras foram calculadas.")
    if review:
        limits.append(f"{review} notas lidas com baixa confiança (marcadas com '?' no PDF).")
    if chord_skipped:
        limits.append("Cordas dobradas/acordes: só a nota superior recebeu dedilhado.")
    if ref_checks:
        limits.append(f"{len(ref_checks)} indicações da referência eram fisicamente impossíveis e foram ignoradas.")
    src = None
    if identified:
        m = identified.ref.meta
        src = {"reference_id": identified.ref.id, "work": f"{m.get('composer', '')} — {m.get('work', '')} {m.get('movement', '')}".strip(),
               "edition": m.get("source", {}).get("edition"), "license": identified.ref.license_class,
               "category": identified.ref.category}
    return {
        "status": status, "label": VALIDATION_LABELS[status],
        "teacher_validated": False,
        "identification": {"identified": bool(identified),
                           "alignment_score": round(identified.score, 3) if identified else None,
                           "aligned_notes": identified.coverage if identified else 0,
                           "note": "Identificar a obra NÃO valida o dedilhado."},
        "source": src, "printed_fingerings_in_user_pdf": len(printed),
        "total_notes": total, "referenced_notes": len(ref_ids), "agreeing_notes": agreeing,
        "reference_coverage": round(len(ref_ids) / total, 3) if total else 0.0,
        "computed_without_reference_matches_final": round(comp_vs_final, 3),
        "alternative": alt, "notes_needing_review": review, "limitations": limits,
    }


def _bow_with_canonical(bow_notes: list[BowNote], al: Alignment, spq: float) -> tuple[list[BowNote], int]:
    """Na zona identificada, a sequência de golpes segue a grelha canónica (inclui notas que o OMR perdeu)."""
    if not al.pairs:
        return bow_notes, 0
    i0, i1 = al.pairs[0][0], al.pairs[-1][0]
    j0, j1 = al.pairs[0][1], al.pairs[-1][1]
    jmap = {j: i for i, j in al.pairs}
    ref = al.ref
    mid: list[BowNote] = []
    phantoms = 0
    last_i = i0 - 1
    for j in range(j0, j1 + 1):
        rn = ref.notes[j]
        prev_m = ref.notes[j - 1].measure if j > 0 else -1
        if j in jmap:
            # notas lidas pelo OMR mas sem par na referência mantêm-se, pela ordem
            mid.extend(bow_notes[last_i + 1:jmap[j]])
            last_i = jmap[j]
            b = bow_notes[jmap[j]]
            b.measure_start = rn.measure != prev_m
            mid.append(b)
        else:
            phantoms += 1
            mid.append(BowNote(id=-(j + 1), seconds=rn.duration * spq, onset_beats=0.0,
                               measure_start=rn.measure != prev_m, slur_id=None))
    return bow_notes[:i0] + mid + bow_notes[i1 + 1:], phantoms


def _in_slur(ref_notes: list[RefNote], j: int) -> bool:
    depth = False
    for k in range(j + 1):
        if ref_notes[k].slur_start:
            depth = True
        if k < j and ref_notes[k].slur_end:
            depth = False
    return depth


def _renumber_ref_slurs(melody: list[Note], al: Alignment) -> None:
    sid = None
    group = 20_000
    jmap = dict(al.pairs)
    for i, n in enumerate(melody):
        j = jmap.get(i)
        if j is None:
            continue
        rn = al.ref.notes[j]
        if rn.slur_start:
            group += 1
            sid = group
        n.slur_id = sid if sid is not None and _in_slur(al.ref.notes, j) else None
        if rn.slur_end:
            sid = None
