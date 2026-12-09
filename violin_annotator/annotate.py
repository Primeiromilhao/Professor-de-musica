"""Desenho das anotações sobre o PDF original.

As anotações são acrescentadas como texto/vectores por cima das páginas:
o conteúdo original não é deslocado nem rasterizado. Cada anotação procura
um espaço livre de tinta para não cobrir elementos da partitura.

Códigos visuais:
  dedo        — algarismo azul-escuro, acima da nota
  corda       — numeral romano verde, abaixo do pentagrama (I=Mi II=Lá III=Ré IV=Sol)
  posição     — "3ª" laranja acima do dedo, na nota de chegada
  mudança     — linha laranja entre os dedos de partida e chegada
  arco        — ⊓ (para baixo) / V (para cima) em roxo
  revisão     — "?" vermelho: elemento lido com baixa confiança
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pymupdf

from .model import Note, Staff
from .omr import binarize, render_page
from .violin import STRING_ROMAN, position_label

C_FINGER = (0.05, 0.15, 0.55)
C_FINGER_DIFF = (0.75, 0.1, 0.1)
C_STRING = (0.0, 0.45, 0.2)
C_SHIFT = (0.9, 0.45, 0.0)
C_BOW = (0.45, 0.1, 0.6)
C_REVIEW = (0.85, 0.0, 0.0)


@dataclass
class NoteAnnotation:
    note: Note
    finger: int | None
    string: int | None
    shift_to: int | None = None        # base da nova posição quando há mudança
    show_position: int | None = None   # base a indicar (início de pentagrama)
    show_string: bool = False
    bow: str | None = None             # "down" | "up"
    differs_from_printed: bool = False
    review: bool = False
    string_beside: bool = False        # corda (numeração romana) ao lado do dedo, ex.: «4 II»
    in_string_line: bool = False       # a corda é indicada pela linha pontilhada da passagem


class _Placer:
    """Procura espaço livre (sem tinta e sem outras anotações) numa imagem binária da página."""

    def __init__(self, bw: np.ndarray):
        self.bw = bw
        self.taken: list[tuple[float, float, float, float]] = []

    def free(self, x0, y0, x1, y1) -> bool:
        h, w = self.bw.shape
        xi0, yi0, xi1, yi1 = int(max(0, x0)), int(max(0, y0)), int(min(w, x1)), int(min(h, y1))
        if xi1 <= xi0 or yi1 <= yi0:
            return False
        # margem de 2 px e tolerância mínima: nem os topos finos das letras podem ser tapados
        m = 2
        reg = self.bw[max(0, yi0 - m):yi1 + m, max(0, xi0 - m):xi1 + m]
        if int(reg.sum()) > max(3, int(0.002 * reg.size)):
            return False
        for a in self.taken:
            if not (x1 <= a[0] or x0 >= a[2] or y1 <= a[1] or y0 >= a[3]):
                return False
        return True

    def try_place(self, cx, y_start, w, h, direction, limit):
        """Como place(), mas devolve None se não houver espaço livre até ao limite."""
        y = y_start
        step = max(1.0, h * 0.15)
        while (direction < 0 and y >= limit) or (direction > 0 and y <= limit):
            box = (cx - w / 2, y - h if direction < 0 else y, cx + w / 2, y if direction < 0 else y + h)
            if self.free(*box):
                self.taken.append(box)
                return box
            y += direction * step
        return None

    def place_near(self, cx, top, bottom, w, h, sp):
        """Acima da nota (até ~4,5 espaços); se não couber, logo abaixo — nunca longe da nota."""
        return (self.try_place(cx, top, w, h, -1, top - 4.5 * sp)
                or self.try_place(cx, bottom, w, h, +1, bottom + 5 * sp)
                or self.place(cx, top, w, h, -1, top - 9 * sp))

    def place(self, cx: float, y_start: float, w: float, h: float, direction: int, limit: float) -> tuple[float, float, float, float]:
        """direction -1: procurar para cima; +1: para baixo. Devolve a caixa escolhida."""
        y = y_start
        step = max(1.0, h * 0.15)
        for _ in range(400):
            box = (cx - w / 2, y - h if direction < 0 else y, cx + w / 2, y if direction < 0 else y + h)
            if self.free(*box):
                self.taken.append(box)
                return box
            y += direction * step
            if (direction < 0 and y < limit) or (direction > 0 and y > limit):
                break
        box = (cx - w / 2, y_start - h if direction < 0 else y_start, cx + w / 2, y_start if direction < 0 else y_start + h)
        self.taken.append(box)
        return box


def _text(page: pymupdf.Page, box_pt, text: str, color, fontsize: float, bold: bool = True) -> None:
    font = "hebo" if bold else "helv"
    tw = pymupdf.get_text_length(text, fontname=font, fontsize=fontsize)
    x0, y0, x1, y1 = box_pt
    cx = (x0 + x1) / 2
    page.insert_text(pymupdf.Point(cx - tw / 2, y1 - 0.12 * fontsize), text, fontname=font, fontsize=fontsize,
                     color=color, overlay=True)


def _bow_symbol(page: pymupdf.Page, box_pt, kind: str, lw: float) -> None:
    x0, y0, x1, y1 = box_pt
    if kind == "down":
        pts = [pymupdf.Point(x0, y1), pymupdf.Point(x0, y0), pymupdf.Point(x1, y0), pymupdf.Point(x1, y1)]
        page.draw_polyline(pts, color=C_BOW, width=lw)
        page.draw_rect(pymupdf.Rect(x0, y0, x1, y0 + (y1 - y0) * 0.28), color=None, fill=C_BOW, overlay=True)
    else:
        pts = [pymupdf.Point(x0, y0), pymupdf.Point((x0 + x1) / 2, y1), pymupdf.Point(x1, y0)]
        page.draw_polyline(pts, color=C_BOW, width=lw)


def annotate_pdf(src_pdf: str, out_pdf: str, staves: list[Staff], anns: list[NoteAnnotation],
                 summary_lines: list[str] | None = None, notice: str | None = None,
                 legend_title: str | None = None, string_lines: list[dict] | None = None) -> None:
    doc = pymupdf.open(src_pdf)
    staff_by_idx = {s.index: s for s in staves}
    pages = sorted({a.note.page for a in anns})
    for pno in pages:
        page = doc[pno]
        gray, zoom = render_page(page)
        placer = _Placer(binarize(gray))
        to_pt = page.derotation_matrix
        page_anns = sorted([a for a in anns if a.note.page == pno], key=lambda a: (a.note.staff, a.note.x))
        finger_boxes: dict[int, tuple] = {}
        if notice and pno == pages[0]:
            _place_notice(page, placer, zoom, notice)

        def pt_box(b):
            p0 = pymupdf.Point(b[0] / zoom, b[1] / zoom) * to_pt
            p1 = pymupdf.Point(b[2] / zoom, b[3] / zoom) * to_pt
            return (min(p0.x, p1.x), min(p0.y, p1.y), max(p0.x, p1.x), max(p0.y, p1.y))

        for a in page_anns:
            n = a.note
            st = staff_by_idx[n.staff]
            sp = st.spacing
            fs_px = 1.35 * sp
            fs_pt = fs_px / zoom
            top_obj = min(st.top, n.y - n.head_h / 2) - 0.25 * sp
            # --- dedo + corda lado a lado (ex.: «4 II» = 4.º dedo na corda Lá) ---
            if a.string_beside and a.show_string and a.string is not None and a.finger is not None \
                    and not a.in_string_line:
                roman = STRING_ROMAN[a.string]
                draw_digit = n.printed_finger != a.finger
                dw = 0.8 * fs_px if draw_digit else 0.0
                rw = (0.45 * len(roman) + 0.25) * fs_px * 0.78
                below = max(st.bottom, n.y + n.head_h / 2 + (3.4 * sp if n.stem_dir < 0 else 0)) + 0.3 * sp
                box = placer.place_near(n.x - dw / 2 + (dw + rw) / 2, top_obj, below, dw + rw, fs_px, sp)
                if draw_digit:
                    dbox = (box[0], box[1], box[0] + dw, box[3])
                    finger_boxes[n.id] = dbox
                    _text(page, pt_box(dbox), str(a.finger), C_FINGER_DIFF if a.differs_from_printed else C_FINGER, fs_pt)
                rbox = (box[0] + dw, box[1] + 0.12 * fs_px, box[2], box[3])
                _text(page, pt_box(rbox), roman, C_STRING, fs_pt * 0.74, bold=True)
                top_obj = box[1] - 0.1 * sp
            # --- dedo (acima) ---
            elif a.finger is not None and not (n.printed_finger == a.finger):
                below = max(st.bottom, n.y + n.head_h / 2 + (3.4 * sp if n.stem_dir < 0 else 0)) + 0.3 * sp
                box = placer.place_near(n.x, top_obj, below, 0.85 * fs_px, fs_px, sp)
                finger_boxes[n.id] = box
                _text(page, pt_box(box), str(a.finger), C_FINGER_DIFF if a.differs_from_printed else C_FINGER, fs_pt)
                top_obj = box[1] - 0.1 * sp
            elif n.printed_finger is not None:
                top_obj = top_obj - 1.3 * sp
            # --- posição / mudança ---
            pos_base = a.shift_to if a.shift_to is not None else a.show_position
            if pos_base is not None:
                label = position_label(pos_base)
                w = (0.7 * len(label) + 0.6) * fs_px * 0.75
                box = placer.place(n.x, top_obj, w, fs_px * 0.9, -1, top_obj - 8 * sp)
                _text(page, pt_box(box), label, C_SHIFT, fs_pt * 0.85)
                top_obj = box[1] - 0.1 * sp
            # --- arco ---
            if a.bow:
                bw_ = 0.9 * sp
                box = placer.place(n.x, top_obj, bw_, 0.8 * sp, -1, top_obj - 8 * sp)
                _bow_symbol(page, pt_box(box), a.bow, max(0.5, 0.12 * sp / zoom))
            # --- corda (abaixo do pentagrama), quando não vai ao lado do dedo ---
            if a.show_string and a.string is not None and not a.string_beside and not a.in_string_line:
                bottom_obj = max(st.bottom, n.y + n.head_h / 2) + 0.3 * sp
                if n.stem_dir < 0:
                    bottom_obj = max(bottom_obj, n.y + 3.6 * sp)
                label = STRING_ROMAN[a.string]
                w = (0.55 * len(label) + 0.5) * fs_px * 0.8
                box = placer.place(n.x, bottom_obj, w, fs_px * 0.9, +1, bottom_obj + 8 * sp)
                _text(page, pt_box(box), label, C_STRING, fs_pt * 0.8, bold=False)
            # --- revisão ---
            if a.review:
                box = placer.place(n.x + 0.9 * sp, n.y - 0.5 * sp, 0.7 * sp, 1.0 * sp, -1, n.y - 6 * sp)
                _text(page, pt_box(box), "?", C_REVIEW, fs_pt * 0.8)

        # linhas de corda: «III ··········┐» por baixo do pentagrama, até à última nota nessa corda
        for ln in (string_lines or []):
            if ln["page"] != pno:
                continue
            st = staff_by_idx[ln["staff"]]
            sp = st.spacing
            fs_px = 1.35 * sp
            label = STRING_ROMAN[ln["string"]]
            lw = (0.5 * len(label) + 0.35) * fs_px * 0.85
            span = (ln["x1"] + 0.6 * sp) - (ln["x0"] - 0.5 * sp)
            notes_here = [a.note for a in page_anns if a.note.id in set(ln["note_ids"])]
            low = max([st.bottom] + [n.y + n.head_h / 2 + (3.4 * sp if n.stem_dir < 0 else 0) for n in notes_here]) + 0.4 * sp
            box = placer.place(ln["x0"] - 0.5 * sp + span / 2, low, span, 0.95 * fs_px, +1, low + 9 * sp)
            x0, y0, x1, y1 = pt_box(box)
            fs_pt = fs_px / zoom
            _text(page, (x0, y0, x0 + lw / zoom, y1), label, C_STRING, fs_pt * 0.8)
            ymid = (y0 + y1) / 2
            xs = x0 + lw / zoom + 1.0
            if x1 - 1.5 > xs:
                page.draw_line(pymupdf.Point(xs, ymid), pymupdf.Point(x1 - 1.0, ymid), color=C_STRING, width=0.7,
                               dashes="[1.2 1.6] 0", overlay=True)
                page.draw_line(pymupdf.Point(x1 - 1.0, ymid), pymupdf.Point(x1 - 1.0, ymid - 0.45 * fs_pt), color=C_STRING,
                               width=0.7, overlay=True)

        # linhas de mudança de posição: do dedo anterior ao dedo de chegada
        ordered = [a for a in page_anns]
        for i, a in enumerate(ordered):
            if a.shift_to is None or i == 0:
                continue
            prev = ordered[i - 1]
            if prev.note.staff != a.note.staff:
                continue
            b1 = finger_boxes.get(prev.note.id)
            b2 = finger_boxes.get(a.note.id)
            if not b1 or not b2:
                continue
            p1 = pt_box(b1)
            p2 = pt_box(b2)
            page.draw_line(pymupdf.Point(p1[2] + 0.3, p1[3] - (p1[3] - p1[1]) * 0.15),
                           pymupdf.Point(p2[0] - 0.3, p2[3] - (p2[3] - p2[1]) * 0.15),
                           color=C_SHIFT, width=0.6, overlay=True)

    if summary_lines:
        _append_summary_page(doc, summary_lines, legend_title)
    doc.save(out_pdf, garbage=3, deflate=True)
    doc.close()


def _place_notice(page: pymupdf.Page, placer: "_Placer", zoom: float, text: str) -> None:
    """Aviso discreto na margem superior (só se houver espaço livre de tinta)."""
    text = _latin1(text)
    fs = 6.5
    w_pt = pymupdf.get_text_length(text, fontname="helv", fontsize=fs) + 4
    h_pt = fs * 1.5
    for y_pt in (6, 12, 18):
        box = (14 * zoom, y_pt * zoom, (14 + w_pt) * zoom, (y_pt + h_pt) * zoom)
        if placer.free(*box):
            placer.taken.append(box)
            page.insert_text(pymupdf.Point(16, y_pt + fs * 1.05) * page.derotation_matrix, text, fontname="helv",
                             fontsize=fs, color=(0.4, 0.4, 0.4), overlay=True)
            return


def _append_summary_page(doc: pymupdf.Document, lines: list[str], title: str | None = None) -> None:
    w, h = doc[0].rect.width, doc[0].rect.height
    page = doc.new_page(width=w, height=h)
    y = 50
    page.insert_text((40, y), _latin1(title or "Legenda e resumo das anotações"), fontname="hebo", fontsize=14)
    y += 26
    legend = [
        ("1 2 3 4 / 0", "dedo (0 = corda solta)", C_FINGER),
        ("1", "dedo diferente do impresso na edição (ver relatório)", C_FINGER_DIFF),
        ("I II III IV", "corda em numeração romana: I = Mi, II = Lá, III = Ré, IV = Sol", C_STRING),
        ("4 II", "dedo + corda: 4.º dedo na corda II (Lá); 0 = corda solta (ex.: 0 III = Ré solta)", C_FINGER),
        ("III ·····┐", "ficar na corda indicada até ao fim da linha pontilhada (os dedos dessa passagem são nessa corda)", C_STRING),
        ("3ª  ---", "posição de chegada e linha de mudança de posição", C_SHIFT),
        ("BOW", "arco para baixo / arco para cima", C_BOW),
        ("?", "leitura incerta — confirmar na partitura", C_REVIEW),
    ]
    for sym, desc, col in legend:
        if sym == "BOW":
            _bow_symbol(page, (48, y - 8, 56, y - 1), "down", 0.8)
            _bow_symbol(page, (66, y - 8, 74, y - 1), "up", 0.8)
        else:
            page.insert_text((48, y), sym, fontname="hebo", fontsize=10, color=col)
        page.insert_text((150, y), desc, fontname="helv", fontsize=10)
        y += 16
    y += 12
    for ln in lines:
        for chunk in _wrap(ln, 95):
            if y > h - 40:
                page = doc.new_page(width=w, height=h)
                y = 50
            page.insert_text((40, y), _latin1(chunk), fontname="helv", fontsize=9)
            y += 12


def _latin1(s: str) -> str:
    """As fontes base do PDF só cobrem Latin-1: substituir símbolos fora dele."""
    rep = {"−": "-", "—": "-", "–": "-", "→": "->", "≠": "!=", "’": "'", "“": '"', "”": '"'}
    for a, b in rep.items():
        s = s.replace(a, b)
    return s.encode("latin-1", "replace").decode("latin-1")


def _wrap(s: str, n: int) -> list[str]:
    words, out, cur = s.split(" "), [], ""
    for wd in words:
        if len(cur) + len(wd) + 1 > n:
            out.append(cur)
            cur = "   " + wd
        else:
            cur = (cur + " " + wd).strip(" ") if cur else wd
    out.append(cur)
    return out
