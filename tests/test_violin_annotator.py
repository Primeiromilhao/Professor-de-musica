"""Testes do ciclo PDF -> PDF anotado.

Executar:  python -m pytest tests -q
"""
from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path

import numpy as np
import pymupdf
import pytest

from violin_annotator.bowing import BOW_LEN, BowNote, optimize_bowing, tempo_from_text
from violin_annotator.explain import COMPONENT_PT, explain_note
from violin_annotator.fingering import NoteEvent, RefPrior, optimize
from violin_annotator.omr import binarize, extract_score, render_page
from violin_annotator.pipeline import run
from violin_annotator.references import (Alignment, RefNote, Reference, build_priors, identify, load_library,
                                         parse_transcription, smith_waterman)
from violin_annotator.violin import candidates, is_playable, position_label

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"
SCALE = FIX / "g_major_scale.pdf"
SHIFT = FIX / "shifting_passage.pdf"
WOHL_OTHER = FIX / "wohlfahrt_no1_other_edition.pdf"
WOHL_SCAN = ROOT / "methods" / "Wohlfahrt_Op45_Book1.pdf"
WOHL_REF = ROOT / "reference_library" / "wohlfahrt_op45_no1_schirmer1905" / "transcription.txt"

G_SCALE = ["G3", "A3", "B3", "C4", "D4", "E4", "F#4", "G4", "A4", "B4", "C5", "D5", "E5", "F#5", "G5",
           "G5", "F#5", "E5", "D5", "C5", "B4", "A4", "G4", "F#4", "E4", "D4", "C4", "B3", "A3", "G3"]


# ---------------------------------------------------------------- leitura do PDF / OMR

@pytest.fixture(scope="module")
def scale_score():
    return extract_score(str(SCALE))


def test_pdf_reading_staff_and_key(scale_score):
    assert len(scale_score.staves) == 1
    assert scale_score.key_fifths == 1          # Sol maior: 1 sustenido
    assert scale_score.key_confidence >= 0.9


def test_omr_pitches_exact(scale_score):
    assert [n.name for n in scale_score.notes] == G_SCALE


def test_omr_measures_and_durations(scale_score):
    assert [n.measure for n in scale_score.notes][:8] == [0, 0, 0, 0, 1, 1, 1, 1]
    assert scale_score.notes[14].duration == 2.0     # mínima
    assert scale_score.notes[0].duration == 1.0      # semínima


def test_omr_slurs_beams_accidentals():
    s = extract_score(str(SHIFT))
    names = [n.name for n in s.notes]
    assert s.key_fifths == 3
    assert names[:8] == ["A4", "B4", "C#5", "D5", "E5", "F#5", "G#5", "A5"]
    assert "F#6" in names
    assert s.notes[0].duration == 0.5                # colcheias com viga
    assert s.notes[0].slur_start and s.notes[3].slur_end
    assert s.notes[0].slur_id == s.notes[3].slur_id
    assert s.notes[4].slur_id != s.notes[3].slur_id


def test_omr_does_not_trust_blindly_confidence_present():
    s = extract_score(str(WOHL_OTHER))
    assert len(s.notes) == 217
    assert all(0.0 <= n.confidence <= 1.0 for n in s.notes)
    assert sum(n.needs_review() for n in s.notes) <= 5


def test_omr_real_scan_reads_printed_fingerings():
    s = extract_score(str(WOHL_SCAN), pages=[2])
    printed = [n for n in s.notes if n.printed_finger is not None]
    assert len(printed) >= 8
    # todos os "4" impressos no Nº1 estão sobre Mi5 ou Lá4 (verificado na digitalização)
    fours = [n.name for n in printed if n.printed_finger == 4 and not n.needs_review()]
    assert fours and set(fours) <= {"E5", "A4"}


# ---------------------------------------------------------------- identificação / referências

def test_reference_library_loads_with_license():
    lib = load_library()
    ids = {r.id for r in lib}
    assert "wohlfahrt_op45_no1_schirmer1905" in ids
    for r in lib:
        assert r.license_class in {"PUBLIC_DOMAIN", "ACADEMIC_DATASET", "PRIVATE_USER", "METADATA_ONLY"}
    ref = next(r for r in lib if r.id == "wohlfahrt_op45_no1_schirmer1905")
    assert len(ref.notes) == 217 and max(n.measure for n in ref.notes) == 27
    assert sum(1 for n in ref.notes if n.finger is not None) == 21


def test_smith_waterman_is_transposition_invariant_and_local():
    ref = [60, 62, 64, 65, 67, 69, 71, 72, 71, 69, 67]
    query = [50, 51] + [m + 5 for m in ref[2:9]] + [40]
    _, pairs = smith_waterman(query, ref)
    assert pairs[0] == (2, 2) and pairs[-1] == (8, 8)


def test_identification_of_other_edition_by_melody_only():
    s = extract_score(str(WOHL_OTHER))
    lib = load_library()
    als = identify([n.midi for n in s.notes], "", lib)      # sem texto: só a melodia
    assert als and als[0].ref.id == "wohlfahrt_op45_no1_schirmer1905"
    assert als[0].coverage >= 200 and als[0].score > 0.9


def test_identification_of_an_excerpt():
    _, ref_notes = parse_transcription(WOHL_REF.read_text())
    excerpt = [n.midi for n in ref_notes[100:140]]
    als = identify(excerpt, "", load_library())
    assert als and als[0].pairs[0][1] == 100


def test_unknown_piece_is_not_identified(scale_score):
    assert identify([n.midi for n in scale_score.notes], "", load_library()) == []


def _fake_ref(rid, category, fingers, derived_from=None):
    notes = [RefNote(index=i, midi=m, duration=0.5, measure=0, finger=f) for i, (m, f) in enumerate(fingers)]
    return Reference(meta={"id": rid, "work_id": "w", "category": category, "license_class": "PUBLIC_DOMAIN",
                           "derived_from": derived_from}, notes=notes, path=Path("."))


def test_copies_count_as_one_lineage():
    seq = [76, 74, 72]
    a = _fake_ref("a", "PEDAGOGICA", [(76, 0), (74, 3), (72, 2)])
    a_copy1 = _fake_ref("a1", "PEDAGOGICA", [(76, 0), (74, 3), (72, 2)], derived_from="a")
    a_copy2 = _fake_ref("a2", "PEDAGOGICA", [(76, 0), (74, 3), (72, 2)], derived_from="a1")
    b = _fake_ref("b", "PERFORMATIVA", [(76, 4), (74, 3), (72, 2)])
    lib = [a, a_copy1, a_copy2, b]
    als = [Alignment(ref=r, score=1.0, pairs=[(0, 0), (1, 1), (2, 2)], exact_pitch_ratio=1.0) for r in lib]
    priors, rep = build_priors(als, [10, 11, 12], seq, "cantabile", lib)
    assert rep.independent_lineages == 2
    # 3 edições da mesma linhagem (peso pedagógico 0.6) não vencem 1 edição performativa (1.0) no perfil cantabile
    assert priors[10].finger == 4
    assert any(c["note_id"] == 10 for c in rep.conflicts)
    priors_p, _ = build_priors(als, [10, 11, 12], seq, "pedagogico", lib)
    assert priors_p[10].finger == 0


def test_reference_is_hypothesis_not_order():
    # referência impossível (dedo 0 num Ré5) é rejeitada pelo pipeline; aqui: o motor pode desviar-se
    ev = [NoteEvent(i, m, 0.3) for i, m in enumerate([69, 71, 73, 74, 76])]
    pri = {4: RefPrior(finger=4, strength=1.0)}
    sol = optimize(ev, "pedagogico", priors=pri)[0]
    assert sol.steps[4].cand.finger == 4               # referência viável e barata: seguida
    assert not is_playable(74, 1, finger=0)            # Ré5 nunca é corda solta


# ---------------------------------------------------------------- violino / dedilhado

def test_candidates_cover_all_strings():
    cs = candidates(76)   # Mi5
    assert {c.string for c in cs} == {0, 1, 2, 3}
    assert any(c.string == 3 and c.finger == 0 for c in cs)
    assert candidates(54) == []                         # abaixo do Sol3


def test_scale_first_position_fingering():
    seq = [55, 57, 59, 60, 62, 64, 66, 67]
    sol = optimize([NoteEvent(i, m, 0.6) for i, m in enumerate(seq)], "pedagogico")[0]
    got = [(s.cand.string, s.cand.finger) for s in sol.steps]
    assert got == [(0, 0), (0, 1), (0, 2), (0, 3), (1, 0), (1, 1), (1, 2), (1, 3)]
    assert sol.shifts() == 0


def test_low_first_finger_is_not_a_shift():
    # Sol5 Fá5 Mi5 Fá5 Sol5 na corda Mi: 1.º dedo baixo, sem mudança de posição
    seq = [79, 77, 76, 77, 79]
    sol = optimize([NoteEvent(i, m, 0.3) for i, m in enumerate(seq)], "pedagogico")[0]
    assert sol.shifts() == 0
    assert [s.cand.finger for s in sol.steps] == [2, 1, 0, 1, 2]


def test_high_passage_requires_shift_and_reports_position():
    seq = [76, 78, 80, 81, 83, 85, 86, 88, 90]
    sol = optimize([NoteEvent(i, m, 0.4) for i, m in enumerate(seq)], "tecnico")[0]
    assert sol.shifts() >= 1
    top = sol.steps[-1]
    assert top.cand.string == 3 and top.hand >= 7
    assert position_label(5) == "3ª" and position_label(1) == "½"


def test_sequence_not_isolated_choice_same_note_differs_by_context():
    # Mi5 a seguir a Ré5 (corda Lá) -> 4.º dedo; Mi5 a seguir a Fá5/Sol5 (corda Mi) -> corda solta
    a = optimize([NoteEvent(i, m, 0.3) for i, m in enumerate([72, 74, 76, 74, 72])], "pedagogico")[0]
    b = optimize([NoteEvent(i, m, 0.3) for i, m in enumerate([79, 77, 76, 77, 79])], "pedagogico")[0]
    assert a.steps[2].cand.finger == 4 and b.steps[2].cand.finger == 0


def test_profiles_change_solution():
    seq = [69, 71, 73, 74, 76, 78, 80, 81]
    ev = [NoteEvent(i, m, 0.8) for i, m in enumerate(seq)]
    ped = optimize(ev, "pedagogico")[0]
    can = optimize(ev, "cantabile")[0]
    assert sum(s.cand.finger == 0 for s in ped.steps) > sum(s.cand.finger == 0 for s in can.steps)


def test_beam_width_configurable_and_multiple_solutions():
    ev = [NoteEvent(i, m, 0.3) for i, m in enumerate([67, 69, 71, 72, 74, 76, 78, 79])]
    sols = optimize(ev, "tecnico", beam=5, n_solutions=3)
    assert len(sols) == 3 and sols[0].cost <= sols[1].cost <= sols[2].cost


def test_explanations_only_use_computed_costs():
    seq = [72, 74, 76, 74, 72]
    ev = [NoteEvent(i, m, 0.3) for i, m in enumerate(seq)]
    sol = optimize(ev, "pedagogico")[0]
    e = explain_note(ev, sol, 2, "pedagogico")
    assert e["alternative"] is not None and e["total_cost_delta"] >= 0
    for k in e["component_delta"]:
        assert k in COMPONENT_PT
    assert "cruzamentos de corda" in e["text"]   # o motivo real: evita 2 cruzamentos


# ---------------------------------------------------------------- arco

def _bn(n, secs=0.3, slur=None, mstart=False):
    return BowNote(id=n, seconds=secs, onset_beats=0, measure_start=mstart, slur_id=slur)


def test_bow_alternates_and_starts_down():
    strokes, _, _ = optimize_bowing([_bn(i, mstart=(i % 4 == 0)) for i in range(8)])
    assert [s.direction for s in strokes] == ["down", "up"] * 4


def test_anacrusis_starts_up():
    strokes, _, _ = optimize_bowing([_bn(i) for i in range(3)], anacrusis=True)
    assert strokes[0].direction == "up"


def test_urtext_long_slur_is_split_when_physically_impossible():
    notes = [_bn(i, secs=0.8, slur=1) for i in range(8)]   # 6.4 s num só arco: impossível
    strokes, _, log = optimize_bowing(notes)
    assert len(strokes) >= 2 and all(s.split_from_slur for s in strokes)
    assert log


def test_bow_space_is_conserved_randomized():
    rnd = random.Random(7)
    for _ in range(20):
        notes, sid = [], 0
        for i in range(40):
            if rnd.random() < 0.3:
                sid += 1
            notes.append(_bn(i, secs=rnd.choice([0.15, 0.3, 0.6, 1.2, 2.0]),
                             slur=sid if rnd.random() < 0.5 else None, mstart=(i % 4 == 0)))
        strokes, _, _ = optimize_bowing(notes)
        for s in strokes:
            assert 0.0 <= min(s.x_start, s.x_end) and max(s.x_start, s.x_end) <= BOW_LEN + 1e-9
            assert abs(abs(s.x_end - s.x_start) - s.length) < 1e-6
        for a, b in zip(strokes, strokes[1:]):
            if not b.retake:
                assert abs(a.x_end - b.x_start) < 1e-6      # o arco não "salta"


def test_tempo_words():
    assert tempo_from_text("No 1. Allegro moderato")[0] == 112
    assert tempo_from_text("sem indicação")[1] == "por omissão"


# ---------------------------------------------------------------- ciclo completo PDF -> PDF

@pytest.fixture(scope="module")
def wohl_run(tmp_path_factory):
    out = tmp_path_factory.mktemp("wohl")
    return run(str(WOHL_OTHER), str(out), profile="pedagogico"), out


def test_full_cycle_identifies_and_uses_reference(wohl_run):
    res, _ = wohl_run
    assert res.identified == "wohlfahrt_op45_no1_schirmer1905"
    assert res.agreement_with_reference == 1.0
    audit = json.loads(Path(res.audit_json).read_text())
    assert audit["references"]["consensus"]["notes_with_reference"] == 21
    # 1.º compasso: Mi5 com 4.º dedo na corda Lá (como na edição Schirmer)
    e5 = next(n for n in audit["notes"] if n["measure"] == 1 and n["pitch"] == "E5")
    assert e5["chosen"]["finger"] == 4 and e5["chosen"]["string"] == "Lá"
    assert all(not n["chosen"]["shift"] for n in audit["notes"])   # Nº1 é todo na 1.ª posição


def test_full_cycle_output_pdf_preserves_original(wohl_run):
    res, out = wohl_run
    src_hash = hashlib.sha256(WOHL_OTHER.read_bytes()).hexdigest()
    assert hashlib.sha256(Path(res.original_pdf).read_bytes()).hexdigest() == src_hash
    orig = pymupdf.open(str(WOHL_OTHER))
    ann = pymupdf.open(res.annotated_pdf)
    assert len(ann) == len(orig) + 1                    # + página de legenda/resumo
    assert ann[0].rect == orig[0].rect
    g0, _ = render_page(orig[0], dpi=100)
    g1, _ = render_page(ann[0], dpi=100)
    ink0 = binarize(g0) > 0
    still = (g1 < 160)[ink0].mean()
    assert still > 0.995                                # nada do original foi apagado/deslocado
    assert (binarize(g1) > 0).sum() > ink0.sum()        # e há anotações novas
    text = ann[0].get_text()
    assert "4" in text and "II" in text


def test_full_cycle_scan_real_wohlfahrt(tmp_path):
    res = run(str(WOHL_SCAN), str(tmp_path), pages=[2])
    assert res.identified == "wohlfahrt_op45_no1_schirmer1905"
    assert Path(res.annotated_pdf).exists() and Path(res.musicxml).exists()
    doc = pymupdf.open(res.annotated_pdf)
    assert len(doc) == len(pymupdf.open(str(WOHL_SCAN))) + 1


def test_full_cycle_without_reference_computes(tmp_path):
    res = run(str(SHIFT), str(tmp_path), profile="tecnico")
    assert res.identified is None
    audit = json.loads(Path(res.audit_json).read_text())
    assert any(n["chosen"]["shift"] for n in audit["notes"])
    f6 = next(n for n in audit["notes"] if n["pitch"] == "F#6")
    assert f6["chosen"]["string"] == "Mi"
    assert audit["bowing"]["strokes"][0]["direction"] == "down"
    assert len(audit["bowing"]["strokes"]) < len(audit["notes"])   # ligaduras respeitadas
