"""Serviço de alto nível: (PDF | fotos | link) -> PDF anotado. Devolve SEMPRE um PDF.

Se algo falhar, o utilizador recebe na mesma um PDF: o original (quando
existe) seguido de uma página que explica o que aconteceu.
"""
from __future__ import annotations

import tempfile
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import pymupdf

from .fingering import PROFILES
from .inputs import InputError, download, images_to_pdf, safe_name, sniff_kind
from .pipeline import run


@dataclass
class ServiceResult:
    pdf: bytes
    filename: str
    ok: bool
    summary: list[str] = field(default_factory=list)
    message: str = ""


def _message_pdf(title: str, lines: list[str], base_pdf: Optional[bytes] = None) -> bytes:
    doc = pymupdf.open(stream=base_pdf, filetype="pdf") if base_pdf else pymupdf.open()
    w, h = (doc[0].rect.width, doc[0].rect.height) if len(doc) else (595, 842)
    page = doc.new_page(width=w, height=h)
    page.insert_text((40, 60), title, fontname="hebo", fontsize=15, color=(0.7, 0.1, 0.1))
    y = 90
    for ln in lines:
        for chunk in _wrap(ln, 90):
            page.insert_text((40, y), chunk.encode("latin-1", "replace").decode("latin-1"),
                             fontname="helv", fontsize=10)
            y += 14
        y += 4
    return doc.tobytes(garbage=3, deflate=True)


def _wrap(s: str, n: int) -> list[str]:
    out, cur = [], ""
    for w in s.split():
        if len(cur) + len(w) + 1 > n:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return out + [cur]


def process(files: list[tuple[str, bytes, str]] | None = None, url: str = "", profile: str = "pedagogico",
            allow_private_urls: bool = False) -> ServiceResult:
    """files: lista de (nome, bytes, content-type). Ou ``url``. Devolve sempre um PDF."""
    files = files or []
    if profile not in PROFILES:
        profile = "pedagogico"
    name = "partitura"
    pdf_bytes: Optional[bytes] = None
    notes: list[str] = []
    try:
        if files:
            name = safe_name(files[0][0])
            kinds = [sniff_kind(d, c) for _, d, c in files]
            if kinds[0] == "pdf":
                pdf_bytes = files[0][1]
                if len(files) > 1:
                    notes.append("Foi recebido mais do que um ficheiro: só o primeiro PDF foi analisado.")
            elif all(k == "image" for k in kinds):
                pdf_bytes = images_to_pdf([d for _, d, _ in files])
                notes.append(f"{len(files)} fotografia(s) convertida(s) em PDF (iluminação corrigida e página endireitada).")
            else:
                raise InputError("Formato não reconhecido. Envie um PDF ou fotografias (JPG/PNG).")
        elif url:
            dl = download(url, allow_private=allow_private_urls)
            name = safe_name(Path(dl.url.split("?")[0]).name, "partitura_do_link")
            pdf_bytes = dl.data if dl.kind == "pdf" else images_to_pdf([dl.data])
            notes.append(f"Descarregado de: {dl.url}")
            if dl.note:
                notes.append(dl.note)
        else:
            raise InputError("Envie um PDF, uma fotografia ou um endereço.")

        try:
            pymupdf.open(stream=pdf_bytes, filetype="pdf")
        except Exception as exc:
            pdf_bytes = None
            raise InputError("O ficheiro recebido não é um PDF válido.") from exc

        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / f"{name}.pdf"
            src.write_bytes(pdf_bytes)
            res = run(str(src), str(Path(td) / "saida"), profile=profile)
            out = Path(res.annotated_pdf).read_bytes()
        summary = notes + res.summary
        return ServiceResult(pdf=out, filename=f"{name}_dedilhado.pdf", ok=True, summary=summary)
    except InputError as exc:
        msg = str(exc)
    except RuntimeError as exc:
        msg = f"Não foi possível ler música nesta partitura: {exc}"
    except Exception as exc:  # nunca deixar o utilizador sem PDF
        msg = f"Erro inesperado durante a análise ({exc.__class__.__name__}: {exc})."
        traceback.print_exc()
    lines = [msg, ""] + notes + [
        "",
        "Sugestões: use partituras impressas e nítidas; numa fotografia, fotografe a página inteira, "
        "de frente, com boa luz e sem sombras; para links, use o endereço directo do PDF.",
    ]
    return ServiceResult(pdf=_message_pdf("Não foi possível anotar esta partitura", lines, pdf_bytes),
                         filename=f"{name}_dedilhado.pdf", ok=False, summary=notes, message=msg)
