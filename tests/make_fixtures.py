"""Gera os PDFs de teste com LilyPond (necessário apenas para regenerar os fixtures).

    python tests/make_fixtures.py

* g_major_scale / shifting_passage: escritos à mão (.ly).
* wohlfahrt_no1_other_edition: o Nº1 do Wohlfahrt (domínio público) gravado a
  partir da transcrição canónica, SEM dedilhados e com outra paginação —
  simula o utilizador a entregar uma edição diferente da referência.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from violin_annotator.references import parse_transcription  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures"
LY_STEPS = {0: "c", 2: "d", 4: "e", 5: "f", 7: "g", 9: "a", 11: "b"}
LY_DUR = {0.25: "16", 0.5: "8", 1.0: "4", 1.5: "4.", 2.0: "2", 3.0: "2.", 4.0: "1"}


def midi_to_ly(m: int) -> str:
    pc, octave = m % 12, m // 12 - 1
    if pc in LY_STEPS:
        name = LY_STEPS[pc]
    else:
        name = LY_STEPS[pc - 1] + "is"
    marks = octave - 3
    return name + ("'" * marks if marks > 0 else "," * (-marks))


def transcription_to_ly(path: Path, title: str, composer: str, staff_size: int = 22) -> str:
    _, notes = parse_transcription(path.read_text(encoding="utf-8"))
    body, cur = [], 0
    for n in notes:
        if n.measure != cur:
            body.append("|")
            cur = n.measure
        body.append(midi_to_ly(n.midi) + LY_DUR[n.duration])
    body.append("r4 \\bar \"|.\"")
    return f"""\\version "2.24.0"
#(set-global-staff-size {staff_size})
\\header {{ title = "{title}" composer = "{composer}" tagline = ##f }}
\\paper {{ #(set-paper-size "a4") }}
{{ \\clef treble \\key c \\major \\time 4/4 \\tempo "Allegro moderato" {' '.join(body)} }}
"""


def main() -> None:
    src = ROOT / "reference_library/wohlfahrt_op45_no1_schirmer1905/transcription.txt"
    (FIX / "wohlfahrt_no1_other_edition.ly").write_text(
        transcription_to_ly(src, "Etude No. 1", "F. Wohlfahrt, Op. 45"), encoding="utf-8")
    for ly in sorted(FIX.glob("*.ly")):
        subprocess.run(["lilypond", "-s", "-o", str(ly.with_suffix("")), str(ly)], check=True)
        print("ok", ly.with_suffix(".pdf").name)


if __name__ == "__main__":
    main()
