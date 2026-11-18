"""Entradas do produto: PDF, fotografia(s) da partitura ou endereço (link).

Tudo é convertido num PDF antes de ser analisado, e a saída é sempre um PDF.
"""
from __future__ import annotations

import ipaddress
import re
import socket
import urllib.parse
import urllib.request
from dataclasses import dataclass
from html.parser import HTMLParser

import cv2
import numpy as np
import pymupdf

MAX_DOWNLOAD = 60 * 1024 * 1024
USER_AGENT = "Mozilla/5.0 (compatible; HERMES-Dedilhados/1.0)"
IMAGE_MAGIC = (b"\xff\xd8\xff", b"\x89PNG", b"GIF8", b"RIFF", b"II*\x00", b"MM\x00*")


class InputError(Exception):
    """Erro com mensagem destinada ao utilizador (em português)."""


def sniff_kind(data: bytes, content_type: str = "") -> str:
    head = data[:16]
    if head.lstrip().startswith(b"%PDF"):
        return "pdf"
    if any(head.startswith(m) for m in IMAGE_MAGIC) or content_type.startswith("image/"):
        return "image"
    if b"<html" in data[:2048].lower() or b"<!doctype html" in data[:2048].lower() or "html" in content_type:
        return "html"
    return "unknown"


# ---------------------------------------------------------------------------
# Fotografias -> PDF
# ---------------------------------------------------------------------------

def _decode_image(data: bytes) -> np.ndarray:
    arr = np.frombuffer(data, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)  # respeita a orientação EXIF
    if img is None:
        # HEIC e formatos raros: tentar via PyMuPDF
        try:
            pix = pymupdf.Pixmap(data)
            if pix.n > 1:
                pix = pymupdf.Pixmap(pymupdf.csGRAY, pix)
            img = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy()
        except Exception as exc:
            raise InputError("Não consegui abrir a imagem. Use JPG ou PNG.") from exc
    return img


def _skew_angle(bw: np.ndarray) -> float:
    """Ângulo (graus) das linhas longas quase horizontais (linhas do pentagrama)."""
    h, w = bw.shape
    lines = cv2.HoughLinesP(bw, 1, np.pi / 1800, threshold=200, minLineLength=w // 4, maxLineGap=w // 80)
    if lines is None:
        return 0.0
    angles = []
    for x1, y1, x2, y2 in np.asarray(lines).reshape(-1, 4):
        a = np.degrees(np.arctan2(y2 - y1, x2 - x1))
        if abs(a) < 15:
            angles.append(a)
    return float(np.median(angles)) if angles else 0.0


def clean_photo(gray: np.ndarray) -> np.ndarray:
    """Normaliza a iluminação, endireita e devolve uma imagem limpa (preto sobre branco)."""
    h, w = gray.shape
    # escala de trabalho: ~2500 px de largura (pentagramas com espaçamento útil)
    scale = 2500.0 / w
    if abs(scale - 1) > 0.05:
        gray = cv2.resize(gray, None, fx=scale, fy=scale,
                          interpolation=cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA)
    # remover sombras / iluminação desigual
    bg = cv2.medianBlur(cv2.dilate(gray, np.ones((7, 7), np.uint8)), 51)
    norm = cv2.divide(gray, bg, scale=255)
    norm = cv2.normalize(norm, None, 0, 255, cv2.NORM_MINMAX)
    _, bw = cv2.threshold(norm, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    angle = _skew_angle(bw)
    if abs(angle) > 0.1:
        hh, ww = norm.shape
        m = cv2.getRotationMatrix2D((ww / 2, hh / 2), angle, 1.0)
        norm = cv2.warpAffine(norm, m, (ww, hh), flags=cv2.INTER_CUBIC, borderValue=255)
    # limpar o fundo (papel) para branco puro, mantendo os tons da tinta
    norm = np.where(norm > 225, 255, norm).astype(np.uint8)
    return norm


def images_to_pdf(images: list[bytes]) -> bytes:
    if not images:
        raise InputError("Nenhuma imagem recebida.")
    doc = pymupdf.open()
    for data in images:
        img = clean_photo(_decode_image(data))
        ok, png = cv2.imencode(".png", img)
        if not ok:
            raise InputError("Falha ao converter a imagem.")
        h, w = img.shape
        page_w = 595.0                       # largura A4 em pontos
        page = doc.new_page(width=page_w, height=page_w * h / w)
        page.insert_image(page.rect, stream=png.tobytes())
    return doc.tobytes(garbage=3, deflate=True)


# ---------------------------------------------------------------------------
# Endereço (link) -> PDF
# ---------------------------------------------------------------------------

@dataclass
class Downloaded:
    data: bytes
    kind: str
    url: str
    note: str = ""


class _LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href = None
        self._text = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self._href, self._text = a["href"], []
        for key in ("src", "data"):
            if tag in ("iframe", "embed", "object") and a.get(key):
                self.links.append((a[key], tag))

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join(self._text).strip()))
            self._href = None


def find_pdf_links(html: str, base_url: str) -> list[str]:
    p = _LinkParser()
    p.feed(html)
    scored = []
    for href, text in p.links:
        url = urllib.parse.urljoin(base_url, href.strip())
        if not url.startswith(("http://", "https://")):
            continue
        low = (url + " " + text).lower()
        if ".pdf" not in low and "pdf" not in text.lower():
            continue
        score = 0
        if urllib.parse.urlparse(url).path.lower().endswith(".pdf"):
            score += 3
        for word, pts in (("violin", 2), ("violino", 2), ("solo", 1), ("part", 1), ("parte", 1),
                          ("score", -1), ("piano", -2), ("partitura completa", -1)):
            if word in low:
                score += pts
        scored.append((score, len(scored), url))
    seen, out = set(), []
    for _, _, u in sorted(scored, key=lambda t: (-t[0], t[1])):
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def _check_public(url: str, allow_private: bool) -> None:
    parts = urllib.parse.urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise InputError("O endereço tem de começar por http:// ou https://")
    if allow_private:
        return
    try:
        infos = socket.getaddrinfo(parts.hostname, None)
    except socket.gaierror as exc:
        raise InputError(f"Não encontrei o site «{parts.hostname}».") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise InputError("Esse endereço aponta para uma rede interna e não é permitido.")


def _get(url: str, allow_private: bool, timeout: float) -> tuple[bytes, str, str]:
    _check_public(url, allow_private)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/pdf,image/*,text/html;q=0.8,*/*;q=0.5"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            final = r.geturl()
            _check_public(final, allow_private)
            ctype = r.headers.get("Content-Type", "").lower()
            data = r.read(MAX_DOWNLOAD + 1)
    except InputError:
        raise
    except Exception as exc:
        raise InputError(f"Não consegui descarregar o endereço ({exc.__class__.__name__}: {exc}).") from exc
    if len(data) > MAX_DOWNLOAD:
        raise InputError("O ficheiro é demasiado grande (máximo 60 MB).")
    return data, ctype, final


def download(url: str, allow_private: bool = False, timeout: float = 40.0) -> Downloaded:
    """Descarrega um PDF/imagem directamente ou procura o PDF dentro de uma página web."""
    url = url.strip()
    data, ctype, final = _get(url, allow_private, timeout)
    kind = sniff_kind(data, ctype)
    if kind in ("pdf", "image"):
        return Downloaded(data, kind, final)
    if kind != "html":
        raise InputError("O endereço não devolveu um PDF, uma imagem nem uma página web.")
    html = data.decode("utf-8", "replace")
    links = find_pdf_links(html, final)
    host = urllib.parse.urlparse(final).hostname or ""
    tried = []
    for link in links[:6]:
        try:
            d2, c2, f2 = _get(link, allow_private, timeout)
        except InputError:
            continue
        tried.append(link)
        if sniff_kind(d2, c2) == "pdf":
            note = "" if len(links) == 1 else f"Foram encontrados {len(links)} PDFs na página; foi usado o primeiro válido."
            return Downloaded(d2, "pdf", f2, note)
    if "imslp" in host:
        raise InputError("No IMSLP o PDF só é entregue depois de aceitar o aviso de direitos de autor no "
                         "navegador. Abra a partitura, aceite o aviso e cole aqui o endereço directo do PDF "
                         "(o que termina em .pdf).")
    if not links:
        raise InputError("Não encontrei nenhum PDF nessa página. Cole o endereço directo do PDF.")
    raise InputError("Encontrei ligações para PDF, mas nenhuma devolveu um PDF válido. Cole o endereço directo.")


def safe_name(name: str, default: str = "partitura") -> str:
    base = re.sub(r"\.[A-Za-z0-9]{2,5}$", "", name or "")
    base = re.sub(r"[^A-Za-z0-9_\-]+", "_", base).strip("_")
    return (base or default)[:60]
