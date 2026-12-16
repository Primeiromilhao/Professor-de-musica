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
        if r.startswith(("http://", "https://")):
            continue                     # bibliotecas externas (ex.: Tone.js na CDN)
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
def test_browser_end_to_end(tmp_path, monkeypatch):
    import violin_annotator.server as srvmod
    # a biblioteca e o progresso do E2E não podem ficar nas pastas reais (senão a corrida seguinte já tem partitura)
    monkeypatch.setattr(srvmod, "LIB_DIR", tmp_path / "lib")
    monkeypatch.setattr(srvmod, "DATA_DIR", tmp_path / "dados")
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
    assert len(rows) >= 33


# ---------------------------------------------------------------- partituras reais: violino + piano, notas ocas

def test_piano_staves_are_not_fingered():
    from violin_annotator.omr import extract_score
    s = extract_score(str(FIX / "violino_piano_baixo.pdf"))
    assert len(s.staves) == 1 and s.key_fifths == 1          # só a pauta do violino; Sol maior
    assert [n.name for n in s.notes][:6] == ["G4", "A4", "B4", "C5", "D5", "E5"] and len(s.notes) == 28
    assert any("várias pautas" in w for w in s.warnings)


def test_half_and_whole_notes_on_staff_lines():
    from violin_annotator.omr import extract_score
    s = extract_score(str(FIX / "violino_piano.pdf"))
    assert len(s.notes) == 28 and s.key_fifths == 2
    durs = [n.duration for n in s.notes]
    assert durs.count(2.0) == 2 and durs.count(4.0) == 2


def test_out_of_range_note_does_not_abort(monkeypatch, tmp_path):
    import copy
    import violin_annotator.pipeline as pl
    from violin_annotator.omr import extract_score as real
    def fake(*a, **k):
        s = real(*a, **k)
        bad = copy.deepcopy(s.notes[3]); bad.id = 9999; bad.midi = 40      # Mi2: impossível no violino
        s.notes.insert(4, bad)
        return s
    monkeypatch.setattr(pl, "extract_score", fake)
    r = pl.run(str(FIX / "g_major_scale.pdf"), str(tmp_path))
    assert Path(r.annotated_pdf).exists()
    assert any("fora da tessitura" in l for l in r.summary)


# ---------------------------------------------------------------- duas propostas, trecho, corda ao lado do dedo

def test_two_proposals_comfortable_and_school():
    r = process(files=[("w.pdf", (FIX / "wohlfahrt_no1_other_edition.pdf").read_bytes(), "application/pdf")],
                variantes=["confortavel", "escola"])
    assert r.ok and [v["id"] for v in r.variants] == ["confortavel", "escola"]
    assert r.variants[0]["label"] == "Mais confortável"
    assert r.variants[1]["label"] == "Escola / época (romântico)"          # época da referência identificada
    for v in r.variants:
        assert v["pdf"].startswith(b"%PDF") and v["validation"]["teacher_validated"] is False
        assert v["filename"].endswith(f"_dedilhado_{v['id']}.pdf")


def test_school_without_reference_says_so():
    r = process(files=[("s.pdf", (FIX / "shifting_passage.pdf").read_bytes(), "application/pdf")], variantes=["escola"])
    assert "época não identificada" in r.variants[0]["label"]
    assert any("Nenhum dedilhado de referência" in l for l in r.variants[0]["summary"])


def test_selection_annotates_only_excerpt_but_analyses_all():
    full = process(files=[("s.pdf", (FIX / "shifting_passage.pdf").read_bytes(), "application/pdf")], variantes=["confortavel"])
    sel = process(files=[("s.pdf", (FIX / "shifting_passage.pdf").read_bytes(), "application/pdf")], variantes=["confortavel"],
                  trecho='[{"pagina":1,"x0":0.0,"y0":0.0,"x1":0.45,"y1":0.3}]')
    nf, ns = full.variants[0]["validation"]["total_notes"], sel.variants[0]["validation"]["total_notes"]
    assert 0 < ns < nf
    assert any("Trecho seleccionado" in l and "música inteira" in l for l in sel.variants[0]["summary"])
    with pytest.raises(Exception):
        from violin_annotator.service import parse_selection
        parse_selection('[{"pagina":1,"x0":0.1,"y0":0.1,"x1":0.1,"y1":0.1}]')


def test_finger_with_roman_string_and_string_lines():
    r = process(files=[("w.pdf", (FIX / "wohlfahrt_no1_other_edition.pdf").read_bytes(), "application/pdf")],
                variantes=["confortavel"])
    page = pymupdf.open(stream=r.variants[0]["pdf"], filetype="pdf")[0]
    words = [w[4] for w in page.get_text("words")]
    assert {"I", "II", "III", "IV"} & set(words)                         # cordas em numeração romana
    dashed = [d for d in page.get_drawings() if d.get("dashes") and d["dashes"] not in ("[] 0", "")]
    assert len(dashed) >= 3                                              # linhas pontilhadas de corda


def test_string_lines_cover_runs_on_one_string():
    from violin_annotator.annotate import NoteAnnotation
    from violin_annotator.model import Note
    from violin_annotator.pipeline import _string_lines
    notes = [Note(id=i, page=0, staff=0, measure=0, x=100 + 40 * i, y=50, head_w=10, head_h=8, step="C", octave=5,
                  alter=0, midi=72, duration=0.5) for i in range(9)]
    strings = [2, 2, 2, 2, 2, 1, 1, 2, 2]                                 # 5 na Lá, 2 na Ré, 2 na Lá
    anns = [NoteAnnotation(note=n, finger=1, string=s) for n, s in zip(notes, strings)]
    lines = _string_lines(anns, notes, None)
    assert len(lines) == 1 and lines[0]["string"] == 2 and lines[0]["note_ids"] == [0, 1, 2, 3, 4]
    assert all(a.in_string_line for a in anns[:5]) and not any(a.in_string_line for a in anns[5:])


def test_api_json_returns_each_proposal(api):
    import base64, uuid
    b = uuid.uuid4().hex
    body = (f'--{b}\r\nContent-Disposition: form-data; name="variantes"\r\n\r\nconfortavel,escola\r\n'
            f'--{b}\r\nContent-Disposition: form-data; name="formato"\r\n\r\njson\r\n'
            f'--{b}\r\nContent-Disposition: form-data; name="ficheiro"; filename="s.pdf"\r\nContent-Type: application/pdf\r\n\r\n').encode() \
        + (FIX / "shifting_passage.pdf").read_bytes() + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(api + "/api/dedilhado", data=body, method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=300) as r:
        j = json.load(r)
    assert j["ok"] and [v["id"] for v in j["variantes"]] == ["confortavel", "escola"]
    for v in j["variantes"]:
        assert base64.b64decode(v["pdf_base64"]).startswith(b"%PDF") and v["validacao"]["label"]


# ---------------------------------------------------------------- Escalas: o loop não perde notas

def _escalas_assets(tmp):
    """Tone.js e VexFlow das mesmas versões, do registo npm (para o ensaio sem CDN)."""
    if shutil.which("npm") is None:
        return None
    out = {}
    for pkg, rel in (("tone@14.8.49", "package/build/Tone.js"), ("vexflow@4.2.2", "package/build/cjs/vexflow.js")):
        d = tmp / pkg.split("@")[0]
        d.mkdir()
        r = subprocess.run(["npm", "pack", pkg, "--silent"], cwd=d, capture_output=True, text=True, timeout=180)
        tgz = list(d.glob("*.tgz"))
        if r.returncode or not tgz:
            return None
        subprocess.run(["tar", "xzf", tgz[0].name], cwd=d, check=True)
        out[pkg.split("@")[0]] = d / rel
    import math, struct, wave
    w = wave.open(str(tmp / "beep.wav"), "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
    w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * 440 * i / 22050))) for i in range(8820)))
    w.close()
    out["beep"] = tmp / "beep.wav"
    return out


@pytest.mark.skipif(not _have_playwright(), reason="node/playwright indisponível")
@pytest.mark.parametrize("cfg", [
    {"aba": "maior", "tipo": "maior", "tonica": "G", "oitavas": 1, "figura": 2, "bpm": 240, "repetir": True,
     "contagem": False, "metronomo": False, "bordao": False},
    {"aba": "maior", "tipo": "maior", "tonica": "G", "oitavas": 2, "figura": 4, "bpm": 60, "repetir": True,
     "contagem": True, "metronomo": True, "bordao": True},
])
def test_escalas_loop_keeps_every_note_and_restarts_on_time(tmp_path, cfg):
    assets = _escalas_assets(tmp_path)
    if not assets:
        pytest.skip("sem acesso ao registo npm para Tone.js/VexFlow")
    static = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Static, directory=str(ROOT)))
    threading.Thread(target=static.serve_forever, daemon=True).start()
    try:
        r = subprocess.run(["node", str(ROOT / "tests/e2e/escalas_loop.js"), f"http://127.0.0.1:{static.server_port}",
                            str(assets["tone"]), str(assets["vexflow"]), str(assets["beep"]), json.dumps(cfg), "16000" if cfg["bpm"] > 100 else "26000"],
                           capture_output=True, text=True, timeout=120)
    finally:
        static.shutdown()
    data = json.loads([l for l in r.stdout.splitlines() if l.startswith("{")][0])
    notes = data["notes"]
    assert not data["errors"] and data["stopped"]
    longest = max(n["d"] for n in notes)
    L = next(i for i, n in enumerate(notes) if n["d"] >= longest - 1e-6) + 1      # termina na nota final
    first = [n["m"] for n in notes[:L]]
    passes = len(notes) // L
    assert passes >= 2
    for k in range(1, passes):
        seq = notes[k * L:(k + 1) * L]
        assert [n["m"] for n in seq] == first                                    # nenhuma nota perdida
        prev = notes[k * L - 1]
        assert abs(seq[0]["t"] - (prev["t"] + prev["d"])) < 0.005               # recomeça quando a última acaba


# ---------------------------------------------------------------- Plano de estudo + professor que ouve

def test_plan_whole_piece_recommends_exact_verified_lessons():
    from violin_annotator.plan import analyze
    r = analyze(str(FIX / "shifting_passage.pdf"))
    assert r["mode"] == "inteira" and r["key"] == "Lá maior" and r["notes_analysed"] == 36
    ex = [p for p in r["plan"] if p["kind"] == "exercicio" and p["status"] == "OK"]
    ids = [p["lessonId"] for p in ex]
    assert "OP1B2_POS5" in ids and "OP1B3_MUDANCAS" in ids            # 5.ª posição e mudanças detectadas
    assert all(p["page"] and p["why"] for p in ex)                    # página exacta + porquê
    assert r["plan"][0]["kind"] == "escala" and "escalas.html?aba=completa&tonica=A" in r["plan"][0]["link"]
    assert r["plan"][-1]["kind"] == "retorno"


def test_plan_excerpt_excludes_rest_of_music():
    from violin_annotator.plan import analyze
    full = analyze(str(FIX / "wohlfahrt_no1_other_edition.pdf"))
    part = analyze(str(FIX / "wohlfahrt_no1_other_edition.pdf"), [{"pagina": 1, "x0": 0, "y0": 0.1, "x1": 0.5, "y1": 0.22}])
    assert part["mode"] == "trecho" and 0 < part["notes_analysed"] < full["notes_analysed"] // 3
    assert len(part["expected"]) == part["notes_analysed"]


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract não instalado")
@pytest.mark.parametrize("pdf,page,word", [("Sevcik_Op1_Book2.pdf", 15, "Position"), ("Sevcik_Op1_Book3.pdf", 17, "Changing")])
def test_new_position_lessons_confirmed_by_ocr(pdf, page, word, tmp_path):
    pymupdf.open(str(ROOT / "methods" / pdf))[page - 1].get_pixmap(dpi=150, colorspace=pymupdf.csGRAY).save(str(tmp_path / "p.png"))
    txt = subprocess.run(["tesseract", str(tmp_path / "p.png"), "stdout", "--psm", "4"], capture_output=True, text=True).stdout
    assert word.lower() in txt.lower()


def test_listening_teacher_clean_performance_has_no_false_errors():
    sys.path.insert(0, str(ROOT / "tests"))
    from audio_synth import synth
    from violin_annotator.evaluate import evaluate
    from violin_annotator.plan import analyze
    exp = analyze(str(FIX / "shifting_passage.pdf"))["expected"]
    s = evaluate(synth([(e["midi"], e["seconds"]) for e in exp]), exp)["summary"]
    assert s["in_tune"] == s["expected"] == 36 and s["wrong"] == s["out_of_tune"] == s["missing"] == s["extra"] == 0


def test_listening_teacher_finds_wrong_out_of_tune_and_flat_trend():
    from violin_annotator.evaluate import evaluate
    from violin_annotator.plan import analyze
    exp = analyze(str(FIX / "shifting_passage.pdf"))["expected"]
    r = evaluate((FIX / "gravacao_passagem_com_erros.wav").read_bytes(), exp)
    s = r["summary"]
    assert s["wrong"] == 1 and s["out_of_tune"] == 1
    assert any("errada" in x and exp[3]["name"] in x for x in r["melhorar"])
    assert any("+42" in x or "+41" in x or "+43" in x for x in r["melhorar"])
    assert any(t["group"].startswith("dedo 4") and t["direction"] == "baixo" for t in r["trends"])
    assert any("Hipótese" in x for x in r["evoluir"]) and "harmónicos" in " ".join(r["nao_avaliado"])


def test_plan_and_evaluate_apis(api):
    import uuid
    def post(path, parts):
        b = uuid.uuid4().hex
        body = b"".join((f'--{b}\r\nContent-Disposition: form-data; name="{k}"' +
                         (f'; filename="{fn}"\r\nContent-Type: {ct}\r\n\r\n' if fn else '\r\n\r\n')).encode() + v + b"\r\n"
                        for k, v, fn, ct in parts) + f"--{b}--\r\n".encode()
        req = urllib.request.Request(api + path, data=body, method="POST",
                                     headers={"Content-Type": f"multipart/form-data; boundary={b}"})
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r)
    plan = post("/api/plano", [("ficheiro", (FIX / "shifting_passage.pdf").read_bytes(), "s.pdf", "application/pdf")])
    assert plan["ok"] and plan["expected"] and plan["plan"]
    ev = post("/api/avaliar", [("ficheiro", (FIX / "gravacao_passagem_com_erros.wav").read_bytes(), "g.wav", "audio/wav"),
                               ("esperado", json.dumps(plan["expected"]).encode(), None, None)])
    assert ev["ok"] and ev["summary"]["wrong"] == 1
    bad = post("/api/avaliar", [("ficheiro", b"nada", "g.wav", "audio/wav"), ("esperado", b"[]", None, None)])
    assert not bad["ok"] and bad["mensagem"]


def test_school_routes_progress_library_and_omr(api, tmp_path, monkeypatch):
    import base64
    import violin_annotator.server as srv
    monkeypatch.setattr(srv, "DATA_DIR", tmp_path / "dados")
    monkeypatch.setattr(srv, "LIB_DIR", tmp_path / "lib")
    def call(path, data=None, ctype="application/json"):
        req = urllib.request.Request(api + path, data=data, method="POST" if data is not None else "GET",
                                     headers={"Content-Type": ctype} if data is not None else {})
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r)
    assert call("/api/estado")["omr"] is True
    assert call("/api/progresso", json.dumps({"nivel": "N1", "atualizado": "x"}).encode())["ok"]
    assert call("/api/progresso")["nivel"] == "N1"
    assert call("/api/biblioteca?id=paganini_16", (FIX / "g_major_scale.pdf").read_bytes(), "application/pdf")["ok"]
    assert "paganini_16" in call("/api/biblioteca")["ids"]
    with pytest.raises(urllib.error.HTTPError) as e:
        call("/api/biblioteca?id=x", b"nao e pdf", "application/pdf")
    assert e.value.code == 400
    png = pymupdf.open(str(FIX / "g_major_scale.pdf"))[0].get_pixmap(dpi=150, clip=pymupdf.Rect(30, 40, 580, 170)).tobytes("png")
    r = call("/api/omr", json.dumps({"img": "data:image/png;base64," + base64.b64encode(png).decode()}).encode())
    assert r["ok"] and "<score-partwise" in r["xml"] and r["xml"].count("<note") >= 20


# ---------------------------------------------------------------- Professor que ouve: violino REAL, bom vs ruim

def test_professor_ouve_violino_real_bom_e_ruim(tmp_path):
    if shutil.which("npm") is None or shutil.which("ffmpeg") is None:
        pytest.skip("sem npm/ffmpeg")
    r = subprocess.run(["npm", "pack", "tonejs-instrument-violin-mp3@1.1.1", "--silent"], cwd=tmp_path,
                       capture_output=True, text=True, timeout=180)
    tgz = list(tmp_path.glob("*.tgz"))
    if r.returncode or not tgz:
        pytest.skip("sem acesso ao registo npm para as amostras de violino")
    subprocess.run(["tar", "xzf", tgz[0].name], cwd=tmp_path, check=True)
    subprocess.run([sys.executable, str(ROOT / "tests/violino_real.py"), str(tmp_path / "package") + "/", str(tmp_path)],
                   check=True, timeout=300)
    from violin_annotator.evaluate import evaluate
    exp = json.loads((tmp_path / "esperado.json").read_text())
    bom = evaluate((tmp_path / "violinista_bom.wav").read_bytes(), exp)
    assert bom["summary"]["in_tune"] == 15 and not bom["trends"] and not bom["rhythm"]["irregular_notes"]
    ruim = evaluate((tmp_path / "violinista_ruim.wav").read_bytes(), exp)
    s = ruim["summary"]
    assert s["wrong"] == 1 and s["missing"] == 1 and s["out_of_tune"] >= 1
    rows = {(n["name"], n["status"]) for n in ruim["notes"]}
    assert ("F#5", "errada") in rows and ("C5", "em falta") in rows
    e4 = next(n for n in ruim["notes"] if n["name"] == "E4")
    assert 35 <= e4["cents"] <= 60                                        # Mi4 +45 cents
    assert any(t["group"].startswith("dedo 3") and t["direction"] == "baixo" for t in ruim["trends"])
    assert ruim["rhythm"]["irregular_notes"] >= 2


# ---------------------------------------------------------------- Só o exercício pedido (zona dentro da página)

def test_zonas_de_exercicio_coerentes_e_usadas_no_plano():
    z = json.loads((ROOT / "08_DADOS/exercise_zones.json").read_text(encoding="utf-8"))["pdfs"]
    for pdf, zones in z.items():
        assert (ROOT / pdf).exists()
        ns = [x["n"] for x in zones]
        assert ns == sorted(set(ns))
        for x in zones:
            assert 0 <= x["y0"] < 1 and 0 < x["y1"] <= 1
            assert x.get("pageEnd", x["page"]) >= x["page"]
            if "pageEnd" not in x:
                assert x["y1"] > x["y0"]
    # n.º 24 do Op. 1 L. 2 começa no topo da p. 29 (confirmado visualmente: «24. Exercises in the 1st and 4th Positions»)
    assert {"n": 24, "page": 29, "y0": 0.022, "y1": 0.741} in z["methods/Sevcik_Op1_Book2.pdf"]
    from violin_annotator.plan import _first_exercise
    assert _first_exercise("methods/Sevcik_Op1_Book2.pdf", 29, 35)["n"] == 24
    assert _first_exercise("methods/Sevcik_Op2_Part1.pdf", 15, 20) is None          # sem zona: página inteira


# ---------------------------------------------------------------- Escola Paganini: 24 Caprichos dentro do HERMES e trechos

def test_paganini_24_caprichos_e_trechos_prontos():
    import pymupdf
    d = json.loads((ROOT / "08_DADOS/paganini_caprichos.json").read_text(encoding="utf-8"))
    caps = {c["capricho"]: c for c in d["caprichos"]}
    assert sorted(caps) == list(range(1, 25)) and "archive.org" in d["fonte"]["url"]
    assert sorted(c["ordemFischer"] for c in caps.values()) == list(range(1, 25))
    assert caps[16]["ordemFischer"] == 1 and caps[24]["ordemFischer"] == 24        # «Nº 1 (Nº 16)» na edição
    for c in caps.values():
        doc = pymupdf.open(ROOT / c["pdf"])
        assert len(doc) == c["paginas"] >= 1
    t = json.loads((ROOT / "08_DADOS/paganini_trechos.json").read_text(encoding="utf-8"))["16"]
    db = json.loads((ROOT / "08_DADOS/hermes_training_database_v2.json").read_text(encoding="utf-8"))
    lessons = {l["id"] for m in db["methodLessons"].values() for l in m["lessons"]}
    assert t["tonalidade"] == [-2, "menor"] and 3 <= len(t["trechos"]) <= 5
    for tr in t["trechos"]:
        assert (ROOT / tr["pdfTrecho"]).exists() and (ROOT / tr["pdfDedilhado"]).exists()
        assert 1 <= len(tr["exercicios"]) <= 2                                   # não saturar
        assert all(e["lessonId"] in lessons for e in tr["exercicios"])
        assert any("Metrónomo" in c for c in tr["como"]) and tr["encontrado"]
        assert "armação de clave: -2" in " ".join(tr["dedilhadoResumo"])        # dedilhado em sol menor


def test_dedilhado_so_nas_notas_tocadas():
    """O aluno toca em notas isoladas: o motor analisa a música inteira e anota SÓ essas notas."""
    from violin_annotator.omr import extract_score
    from violin_annotator.service import parse_selection, process
    pdf = ROOT / "tests/fixtures/wohlfahrt_no1_other_edition.pdf"
    sc = extract_score(str(pdf))
    scale = {s.index: s.scale for s in sc.staves}
    ns = [n for n in sc.notes if n.chord_id is None]
    pts = []
    for n in (ns[10], ns[12], ns[40]):
        w, h = sc.page_sizes[n.page]
        pts.append({"pagina": n.page + 1, "x": (n.x / scale[n.staff]) / w + 0.004, "y": (n.y / scale[n.staff]) / h - 0.003})
    assert parse_selection(pts)[0].keys() == {"pagina", "x", "y"}
    r = process([("w.pdf", pdf.read_bytes(), "application/pdf")], trecho=pts, variantes=["confortavel"])
    linha = next(l for l in r.variants[0]["summary"] if l.startswith("Trecho seleccionado"))
    assert linha.startswith("Trecho seleccionado: 3 de ")


def test_metodos_guia_coerente():
    """Área «Métodos»: PDFs existem, páginas das lições dentro do PDF e por ordem, fontes citadas existem."""
    import json
    import fitz
    g = json.loads((ROOT / "08_DADOS" / "metodos_guia.json").read_text(encoding="utf-8"))
    ids = {m["id"] for m in g["metodos"]}
    assert {"sevcik", "dounis", "kreutzer", "fiorillo", "flesch", "galamian", "schradieck", "dont"} <= ids
    assert all(m["base"] for m in g["metodos"] if m["id"] in ("sevcik", "dounis"))
    for m in g["metodos"]:
        for l in m["livros"]:
            assert (ROOT / l["pdf"]).exists(), l["pdf"]
        refs = [c[1] for c in m["como"]] + [x[2] for x in m.get("liga", [])] + [m.get("seqFonte"), m.get("fonteFalta")]
        refs += [l.get("fonte") for l in m.get("licoes", [])]
        assert all(r in (None, "proposta") or r in g["fontes"] for r in refs), m["id"]
        if m.get("licoes"):
            n = len(fitz.open(ROOT / m["livros"][0]["pdf"]))
            pags = [l["pagina"] for l in m["licoes"]]
            assert pags == sorted(pags) and pags[-1] <= n and [l["n"] for l in m["licoes"]] == list(range(1, len(pags) + 1))


def test_livros_lidos_caixas_batem_com_compassos():
    """Cada página lida de antemão tem uma caixa por compasso; as de edição exacta dizem a fonte."""
    import xml.etree.ElementTree as ET
    raiz = ROOT / "08_DADOS" / "livros_lidos"
    exactas = 0
    for f in raiz.rglob("p*.json"):
        if f.name.endswith(".cor.json"):
            continue
        j = json.loads(f.read_text(encoding="utf-8"))
        n = len(ET.fromstring(j["xml"]).find("part").findall("measure"))
        assert n == len(j["compassos"]), f
        if "fonte" in j:
            exactas += 1
            # edição digital (Mutopia) encaixada, ou transcrição HERMES conferida na partitura (texto em 08_DADOS/transcricoes)
            assert ("Mutopia" in j["fonte"] and j["acerto"] >= 0.75) or \
                (j["fonte"].startswith("transcrição HERMES") and
                 (ROOT / "08_DADOS" / "transcricoes" / (f.parent.name + ".txt")).exists()), f
    assert exactas >= 3


def test_combinacoes_licao_exacta():
    """Cada combinação abre só lições exactas: PDF existente, páginas dentro do PDF, fonte válida."""
    import fitz
    g = json.loads((ROOT / "08_DADOS" / "metodos_guia.json").read_text(encoding="utf-8"))
    assert g["combinacoes"]
    for c in g["combinacoes"]:
        assert len(c["licoes"]) >= 2
        for L in c["licoes"]:
            n = fitz.open(ROOT / L["pdf"]).page_count
            assert 1 <= L["pagina"] <= L["paginaFim"] <= n, (c["id"], L["titulo"])
            assert L["fonte"] == "proposta" or L["fonte"] in g["fontes"], L
            assert 0 <= L.get("y0", 0) <= 1 and 0 <= L.get("y1", 1) <= 1
            assert L["pagina"] < L["paginaFim"] or L.get("y0", 0) < L.get("y1", 1), L


def test_sevcik_op1_exercicios_por_zona():
    """Ševčík Op. 1: cada exercício tem zona dentro do PDF e os n.º seguem 1..N por livro."""
    import fitz
    g = json.loads((ROOT / "08_DADOS" / "metodos_guia.json").read_text(encoding="utf-8"))
    sv = next(m for m in g["metodos"] if m["id"] == "sevcik")
    assert len(sv["licoesLivros"]) == 3
    for LL in sv["licoesLivros"]:
        n = fitz.open(ROOT / sv["livros"][LL["livro"]]["pdf"]).page_count
        assert [l["n"] for l in LL["licoes"]] == list(range(1, len(LL["licoes"]) + 1))
        for l in LL["licoes"]:
            assert 1 <= l["pagina"] <= l["paginaFim"] <= n
            assert l["pagina"] < l["paginaFim"] or l["y0"] < l["y1"]


def test_escola_pdfs_locais_existem():
    """Todos os PDFs que a Escola abre (LOCAL em hermes_escola.js) estão no acervo publicado."""
    import re
    js = (ROOT / "hermes_escola.js").read_text(encoding="utf-8")
    bloco = js[js.index("var LOCAL = {"):js.index("};", js.index("var LOCAL = {"))]
    caminhos = re.findall(r'"(methods/[^"]+\.pdf)"', bloco)
    assert len(caminhos) >= 10
    falta = [c for c in caminhos if not (ROOT / c).is_file()]
    assert not falta, falta


@pytest.mark.skipif(not _have_playwright(), reason="node/playwright indisponível")
def test_escalas_notas_soltas_pela_ordem_com_ida_e_volta(tmp_path):
    """Notas escolhidas «nota a nota» (saltos, fora de ordem) tocam pela ordem escolhida, depois de trás para a
    frente, em loop (11/12, Bruno: Ré Mi Fá Sol · Sol Fá Mi Ré). Ida e volta vem ligado por defeito."""
    assets = _escalas_assets(tmp_path)
    if not assets:
        pytest.skip("sem acesso ao registo npm para Tone.js/VexFlow")
    cfg = {"aba": "maior", "tipo": "maior", "tonica": "G", "oitavas": 1, "figura": 2, "bpm": 240, "repetir": True,
           "contagem": False, "metronomo": False, "bordao": False, "corda": "",
           "trechosGuardados": {"sig": "maior|maior|G|1||2", "lista": [{"a": 4, "b": 4}, {"a": 1, "b": 1}, {"a": 6, "b": 6}]}}
    static = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Static, directory=str(ROOT)))
    threading.Thread(target=static.serve_forever, daemon=True).start()
    try:
        r = subprocess.run(["node", str(ROOT / "tests/e2e/escalas_loop.js"), f"http://127.0.0.1:{static.server_port}",
                            str(assets["tone"]), str(assets["vexflow"]), str(assets["beep"]), json.dumps(cfg), "6000"],
                           capture_output=True, text=True, timeout=120)
    finally:
        static.shutdown()
    data = json.loads([l for l in r.stdout.splitlines() if l.startswith("{")][0])
    assert not data["errors"] and data["stopped"]
    m = [n["m"] for n in data["notes"]]
    ida = m[:3]
    assert len(set(ida)) == 3 and ida != sorted(ida)                 # pela ordem escolhida, não a da escala
    ciclo = ida + ida[::-1]
    assert len(m) >= 12 and m[:12] == ciclo * 2                     # ida, volta, e recomeça


@pytest.mark.skipif(not _have_playwright(), reason="node/playwright indisponível")
def test_escalas_flesch_arcadas_e_mudancas(tmp_path):
    """12/12 (Bruno): modelo Flesch (Sol Maior: arpejos sobre a tónica com acidentes a meio, terças quebradas,
    cromática), golpes de arco com som diferente e mudanças de posição com glissando audível."""
    assets = _escalas_assets(tmp_path)
    if not assets:
        pytest.skip("sem acesso ao registo npm para Tone.js/VexFlow")
    static = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Static, directory=str(ROOT)))
    threading.Thread(target=static.serve_forever, daemon=True).start()
    try:
        r = subprocess.run(["node", str(ROOT / "tests/e2e/escalas_maos.js"), f"http://127.0.0.1:{static.server_port}",
                            str(assets["tone"]), str(assets["vexflow"]), str(assets["beep"])],
                           capture_output=True, text=True, timeout=180)
    finally:
        static.shutdown()
    d = json.loads([l for l in r.stdout.splitlines() if l.startswith("{")][0])
    assert not d["errors"], d["errors"]
    escala, arpejos, tercas, crom = d["flesch"]
    assert escala == "g/3 a/3 b/3 c/4 d/4 e/4 f#/4 g/4 f#/4 e/4 d/4 c/4 b/3 a/3 g/3"
    # Flesch (Dó Maior transposto): menor, Maior, 6/3, 6/4, 6/4 menor, 7.ª dim., 7.ª dom. → resolve na subdominante
    assert arpejos.startswith("g/3 bb/3 d/4 g/4 d/4 bb/3 g/3 b/3 d/4 g/4 d/4 b/3 g/3 b/3 e/4 g/4 e/4 b/3")
    assert "g/3 a#/3 c#/4 e/4 g/4 e/4 c#/4 a#/3" in arpejos and arpejos.endswith("g/3 b/3 d/4 f/4 g/4 f/4 d/4 b/3 c/4")
    assert tercas.startswith("g/3 b/3 a/3 c/4 b/3 d/4") and tercas.endswith("c/4 a/3 b/3 g/3")
    assert crom.startswith("g/3 g#/3 a/3 a#/3 b/3 c/4 c#/4 d/4 d#/4 e/4 f/4 f#/4 g/4 gb/4 f/4")
    # golpes: ligado sem buracos, martelé curto e acentuado, spiccato curtíssimo
    dur = lambda k: sorted(n["d"] for n in d[k])[len(d[k]) // 2]
    assert d["ligado4"] and d["spiccato"] and d["martele"]
    assert dur("spiccato") < dur("martele") < dur("ligado4")
    assert max(n["v"] for n in d["martele"]) == 1 and min(n["v"] for n in d["ligado4"]) < 0.7
    # mudanças: dedo antigo I ↔ III na corda Sol, com glissando até à nota-guia
    m = d["mudanca"]
    assert [(x["k"], x["dedo"], x["pos"]) for x in m[:3]] == [("a/3", 1, 1), ("d/4", 2, 3), ("a/3", 1, 1)]
    assert m[0]["gl"] == {"fim": 60} and d["mudancaSom"]["gliss"] >= 2


@pytest.mark.skipif(not _have_playwright(), reason="node/playwright indisponível")
def test_capricho16_cada_pauta_da_os_seus_compassos_com_notas_conferidas():
    """11/12 (Bruno): no Capricho 16 faltavam notas e havia notas erradas, e o trecho seleccionado não batia
    com a pauta (caixas dos compassos desviadas). Cada pauta seleccionada dá agora exactamente os seus
    compassos, com a transcrição conferida na partitura e os nomes escritos como na partitura."""
    static = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Static, directory=str(ROOT)))
    threading.Thread(target=static.serve_forever, daemon=True).start()
    try:
        r = subprocess.run(["node", str(ROOT / "tests/e2e/capricho16_trechos.js"), f"http://127.0.0.1:{static.server_port}"],
                           capture_output=True, text=True, timeout=120)
    finally:
        static.shutdown()
    d = json.loads([l for l in r.stdout.splitlines() if l.startswith("{")][0])
    assert not d["errors"], d["errors"]
    s = d["sistemas"]
    esperado = [(1, list(range(i, i + 4))) for i in range(1, 33, 4)] + \
               [(2, list(range(i, i + 4))) for i in range(1, 25, 4)] + [(2, [25, 26, 27, 28, 29])]
    assert [(x["pagina"], [int(n) for n in x["compassos"]]) for x in s] == esperado
    assert all(x["fonte"].startswith("transcrição HERMES") for x in s)
    # c. 1: Lá5 (não Sol5) e Fá♯ escrito como Fá♯
    assert s[0]["nomes"][:12] == ["Sol4", "Si♭4", "Ré5", "Sol5", "Lá5", "Si♭5", "Fá♯5", "Lá5", "Sol5", "Ré5", "Si♭4", "Sol4"]
    # c. 25 (p. 1): Dó♭5; c. 26 em 8va
    assert s[6]["nomes"][3] == "Dó♭5" and s[6]["nomes"][14:16] == ["Mi6", "Sol♭6"]
    # p. 2, c. 1–3: a armação (2 bemóis) vale: Mi♭6 e o arpejo de Mi♭ Maior
    assert s[8]["nomes"][1] == "Mi♭6" and s[8]["nomes"][24:28] == ["Mi♭4", "Sol4", "Sol4", "Si♭4"]
    # final: acorde Sol3+Ré4+Si♭4 e Sol5
    assert s[-1]["nomes"][-2:] == ["Sol3+Ré4+Si♭4", "Sol5"]


@pytest.mark.skipif(not _have_playwright(), reason="node/playwright indisponível")
def test_excertos_czardas_toca_com_andamento_arcada_e_ritmo(tmp_path):
    """11/12 (Bruno): área pessoal de excertos — o excerto toca como as escalas, com andamento, arcada e ritmo."""
    ex = json.loads((ROOT / "08_DADOS/excertos/excertos.json").read_text(encoding="utf-8"))["excertos"]
    assert ex[0]["id"] == "czardas_allegro_vivo" and (ROOT / ex[0]["imagem"]).exists()
    assets = _escalas_assets(tmp_path)
    if not assets:
        pytest.skip("sem acesso ao registo npm para Tone.js/VexFlow")
    static = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Static, directory=str(ROOT)))
    threading.Thread(target=static.serve_forever, daemon=True).start()
    try:
        r = subprocess.run(["node", str(ROOT / "tests/e2e/excertos.js"), f"http://127.0.0.1:{static.server_port}",
                            str(assets["tone"]), str(assets["vexflow"]), str(assets["beep"])],
                           capture_output=True, text=True, timeout=180)
    finally:
        static.shutdown()
    linhas = [l for l in r.stdout.splitlines() if l.startswith("{")]
    assert linhas, r.stderr[-2000:]
    d = json.loads(linhas[0])
    assert not d["errors"], d["errors"]
    assert d["desenho"]["gracas"] >= 4 and d["desenho"]["notas"] >= 100 and d["desenho"]["chips"] >= 1
    # c. 1: apojaturas Dó5 Ré5 e depois Dó5 Si4 Dó5 Mi5 Sol5 Si♭5 Sol5 Mi5
    assert [n["m"] for n in d["escrito"][:10]] == [72, 74, 72, 71, 72, 76, 79, 82, 79, 76]
    principais = lambda ns: [n for n in ns if abs(n["d"] - 0.05) > 1e-6]      # sem as apojaturas
    e, l = principais(d["escrito"]), principais(d["lento"])
    passo = lambda ns: ns[3]["t"] - ns[2]["t"]
    assert abs(passo(e) - 60 / 200 / 4) < 0.01 and abs(passo(l) - 60 / 100 / 4) < 0.01      # andamento
    med = lambda ns: sorted(n["d"] for n in principais(ns)[:8])[4]
    assert med(d["spic"]) < 0.5 * med(d["escrito"]) < med(d["lig4"])                       # golpes de arco
    lc = principais(d["lc"])
    assert abs((lc[1]["t"] - lc[0]["t"]) - 3 * (lc[2]["t"] - lc[1]["t"])) < 0.01             # longa–curta
    assert d["sinais"] > 0
    pedaco = [n["m"] for n in principais(d["pedaco"])]
    assert pedaco[:8] == d["pedacoEsperado"] * 2                                            # só o pedaço, em loop
    soltas = principais(d["soltas"])
    assert [n["m"] for n in soltas[:4]] == d["soltasEsperado"] * 2 and min(n["d"] for n in soltas[:4]) > 0.25   # notas soltas
    assert d["selTexto"] == "2 escolha(s) · 2 nota(s)"
    assert d["numeros"] == ["1", "2"] and d["depoisUltima"] == ["1 escolha(s) · 1 nota(s)", 1]   # números e «limpar última»
    # 11/12 (Bruno): minimizar as áreas que não se usam; fica o título com a escolha
    assert d["minimizado"] == {"chips": False, "resumo": "· Ligado 2"} and d["depoisRecarregar"]["chips"] is False
    # 11/12 (Bruno): botão do som, verde quando ligado
    assert "ligado" in d["motor"][0].split() and d["motor"][1] == "Som ligado"


def test_telegram_excertos_adicionar_conferir_excluir(tmp_path, monkeypatch):
    """11/12 (Bruno): pelo Telegram, uma foto vira excerto (por conferir), aparece nos botões e pode ser excluída."""
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    import telegram_excertos as T
    real = json.loads((ROOT / "08_DADOS/excertos/excertos.json").read_text(encoding="utf-8"))
    assert all(not T.validar(e) for e in real["excertos"])                   # o banco publicado é válido
    assert T.validar({**real["excertos"][0], "compassos": ["C5:8", "C5 D5", "C5:8"]})   # compasso curto no meio → erro
    assert T.validar({**real["excertos"][0], "compassos": ["C5:4", "H5:4", "C5:8"]})
    banco = tmp_path / "excertos.json"
    banco.write_text(json.dumps({"nota": "", "excertos": []}), encoding="utf-8")
    monkeypatch.setattr(T, "RAIZ", tmp_path); monkeypatch.setattr(T, "BANCO", banco)
    monkeypatch.setattr(T, "PASTA_IMG", tmp_path / "excertos")
    publicados = []
    monkeypatch.setattr(T, "publicar", lambda msg: publicados.append(msg))
    czardas = {k: v for k, v in real["excertos"][0].items() if k in
               ("titulo", "compositor", "tonalidade", "armacao", "tempo", "bpm", "repeticao", "pedalTonica", "compassos")}
    monkeypatch.setattr(T, "transcrever", lambda dados, tipo, legenda="": {**czardas, "duvidas": ["c. 1: ordem das apogiaturas"]})

    class Fake:
        def __init__(self): self.msgs = []
        def chamar(self, metodo, **d): return None
        def enviar(self, chat, texto, botoes=None): self.msgs.append((texto, botoes))
        def baixar(self, fid): return b"\xff\xd8jpg"
    tg = Fake()
    eu = {"id": 42}
    foto = {"update_id": 1, "message": {"chat": {"id": 7}, "from": eu, "photo": [{"file_id": "a"}], "caption": ""}}
    T.tratar(tg, foto, "42", "11/12/2026")
    b = json.loads(banco.read_text(encoding="utf-8"))
    e = b["excertos"][0]
    assert e["id"].startswith("czardas_allegro_vivo")
    assert e["estado"] == "PENDING_CONFERENCIA" and "POR CONFERIR" in e["fonte"] and e["duvidas"]
    assert (tmp_path / e["imagem"]).read_bytes() == b"\xff\xd8jpg" and publicados
    texto, botoes = tg.msgs[-1]
    assert "Leituras incertas" in texto and botoes[0][0]["url"].endswith("#" + e["id"])
    cb = lambda dado: {"update_id": 2, "callback_query": {"id": "1", "data": dado, "from": eu, "message": {"chat": {"id": 7}}}}
    T.tratar(tg, cb("ok:" + e["id"]), "42", "11/12/2026")
    assert json.loads(banco.read_text(encoding="utf-8"))["excertos"][0]["estado"] == "CONFERIDO"
    T.tratar(tg, cb("del"), "42", "11/12/2026")
    assert tg.msgs[-1][1][0][0]["callback_data"] == "x:" + e["id"]
    T.tratar(tg, cb("xs:" + e["id"]), "42", "11/12/2026")
    assert json.loads(banco.read_text(encoding="utf-8"))["excertos"] == [] and not (tmp_path / e["imagem"]).exists()
    # um desconhecido não mexe em nada
    T.tratar(tg, {**foto, "message": {**foto["message"], "from": {"id": 99}}}, "42", "11/12/2026")
    assert json.loads(banco.read_text(encoding="utf-8"))["excertos"] == [] and "privado" in tg.msgs[-1][0]


def test_executor_entrega_foto_e_github_transcreve(tmp_path, monkeypatch):
    """11/12 (Bruno): modo «Excertos Hermes» do bot Executor → foto na entrada (push) → o GitHub transcreve e publica."""
    import importlib, sys
    sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "integracoes")]
    T = importlib.import_module("telegram_excertos")
    X = importlib.import_module("executor_excertos")
    # um «GitHub» local: repositório nu + clone com o banco de excertos
    remoto, clone = tmp_path / "remoto.git", tmp_path / "clone"
    run = lambda *a, cwd=None: subprocess.run(a, cwd=cwd, check=True, capture_output=True)
    run("git", "init", "-q", "--bare", "-b", "main", str(remoto))
    run("git", "clone", "-q", str(remoto), str(clone))
    (clone / "08_DADOS/excertos").mkdir(parents=True); (clone / "excertos").mkdir(); (clone / "excertos/.keep").write_text("")
    (clone / "08_DADOS/excertos/excertos.json").write_text('{"nota": "", "excertos": []}', encoding="utf-8")
    for k, v in (("user.name", "t"), ("user.email", "t@t")):
        run("git", "config", k, v, cwd=clone)
    run("git", "checkout", "-q", "-b", "main", cwd=clone)
    run("git", "add", "-A", cwd=clone); run("git", "commit", "-qm", "i", cwd=clone); run("git", "push", "-q", "origin", "main", cwd=clone)
    foto = tmp_path / "foto.jpg"; foto.write_bytes(b"\xff\xd8jpg")
    monkeypatch.setenv("HERMES_REPO", str(clone))
    monkeypatch.setattr(X, "RAIZ", clone)                       # o módulo lê HERMES_REPO ao ser importado
    monkeypatch.setattr(X, "ENTRADA", clone / "08_DADOS/excertos/entrada")
    msg = X.enviar_excerto(foto, "Czardas — Allegro vivo")
    assert "«Czardas — Allegro vivo»" in msg and "GitHub" in msg              # mensagem do bot Executor
    entrada = clone / "08_DADOS/excertos/entrada"
    fotos = list(entrada.glob("*_czardas_allegro_vivo.jpg"))
    assert len(fotos) == 1 and fotos[0].with_suffix(".txt").read_text(encoding="utf-8").strip() == "Czardas — Allegro vivo"
    log = subprocess.run(["git", "log", "--oneline", "main"], cwd=remoto, capture_output=True, text=True).stdout
    assert "bot Executor" in log                                                   # chegou ao «GitHub»
    # 16/12: duas fotos no mesmo segundo não se apagam uma à outra
    assert X._nome_ficheiro("", ".jpg") != X._nome_ficheiro("", ".jpg")
    # o workflow: transcreve (simulado), junta ao banco, apaga da entrada, publica e avisa
    real = json.loads((ROOT / "08_DADOS/excertos/excertos.json").read_text(encoding="utf-8"))["excertos"][0]
    legendas, avisos, publicados = [], [], []
    def falso(dados, tipo, legenda=""):
        legendas.append(legenda)
        return {k: real[k] for k in ("titulo", "compositor", "tonalidade", "armacao", "tempo", "compassos")}
    monkeypatch.setattr(T, "BANCO", clone / "08_DADOS/excertos/excertos.json")
    monkeypatch.setattr(T, "RAIZ", clone); monkeypatch.setattr(T, "PASTA_IMG", clone / "excertos")
    monkeypatch.setattr(T, "transcrever", falso)
    monkeypatch.setattr(T, "publicar", lambda m: publicados.append(m))
    monkeypatch.setattr(T, "avisar", lambda t, b=None: avisos.append((t, b)))
    feitos = T.processar_entrada()
    assert legendas == ["Czardas — Allegro vivo"] and len(feitos) == 1 and publicados
    assert not list(entrada.glob("*.jpg")) and not list(entrada.glob("*.txt"))
    # 16/12 (Bruno: «já faz mais de 24 horas»): o PC lê a entrada; sem Claude a foto espera; ilegível não se apaga
    monkeypatch.setattr(X, "_AVISADOS", set())
    X.enviar_excerto(foto, "Sem Claude")
    def sem_claude(*a): raise T.ClaudeIndisponivel("sem sessão")
    monkeypatch.setattr(T, "transcrever", sem_claude)
    ditos = []
    diz = lambda t, i=None: ditos.append((t, i))
    assert X.processar_pendentes(diz) == 0 and X.processar_pendentes(diz) == 0
    assert len(X.pendentes()) == 1 and len(ditos) == 1                             # espera, avisa só uma vez
    monkeypatch.setattr(T, "transcrever", falso)
    assert X.processar_pendentes(diz) == 1 and not X.pendentes()
    banco = json.loads((clone / "08_DADOS/excertos/excertos.json").read_text(encoding="utf-8"))["excertos"]
    assert ditos[-1][1] == banco[-1]["id"] and (clone / banco[-1]["imagem"]).exists()
    def ilegivel(*a): raise RuntimeError("não ficou válida")
    X.enviar_excerto(foto, "Borrada")
    monkeypatch.setattr(T, "transcrever", ilegivel)
    assert X.processar_pendentes(diz) == 0 and not X.pendentes() and "❌" in ditos[-1][0]
    assert list((clone / "08_DADOS/excertos/nao_lidos").glob("*_borrada.jpg"))
    log = subprocess.run(["git", "log", "--oneline", "main"], cwd=remoto, capture_output=True, text=True).stdout
    assert "lido no PC" in log
    banco = json.loads((clone / "08_DADOS/excertos/excertos.json").read_text(encoding="utf-8"))
    assert banco["excertos"][0]["estado"] == "PENDING_CONFERENCIA"
    assert (clone / banco["excertos"][0]["imagem"]).read_bytes() == b"\xff\xd8jpg"
    assert avisos and avisos[0][1][0][0]["url"].endswith("#" + banco["excertos"][0]["id"])
