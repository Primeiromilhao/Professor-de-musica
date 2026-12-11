#!/usr/bin/env python3
"""Acerta as caixas dos compassos (p<N>.json) às pautas reais do PDF.

As caixas que saem do layout do Audiveris ficam esticadas/deslocadas em algumas partituras
(Capricho 16: a última pauta da p. 1 ficava fora da caixa). Esta ferramenta detecta no PDF
as pautas (5 linhas) e as barras de compasso e:
  * põe y0/y1 de cada sistema na pauta detectada (meia altura de pauta de margem, como o original);
  * ajusta x com uma recta x' = s·x + c por página, escolhida para que o fim de cada sistema caia
    no fim da pauta e as divisões entre compassos caiam em barras detectadas.
Só altera a página se o número de pautas detectadas for igual ao número de sistemas das caixas e
se as barras confirmarem o ajuste; caso contrário deixa como está e diz porquê.

Uso: python tools/acertar_caixas.py <pdf> [--aplicar]
     (os p<N>.json estão em 08_DADOS/livros_lidos/<pdf sem .pdf>/)
"""
import argparse
import json
import sys
from pathlib import Path

import pymupdf as fitz
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "08_DADOS" / "livros_lidos"
DPI = 300


def imagem(doc, p):
    pm = doc[p - 1].get_pixmap(dpi=DPI, colorspace=fitz.csGRAY)
    return np.frombuffer(pm.samples, dtype=np.uint8).reshape(pm.height, pm.width) < 160


def pautas(B):
    """[(topo, base, direita)] em fracções, uma por pauta de 5 linhas."""
    H, W = B.shape
    achados = []  # (topo, base) em px, de faixas verticais estreitas (a digitalização pode estar inclinada)
    for f in np.arange(0.15, 0.86, 0.05):
        prof = B[:, int(f * W):int((f + 0.04) * W)].mean(axis=1)
        g = []
        for y in np.where(prof > 0.5)[0]:
            if g and y - g[-1][-1] <= 2:
                g[-1].append(y)
            else:
                g.append([y])
        ys = [sum(v) / len(v) for v in g]
        i = 0
        while i + 4 < len(ys):
            sp = np.diff(ys[i:i + 5])
            if sp.max() - sp.min() < 0.25 * sp.mean() and 6 < sp.mean() < 40:
                achados.append((ys[i], ys[i + 4], f + 0.02))
                i += 5
            else:
                i += 1
    achados.sort()
    grupos = []
    for t, b, x in achados:
        if grupos and t - grupos[-1][-1][0] < (b - t):
            grupos[-1].append((t, b, x))
        else:
            grupos.append([(t, b, x)])
    out = []
    for g in grupos:
        if len(g) < 3:
            continue
        sp = float(np.median([(q[1] - q[0]) / 4 for q in g]))
        # cada detecção dá 5 linhas; linhas suplementares e barras de ligação fazem conjuntos deslocados de uma
        # linha. As 5 linhas da pauta são as que aparecem em mais faixas.
        ys = sorted(q[0] + k * (q[1] - q[0]) / 4 for q in g for k in range(5))
        cl = []
        for y in ys:
            if cl and y - cl[-1][-1] < 0.4 * sp:
                cl[-1].append(y)
            else:
                cl.append([y])
        if len(cl) < 5:
            continue
        melhor = max(range(len(cl) - 4), key=lambda i: sum(len(c) for c in cl[i:i + 5]))
        L = cl[melhor:melhor + 5]
        top, bot = float(np.median(L[0])), float(np.median(L[4]))
        dark = []
        for y in np.linspace(top, bot, 5):
            linha = B[int(y) - 2:int(y) + 3].any(axis=0).astype(float)
            d = np.where(np.convolve(linha, np.ones(9) / 9, "same") > 0.8)[0]
            if len(d):
                dark.append(d.max())
        # topo/base com a inclinação da digitalização (extremos das linhas de cima e de baixo)
        out.append((min(L[0]) / H, max(L[4]) / H, float(np.median(dark)) / W if dark else None, top / H, bot / H))
    return out


def barras(B, top, bot):
    H, W = B.shape
    h = bot - top
    a, b = int((top + 0.2 * h) * H), int((bot - 0.2 * h) * H)
    col = B[a:b].mean(axis=0)
    return np.where(col > 0.85)[0] / W


def acertar(doc, p, cx):
    B = imagem(doc, p)
    ps = pautas(B)
    sist = {}
    for i, c in enumerate(cx):
        if c:
            sist.setdefault(round(c[1], 3), []).append(i)
    grupos = [sist[k] for k in sorted(sist)]
    if len(grupos) != len(ps):
        return None, f"{len(ps)} pautas detectadas vs {len(grupos)} sistemas"
    # x: fim do sistema -> fim da pauta; s escolhido pelas barras
    dirs = [(max(cx[i][2] for i in g), ps[k][2]) for k, g in enumerate(grupos) if ps[k][2]]
    if not dirs:
        return None, "sem fim de pauta"
    bars = [barras(B, q[3], q[4]) for q in ps]
    melhor = None
    for s in np.arange(0.90, 1.20, 0.0005):
        c = float(np.median([r - s * x for x, r in dirs]))
        ok = tot = 0
        for k, g in enumerate(grupos):
            for i in g[1:]:
                xn = s * cx[i][0] + c
                tot += 1
                if len(bars[k]) and np.min(np.abs(bars[k] - xn)) < 0.006:
                    ok += 1
        if melhor is None or ok > melhor[0]:
            melhor = (ok, tot, s, c)
    ok, tot, s, c = melhor
    if not 1.08 <= s <= 1.16:  # o desvio típico do layout do Audiveris é ≈1,11; fora disto não confio
        return None, f"escala fora do habitual (s={s:.3f}, barras {ok}/{tot})"
    if tot < 3 or ok < 0.9 * tot:
        return None, f"barras não confirmam ({ok}/{tot})"
    novo = list(cx)
    for k, g in enumerate(grupos):
        top, bot = ps[k][0], ps[k][1]
        pad = (bot - top) / 2
        for i in g:
            x0, _, x1, _ = cx[i]
            novo[i] = [round(s * x0 + c, 4), round(top - pad, 4), round(s * x1 + c, 4), round(bot + pad, 4)]
    return novo, f"s={s:.4f} c={c:+.4f} barras {ok}/{tot}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--aplicar", action="store_true")
    a = ap.parse_args()
    pdf = Path(a.pdf).resolve()
    pasta = OUT / pdf.relative_to(ROOT).with_suffix("")
    doc = fitz.open(pdf)
    for f in sorted(pasta.glob("p*.json")):
        if not f.stem[1:].isdigit():
            continue
        p = int(f.stem[1:])
        d = json.loads(f.read_text(encoding="utf-8"))
        novo, msg = acertar(doc, p, d.get("compassos") or [])
        print(f"{pdf.name} p{p}: {msg}")
        if novo and a.aplicar:
            d["compassos"] = novo
            f.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
