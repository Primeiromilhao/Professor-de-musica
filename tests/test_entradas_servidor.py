"""Testes das entradas (PDF, foto, link) e do servidor: a resposta é SEMPRE um PDF."""
from __future__ import annotations

import base64
import functools
import http.server
import json
import threading
import urllib.request
import uuid
from pathlib import Path

import pymupdf
import pytest

from violin_annotator.inputs import InputError, download, find_pdf_links, images_to_pdf, sniff_kind
from violin_annotator.server import make_server
from violin_annotator.service import process

FIX = Path(__file__).resolve().parent / "fixtures"
PHOTO = FIX / "foto_wohlfahrt_no1.jpg"
SCALE = FIX / "g_major_scale.pdf"


def test_sniff_kind():
    assert sniff_kind(SCALE.read_bytes()) == "pdf"
    assert sniff_kind(PHOTO.read_bytes()) == "image"
    assert sniff_kind(b"<!DOCTYPE html><html>") == "html"


def test_find_pdf_links_prefers_violin_part():
    html = ('<a href="/x/score.pdf">Full score (piano)</a> <a href="parts/violin.pdf">Violin part</a>'
            '<a href="page.html">outra</a> <iframe src="viewer/ficheiro.pdf"></iframe>')
    links = find_pdf_links(html, "https://exemplo.org/obra/")
    assert links[0] == "https://exemplo.org/obra/parts/violin.pdf"
    assert "https://exemplo.org/x/score.pdf" in links and all(".pdf" in u for u in links)


def test_private_addresses_are_blocked():
    with pytest.raises(InputError):
        download("http://127.0.0.1:9/qualquer.pdf")
    with pytest.raises(InputError):
        download("ftp://exemplo.org/a.pdf")


def test_photo_becomes_straight_clean_pdf():
    pdf = images_to_pdf([PHOTO.read_bytes()])
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    assert len(doc) == 1 and doc[0].rect.width == 595


def test_photo_full_cycle_identifies_piece():
    r = process(files=[("foto.jpg", PHOTO.read_bytes(), "image/jpeg")])
    assert r.ok
    assert any("Wohlfahrt" in s for s in r.summary)
    assert pymupdf.open(stream=r.pdf, filetype="pdf").page_count == 2   # página + legenda


def test_always_returns_pdf_even_on_garbage():
    r = process(files=[("lixo.pdf", b"isto nao e um pdf", "application/pdf")])
    assert not r.ok and r.pdf.startswith(b"%PDF")
    assert "Não foi possível" in pymupdf.open(stream=r.pdf, filetype="pdf")[0].get_text()
    blank = pymupdf.open()
    blank.new_page()
    r2 = process(files=[("vazio.pdf", blank.tobytes(), "application/pdf")])
    assert not r2.ok and r2.pdf.startswith(b"%PDF")
    assert pymupdf.open(stream=r2.pdf, filetype="pdf").page_count == 2   # original + explicação
    r3 = process()
    assert not r3.ok and r3.pdf.startswith(b"%PDF")


@pytest.fixture(scope="module")
def servers():
    api = make_server("127.0.0.1", 0, allow_private_urls=True)
    threading.Thread(target=api.serve_forever, daemon=True).start()
    site = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(_QuietHandler, directory=str(FIX)))
    threading.Thread(target=site.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{api.server_port}", f"http://127.0.0.1:{site.server_port}"
    api.shutdown()
    site.shutdown()


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/pagina.html":
            body = b'<html><body><a href="g_major_scale.pdf">Escala - violino (PDF)</a></body></html>'
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def log_message(self, *a):
        pass


def _multipart(fields: dict, files: list[tuple[str, str, bytes, str]]) -> tuple[bytes, str]:
    b = uuid.uuid4().hex
    out = []
    for k, v in fields.items():
        out.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    for field, name, data, ctype in files:
        out.append(f'--{b}\r\nContent-Disposition: form-data; name="{field}"; filename="{name}"\r\n'
                   f'Content-Type: {ctype}\r\n\r\n'.encode() + data + b"\r\n")
    out.append(f"--{b}--\r\n".encode())
    return b"".join(out), f"multipart/form-data; boundary={b}"


def _post(url, body, ctype):
    req = urllib.request.Request(url, data=body, headers={"Content-Type": ctype}, method="POST")
    with urllib.request.urlopen(req, timeout=300) as r:
        info = json.loads(base64.b64decode(r.headers["X-Resumo"]).decode())
        return r.read(), r.headers, info


def test_server_health_and_static(servers):
    api, _ = servers
    with urllib.request.urlopen(api + "/api/saude") as r:
        assert json.load(r)["ok"]
    with urllib.request.urlopen(api + "/") as r:
        assert b"hermes_dedilhado.js" in r.read()


def test_server_pdf_upload(servers):
    api, _ = servers
    body, ctype = _multipart({"perfil": "tecnico"}, [("ficheiro", "escala.pdf", SCALE.read_bytes(), "application/pdf")])
    pdf, headers, info = _post(api + "/api/dedilhado", body, ctype)
    assert headers["Content-Type"] == "application/pdf" and pdf.startswith(b"%PDF")
    assert "escala_dedilhado.pdf" in headers["Content-Disposition"]
    assert info["ok"] and headers["Access-Control-Allow-Origin"] == "*"


def test_server_link_to_web_page_with_pdf(servers):
    api, site = servers
    body, ctype = _multipart({"url": site + "/pagina.html"}, [])
    pdf, headers, info = _post(api + "/api/dedilhado", body, ctype)
    assert info["ok"] and pdf.startswith(b"%PDF")
    assert any("Descarregado de" in s and "g_major_scale.pdf" in s for s in info["resumo"])


def test_server_link_error_still_pdf(servers):
    api, site = servers
    body, ctype = _multipart({"url": site + "/nao_existe.pdf"}, [])
    pdf, headers, info = _post(api + "/api/dedilhado", body, ctype)
    assert not info["ok"] and pdf.startswith(b"%PDF")
