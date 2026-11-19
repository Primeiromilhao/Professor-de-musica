"""Entradas do produto: PDF, fotografia(s) da partitura ou endereço (link).

Tudo é convertido num PDF antes de ser analisado, e a saída é sempre um PDF.
"""
from __future__ import annotations

import ipaddress
import re
import socket
import urllib.error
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

def _image_size(data: bytes) -> tuple[int, int] | None:
    """Dimensões sem descodificar a imagem inteira (protecção contra 'bombas' de descompressão)."""
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        if data[:3] == b"\xff\xd8\xff":
            i = 2
            while i < len(data) - 9:
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
                i += 2 + int.from_bytes(data[i + 2:i + 4], "big")
    except Exception:
        return None
    return None


def _decode_image(data: bytes) -> np.ndarray:
    dims = _image_size(data)
    if dims and dims[0] * dims[1] > MAX_PIXELS:
        raise InputError("A imagem é demasiado grande (máximo 60 megapíxeis).")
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


def _order_quad(pts: np.ndarray) -> np.ndarray:
    pts = pts.reshape(4, 2).astype(np.float32)
    s_ = pts.sum(axis=1)
    d = np.diff(pts, axis=1).ravel()
    return np.array([pts[np.argmin(s_)], pts[np.argmin(d)], pts[np.argmax(s_)], pts[np.argmax(d)]], np.float32)


def find_page_quad(gray: np.ndarray) -> np.ndarray | None:
    """Os 4 cantos da folha (papel claro sobre fundo mais escuro), se forem detectáveis com segurança."""
    h, w = gray.shape
    k = 800.0 / max(h, w)
    small = cv2.resize(gray, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    blur = cv2.GaussianBlur(small, (7, 7), 0)
    _, bright = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    bright = cv2.morphologyEx(bright, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    cnts, _ = cv2.findContours(bright, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        return None
    c = max(cnts, key=cv2.contourArea)
    area = cv2.contourArea(c) / float(small.shape[0] * small.shape[1])
    if not 0.25 <= area <= 0.97:
        return None   # a folha ocupa a foto inteira (nada a corrigir) ou não foi encontrada
    approx = cv2.approxPolyDP(c, 0.02 * cv2.arcLength(c, True), True)
    if len(approx) != 4 or not cv2.isContourConvex(approx):
        return None
    return _order_quad(approx) / k


def correct_perspective(gray: np.ndarray) -> tuple[np.ndarray, bool]:
    quad = find_page_quad(gray)
    if quad is None:
        return gray, False
    tl, tr, br, bl = quad
    wdt = int(max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl)))
    hgt = int(max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr)))
    if wdt < 300 or hgt < 300:
        return gray, False
    dst = np.array([[0, 0], [wdt - 1, 0], [wdt - 1, hgt - 1], [0, hgt - 1]], np.float32)
    m = cv2.getPerspectiveTransform(quad.astype(np.float32), dst)
    return cv2.warpPerspective(gray, m, (wdt, hgt), flags=cv2.INTER_CUBIC, borderValue=255), True


def _line_energy(bw: np.ndarray) -> tuple[float, float]:
    """Quantidade de tinta em linhas longas horizontais vs. verticais (linhas do pentagrama)."""
    h, w = bw.shape
    hor = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(30, w // 12), 1)))
    ver = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(30, h // 12))))
    return float(hor.sum()), float(ver.sum())


def _osd_rotation(gray: np.ndarray) -> int | None:
    """Rotação sugerida pelo OSD do Tesseract (só usada se houver texto e confiança suficiente)."""
    import shutil
    import subprocess
    import tempfile
    from pathlib import Path
    if shutil.which("tesseract") is None:
        return None
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "o.png"
        cv2.imwrite(str(p), gray)
        try:
            out = subprocess.run(["tesseract", str(p), "stdout", "--psm", "0"], capture_output=True, text=True,
                                 timeout=60).stdout
        except Exception:
            return None
    rot = re.search(r"Rotate:\s*(\d+)", out)
    conf = re.search(r"Orientation confidence:\s*([\d.]+)", out)
    if rot and conf and float(conf.group(1)) >= 2.0:
        return int(rot.group(1))
    return None


def _rotate90s(img: np.ndarray, deg: int) -> np.ndarray:
    return {90: cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE), 180: cv2.rotate(img, cv2.ROTATE_180),
            270: cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)}.get(deg % 360, img)


def clean_photo(gray: np.ndarray, report: list[str] | None = None) -> np.ndarray:
    """Perspectiva, rotação, iluminação e inclinação. A música tem prioridade: nada é apagado.

    Ordem: (1) recortar e endireitar a folha pelos 4 cantos; (2) rodar 90°/180° se as
    linhas do pentagrama estiverem na vertical (ou se o OSD do texto o indicar com
    confiança); (3) remover sombras; (4) corrigir pequena inclinação.
    """
    report = report if report is not None else []
    gray, warped = correct_perspective(gray)
    if warped:
        report.append("perspectiva corrigida (folha detectada pelos 4 cantos)")
    h, w = gray.shape
    # escala de trabalho: ~2500 px de largura (pentagramas com espaçamento útil)
    scale = 2500.0 / min(w, h) if h < w else 2500.0 / w
    if abs(scale - 1) > 0.05:
        gray = cv2.resize(gray, None, fx=scale, fy=scale,
                          interpolation=cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA)
    # remover sombras / iluminação desigual
    bg = cv2.medianBlur(cv2.dilate(gray, np.ones((7, 7), np.uint8)), 51)
    norm = cv2.divide(gray, bg, scale=255)
    norm = cv2.normalize(norm, None, 0, 255, cv2.NORM_MINMAX)
    _, bw = cv2.threshold(norm, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    hor, ver = _line_energy((bw > 0).astype(np.uint8))
    rot = 0
    if ver > 2.5 * hor and ver > 0:
        rot = 90
        osd = _osd_rotation(cv2.rotate(norm, cv2.ROTATE_90_CLOCKWISE))
        if osd == 180:
            rot = 270
    else:
        osd = _osd_rotation(norm)
        if osd == 180:
            rot = 180
    if rot:
        norm = _rotate90s(norm, rot)
        bw = _rotate90s(bw, rot)
        report.append(f"página rodada {rot}°")
    angle = _skew_angle(bw)
    if abs(angle) > 0.1:
        hh, ww = norm.shape
        m = cv2.getRotationMatrix2D((ww / 2, hh / 2), angle, 1.0)
        norm = cv2.warpAffine(norm, m, (ww, hh), flags=cv2.INTER_CUBIC, borderValue=255)
        report.append(f"inclinação corrigida ({angle:+.1f}°)")
    # papel -> branco puro; a tinta mantém os seus tons (não se binariza a música)
    norm = np.where(norm > 225, 255, norm).astype(np.uint8)
    return norm


MAX_IMAGES = 20
MAX_PIXELS = 60_000_000


def images_to_pdf(images: list[bytes], report: list[str] | None = None) -> bytes:
    if not images:
        raise InputError("Nenhuma imagem recebida.")
    if len(images) > MAX_IMAGES:
        raise InputError(f"Demasiadas fotografias (máximo {MAX_IMAGES} por pedido).")
    doc = pymupdf.open()
    for data in images:
        img = clean_photo(_decode_image(data), report)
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


BLOCKED_HOST_SUFFIXES = (".local", ".internal", ".localhost", ".lan", ".home.arpa")
MAX_REDIRECTS = 5
TOTAL_DEADLINE = 90.0   # segundos por pedido (inclui leitura lenta)


def _host_allowed_private(host: str, allow_private) -> bool:
    if allow_private is True:
        return True
    if isinstance(allow_private, (set, frozenset, list, tuple)):
        return host in allow_private
    return False


def _check_public(url: str, allow_private=False) -> None:
    """Bloqueia esquemas não-HTTP, nomes internos e endereços privados/reservados (SSRF)."""
    parts = urllib.parse.urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise InputError("O endereço tem de começar por http:// ou https://")
    if parts.username or parts.password:
        raise InputError("Endereços com utilizador/palavra-passe não são aceites.")
    host = parts.hostname.lower().rstrip(".")
    if _host_allowed_private(host, allow_private):
        return
    if host == "localhost" or host.endswith(BLOCKED_HOST_SUFFIXES) or "." not in host and ":" not in host:
        raise InputError("Esse endereço aponta para uma rede interna e não é permitido.")
    try:
        infos = socket.getaddrinfo(host, parts.port or (443 if parts.scheme == "https" else 80))
    except (socket.gaierror, UnicodeError) as exc:
        raise InputError(f"Não encontrei o site «{host}».") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if getattr(ip, "ipv4_mapped", None):
            ip = ip.ipv4_mapped
        if not ip.is_global or ip.is_multicast:
            raise InputError("Esse endereço aponta para uma rede interna e não é permitido.")


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    """Valida CADA redirecção antes de ligar (um site público não pode reencaminhar para a rede interna)."""
    max_redirections = MAX_REDIRECTS

    def __init__(self, allow_private):
        super().__init__()
        self.allow_private = allow_private

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        newurl = urllib.parse.urljoin(req.full_url, newurl)
        _check_public(newurl, self.allow_private)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _get(url: str, allow_private=False, timeout: float = 30.0) -> tuple[bytes, str, str]:
    import time
    _check_public(url, allow_private)
    opener = urllib.request.build_opener(_SafeRedirect(allow_private))
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                               "Accept": "application/pdf,image/*,text/html;q=0.8,*/*;q=0.5"})
    t0 = time.monotonic()
    try:
        with opener.open(req, timeout=timeout) as r:
            final = r.geturl()
            _check_public(final, allow_private)
            ctype = r.headers.get("Content-Type", "").lower()
            clen = r.headers.get("Content-Length")
            if clen and clen.isdigit() and int(clen) > MAX_DOWNLOAD:
                raise InputError("O ficheiro é demasiado grande (máximo 60 MB).")
            chunks, size = [], 0
            while True:
                if time.monotonic() - t0 > TOTAL_DEADLINE:
                    raise InputError("O site demorou demasiado a responder.")
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_DOWNLOAD:
                    raise InputError("O ficheiro é demasiado grande (máximo 60 MB).")
                chunks.append(chunk)
            data = b"".join(chunks)
    except InputError:
        raise
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 402, 403):
            raise InputError(f"O site recusou o acesso (HTTP {exc.code}): pode exigir conta, pagamento ou "
                             "aceitação de um aviso. O HERMES não contorna essas protecções.") from exc
        raise InputError(f"O site respondeu com erro HTTP {exc.code}.") from exc
    except Exception as exc:
        raise InputError(f"Não consegui descarregar o endereço ({exc.__class__.__name__}).") from exc
    return data, ctype, final


def download(url: str, allow_private=False, timeout: float = 30.0) -> Downloaded:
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
