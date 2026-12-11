#!/usr/bin/env python3
"""Lê de antemão (Audiveris) as páginas dos PDFs da Escola e publica as notas com o site:
08_DADOS/livros_lidos/<pdf sem .pdf>/p<N>.json = {"xml": MusicXML reduzido, "compassos": [[x0,y0,x1,y1]|null, …]}
(caixas em fracções da página, na ordem dos compassos da 1.ª parte). Com isto o áudio de qualquer trecho
seleccionado funciona no telemóvel sem o HERMES do PC (hermes_trecho_audio.js → lerPublicado).

Uso: python tools/build_livros_lidos.py --audiveris <bin/Audiveris> <pdf> [--paginas 1-5] [--dpi 300]
Idempotente: páginas já lidas são saltadas.
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

import fitz

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "08_DADOS" / "livros_lidos"
# elementos que o leitor de áudio usa; o resto (layout, hastes, feixes…) sai para poupar espaço
KEEP_NOTE = {"pitch", "rest", "duration", "chord", "grace", "tie", "voice", "staff", "notations", "unpitched"}
KEEP_NOT = {"tied", "slur"}


def paginas(spec, n):
    if not spec:
        return list(range(1, n + 1))
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return [p for p in out if 1 <= p <= n]


def caixas(root):
    """Caixa de cada compasso (fracções da página) a partir do layout que o Audiveris escreve."""
    defaults = root.find("defaults")
    pl = defaults.find("page-layout") if defaults is not None else None
    W, H = float(pl.findtext("page-width")), float(pl.findtext("page-height"))
    sd = defaults.find("staff-layout/staff-distance") if defaults is not None else None
    part = root.find("part")
    nstaves = int(part.findtext("measure/attributes/staves") or 1)
    staff_dist = float(sd.text) if sd is not None else 60.0
    alto = 40 * nstaves + staff_dist * (nstaves - 1)
    left_pg = float(pl.findtext("page-margins/left-margin") or 0)
    top_pg = float(pl.findtext("page-margins/top-margin") or 0)
    out, x, y, left = [], 0.0, None, 0.0
    for m in part.findall("measure"):
        pr = m.find("print")
        sl = pr.find("system-layout") if pr is not None else None
        if sl is not None:
            lm = float(sl.findtext("system-margins/left-margin") or 0)
            left = left_pg + lm
            if sl.find("top-system-distance") is not None:
                y = top_pg + float(sl.findtext("top-system-distance"))
            elif sl.find("system-distance") is not None and y is not None:
                y = y + alto + float(sl.findtext("system-distance"))
            x = left
        w = float(m.get("width") or 0)
        if y is None or not w:
            out.append(None)
            continue
        out.append([round(x / W, 4), round((y - 20) / H, 4), round((x + w) / W, 4), round((y + alto + 20) / H, 4)])
        x += w
    return out


def reduzir(root):
    for part in root.findall("part"):
        for m in part.findall("measure"):
            for k in list(m.attrib):
                if k != "number":
                    del m.attrib[k]
            for el in list(m):
                if el.tag in ("print", "direction", "barline", "harmony"):
                    m.remove(el)
                elif el.tag == "note":
                    for c in list(el):
                        if c.tag not in KEEP_NOTE:
                            el.remove(c)
                        elif c.tag == "notations":
                            for d in list(c):
                                if d.tag not in KEEP_NOT:
                                    c.remove(d)
                    for k in list(el.attrib):
                        del el.attrib[k]
    for tag in ("defaults", "credit", "identification", "work", "movement-title"):
        for el in root.findall(tag):
            root.remove(el)
    s = ET.tostring(root, encoding="unicode")
    return re.sub(r">\s+<", "><", s)


def ler_mxl(path):
    with zipfile.ZipFile(path) as z:
        nome = next(n for n in z.namelist() if n.endswith(".xml") and not n.startswith("META-INF"))
        return ET.fromstring(z.read(nome))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--audiveris", required=True)
    ap.add_argument("--paginas")
    ap.add_argument("--dpi", type=int, default=300)
    a = ap.parse_args()
    pdf = Path(a.pdf).resolve()
    destino = OUT / pdf.relative_to(ROOT).with_suffix("")
    destino.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(pdf)
    falta = [p for p in paginas(a.paginas, len(doc)) if not (destino / f"p{p}.json").exists()
             and not (destino / f"p{p}.vazio").exists()]
    if not falta:
        return
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        imgs = []
        for p in falta:
            f = tmp / f"p{p}.png"
            doc[p - 1].get_pixmap(dpi=a.dpi, colorspace=fitz.csGRAY).save(f)
            imgs.append(f)
        subprocess.run([a.audiveris, "-batch", "-export", "-output", str(tmp / "out"), "--", *map(str, imgs)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600 * len(imgs))
        for p in falta:
            mx = list((tmp / "out").rglob(f"p{p}.mxl")) + list((tmp / "out").rglob(f"p{p}.mvt1.mxl"))
            if not mx:
                (destino / f"p{p}.vazio").write_text("", encoding="utf-8")
                print(f"{pdf.name} p{p}: sem música", flush=True)
                continue
            root = ler_mxl(mx[0])
            cx = caixas(root)
            try:  # o layout do Audiveris desvia as caixas (≈11 %): encostá-las às pautas e barras reais do PDF
                from acertar_caixas import acertar
                novo, _ = acertar(doc, p, cx)
                cx = novo or cx
            except Exception:
                pass
            (destino / f"p{p}.json").write_text(json.dumps({"xml": reduzir(root), "compassos": cx}, ensure_ascii=False),
                                                 encoding="utf-8")
            print(f"{pdf.name} p{p}: {sum(1 for c in cx if c)} compassos", flush=True)


if __name__ == "__main__":
    sys.exit(main())
