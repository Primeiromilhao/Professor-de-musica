"""OMR mínimo para partituras impressas de violino (clave de sol, uma voz).

Objectivo da V1: partituras impressas de boa qualidade (digitalizações a
~300 dpi ou PDFs vectoriais gerados por software de notação). Manuscritos
estão fora do caminho principal.

O OMR nunca é tratado como verdade: cada nota recebe uma confiança e as
notas duvidosas são marcadas para revisão.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import pymupdf

from .model import (
    Barline, BBox, ExtractedScore, Note, Slur, Staff, diatonic_to_pitch,
)

RENDER_DPI = 300
E4_DIATONIC = 4 * 7 + 2  # E4: linha inferior da clave de sol

SHARP_ORDER = ["F", "C", "G", "D", "A", "E", "B"]
FLAT_ORDER = ["B", "E", "A", "D", "G", "C", "F"]


def key_alters(fifths: int) -> dict[str, int]:
    if fifths > 0:
        return {s: 1 for s in SHARP_ORDER[:fifths]}
    if fifths < 0:
        return {s: -1 for s in FLAT_ORDER[:-fifths]}
    return {}


# ---------------------------------------------------------------------------
# Renderização
# ---------------------------------------------------------------------------

def render_page(page: pymupdf.Page, dpi: int = RENDER_DPI) -> tuple[np.ndarray, float]:
    zoom = dpi / 72.0
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY, alpha=False)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    return img.copy(), zoom


def binarize(gray: np.ndarray) -> np.ndarray:
    """Devolve imagem binária com tinta = 1."""
    _, bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    return (bw > 0).astype(np.uint8)


# ---------------------------------------------------------------------------
# Pentagramas
# ---------------------------------------------------------------------------

def _runs(mask_1d: np.ndarray) -> list[tuple[int, int]]:
    """Sequências contíguas de True: lista de (início, fim exclusivo)."""
    m = np.concatenate([[0], mask_1d.astype(np.int8), [0]])
    d = np.diff(m)
    starts = np.where(d == 1)[0]
    ends = np.where(d == -1)[0]
    return list(zip(starts.tolist(), ends.tolist()))


def detect_staves(bw: np.ndarray, page_no: int, scale: float, first_index: int) -> tuple[list[Staff], np.ndarray]:
    h, w = bw.shape
    k = max(30, w // 25)
    lines_mask = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (k, 1)))
    proj = lines_mask.sum(axis=1)
    thresh = max(proj.max() * 0.35, w * 0.08) if proj.max() > 0 else 1
    rows = _runs(proj > thresh)
    centers = [((a + b - 1) / 2.0, b - a) for a, b in rows]

    staves: list[Staff] = []
    i = 0
    while i + 4 < len(centers):
        ys = [c[0] for c in centers[i:i + 5]]
        gaps = np.diff(ys)
        g = float(np.median(gaps))
        if g > 4 and np.all(np.abs(gaps - g) < 0.25 * g):
            band = lines_mask[int(ys[0]) - 1:int(ys[4]) + 2]
            cols = np.where(band.sum(axis=0) >= 3)[0]
            if len(cols) == 0:
                i += 1
                continue
            x0, x1 = float(cols.min()), float(cols.max())
            staves.append(Staff(page=page_no, index=first_index + len(staves), lines_y=[float(y) for y in ys],
                                x0=x0, x1=x1, spacing=g, scale=scale))
            i += 5
        else:
            i += 1
    return staves, lines_mask


def group_systems(bw: np.ndarray, staves: list[Staff]) -> list[list[Staff]]:
    """Agrupa pentagramas em sistemas: dois pentagramas seguidos pertencem ao mesmo sistema
    quando uma linha vertical os une no início (linha de sistema / chaveta do piano)."""
    if not staves:
        return []
    systems = [[staves[0]]]
    h, w = bw.shape
    for a, b in zip(staves, staves[1:]):
        sp = a.spacing
        y0, y1 = int(a.bottom) + 2, int(b.top) - 1
        joined = False
        if y1 > y0 and b.top - a.bottom < 12 * sp:
            x0 = int(max(0, min(a.x0, b.x0) - 2.0 * sp))
            x1 = int(min(w, max(a.x0, b.x0) + 0.6 * sp))
            band = bw[y0:y1, x0:x1]
            if band.size and (band.mean(axis=0) > 0.9).any():
                joined = True
        if joined:
            systems[-1].append(b)
        else:
            systems.append([b])
    return systems


def remove_staff_lines(bw: np.ndarray, staves: list[Staff], line_thickness: int) -> np.ndarray:
    """Remove as linhas do pentagrama preservando símbolos que as cruzam.

    Um pixel de linha só é apagado se a sequência vertical de tinta que o
    contém for pouco mais espessa do que a própria linha.
    """
    out = bw.copy()
    h, w = bw.shape
    maxrun = int(round(line_thickness * 1.8)) + 1
    for st in staves:
        x0, x1 = max(0, int(st.x0) - 2), min(w, int(st.x1) + 3)
        for ly in st.lines_y:
            yc = int(round(ly))
            ya, yb = max(0, yc - maxrun - 2), min(h, yc + maxrun + 3)
            band = bw[ya:yb, x0:x1].astype(bool)
            for cx in range(band.shape[1]):
                col = band[:, cx]
                if not col.any():
                    continue
                for a, b in _runs(col):
                    if b - a <= maxrun and a <= yc - ya + line_thickness and b >= yc - ya - line_thickness:
                        # só apaga se a sequência não toca a borda da janela
                        if a > 0 and b < len(col):
                            out[ya + a:ya + b, x0 + cx] = 0
    return out


# ---------------------------------------------------------------------------
# Cabeças de nota
# ---------------------------------------------------------------------------

@dataclass
class Head:
    x: float
    y: float
    w: float
    h: float
    filled: bool
    fill_ratio: float
    staff: Staff
    stem_dir: int = 0
    stem_tip: float = 0.0
    stem_x: float = 0.0
    beams: int = 0
    dotted: bool = False
    score: float = 1.0


def _holes(img: np.ndarray, max_area: float, sp: float | None = None) -> np.ndarray:
    """Máscara das pequenas regiões brancas totalmente fechadas (ex.: interior de mínimas).

    Com ``sp``, só conta a forma de interior de cabeça (compacta, ≤ ~1,2 × 1,0 espaços):
    rectângulos fechados por hastes, vigas e linhas da pauta não são cabeças ocas."""
    inv = (1 - img).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
    small = np.zeros(n, dtype=bool)
    for i in range(1, n):
        x, y, w, h, a = stats[i]
        if a <= max_area and x > 0 and y > 0 and x + w < img.shape[1] and y + h < img.shape[0]:
            if sp is not None and (w > 1.2 * sp or h > 1.0 * sp or a < 0.35 * w * h):
                continue
            small[i] = True
    return small[lab].astype(np.uint8)


def detect_heads(bw: np.ndarray, nostaff: np.ndarray, staves: list[Staff]) -> list[Head]:
    heads: list[Head] = []
    if not staves:
        return heads
    # pentagramas de tamanhos diferentes (ex.: exercícios em corpo menor) são tratados à parte
    groups: list[list[Staff]] = []
    for st in sorted(staves, key=lambda s: s.spacing):
        if groups and abs(groups[-1][0].spacing - st.spacing) < 0.12 * st.spacing:
            groups[-1].append(st)
        else:
            groups.append([st])
    for grp in groups:
        heads.extend(_detect_heads_group(bw, nostaff, grp, staves))
    return heads


def _detect_heads_group(bw: np.ndarray, nostaff: np.ndarray, group: list[Staff], all_staves: list[Staff]) -> list[Head]:
    heads: list[Head] = []
    sp = float(np.median([s.spacing for s in group]))
    # interior das cabeças ocas: na imagem original (cabeça num espaço) e sem linhas de pauta
    # (cabeça EM CIMA de uma linha, cujo interior a linha dividia em duas metades)
    holes = _holes(bw, max_area=0.6 * sp * sp, sp=sp) | _holes(nostaff, max_area=0.6 * sp * sp, sp=sp)
    filled_img = nostaff | holes
    kw = max(3, int(round(sp * 0.75)))
    kh = max(3, int(round(sp * 0.62)))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kw, kh))
    opened = cv2.morphologyEx(filled_img, cv2.MORPH_OPEN, kernel)
    opened_plain = None   # abertura SEM preencher buracos (só para a alternativa abaixo)

    def plain_heads(x, y, w, h):
        """Alternativa: um "buraco" falso (linhas + hastes + viga) colou cabeças vizinhas.
        Nessa zona, procurar só cabeças cheias, sem preencher buracos."""
        nonlocal opened_plain
        if opened_plain is None:
            opened_plain = cv2.morphologyEx(nostaff, cv2.MORPH_OPEN, kernel)
        sub = opened_plain[y:y + h, x:x + w]
        m, lab2, st2, _ = cv2.connectedComponentsWithStats(sub, connectivity=8)
        for j in range(1, m):
            x2, y2, w2, h2, a2 = st2[j]
            if 0.8 * sp <= w2 <= 1.7 * sp and 0.6 * sp <= h2 <= 1.4 * sp:
                stf = _nearest_staff(all_staves, y + y2 + h2 / 2)
                if stf is not None and stf in group:
                    heads.append(Head(x=x + x2 + w2 / 2, y=y + y2 + h2 / 2, w=float(w2), h=float(h2), filled=True,
                                      fill_ratio=float(nostaff[y + y2:y + y2 + h2, x + x2:x + x2 + w2].mean()), staff=stf))

    n, lab, stats, cents = cv2.connectedComponentsWithStats(opened, connectivity=8)
    for i in range(1, n):
        x, y, w, h, a = stats[i]
        if w < 0.8 * sp or h < 0.6 * sp:
            continue
        staff = _nearest_staff(all_staves, y + h / 2)
        if staff is None or staff not in group:
            continue
        hf = holes[y:y + h, x:x + w].mean()
        if w > 2.0 * sp:
            if hf >= 0.03 and h <= 2.2 * sp:
                plain_heads(x, y, w, h)
            continue
        extent = a / float(w * h)
        if 0.06 <= hf < 0.24 and not (hf >= 0.15 and h >= 0.9 * sp and w <= 1.5 * sp):
            plain_heads(x, y, w, h)
            continue  # buraco parcial: espaço fechado entre vigas/hastes/linhas
        if 0.06 <= hf < 0.24:
            hf = 0.24  # mínima atravessada por linha suplementar
        if hf >= 0.24 and (extent > 0.86 or w > 2.0 * sp or h > 1.5 * sp):
            continue  # região rectangular fechada (barras/linhas), não é cabeça oca
        # Cabeças empilhadas (acordes) — dividir verticalmente.
        k = max(1, int(round(h / (1.05 * sp))))
        if h > 1.5 * sp:
            k = max(2, k)
        for j in range(k):
            yy0 = y + j * h / k
            yy1 = y + (j + 1) * h / k
            hsub = holes[int(yy0):int(yy1) + 1, x:x + w]
            hole_frac = float(hsub.mean()) if hsub.size else 0.0
            sub = nostaff[int(yy0):int(yy1) + 1, x:x + w]
            fr = float(sub.mean()) if sub.size else 0.0
            heads.append(Head(x=x + w / 2, y=(yy0 + yy1) / 2, w=float(w), h=float(yy1 - yy0),
                              filled=hole_frac < 0.06, fill_ratio=fr, staff=staff))
    return heads


def _isolated(nostaff: np.ndarray, hd: "Head") -> bool:
    """Uma semibreve não tem haste nem viga: à sua volta (0,6 espaços) quase não há tinta."""
    sp = hd.staff.spacing
    H, W = nostaff.shape
    x0, x1 = int(max(0, hd.x - hd.w / 2 - 0.6 * sp)), int(min(W, hd.x + hd.w / 2 + 0.6 * sp))
    y0, y1 = int(max(0, hd.y - hd.h / 2 - 0.6 * sp)), int(min(H, hd.y + hd.h / 2 + 0.6 * sp))
    ring = nostaff[y0:y1, x0:x1].astype(np.float32).copy()
    hx0, hy0 = int(hd.x - hd.w / 2 - x0), int(hd.y - hd.h / 2 - y0)
    ring[max(0, hy0):hy0 + int(hd.h) + 1, max(0, hx0):hx0 + int(hd.w) + 1] = 0
    return float(ring.mean()) < 0.06


def _nearest_staff(staves: list[Staff], y: float) -> Staff | None:
    best, bd = None, 1e9
    for s in staves:
        if s.top - 6 * s.spacing <= y <= s.bottom + 6 * s.spacing:
            d = 0 if s.top <= y <= s.bottom else min(abs(y - s.top), abs(y - s.bottom))
            if d < bd:
                best, bd = s, d
    return best


def attach_stems(nostaff: np.ndarray, heads: list[Head]) -> None:
    H, W = nostaff.shape
    for hd in heads:
        sp = hd.staff.spacing
        best = (0, 0, 0.0, 0.0)  # (len, dir, tip, x)
        for side, direction in ((+1, +1), (-1, -1)):
            # haste para cima fica à direita, haste para baixo à esquerda
            xc = hd.x + side * (hd.w / 2 - 1)
            for dx in range(-3, 4):
                xi = int(round(xc + dx))
                if not 0 <= xi < W:
                    continue
                col = nostaff[:, xi]
                yi = int(hd.y)
                step = -direction
                length = 0
                y = yi
                gaps = 0
                while 0 <= y < H and length < 6 * sp:
                    if col[y]:
                        gaps = 0
                    else:
                        gaps += 1
                        if gaps > 2:
                            break
                    y += step
                    length += 1
                if length > best[0]:
                    best = (length, direction, float(y - step * (gaps + 1)), float(xi))
        if best[0] >= 2.3 * sp:
            hd.stem_dir, hd.stem_tip, hd.stem_x = best[1], best[2], best[3]
            if best[0] >= 2.5 * sp:
                hd.score = min(hd.score, 1.0)
        else:
            hd.stem_dir = 0
            hd.score *= 0.8 if not hd.filled else 0.55


def count_beams(nostaff: np.ndarray, hd: Head) -> int:
    if hd.stem_dir == 0:
        return 0
    sp = hd.staff.spacing
    H, W = nostaff.shape
    best = 0
    sx = int(round(hd.stem_x))
    for side in (-1, +1):
        xi = int(round(hd.stem_x + side * 0.6 * sp))
        if not 0 <= xi < W:
            continue
        if hd.stem_dir > 0:
            y0, y1 = int(hd.stem_tip - 0.6 * sp), int(hd.stem_tip + 2.2 * sp)
        else:
            y0, y1 = int(hd.stem_tip - 2.2 * sp), int(hd.stem_tip + 0.6 * sp)
        y0, y1 = max(0, y0), min(H, y1)
        seg = nostaff[y0:y1, xi].astype(bool)
        hy0, hy1 = hd.y - 0.8 * sp - y0, hd.y + 0.8 * sp - y0
        cnt = 0
        for a, b in _runs(seg):
            ln = b - a
            if a < hy1 and b > hy0:
                continue
            # a viga tem de estar ligada à haste (tinta contínua na horizontal)
            ym = y0 + (a + b) // 2
            xa, xb = sorted((sx, xi))
            rows = nostaff[max(0, ym - 2):ym + 3, xa:xb + 1]
            if rows.size == 0 or not rows.any(axis=0).all():
                continue
            if 0.25 * sp <= ln <= 0.85 * sp:
                cnt += 1
            elif 0.85 * sp < ln <= 1.8 * sp:
                cnt += int(round(ln / (0.75 * sp)))
        best = max(best, cnt)
    return min(best, 3)


def detect_dot(nostaff: np.ndarray, hd: Head) -> bool:
    sp = hd.staff.spacing
    H, W = nostaff.shape
    x0 = int(hd.x + hd.w / 2 + 0.15 * sp)
    x1 = int(hd.x + hd.w / 2 + 1.3 * sp)
    y0 = int(hd.y - 0.75 * sp)
    y1 = int(hd.y + 0.6 * sp)
    if x1 >= W or y0 < 0 or y1 >= H:
        return False
    roi = nostaff[y0:y1, x0:x1].astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(roi, connectivity=8)
    for i in range(1, n):
        x, y, w, h, a = stats[i]
        if 0.2 * sp <= w <= 0.6 * sp and 0.2 * sp <= h <= 0.6 * sp and a >= 0.5 * w * h \
                and x > 0 and x + w < roi.shape[1] and y > 0 and y + h < roi.shape[0]:
            return True
    return False


# ---------------------------------------------------------------------------
# Acidentes / armação de clave
# ---------------------------------------------------------------------------

def classify_accidental(comp: np.ndarray, sp: float) -> tuple[str, float]:
    """comp: recorte binário de um componente. Devolve (tipo, confiança)."""
    h, w = comp.shape
    if h < 1.5 * sp or h > 3.6 * sp or w < 0.35 * sp or w > 1.4 * sp:
        return "none", 0.0

    inv = (1 - comp).astype(np.uint8)
    nl, lab_h, st_h, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
    hole_ok = False
    for i in range(1, nl):
        x, y, ww, hh, a = st_h[i]
        if x > 0 and y > 0 and x + ww < w and y + hh < h and 0.02 * sp * sp <= a <= 0.6 * sp * sp:
            hole_ok = True
    if not hole_ok:
        return "none", 0.0

    def nruns(row):
        return len([r for r in _runs(row.astype(bool)) if r[1] - r[0] >= 1])

    top = comp[: max(1, int(h * 0.18))]
    bot = comp[int(h * 0.82):]
    top_runs = max(nruns(r) for r in top)
    bot_runs = max(nruns(r) for r in bot)
    if top_runs >= 2 and bot_runs >= 2:
        return "sharp", 0.85
    # natural: haste esquerda no topo, haste direita em baixo
    top_x = np.mean(np.where(top.any(axis=0))[0]) / w
    bot_x = np.mean(np.where(bot.any(axis=0))[0]) / w
    lower = comp[int(h * 0.55):]
    fill = lower.mean()
    if top_x < 0.4 and bot_x > 0.6:
        return "natural", 0.75
    if top_x < 0.45 and w < 1.0 * sp and fill > 0.2:
        return "flat", 0.75
    if top_runs >= 2 or bot_runs >= 2:
        return "sharp", 0.5
    return "none", 0.0


def detect_key_signature(nostaff: np.ndarray, staff: Staff, first_head_x: float) -> tuple[int, float]:
    sp = staff.spacing
    y0 = int(staff.top - 2.5 * sp)
    y1 = int(staff.bottom + 1.5 * sp)
    x0 = int(staff.x0)
    x1 = int(min(first_head_x - 0.8 * sp, staff.x0 + 14 * sp))
    if x1 <= x0:
        return 0, 0.3
    roi = nostaff[max(0, y0):y1, x0:x1].astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(roi, connectivity=8)
    comps = []
    for i in range(1, n):
        x, y, w, h, a = stats[i]
        comps.append((x, y, w, h, i))
    if not comps:
        return 0, 0.3
    # O maior componente à esquerda é a clave.
    clef = max(comps, key=lambda c: c[3])
    if clef[3] < 4 * sp:
        return 0, 0.3
    clef_right = clef[0] + clef[2]
    sharps = flats = 0
    for x, y, w, h, i in sorted(comps):
        if x <= clef_right + 0.1 * sp:
            continue
        if x > clef_right + 8 * sp:
            break
        crop = (lab[y:y + h, x:x + w] == i).astype(np.uint8)
        kind, conf = classify_accidental(crop, sp)
        if kind == "sharp":
            sharps += 1
        elif kind == "flat":
            flats += 1
        elif h > 1.5 * sp and w > 1.2 * sp:
            break  # fórmula de compasso: fim da armação
    if sharps and flats:
        return (sharps if sharps > flats else -flats), 0.4
    return (sharps if sharps else -flats), 0.85


def find_local_accidental(nostaff: np.ndarray, hd: Head) -> tuple[int | None, float]:
    sp = hd.staff.spacing
    H, W = nostaff.shape
    x1 = int(hd.x - hd.w / 2 - 0.05 * sp)
    x0 = int(x1 - 1.8 * sp)
    y0 = int(hd.y - 2.2 * sp)
    y1 = int(hd.y + 1.6 * sp)
    if x0 < 0 or y0 < 0 or y1 >= H:
        return None, 0.0
    roi = nostaff[y0:y1, x0:x1].astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(roi, connectivity=8)
    best = (None, 0.0)
    for i in range(1, n):
        x, y, w, h, a = stats[i]
        if x + w < roi.shape[1] - 1.2 * sp:
            continue
        cy = y + h / 2 + y0
        if abs(cy - hd.y) > 1.0 * sp:
            continue
        crop = (lab[y:y + h, x:x + w] == i).astype(np.uint8)
        kind, conf = classify_accidental(crop, sp)
        if kind == "none":
            continue
        alter = {"sharp": 1, "flat": -1, "natural": 0}[kind]
        if conf > best[1]:
            best = (alter, conf)
    return best


# ---------------------------------------------------------------------------
# Barras de compasso e ligaduras
# ---------------------------------------------------------------------------

def detect_barlines(nostaff: np.ndarray, staff: Staff, heads: list[Head]) -> list[float]:
    sp = staff.spacing
    y0, y1 = int(staff.top), int(staff.bottom)
    band = nostaff[y0 + 1:y1, int(staff.x0):int(staff.x1) + 1]
    full = band.mean(axis=0) > 0.92
    xs = []
    for a, b in _runs(full):
        if b - a > 0.8 * sp:
            continue
        x = staff.x0 + (a + b - 1) / 2
        # não pode ser haste de nota
        if any(abs(hd.stem_x - x) < 0.35 * sp or abs(hd.x - x) < 0.9 * sp for hd in heads if hd.staff is staff):
            continue
        # barra não se prolonga muito para além do pentagrama
        above = nostaff[max(0, y0 - int(0.8 * sp)):y0 - 2, int(x)]
        below = nostaff[y1 + 2:y1 + int(0.8 * sp), int(x)]
        if above.mean() > 0.8 or below.mean() > 0.8:
            continue
        if xs and x - xs[-1] < 1.0 * sp:
            continue  # barra dupla / final
        xs.append(x)
    return xs


def _erase_heads_and_stems(img: np.ndarray, heads: list[Head], staff: Staff, y0: int) -> None:
    for hd in heads:
        if hd.staff is not staff:
            continue
        cv2.ellipse(img, (int(round(hd.x)), int(round(hd.y - y0))),
                    (int(hd.w / 2) + 1, int(hd.h / 2) + 1), 0, 0, 360, 0, -1)
        if hd.stem_dir:
            a, b = sorted([hd.y, hd.stem_tip])
            cv2.rectangle(img, (int(hd.stem_x - 2), int(a - y0)), (int(hd.stem_x + 2), int(b - y0)), 0, -1)


def detect_slurs(nostaff: np.ndarray, staff: Staff, heads: list[Head], next_id: int) -> list[Slur]:
    """Ligaduras: arcos finos e curvos. Fragmentos (cortados por cabeças/hastes) são encadeados."""
    sp = staff.spacing
    H, W = nostaff.shape
    y0 = max(0, int(staff.top - 5 * sp))
    y1 = min(H, int(staff.bottom + 5 * sp))
    roi = nostaff[y0:y1].astype(np.uint8).copy()
    _erase_heads_and_stems(roi, heads, staff, y0)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(roi, connectivity=8)
    frags = []
    for i in range(1, n):
        x, y, w, h, a = stats[i]
        if w < 0.5 * sp or h > 3.5 * sp:
            continue
        if x < staff.x0 + 2.5 * sp or x + w > staff.x1 + 2 * sp:
            continue
        mask = lab[y:y + h, x:x + w] == i
        thick = mask.sum(axis=0)
        cols = thick[thick > 0]
        if len(cols) < 0.85 * w:
            continue
        if float(np.median(cols)) > 0.42 * sp:
            continue  # demasiado espesso: viga
        if h > 0.6 * w + 0.5 * sp:
            continue  # demasiado vertical
        pts = [(x + c, y + y0 + float(np.mean(np.where(mask[:, c])[0]))) for c in range(w) if mask[:, c].any()]
        frags.append(pts)
    frags.sort(key=lambda p: p[0][0])
    # encadear fragmentos cujas extremidades se tocam
    chains: list[list[tuple[float, float]]] = []
    used = [False] * len(frags)
    for i, f in enumerate(frags):
        if used[i]:
            continue
        used[i] = True
        chain = list(f)
        extended = True
        while extended:
            extended = False
            ex, ey = chain[-1]
            for j in range(len(frags)):
                if used[j]:
                    continue
                sx, sy = frags[j][0]
                if 0 <= sx - ex <= 1.3 * sp and abs(sy - ey) <= 0.7 * sp:
                    chain.extend(frags[j])
                    used[j] = True
                    extended = True
                    break
        chains.append(chain)
    slurs: list[Slur] = []
    for chain in chains:
        cx = np.array([p[0] for p in chain], dtype=float)
        cy = np.array([p[1] for p in chain], dtype=float)
        width = cx[-1] - cx[0]
        if width < 1.6 * sp or len(cx) < 6:
            continue
        line = np.interp(cx, [cx[0], cx[-1]], [cy[0], cy[-1]])
        dev = cy - line
        mid = dev[len(dev) // 3: 2 * len(dev) // 3]
        if len(mid) == 0:
            continue
        sag = float(np.mean(mid))
        if abs(sag) < 0.15 * sp:
            continue  # recta: viga, linha de crescendo, linha suplementar...
        coef = np.polyfit(cx, cy, 2)
        resid = float(np.sqrt(np.mean((np.polyval(coef, cx) - cy) ** 2)))
        if resid > 0.35 * sp:
            continue
        # os extremos não podem ser mais altos/baixos do que o meio no sentido errado
        above = sag < 0
        conf = 0.75 if width > 2.5 * sp else 0.6
        slurs.append(Slur(id=next_id + len(slurs), page=staff.page, staff=staff.index,
                          bbox=BBox(float(cx[0]), float(cy.min()), float(cx[-1]), float(cy.max())),
                          above=above, confidence=conf))
    return slurs


# ---------------------------------------------------------------------------
# Dedilhados impressos (referência fornecida pela própria edição)
# ---------------------------------------------------------------------------

def _ocr_digits(crops: list[np.ndarray]) -> list[tuple[int | None, float]]:
    if not crops or shutil.which("tesseract") is None:
        return [(None, 0.0)] * len(crops)
    results = []
    with tempfile.TemporaryDirectory() as td:
        for k, c in enumerate(crops):
            pad = 12
            img = np.full((c.shape[0] + 2 * pad, c.shape[1] + 2 * pad), 255, np.uint8)
            img[pad:pad + c.shape[0], pad:pad + c.shape[1]] = np.where(c > 0, 0, 255)
            scale = max(1.0, 48.0 / c.shape[0])
            img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
            p = Path(td) / f"d{k}.png"
            cv2.imwrite(str(p), img)
            try:
                out = subprocess.run(
                    ["tesseract", str(p), "stdout", "--psm", "10", "-c", "tessedit_char_whitelist=01234"],
                    capture_output=True, text=True, timeout=20).stdout.strip()
            except Exception:
                out = ""
            if len(out) == 1 and out in "01234":
                results.append((int(out), 0.7))
            else:
                results.append((None, 0.0))
    return results


def detect_printed_fingerings(nostaff: np.ndarray, staff: Staff, heads: list[Head]) -> list[tuple[float, float, int, float]]:
    """Procura algarismos pequenos (0-4) perto das notas. Devolve (x, y, dedo, conf)."""
    sp = staff.spacing
    H, W = nostaff.shape
    y0 = max(0, int(staff.top - 4.5 * sp))
    y1 = min(H, int(staff.bottom + 4.5 * sp))
    roi = nostaff[y0:y1].astype(np.uint8).copy()
    _erase_heads_and_stems(roi, heads, staff, y0)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(roi, connectivity=8)
    cands, crops = [], []
    smalls = [tuple(stats[i]) for i in range(1, n) if 0.3 * sp <= stats[i][3] <= 1.8 * sp and stats[i][2] <= 2 * sp]

    def in_word(x, y, w, h):
        # letras vizinhas na mesma linha de base => texto, não dedilhado
        for (x2, y2, w2, h2, _a) in smalls:
            if (x2, y2) == (x, y):
                continue
            gap = max(x2 - (x + w), x - (x2 + w2))
            ov = min(y + h, y2 + h2) - max(y, y2)
            if gap < 0.45 * sp and ov > 0.4 * min(h, h2):
                return True
        return False

    for i in range(1, n):
        x, y, w, h, a = stats[i]
        if not (0.7 * sp <= h <= 1.6 * sp and 0.3 * sp <= w <= 1.1 * sp):
            continue
        if in_word(x, y, w, h):
            continue
        if x < staff.x0 + 3 * sp:
            continue
        cx, cy = x + w / 2, y + h / 2 + y0
        # deve estar perto de alguma nota (horizontalmente)
        near = [hd for hd in heads if hd.staff is staff and abs(hd.x - cx) < 1.0 * sp]
        if not near:
            continue
        if any(abs(hd.x - cx) < 1.1 * sp and abs(hd.y - cy) < 1.1 * sp for hd in near):
            continue  # restos da própria cabeça / linhas suplementares
        # algarismos de dedilhado ficam fora da zona dos acidentes (à esquerda das notas)
        if any(0 < hd.x - cx < 2.2 * sp and abs(hd.y - cy) < 1.2 * sp for hd in heads if hd.staff is staff):
            continue
        fill = a / float(w * h)
        if fill > 0.75:
            continue
        crop = (lab[y:y + h, x:x + w] == i).astype(np.uint8)
        cands.append((cx, cy))
        crops.append(crop)
    out = []
    for (cx, cy), (d, conf) in zip(cands, _ocr_digits(crops)):
        if d is not None:
            out.append((cx, cy, d, conf))
    return out


# ---------------------------------------------------------------------------
# Leitura completa
# ---------------------------------------------------------------------------

def _pitch_from_y(staff: Staff, y: float) -> tuple[int, float]:
    """Índice diatónico e resíduo (0 = exactamente numa linha/espaço)."""
    half = staff.spacing / 2.0
    pos = (staff.bottom - y) / half
    r = int(round(pos))
    return E4_DIATONIC + r, abs(pos - r)


def extract_score(pdf_path: str, pages: list[int] | None = None, key_override: int | None = None,
                  read_fingerings: bool = True) -> ExtractedScore:
    doc = pymupdf.open(pdf_path)
    staves_all: list[Staff] = []
    notes: list[Note] = []
    barlines: list[Barline] = []
    slurs: list[Slur] = []
    texts: list[str] = []
    warnings: list[str] = []
    page_sizes = []
    key_votes: list[tuple[int, float]] = []
    per_staff: list[tuple[Staff, list[Head], list[float], list[tuple]]] = []
    page_list = pages if pages is not None else list(range(len(doc)))

    for pno in range(len(doc)):
        page_sizes.append((doc[pno].rect.width, doc[pno].rect.height))
    for pno in page_list:
        page = doc[pno]
        texts.append(page.get_text())
        gray, scale = render_page(page)
        bw = binarize(gray)
        bw = _mask_text_layer(page, bw, scale)
        staves, lines_mask = detect_staves(bw, pno, scale, len(staves_all))
        # digitalizações com linhas onduladas (curvatura do papel): engrossar 2 px na vertical junta os segmentos;
        # só se usa quando encontra mais pentagramas (os centros das linhas não mudam)
        alt = detect_staves(cv2.dilate(bw, cv2.getStructuringElement(cv2.MORPH_RECT, (1, 5))), pno, scale, len(staves_all))
        if len(alt[0]) > len(staves):
            staves, lines_mask = alt
        if not staves:
            warnings.append(f"página {pno + 1}: nenhum pentagrama detectado")
            continue
        systems = group_systems(bw, staves)
        if any(len(sy) > 1 for sy in systems):
            # violino + piano (ou várias pautas): só a pauta superior de cada sistema é o violino
            keep = [sy[0] for sy in systems]
            warnings.append(f"página {pno + 1}: partitura com várias pautas por sistema (ex.: violino e piano); "
                            f"analisada só a pauta superior de cada sistema ({len(keep)} de {len(staves)}).")
            for i, st in enumerate(keep):
                st.index = len(staves_all) + i
            staves = keep
        sp = float(np.median([s.spacing for s in staves]))
        if not page.get_text("words") and shutil.which("tesseract"):
            bw = _mask_ocr_words(gray, bw, staves)
        lt = max(1, int(round(sp * 0.12)))
        nostaff = remove_staff_lines(bw, staves, lt)
        heads = detect_heads(bw, nostaff, staves)
        attach_stems(nostaff, heads)
        good = []
        for hd in heads:
            # cabeças sem haste só são aceites se forem semibreves (ocas e largas)
            if hd.stem_dir == 0 and (hd.filled or hd.w < 1.15 * hd.staff.spacing):
                continue
            if not hd.filled and hd.stem_dir != 0 and hd.w > 1.55 * hd.staff.spacing:
                continue  # mínima demasiado larga: espaço fechado entre vigas/hastes
            if not hd.filled and hd.stem_dir == 0 and not _isolated(nostaff, hd):
                continue  # "semibreve" encostada a vigas/hastes: não é nota
            hd.beams = count_beams(nostaff, hd) if hd.filled else 0
            hd.dotted = detect_dot(nostaff, hd)
            good.append(hd)
        heads = good
        if not texts[-1].strip() and shutil.which("tesseract"):
            texts[-1] = _ocr_header(gray, staves[0])
        for st in staves:
            sh = sorted([h for h in heads if h.staff is st], key=lambda h: h.x)
            if not sh:
                continue
            # ignora cabeças falsas na zona da clave
            sh = [h for h in sh if h.x > st.x0 + 2.5 * st.spacing]
            if not sh:
                continue
            ks = detect_key_signature(nostaff, st, sh[0].x)
            key_votes.append(ks)
            bars = detect_barlines(nostaff, st, sh)
            sl = detect_slurs(nostaff, st, sh, len(slurs))
            slurs.extend(sl)
            fings = detect_printed_fingerings(nostaff, st, sh) if read_fingerings else []
            per_staff.append((st, sh, bars, fings, nostaff))
            for bx in bars:
                barlines.append(Barline(page=pno, staff=st.index, x=bx))
        staves_all.extend(staves)

    # armação de clave: voto maioritário entre pentagramas
    if key_override is not None:
        key_fifths, key_conf = key_override, 1.0
    elif key_votes:
        vals = [k for k, c in key_votes]
        key_fifths = max(set(vals), key=vals.count)
        key_conf = vals.count(key_fifths) / len(vals)
    else:
        key_fifths, key_conf = 0, 0.3
    kalt = key_alters(key_fifths)

    nid = 0
    measure = 0
    chord_id = 0
    for st, sh, bars, fings, nostaff in per_staff:
        bar_iter = sorted(bars)
        acc_state: dict[int, int] = {}
        # agrupar acordes (cabeças com o mesmo x)
        groups: list[list[Head]] = []
        for hd in sh:
            if groups and abs(groups[-1][0].x - hd.x) < 0.6 * st.spacing:
                groups[-1].append(hd)
            else:
                groups.append([hd])
        bi = 0
        for grp in groups:
            while bi < len(bar_iter) and bar_iter[bi] < grp[0].x:
                measure += 1
                acc_state = {}
                bi += 1
            cid = None
            if len(grp) > 1:
                chord_id += 1
                cid = chord_id
            for hd in sorted(grp, key=lambda h: h.y):
                dia, resid = _pitch_from_y(st, hd.y)
                acc, acc_conf = find_local_accidental(nostaff, hd)
                conf = 1.0
                notes_c = []
                if acc is not None:
                    acc_state[dia] = acc
                    if acc_conf < 0.8:
                        conf = min(conf, 0.65)
                        notes_c.append("acidente local incerto")
                step = "CDEFGAB"[dia % 7]
                alter = acc_state.get(dia, kalt.get(step, 0))
                step, octave, midi = diatonic_to_pitch(dia, alter)
                if resid > 0.3:
                    conf = min(conf, 0.5)
                    notes_c.append("altura ambígua (posição vertical)")
                if hd.stem_dir == 0 and hd.filled:
                    conf = min(conf, 0.5)
                    notes_c.append("cabeça sem haste")
                if key_conf < 0.6:
                    conf = min(conf, 0.7)
                    notes_c.append("armação de clave incerta")
                if hd.filled:
                    dur = {0: 1.0, 1: 0.5, 2: 0.25, 3: 0.125}[hd.beams]
                else:
                    dur = 2.0 if hd.stem_dir != 0 else 4.0
                if hd.dotted:
                    dur *= 1.5
                if dia > E4_DIATONIC + 8 + 10 or dia < E4_DIATONIC - 8:
                    conf = min(conf, 0.4)
                    notes_c.append("demasiadas linhas suplementares (provável erro de leitura)")
                if midi < 55:
                    conf = min(conf, 0.3)
                    notes_c.append("abaixo da tessitura do violino")
                notes.append(Note(id=nid, page=st.page, staff=st.index, measure=measure, x=hd.x, y=hd.y,
                                  head_w=hd.w, head_h=hd.h, step=step, octave=octave, alter=alter, midi=midi,
                                  duration=dur, stem_dir=hd.stem_dir, chord_id=cid, confidence=conf,
                                  confidence_notes=notes_c))
                nid += 1
        # fim do sistema: o compasso seguinte começa no próximo pentagrama
        measure += 1
        # dedilhados impressos -> nota mais próxima
        staff_notes = [n for n in notes if n.staff == st.index]
        for fx, fy, d, fc in fings:
            cand = min(staff_notes, key=lambda n: abs(n.x - fx), default=None)
            if cand is not None and abs(cand.x - fx) < 1.0 * st.spacing:
                if cand.printed_finger is None or fc > cand.printed_finger_conf:
                    cand.printed_finger, cand.printed_finger_conf = d, fc

    # ligaduras -> notas
    for sl in slurs:
        st = next(s for s in staves_all if s.index == sl.staff)
        inside = [n for n in notes if n.staff == sl.staff and sl.bbox.x0 - 0.9 * st.spacing <= n.x <= sl.bbox.x1 + 0.9 * st.spacing]
        inside = [n for n in inside if n.chord_id is None or n is min([m for m in inside if m.chord_id == n.chord_id], key=lambda m: m.y)]
        if len(inside) < 2:
            continue
        if len(inside) == 2 and inside[0].midi == inside[1].midi:
            inside[0].tie_to_next = True
            continue
        for n in inside:
            if n.slur_id is None:
                n.slur_id = sl.id
        inside[0].slur_start = True
        inside[-1].slur_end = True

    _repair_durations(notes, warnings)

    # tempos de início (onset)
    t = 0.0
    last_chord = None
    for n in notes:
        if n.chord_id is not None and n.chord_id == last_chord:
            n.onset = notes[n.id - 1].onset
            continue
        n.onset = t
        t += n.duration
        last_chord = n.chord_id

    return ExtractedScore(source_pdf=str(pdf_path), page_sizes=page_sizes, staves=staves_all, notes=notes,
                          barlines=barlines, slurs=slurs, key_fifths=key_fifths, key_confidence=key_conf,
                          text="\n".join(texts), warnings=warnings)


def _mask_text_layer(page: pymupdf.Page, bw: np.ndarray, scale: float) -> np.ndarray:
    """Apaga da imagem as palavras da camada de texto (títulos, indicações de andamento...).

    Só palavras com letras latinas: os glifos musicais de fontes como a
    Emmentaler/Bravura usam códigos privados e não são apagados.
    """
    words = page.get_text("words")
    if not words:
        return bw
    out = bw.copy()
    mat = page.rotation_matrix
    for x0, y0, x1, y1, w, *_ in words:
        if sum(ch.isascii() and ch.isalpha() for ch in w) < 2:
            continue
        r = pymupdf.Rect(x0, y0, x1, y1) * mat
        a, b = int(r.x0 * scale) - 2, int(r.y0 * scale) - 2
        c, d = int(r.x1 * scale) + 2, int(r.y1 * scale) + 2
        out[max(0, b):max(0, d), max(0, a):max(0, c)] = 0
    return out


def _mask_ocr_words(gray: np.ndarray, bw: np.ndarray, staves: list[Staff]) -> np.ndarray:
    """Digitalizações/fotos: apaga palavras reconhecidas com segurança pelo OCR (fora das linhas do pentagrama)."""
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "p.png"
        cv2.imwrite(str(p), gray)
        try:
            tsv = subprocess.run(["tesseract", str(p), "stdout", "--psm", "11", "tsv"], capture_output=True,
                                 text=True, timeout=120).stdout
        except Exception:
            return bw
    out = bw.copy()
    for line in tsv.splitlines()[1:]:
        f = line.split("\t")
        if len(f) < 12:
            continue
        word = f[11].strip()
        try:
            conf = float(f[10])
            x, y, w, h = (int(v) for v in f[6:10])
        except ValueError:
            continue
        if conf < 75 or sum(ch.isalpha() for ch in word) < 3:
            continue
        cy = y + h / 2
        st = min(staves, key=lambda s_: abs((s_.top + s_.bottom) / 2 - cy))
        if st.top - 0.3 * st.spacing <= cy <= st.bottom + 0.3 * st.spacing:
            continue  # dentro do pentagrama: nunca apagar
        if h > 2.2 * st.spacing:
            continue
        out[max(0, y - 2):y + h + 2, max(0, x - 2):x + w + 2] = 0
    return out


def _repair_durations(notes: list[Note], warnings: list[str]) -> None:
    """Verifica a soma de durações por compasso e corrige valores isolados implausíveis.

    O compasso modal (o total mais frequente) é tomado como a métrica. Num
    compasso que não soma esse total, notas cuja duração difere da duração
    dominante do compasso são substituídas por ela se isso resolver a soma.
    """
    from collections import Counter, defaultdict
    by_m: dict[int, list[Note]] = defaultdict(list)
    for n in notes:
        if n.chord_id is not None and by_m[n.measure] and by_m[n.measure][-1].chord_id == n.chord_id:
            continue
        by_m[n.measure].append(n)
    totals = Counter(round(sum(n.duration for n in ns), 3) for ns in by_m.values() if len(ns) > 1)
    if not totals:
        return
    target, freq = totals.most_common(1)[0]
    if freq < 2:
        return
    for m, ns in by_m.items():
        tot = round(sum(n.duration for n in ns), 3)
        if tot == target:
            continue
        common = Counter(n.duration for n in ns).most_common(1)[0][0]
        odd = [n for n in ns if n.duration != common]
        fixed = tot - sum(n.duration for n in odd) + common * len(odd)
        if odd and abs(fixed - target) < 1e-6:
            for n in odd:
                n.duration = common
                n.confidence = min(n.confidence, 0.75)
                n.confidence_notes.append("duração corrigida pela soma do compasso")
        elif tot != target and m != max(by_m) and m != min(by_m):
            for n in ns:
                n.confidence_notes.append("compasso com soma de durações irregular")


def _ocr_header(gray: np.ndarray, first_staff: Staff) -> str:
    """OCR do texto acima do primeiro pentagrama (título/compositor) para PDFs digitalizados."""
    top = int(max(0, first_staff.top - 3 * first_staff.spacing))
    if top < 40:
        return ""
    crop = gray[:top]
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "h.png"
        cv2.imwrite(str(p), crop)
        try:
            return subprocess.run(["tesseract", str(p), "stdout", "--psm", "3"], capture_output=True,
                                  text=True, timeout=60).stdout
        except Exception:
            return ""
