"""Leitura de um trecho (imagem) -> MusicXML, para o painel do trecho (hermes_trecho_audio.js)."""
from __future__ import annotations

import base64
import hashlib
import tempfile
from pathlib import Path

import pymupdf

from .omr import extract_score
from .references import RefNote, write_canonical_musicxml


def omr_image(data_url: str) -> dict:
    if "," not in data_url:
        return {"ok": False, "erro": "imagem em falta"}
    raw = base64.b64decode(data_url.split(",", 1)[1])
    if len(raw) > 30_000_000:
        return {"ok": False, "erro": "imagem demasiado grande"}
    pix = pymupdf.Pixmap(raw)
    doc = pymupdf.open()
    w = 595.0
    page = doc.new_page(width=w, height=w * pix.height / pix.width)
    page.insert_image(page.rect, stream=raw)
    with tempfile.TemporaryDirectory() as td:
        pdf = Path(td) / "trecho.pdf"
        doc.save(str(pdf))
        score = extract_score(str(pdf))
        notes = [RefNote(index=i, midi=n.midi, duration=n.duration, measure=n.measure, slur_start=n.slur_start,
                         slur_end=n.slur_end) for i, n in enumerate(score.notes) if n.chord_id is None or
                 n is min((m for m in score.notes if m.chord_id == n.chord_id), key=lambda m: m.y)]
        if not notes:
            return {"ok": True, "xml": "<score-partwise/>", "id": ""}
        xml = Path(td) / "t.musicxml"
        write_canonical_musicxml(notes, {"key": score.key_fifths}, xml, title="trecho")
        text = xml.read_text(encoding="utf-8")
    return {"ok": True, "xml": text, "id": hashlib.sha1(raw).hexdigest()[:12]}
