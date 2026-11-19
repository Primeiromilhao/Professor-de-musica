"""Integração HERMES: base de dados, mapeamentos, métodos, concertos, segurança, fotos e browser (E2E)."""
from __future__ import annotations

import functools
import http.server
import json
import re
import shutil
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

import pymupdf
import pytest

from violin_annotator.inputs import InputError, _check_public, download, images_to_pdf
from violin_annotator.server import make_server
from violin_annotator.service import parse_pages, process

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"
DB = json.loads((ROOT / "08_DADOS/hermes_training_database_v2.json").read_text(encoding="utf-8"))
CVC_IDS = {c["id"] for c in json.loads((ROOT / "08_DADOS/hermes_cvc_graph_v1.json").read_text(encoding="utf-8"))["competencies"]}
LIB = json.loads((ROOT / "08_DADOS/hermes_biblioteca_mestres_v1.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- base de dados / mapeamentos

def test_migration_is_applied_and_idempotent():
    r = subprocess.run([sys.executable, str(ROOT / "tools/hermes_db_migrate.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_no_invented_measures():
    for c in DB["concerts"]:
        assert c["mappingStatus"] == "PENDING_SCORE_MAPPING"
        for s in c["sessions"]:
            ex = s["excerpt"]
            if ex["measures"]:
                assert ex["edition"], f"{s['id']}: compassos sem edição confirmada"
            else:
                assert ex["status"] == "PENDING_SCORE_MAPPING"
            assert "needs_score_mapping" not in json.dumps(s)


def test_verified_lessons_point_to_existing_pages():
    for mid, info in DB["methodLessons"].items():
        src = ROOT / info["source"]
        assert info["fileAvailable"] == src.exists()
        for les in info["lessons"]:
            ver = les.get("verification", {})
            if ver.get("status") == "VERIFIED_PDF_PAGE":
                n = pymupdf.open(str(src)).page_count
                assert 1 <= les["pdfPage"] <= n and (les.get("pageEnd") or les["pdfPage"]) <= n
                assert ver["evidence"]


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract não instalado")
@pytest.mark.parametrize("lesson,word", [("OP1B4_10", "Sixths"), ("OP1B4_12", "Tenths"), ("OP1B4_21", "Harmonics"),
                                         ("OP1B4_23", "Thirds")])
def test_corrected_pages_confirmed_by_ocr(lesson, word, tmp_path):
    les = next(l for l in DB["methodLessons"]["SEVCIK_OP1_B4"]["lessons"] if l["id"] == lesson)
    page = pymupdf.open(str(ROOT / "methods/Sevcik_Op1_Book4.pdf"))[les["pdfPage"] - 1]
    page.get_pixmap(dpi=150, colorspace=pymupdf.csGRAY).save(str(tmp_path / "p.png"))
    txt = subprocess.run(["tesseract", str(tmp_path / "p.png"), "stdout", "--psm", "4"], capture_output=True, text=True).stdout
    assert word.lower() in txt.lower()


def test_session_support_pages_match_lessons():
    lessons = {(m, l["id"]): l for m, i in DB["methodLessons"].items() for l in i["lessons"]}
    for c in DB["concerts"]:
        for s in c["sessions"]:
            for sup in s["support"]:
                les = lessons.get((sup["method"], sup.get("lessonId")))
                if les:
                    assert sup.get("pdfPage") == les["pdfPage"] and sup.get("pageEnd") == les.get("pageEnd")


def test_sevcik_first_philosophy_preserved():
    for c in DB["concerts"]:
        for s in c["sessions"]:
            assert s["support"][0]["method"].startswith("SEVCIK"), f"{c['id']}/{s['id']}"


def test_competency_links_are_valid():
    comp_ids = {c["id"] for c in DB["competencyMap"]}
    for label in ("Afinação", "Ritmo", "Arco", "Mão esquerda", "Mudanças de posição", "Coordenação", "Som", "Fraseado",
                  "Musicalidade", "Ouvido interno", "Velocidade", "Articulação", "Interpretação", "Consistência", "Autonomia"):
        assert label in {c["label"] for c in DB["competencyMap"]}
    for c in DB["competencyMap"]:
        assert set(c["cvc"]) <= CVC_IDS
    for conc in DB["concerts"]:
        for s in conc["sessions"]:
            assert s["competencies"] and set(s["competencies"]) <= comp_ids
            assert set(s["cvc"]) <= CVC_IDS
            assert s["studyCycle"][0] == "trecho" and s["studyCycle"][-1] == "retorno"


def test_profile_authority_is_teacher():
    sch = DB["studentProfileSchema"]
    assert sch["authority"] == "professor" and "nao_avaliado" in sch["statuses"]
    assert "não é uma nota" in DB["evidenceSchema"]["rule"]


def test_key_concerts_present_with_sessions():
    ids = {c["id"]: c for c in DB["concerts"]}
    for cid, key in (("RIEDING_OP35", "Si menor"), ("SEITZ_OP22", "Ré maior"), ("VIVALDI_RV356", "Lá menor")):
        assert ids[cid]["tonality"] == key and len(ids[cid]["sessions"]) == 3
        assert ids[cid]["score"]["sourcePage"].startswith("https://imslp.org/")


def test_masters_library_is_derived_not_invented():
    subprocess.run([sys.executable, str(ROOT / "tools/build_masters_library.py")], check=True, capture_output=True)
    lib = json.loads((ROOT / "08_DADOS/hermes_biblioteca_mestres_v1.json").read_text(encoding="utf-8"))
    assert lib == LIB, "biblioteca desactualizada: correr tools/build_masters_library.py"
    lesson_ids = {l["id"] for i in DB["methodLessons"].values() for l in i["lessons"]}
    for m in lib["methods"]:
        for e in m["exercises"]:
            assert e["lessonId"] in lesson_ids
        assert (m["localPdf"] is None) == (m["status"] == "SEM_PDF_LOCAL")
    for t in (x for x in lib["masters"] if x["type"] == "professor_referencia"):
        assert t["status"] == "PENDENTE_CURADORIA" and t["materials"] == []
    for p in lib["problems"]:
        assert "NÃO é uma rota validada" in p["observedBasis"] and p["curatedRoutes"] == []


# ---------------------------------------------------------------- integração estática do HERMES

def test_hermes_html_references_existing_files():
    html = (ROOT / "hermes.html").read_text(encoding="utf-8-sig")
    refs = re.findall(r'(?:src|href)="([^"?]+)', html)
    for r in refs:
        assert (ROOT / r).exists(), r
    for needed in ("hermes_score_viewer.js", "hermes_study_store.js", "hermes_dedilhado.js", "hermes_study_progression_ui.js"):
        assert needed in html


def test_viewer_is_safe_and_local():
    js = (ROOT / "hermes_score_viewer.js").read_text(encoding="utf-8")
    assert "isEvalSupported: false" in js            # mitigação CVE-2024-4367
    assert (ROOT / "vendor/pdfjs-3.11.174/pdf.min.js").exists()
    assert (ROOT / "vendor/pdfjs-3.11.174/standard_fonts").is_dir()
    ui = (ROOT / "hermes_training_ui_v2.js").read_text(encoding="utf-8")
    assert "HERMES_VIEWER.open" in ui and "location.href=new URL(b.pdf" not in ui


# ---------------------------------------------------------------- segurança

@pytest.mark.parametrize("url", ["http://127.0.0.1/x.pdf", "http://10.0.0.5/x.pdf", "http://169.254.169.254/latest/meta-data/",
                                 "http://[::1]/x.pdf", "http://localhost:8000/x.pdf", "http://intranet/x.pdf",
                                 "http://metadata.google.internal/x", "file:///etc/passwd", "http://user:pw@example.org/x.pdf",
                                 "http://[::ffff:127.0.0.1]/x.pdf", "http://0.0.0.0/x.pdf"])
def test_ssrf_targets_blocked(url):
    with pytest.raises(InputError):
        _check_public(url)


class _Redirect(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/redir":
            self.send_response(302)
            self.send_header("Location", "http://10.255.255.1/segredo.pdf")
            self.end_headers()
        elif self.path == "/grande":
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Length", str(500 * 1024 * 1024))
            self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def redirector():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Redirect)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def test_redirect_to_internal_network_blocked_before_connecting(redirector):
    with pytest.raises(InputError, match="rede interna"):
        download(redirector + "/redir", allow_private={"127.0.0.1"}, timeout=5)


def test_oversized_download_rejected_by_header(redirector):
    with pytest.raises(InputError, match="grande"):
        download(redirector + "/grande", allow_private={"127.0.0.1"}, timeout=5)


def test_image_bomb_rejected():
    import struct
    import zlib
    ihdr = struct.pack(">IIBBBBB", 50000, 50000, 8, 0, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr + struct.pack(">I", zlib.crc32(b"IHDR" + ihdr))
    with pytest.raises(InputError, match="demasiado grande"):
        images_to_pdf([png])


def test_too_many_photos_rejected():
    with pytest.raises(InputError):
        images_to_pdf([b"x"] * 21)


def test_pages_parameter():
    assert parse_pages("", 10) is None and parse_pages("3", 10) == [2] and parse_pages("2-4,7", 10) == [1, 2, 3, 6]
    with pytest.raises(InputError):
        parse_pages("8-12", 10)


def test_fingering_only_requested_pages():
    r = process(files=[("wohl.pdf", (ROOT / "methods/Wohlfahrt_Op45_Book1.pdf").read_bytes(), "application/pdf")], pages="3")
    assert r.ok and any("Páginas analisadas: 3" in s for s in r.summary)
    assert r.validation["status"] in ("NAO_VALIDADO", "PARCIALMENTE_CORROBORADO") and r.validation["teacher_validated"] is False


@pytest.fixture(scope="module")
def api():
    srv = make_server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


@pytest.mark.parametrize("path", ["/.git/config", "/.gitignore", "/tools/hermes_db_migrate.py", "/violin_annotator/server.py",
                                  "/%2Egit/config"])
def test_static_server_hides_internal_files(api, path):
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(api + path)
    assert e.value.code == 404


# ---------------------------------------------------------------- validação honesta do dedilhado

def test_identification_is_not_validation():
    r = process(files=[("w.pdf", (FIX / "wohlfahrt_no1_other_edition.pdf").read_bytes(), "application/pdf")])
    v = r.validation
    assert v["identification"]["identified"] and v["teacher_validated"] is False
    assert v["status"] == "PARCIALMENTE_CORROBORADO" and v["referenced_notes"] < v["total_notes"]
    assert r.summary[0].startswith("ESTADO DO DEDILHADO:") and "100%" not in " ".join(r.summary)
    assert "proposta automática" in pymupdf.open(stream=r.pdf, filetype="pdf")[0].get_text()


def test_no_reference_means_not_validated():
    r = process(files=[("s.pdf", (FIX / "shifting_passage.pdf").read_bytes(), "application/pdf")])
    assert r.validation["status"] == "NAO_VALIDADO" and r.validation["label"] == "DEDILHADO NÃO VALIDADO"


# ---------------------------------------------------------------- fotografias

@pytest.mark.parametrize("name,ctype,expect", [("foto_perspectiva.jpg", "image/jpeg", "perspectiva"),
                                               ("foto_rodada_90.png", "image/png", "rodada 90")])
def test_photo_geometry_corrections(name, ctype, expect):
    r = process(files=[(name, (FIX / name).read_bytes(), ctype)])
    assert r.ok and expect in r.summary[0]
    assert r.validation["identification"]["identified"]


def test_multiple_photos_become_multiple_pages():
    data = (FIX / "foto_wohlfahrt_no1.jpg").read_bytes()
    pdf = images_to_pdf([data, data])
    assert pymupdf.open(stream=pdf, filetype="pdf").page_count == 2


# ---------------------------------------------------------------- navegador (E2E)

def _have_playwright() -> bool:
    if shutil.which("node") is None:
        return False
    r = subprocess.run(["node", "-e", "require('playwright')"], capture_output=True)
    return r.returncode == 0


class _Static(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


@pytest.mark.skipif(not _have_playwright(), reason="node/playwright indisponível")
def test_browser_end_to_end(tmp_path):
    srv = make_server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    static = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Static, directory=str(ROOT)))
    threading.Thread(target=static.serve_forever, daemon=True).start()
    try:
        r = subprocess.run(["node", str(ROOT / "tests/e2e/hermes_e2e.js"), f"http://127.0.0.1:{srv.server_port}",
                            f"http://127.0.0.1:{static.server_port}", str(tmp_path)],
                           capture_output=True, text=True, timeout=900)
    finally:
        srv.shutdown()
        static.shutdown()
    rows = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
    failed = [x for x in rows if not x["ok"]]
    assert rows and not failed, failed or r.stderr[-2000:]
    assert len(rows) >= 25
