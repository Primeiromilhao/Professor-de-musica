"""Zonas dos exercícios numerados dentro das páginas dos métodos (para mostrar SÓ o exercício pedido).

Para cada página: detecta os pentagramas (motor OMR) e procura, nos espaços maiores entre sistemas (ou acima do
primeiro), um cabeçalho numerado centrado («4.», «No. 6»), lido por OCR só nesse recorte. Cada exercício vai do
seu cabeçalho até ao cabeçalho seguinte. Saída: JSON {pdf: [{n, page, y0, y1, pageEnd?}]} com y em fracção da
altura da página. Números não encontrados ficam de fora (o visualizador mostra a página inteira: sem inventar).

Uso: python tools/build_exercise_zones.py methods/Sevcik_Op1_Book2.pdf [...] > zonas.json
"""
from __future__ import annotations

import csv
import io
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from violin_annotator.omr import binarize, detect_staves, render_page  # noqa: E402

NUM = re.compile(r"^(?:N[o0º°]\.?)?(\d{1,3})[.,]?$")


def _ocr_tokens(crop: np.ndarray) -> list[dict]:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "c.png"
        cv2.imwrite(str(p), crop)
        out = subprocess.run(["tesseract", str(p), "-", "--psm", "6", "tsv"], capture_output=True, text=True,
                             timeout=60).stdout
    rows = csv.DictReader(io.StringIO(out), delimiter="\t", quoting=csv.QUOTE_NONE)
    return [r for r in rows if (r.get("text") or "").strip()]


def _centered_number(gray: np.ndarray, y0: int, y1: int, sp: float):
    """Mancha de tinta centrada (número do exercício) num espaço sem pauta → (y fracção, número)."""
    H, W = gray.shape
    band = (gray[y0:y1] < 128).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(band, 8)
    comps = [stats[i] for i in range(1, n) if 1.3 * sp <= stats[i][3] <= 3.5 * sp
             and abs((stats[i][0] + stats[i][2] / 2) / W - 0.5) < 0.06]
    if not comps:
        return None
    top = min(c[1] for c in comps)
    row = [c for c in comps if abs(c[1] - top) < sp]                  # mesma linha (ex.: «1» «0» «.»)
    xs = [c[0] for c in row] + [c[0] + c[2] for c in row]
    pad = int(sp)
    xa, xb = max(0, min(xs) - 4 * pad), min(W, max(xs) + 4 * pad)
    ya, yb = max(0, y0 + top - pad), min(H, y0 + top + max(c[3] for c in row) + 2 * pad)
    crop = cv2.resize(gray[ya:yb, xa:xb], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "n.png"
        cv2.imwrite(str(p), cv2.copyMakeBorder(crop, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255))
        txt = subprocess.run(["tesseract", str(p), "-", "--psm", "7", "-c", "tessedit_char_whitelist=0123456789.No"],
                             capture_output=True, text=True, timeout=60).stdout.strip()
    m = NUM.match(txt.replace(" ", ""))
    return ((ya - sp) / H, int(m.group(1))) if m else None


def page_headers(page: pymupdf.Page, pno: int) -> list[tuple[float, int]]:
    gray, zoom = render_page(page, 200)
    bw = binarize(gray)
    staves, _ = detect_staves(bw, pno, zoom, 0)
    if not staves:
        return []
    H, W = gray.shape
    sp = float(np.median([s.spacing for s in staves]))
    gaps = [b.top - a.lines_y[-1] for a, b in zip(staves, staves[1:])]
    normal = float(np.median(gaps)) if gaps else 0.0
    cands = [(0.0, staves[0].top)] + [(a.lines_y[-1], b.top) for a, b, g in zip(staves, staves[1:], gaps)
                                      if g > max(1.5 * normal, 8 * sp)]
    found = []
    for top, bottom in cands:
        y0, y1 = int(top + 2.5 * sp) if top else 0, int(bottom - 2.5 * sp)
        if y1 - y0 < 2 * sp:
            continue
        hit = _centered_number(gray, y0, y1, sp)
        if hit:
            found.append(hit)
    return sorted(found)


def _ocr_tokens_page(gray: np.ndarray) -> list[dict]:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "p.png"
        cv2.imwrite(str(p), gray)
        out = subprocess.run(["tesseract", str(p), "-", "--psm", "11", "tsv"], capture_output=True, text=True,
                             timeout=120).stdout
    return [r for r in csv.DictReader(io.StringIO(out), delimiter="\t", quoting=csv.QUOTE_NONE)
            if (r.get("text") or "").strip()]


def zones(pdf: str) -> list[dict]:
    doc = pymupdf.open(pdf)
    heads = [(i + 1, y, n) for i, pg in enumerate(doc) for y, n in page_headers(pg, i + 1)]
    # maior subsequência crescente dos números lidos (leituras erradas ficam de fora)
    best = [1] * len(heads)
    prev = [-1] * len(heads)
    for i in range(len(heads)):
        for j in range(i):
            if heads[j][2] < heads[i][2] and best[j] + 1 > best[i]:
                best[i], prev[i] = best[j] + 1, j
    seq, i = [], (max(range(len(heads)), key=best.__getitem__) if heads else -1)
    while i >= 0:
        seq.append(heads[i])
        i = prev[i]
    seq.reverse()
    out = []
    for k, (p, y, n) in enumerate(seq):
        nxt = seq[k + 1] if k + 1 < len(seq) else None
        if nxt is None or nxt[2] != n + 1:
            continue                                            # fim desconhecido: sem recorte (página inteira)
        z = {"n": n, "page": p, "y0": round(max(0.0, y), 3)}
        if nxt[0] == p:
            z["y1"] = round(nxt[1], 3)
        else:
            z["y1"] = 1.0
            end = nxt[0] if nxt[1] > 0.12 else nxt[0] - 1      # termina na página anterior ao próximo cabeçalho
            if end > p:
                z["pageEnd"] = end
                z["y1"] = round(nxt[1], 3) if end == nxt[0] else 1.0
        out.append(z)
    return out


if __name__ == "__main__":
    json.dump({p: zones(p) for p in sys.argv[1:]}, sys.stdout, ensure_ascii=False, indent=1)
