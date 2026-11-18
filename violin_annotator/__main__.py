"""Uso:  python -m violin_annotator PARTITURA.pdf [-o PASTA] [--perfil pedagogico|tecnico|cantabile|concerto]

Entrega: PDF original (cópia intacta) + PDF anotado + auditoria JSON + MusicXML da solução.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .fingering import DEFAULT_BEAM, PROFILES
from .pipeline import run


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="violin_annotator", description="PDF de violino -> PDF anotado com dedilhados, cordas, posições e arcadas.")
    ap.add_argument("pdf")
    ap.add_argument("-o", "--out", default="saida")
    ap.add_argument("--perfil", "--profile", dest="profile", default="pedagogico", choices=sorted(PROFILES))
    ap.add_argument("--beam", type=int, default=DEFAULT_BEAM, help="largura do Beam Search (K)")
    ap.add_argument("--paginas", "--pages", dest="pages", default=None, help="ex.: 3 ou 3,4 (1 = primeira)")
    ap.add_argument("--armacao", "--key", dest="key", type=int, default=None, help="armação: sustenidos (+) / bemóis (-)")
    ap.add_argument("--tempo", type=int, default=None, help="semínimas por minuto")
    ap.add_argument("--biblioteca", "--library", dest="library", default=None)
    a = ap.parse_args(argv)
    pages = [int(p) - 1 for p in a.pages.split(",")] if a.pages else None
    kw = {}
    if a.library:
        kw["library_path"] = Path(a.library)
    res = run(a.pdf, a.out, profile=a.profile, beam=a.beam, pages=pages, key_fifths=a.key, tempo_bpm=a.tempo, **kw)
    print("\n".join(res.summary[:8]))
    print(f"\nPDF anotado:  {res.annotated_pdf}\nOriginal:     {res.original_pdf}\nAuditoria:    {res.audit_json}\nMusicXML:     {res.musicxml}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
