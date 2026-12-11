#!/usr/bin/env python3
"""Troca a leitura automática de uma peça por uma transcrição HERMES conferida na partitura.

A transcrição é um texto simples (08_DADOS/transcricoes/<nome>.txt), uma linha por compasso:
    p<página> <compasso>: G4 Bb4 D5:2 G3+D4+Bb4 r:4
semicolcheia por omissão, ":N" = N semicolcheias, acorde com "+", "r" = pausa.
Mantém as caixas dos compassos (p<N>.json) e guarda a leitura antiga em omr.p<N>.json.

Uso: python tools/aplicar_transcricao.py <transcricao.txt> <pasta em 08_DADOS/livros_lidos> --fonte "texto"
     [--fifths -2 --modo minor --tempo 3/4]
"""
import argparse
import json
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
TIPOS = {1: "16th", 2: "eighth", 3: "eighth", 4: "quarter", 6: "quarter", 7: "half", 8: "half", 12: "half", 16: "whole"}
PONTO = {3, 6, 12}


def nota_xml(tok, dur, acorde=False):
    tipo = TIPOS.get(dur, "16th")
    extra = "<dot/>" if dur in PONTO else ""
    ch = "<chord/>" if acorde else ""
    if tok == "r":
        return f"<note><rest/><duration>{dur}</duration><voice>1</voice><type>{tipo}</type>{extra}</note>"
    m = re.fullmatch(r"([A-G])(#|b)?(\d)", tok)
    if not m:
        raise ValueError(f"nota inválida: {tok}")
    alt = {"#": "<alter>1</alter>", "b": "<alter>-1</alter>"}.get(m.group(2) or "", "")
    return (f"<note>{ch}<pitch><step>{m.group(1)}</step>{alt}<octave>{m.group(3)}</octave></pitch>"
            f"<duration>{dur}</duration><voice>1</voice><type>{tipo}</type>{extra}</note>")


def compasso_xml(num, notas, primeiro, fifths, modo, beats, beat_type):
    out = [f'<measure number="{num}">']
    if primeiro:
        out.append(f"<attributes><divisions>4</divisions><key><fifths>{fifths}</fifths><mode>{modo}</mode></key>"
                   f"<time><beats>{beats}</beats><beat-type>{beat_type}</beat-type></time>"
                   "<clef><sign>G</sign><line>2</line></clef></attributes>")
    total = 0
    for item in notas.split():
        tok, _, d = item.partition(":")
        dur = int(d or 1)
        for i, t in enumerate(tok.split("+")):
            out.append(nota_xml(t, dur, acorde=i > 0))
        total += dur
    esperado = beats * 16 // beat_type
    if total != esperado:
        raise ValueError(f"c. {num}: {total} semicolcheias, esperado {esperado}")
    out.append("</measure>")
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("transcricao")
    ap.add_argument("pasta")
    ap.add_argument("--fonte", required=True)
    ap.add_argument("--fifths", type=int, default=0)
    ap.add_argument("--modo", default="major")
    ap.add_argument("--tempo", default="4/4")
    a = ap.parse_args()
    beats, beat_type = map(int, a.tempo.split("/"))
    pags = {}
    for linha in Path(a.transcricao).read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        m = re.fullmatch(r"p(\d+) (\d+): (.+)", linha)
        if not m:
            raise ValueError(f"linha inválida: {linha}")
        pags.setdefault(int(m.group(1)), []).append((int(m.group(2)), m.group(3)))
    pasta = ROOT / "08_DADOS" / "livros_lidos" / a.pasta
    for p, comps in sorted(pags.items()):
        f = pasta / f"p{p}.json"
        d = json.loads(f.read_text(encoding="utf-8"))
        n_caixas = len(d.get("compassos") or [])
        if n_caixas != len(comps):
            raise SystemExit(f"p{p}: {len(comps)} compassos transcritos, {n_caixas} caixas")
        backup = pasta / f"omr.p{p}.json"
        if not backup.exists():
            backup.write_text(json.dumps({"xml": d["xml"]}, ensure_ascii=False), encoding="utf-8")
        medidas = "".join(compasso_xml(n, notas, i == 0, a.fifths, a.modo, beats, beat_type)
                          for i, (n, notas) in enumerate(comps))
        d["xml"] = ('<score-partwise version="4.0"><part-list><score-part id="P1"><part-name>Violino</part-name>'
                    f'</score-part></part-list><part id="P1">{medidas}</part></score-partwise>')
        d["fonte"] = a.fonte
        d["acerto"] = 1.0
        f.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        print(f"p{p}: {len(comps)} compassos exactos")


if __name__ == "__main__":
    sys.exit(main())
