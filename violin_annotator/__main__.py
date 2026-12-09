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
    ap.add_argument("--propostas", default=None,
                    help="ex.: confortavel,escola — gera um PDF por proposta (como no site)")
    ap.add_argument("--epoca", default="auto", choices=["auto", "barroco", "classico", "romantico"])
    ap.add_argument("--corda", default="todas", choices=["todas", "mudancas"],
                    help="todas: dedo + corda em numeração romana em cada nota (com linhas de corda)")
    a = ap.parse_args(argv)
    pages = [int(p) - 1 for p in a.pages.split(",")] if a.pages else None
    kw = {}
    if a.library:
        kw["library_path"] = Path(a.library)
    if a.propostas:
        from .service import _variant_plan
        kw["variants"] = _variant_plan([x.strip() for x in a.propostas.split(",")], a.epoca)
        kw["string_mode"] = a.corda
    res = run(a.pdf, a.out, profile=a.profile, beam=a.beam, pages=pages, key_fifths=a.key, tempo_bpm=a.tempo, **kw)
    for v in res.variants if a.propostas else []:
        print(f"Proposta «{v['label']}»: {v['annotated_pdf']}")
    print("\n".join(res.summary[:8]))
    print(f"\nPDF anotado:  {res.annotated_pdf}\nOriginal:     {res.original_pdf}\nAuditoria:    {res.audit_json}\nMusicXML:     {res.musicxml}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
