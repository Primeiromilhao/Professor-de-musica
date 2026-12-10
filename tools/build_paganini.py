"""Separa os 24 Caprichos de Paganini (edição Carl Fischer, Nova Iorque, 1912, «Revised Edition», domínio público)
em 24 PDFs, um por capricho, recortados do cabeçalho até ao início do seguinte.

Fonte: https://archive.org/details/24capricestogeth00paga (digitalização University of Western Ontario, ~350 dpi).
A edição REORDENA os caprichos por ordem de estudo: cada cabeçalho diz «Nº <ordem da edição> (Nº <original>)».
O mapa abaixo foi lido nas margens das páginas e conferido pela tonalidade/carácter de cada capricho (10/12/2026).

Uso: python tools/build_paganini.py <fischer.pdf>   → repertorio/paganini/Capricho_NN.pdf + 08_DADOS/paganini_caprichos.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent

# ordem da edição → (capricho original, página do PDF onde começa, topo do capricho nessa página em fracção da altura;
# None = topo da página). As 5 fronteiras a meio da página foram marcadas à vista sobre uma grelha (a detecção de
# pautas falha nesta digitalização): incluem a nota do editor que antecede o capricho.
FISCHER = {1: (16, 2, None), 2: (5, 3, 0.635), 3: (11, 5, 0.48), 4: (10, 8, None), 5: (15, 10, None),
           6: (21, 12, None), 7: (22, 14, None), 8: (7, 15, None), 9: (14, 17, 0.42), 10: (13, 18, None),
           11: (12, 19, None), 12: (9, 22, None), 13: (8, 24, None), 14: (1, 26, None), 15: (23, 28, None),
           16: (6, 30, None), 17: (19, 31, None), 18: (18, 32, 0.343), 19: (2, 34, None), 20: (3, 36, None),
           21: (20, 38, None), 22: (4, 39, None), 23: (17, 42, 0.692), 24: (24, 44, None)}
END_PAGE_24 = 46
# notas do editor (impressas antes de cada capricho), traduzidas; texto original conferido na digitalização
NOTAS = {16: {"pagina": 2, "texto": "Excepto nas notas marcadas (f), este capricho toca-se mezza voce do princípio ao fim. "
              "Usa-se só o meio do arco, apenas o necessário para pôr as cordas a vibrar. Por causa do andamento rápido é "
              "muito difícil fazer as notas acentuadas com a precisão necessária; a acentuação nunca pode atrapalhar o "
              "andamento. As várias arcadas fazem-se com a maior rapidez, mas também com clareza absoluta.",
              "original": "With exception of the notes specially marked (f) this Caprice is to be played mezza voce "
              "throughout. Only so much of the middle of the bow is to be used as is necessary to set the strings into "
              "vibration. [...] Not only must the various bowings be executed with the greatest rapidity but with "
              "absolute distinctness as well."}}            # o n.º 25 (Moto perpetuo, p. 47) não é um dos 24


def main(src: str) -> None:
    doc = pymupdf.open(src)
    tops = {k: (y or 0.0) for k, (_, p, y) in FISCHER.items()}
    out_dir = ROOT / "repertorio" / "paganini"
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = []
    for k, (orig, p0, _) in FISCHER.items():
        if k < 24:
            nk = FISCHER[k + 1]
            p1, y1 = (nk[1], tops[k + 1]) if tops[k + 1] > 0.05 else (nk[1] - 1, 1.0)
        else:
            p1, y1 = END_PAGE_24, 1.0
        new = pymupdf.open()
        for pno in range(p0, p1 + 1):
            new.insert_pdf(doc, from_page=pno - 1, to_page=pno - 1)
            pg = new[-1]
            r = pg.rect
            a = tops[k] if pno == p0 else 0.0
            b = y1 if pno == p1 else 1.0
            pg.set_cropbox(pymupdf.Rect(0, r.height * a, r.width, r.height * b))
        name = f"Capricho_{orig:02d}.pdf"
        new.save(out_dir / name, garbage=4, deflate=True)
        meta.append({"capricho": orig, "ordemFischer": k, "pdf": f"repertorio/paganini/{name}",
                     "paginasVolume": [p0, p1], "paginas": p1 - p0 + 1,
                     **({"notaEditor": NOTAS[orig]} if orig in NOTAS else {})})
    data = {"fonte": {"edicao": "Paganini — 24 Caprices (Revised Edition), Carl Fischer, New York, 1912",
                      "url": "https://archive.org/details/24capricestogeth00paga",
                      "digitalizacao": "University of Western Ontario (Internet Archive)",
                      "licenca": "Domínio público (publicado nos EUA em 1912)",
                      "ordem": "A edição reordena os caprichos por ordem de estudo; «ordemFischer» é essa ordem."},
            "caprichos": sorted(meta, key=lambda m: m["capricho"])}
    (ROOT / "08_DADOS" / "paganini_caprichos.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
