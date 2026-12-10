"""Serviço de alto nível: (PDF | fotos | link) -> PDF anotado. Devolve SEMPRE um PDF.

Se algo falhar, o utilizador recebe na mesma um PDF: o original (quando
existe) seguido de uma página que explica o que aconteceu.
"""
from __future__ import annotations

import json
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
    validation: dict = field(default_factory=dict)
    variants: list = field(default_factory=list)   # [{id, label, description, pdf (bytes), validation, summary, filename}]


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


MAX_PDF_PAGES = 60


def parse_pages(spec: str, n_pages: int) -> list[int] | None:
    """'3' | '7-14' | '1,3-5' (1 = primeira) -> índices 0-based. Vazio/'todas' -> None (todas)."""
    spec = (spec or "").strip().lower()
    if not spec or spec in ("todas", "all", "*"):
        return None
    out: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            lo, hi = int(a), int(b)
        else:
            lo = hi = int(part)
        if lo < 1 or hi < lo or hi > n_pages:
            raise InputError(f"Páginas inválidas: «{spec}» (o PDF tem {n_pages} páginas).")
        out.extend(range(lo - 1, hi))
    if not out:
        return None
    return sorted(set(out))


VARIANTS = {
    "confortavel": {"id": "confortavel", "label": "Mais confortável", "profile": "confortavel"},
    "escola": {"id": "escola", "label": "Escola / época", "profile": "auto_era"},
}


def _variant_plan(variantes, epoca: str) -> list[dict]:
    ids = [v for v in (variantes or []) if v in VARIANTS]
    plan = []
    for vid in ids:
        v = dict(VARIANTS[vid])
        if vid == "escola" and epoca in ("barroco", "classico", "romantico"):
            v["profile"] = epoca
            v["label"] = f"Escola / época ({ {'barroco': 'barroco', 'classico': 'clássico', 'romantico': 'romântico'}[epoca] })"
        plan.append(v)
    return plan


def parse_selection(trecho) -> list[dict] | None:
    if not trecho:
        return None
    data = json.loads(trecho) if isinstance(trecho, str) else trecho
    if isinstance(data, dict):
        data = [data]
    out = []
    for r in data[:200]:
        if "x" in r and "y" in r and "x0" not in r:            # nota isolada (o aluno tocou nessa nota)
            out.append({"pagina": int(r["pagina"]), "x": min(1.0, max(0.0, float(r["x"]))),
                        "y": min(1.0, max(0.0, float(r["y"])))})
            continue
        r = {k: r[k] for k in ("pagina", "x0", "y0", "x1", "y1")}
        for k in ("x0", "y0", "x1", "y1"):
            r[k] = min(1.0, max(0.0, float(r[k])))
        r["pagina"] = int(r["pagina"])
        if abs(r["x1"] - r["x0"]) < 0.01 or abs(r["y1"] - r["y0"]) < 0.005:
            raise InputError("O trecho seleccionado é demasiado pequeno.")
        out.append(r)
    return out or None


def process(files: list[tuple[str, bytes, str]] | None = None, url: str = "", profile: str = "pedagogico",
            allow_private_urls=False, pages: str = "", variantes=None, epoca: str = "auto",
            trecho=None, cordas: str = "todas", key_fifths: Optional[int] = None) -> ServiceResult:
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
                rep: list[str] = []
                pdf_bytes = images_to_pdf([d for _, d, _ in files], rep)
                notes.append(f"{len(files)} fotografia(s) convertida(s) em PDF"
                             + (": " + "; ".join(dict.fromkeys(rep)) if rep else "") + ".")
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
            n_pages = pymupdf.open(stream=pdf_bytes, filetype="pdf").page_count
        except Exception as exc:
            pdf_bytes = None
            raise InputError("O ficheiro recebido não é um PDF válido.") from exc
        selection = parse_selection(trecho)
        if selection:
            for r in selection:
                if not 1 <= r["pagina"] <= n_pages:
                    raise InputError(f"O trecho está na página {r['pagina']}, mas o PDF tem {n_pages} páginas.")
            pages = ""   # com trecho, analisa-se a música inteira (contexto) e anota-se só o trecho
        page_list = parse_pages(pages, n_pages)
        if (len(page_list) if page_list else n_pages) > MAX_PDF_PAGES:
            raise InputError(f"Demasiadas páginas para analisar de uma vez (máximo {MAX_PDF_PAGES}). "
                             "Indique as páginas do trecho.")
        if page_list:
            notes.append("Páginas analisadas: " + ", ".join(str(i + 1) for i in page_list))

        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / f"{name}.pdf"
            src.write_bytes(pdf_bytes)
            plan = _variant_plan(variantes, epoca)
            res = run(str(src), str(Path(td) / "saida"), profile=profile, pages=page_list, key_fifths=key_fifths,
                      variants=plan or None, selection=selection,
                      string_mode="todas" if cordas != "mudancas" else "mudancas")
            out = Path(res.annotated_pdf).read_bytes()
            variants = []
            for v in res.variants if plan else []:
                variants.append({"id": v["id"], "label": v["label"], "description": v["description"],
                                 "pdf": Path(v["annotated_pdf"]).read_bytes(), "validation": v["validation"],
                                 "summary": notes + v["summary"], "filename": f"{name}_dedilhado_{v['id']}.pdf"})
        summary = notes + res.summary
        fname = variants[0]["filename"] if variants else f"{name}_dedilhado.pdf"
        return ServiceResult(pdf=out, filename=fname, ok=True, summary=summary,
                             validation=res.validation, variants=variants)
    except InputError as exc:
        msg = str(exc)
    except ValueError as exc:
        msg = f"Pedido inválido: {exc}"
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


def load_input(files, url: str, allow_private_urls=False) -> tuple[str, bytes, list[str]]:
    """PDF, fotografias ou link -> (nome, bytes do PDF, notas). Levanta InputError com mensagem para o aluno."""
    files = files or []
    notes: list[str] = []
    if files:
        name = safe_name(files[0][0])
        kinds = [sniff_kind(d, c) for _, d, c in files]
        if kinds[0] == "pdf":
            data = files[0][1]
        elif all(k == "image" for k in kinds):
            rep: list[str] = []
            data = images_to_pdf([d for _, d, _ in files], rep)
            notes.append(f"{len(files)} fotografia(s) convertida(s) em PDF" + (": " + "; ".join(dict.fromkeys(rep)) if rep else ""))
        else:
            raise InputError("Formato não reconhecido. Envie um PDF ou fotografias (JPG/PNG).")
    elif url:
        dl = download(url, allow_private=allow_private_urls)
        name = safe_name(Path(dl.url.split("?")[0]).name, "partitura_do_link")
        data = dl.data if dl.kind == "pdf" else images_to_pdf([dl.data])
        notes.append(f"Descarregado de: {dl.url}")
    else:
        raise InputError("Envie um PDF, uma fotografia ou um endereço.")
    try:
        pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise InputError("O ficheiro recebido não é um PDF válido.") from exc
    return name, data, notes


def process_plan(files=None, url: str = "", trecho=None, allow_private_urls=False) -> dict:
    """Plano de estudo (JSON). Com trecho, só o trecho é analisado."""
    from .plan import analyze
    try:
        name, data, notes = load_input(files, url, allow_private_urls)
        selection = parse_selection(trecho)
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / f"{name}.pdf"
            src.write_bytes(data)
            res = analyze(str(src), selection)
        res.update({"ok": True, "notes": notes, "name": name})
        return res
    except (InputError, RuntimeError, ValueError) as exc:
        return {"ok": False, "mensagem": str(exc)}
    except Exception as exc:
        traceback.print_exc()
        return {"ok": False, "mensagem": f"Erro inesperado ({exc.__class__.__name__}: {exc})."}
