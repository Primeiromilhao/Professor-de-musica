"""Servidor da plataforma HERMES + API de dedilhados.

    python -m violin_annotator.server            # http://localhost:8000
    python -m violin_annotator.server --porta 8080 --host 0.0.0.0

Serve os ficheiros da plataforma (hermes.html, ...) e a API:

    GET  /api/saude              -> {"ok": true, "perfis": [...]}
    POST /api/dedilhado          -> application/pdf (sempre)
         multipart/form-data: ficheiro=<PDF ou foto(s)>, url=<endereço>, perfil=<perfil>
         ou corpo em bruto (PDF/imagem) com ?perfil=...&nome=...

O cabeçalho ``X-Resumo`` (JSON em base64) leva o resumo da análise.
"""
from __future__ import annotations

import argparse
import base64
import email.parser
import email.policy
import json
import re
import os
import threading
import urllib.parse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .fingering import PROFILES
from .service import process, process_plan

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / ".hermes_dados"                 # progresso do aluno (fora do git)
LIB_DIR = ROOT / "03_REPERTORIO" / "ESCOLA"       # partituras carregadas (fora do git)
MAX_UPLOAD = 80 * 1024 * 1024
_SLOTS = threading.BoundedSemaphore(int(os.environ.get("DEDILHADO_PARALELO", "2")))


def parse_multipart(body: bytes, content_type: str) -> tuple[list[tuple[str, bytes, str]], dict[str, str]]:
    msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
        b"Content-Type: " + content_type.encode() + b"\r\nMIME-Version: 1.0\r\n\r\n" + body)
    files, fields = [], {}
    if not msg.is_multipart():
        return files, fields
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if filename:
            if payload:
                files.append((filename, payload, part.get_content_type()))
        elif name:
            fields[name] = payload.decode("utf-8", "replace").strip()
    return files, fields


class Handler(SimpleHTTPRequestHandler):
    server_version = "HERMES-Dedilhados/1.0"
    allow_private_urls = False

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Expose-Headers", "X-Resumo, X-Ok, Content-Disposition")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    BLOCKED = ("/.", "/tests/", "/tools/", "/violin_annotator/", "/Dockerfile", "/requirements.txt")

    def do_GET(self):
        path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
        if "/." in path or path.startswith(self.BLOCKED):
            return self._json(404, {"erro": "não encontrado"})
        if path == "/api/estado":
            return self._json(200, {"ok": True, "omr": True, "versao": "hermes-repo"})
        if path == "/api/progresso":
            f = DATA_DIR / "progresso.json"
            return self._json(200, json.loads(f.read_text(encoding="utf-8")) if f.exists() else {})
        if path == "/api/biblioteca":
            ids = sorted(p.stem for p in LIB_DIR.glob("*.pdf")) if LIB_DIR.exists() else []
            return self._json(200, {"ok": True, "ids": ids})
        if path == "/api/saude":
            return self._json(200, {"ok": True, "perfis": {k: p.description for k, p in PROFILES.items()}})
        if path == "/":
            self.path = "/hermes.html"
        return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path not in ("/api/dedilhado", "/api/plano", "/api/avaliar", "/api/progresso", "/api/biblioteca", "/api/omr"):
            return self._json(404, {"erro": "rota desconhecida"})
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return self._json(400, {"erro": "pedido vazio"})
        if length > MAX_UPLOAD:
            return self._json(413, {"erro": "ficheiro demasiado grande (máximo 80 MB)"})
        body = self.rfile.read(length)
        ctype = self.headers.get("Content-Type", "")
        if parsed.path in ("/api/progresso", "/api/biblioteca", "/api/omr"):
            return self._extra_post(parsed, body)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}
        if ctype.startswith("multipart/form-data"):
            files, fields = parse_multipart(body, ctype)
        elif ctype.startswith("application/json"):
            files, fields = [], json.loads(body.decode("utf-8") or "{}")
        else:
            files, fields = [(q.get("nome", "partitura"), body, ctype)], {}
        if parsed.path == "/api/plano":
            with _SLOTS:
                return self._json(200, process_plan(files=files, url=fields.get("url", ""), trecho=fields.get("trecho") or "",
                                                    allow_private_urls=self.allow_private_urls))
        if parsed.path == "/api/avaliar":
            from .evaluate import evaluate_request
            with _SLOTS:
                return self._json(200, evaluate_request(files, fields))
        profile = fields.get("perfil") or q.get("perfil") or "pedagogico"
        url = fields.get("url", "")
        pages = fields.get("paginas") or q.get("paginas") or ""
        context = (fields.get("contexto") or q.get("contexto") or "")[:200]
        if len(files) > 20:
            return self._json(400, {"erro": "demasiados ficheiros (máximo 20)"})
        variantes = fields.get("variantes") or q.get("variantes") or ""
        variantes = [v.strip() for v in variantes.split(",") if v.strip()]
        epoca = fields.get("epoca") or q.get("epoca") or "auto"
        trecho = fields.get("trecho") or q.get("trecho") or ""
        cordas = fields.get("cordas") or q.get("cordas") or "todas"
        formato = fields.get("formato") or q.get("formato") or "pdf"
        with _SLOTS:
            res = process(files=files, url=url, profile=profile, allow_private_urls=self.allow_private_urls,
                          pages=pages, variantes=variantes, epoca=epoca, trecho=trecho, cordas=cordas)
        if formato == "json":
            # várias propostas: cada uma é um PDF completo (original intacto + anotações), em base64
            return self._json(200, {
                "ok": res.ok, "mensagem": res.message, "resumo": res.summary, "validacao": res.validation,
                "contexto": context,
                "variantes": [{"id": v["id"], "nome": v["label"], "descricao": v["description"],
                               "ficheiro": v["filename"], "validacao": v["validation"], "resumo": v["summary"],
                               "pdf_base64": base64.b64encode(v["pdf"]).decode()} for v in res.variants]
                             or [{"id": "unica", "nome": "Proposta", "descricao": "", "ficheiro": res.filename,
                                  "validacao": res.validation, "resumo": res.summary,
                                  "pdf_base64": base64.b64encode(res.pdf).decode()}],
            })
        resumo = base64.b64encode(json.dumps({"ok": res.ok, "mensagem": res.message, "resumo": res.summary,
                                              "validacao": res.validation, "contexto": context},
                                             ensure_ascii=False).encode()).decode()
        self.send_response(200)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Length", str(len(res.pdf)))
        fn = urllib.parse.quote(res.filename)
        self.send_header("Content-Disposition", f"attachment; filename=\"{res.filename}\"; filename*=UTF-8''{fn}")
        self.send_header("X-Resumo", resumo)
        self.send_header("X-Ok", "1" if res.ok else "0")
        self.end_headers()
        self.wfile.write(res.pdf)

    def _extra_post(self, parsed, body: bytes):
        """Rotas da Escola/Partituras: progresso (JSON), biblioteca de partituras (PDF) e leitura de um trecho (OMR)."""
        q = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}
        if parsed.path == "/api/progresso":
            try:
                data = json.loads(body.decode("utf-8"))
                assert isinstance(data, dict) and len(body) < 2_000_000
            except Exception:
                return self._json(400, {"ok": False, "erro": "progresso inválido"})
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            (DATA_DIR / "progresso.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            return self._json(200, {"ok": True})
        if parsed.path == "/api/biblioteca":
            pid = re.sub(r"[^A-Za-z0-9_\-]", "_", q.get("id", ""))[:80]
            if not pid or not body.startswith(b"%PDF"):
                return self._json(400, {"ok": False, "erro": "envie um PDF e um id"})
            LIB_DIR.mkdir(parents=True, exist_ok=True)
            (LIB_DIR / f"{pid}.pdf").write_bytes(body)
            return self._json(200, {"ok": True, "id": pid})
        # /api/omr: {"img": "data:image/png;base64,…"} -> MusicXML das notas do trecho
        try:
            from .omr_api import omr_image
            img = json.loads(body.decode("utf-8")).get("img", "")
            with _SLOTS:
                return self._json(200, omr_image(img))
        except Exception as exc:
            return self._json(200, {"ok": False, "erro": f"Falhou a leitura ({exc.__class__.__name__}: {exc})"})

    def _json(self, code: int, obj: dict):
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        if "/api/" in str(args[0] if args else ""):
            super().log_message(fmt, *args)


def make_server(host: str = "127.0.0.1", port: int = 8000, allow_private_urls=False) -> ThreadingHTTPServer:
    handler = type("H", (Handler,), {"allow_private_urls": allow_private_urls})
    return ThreadingHTTPServer((host, port), partial(handler, directory=str(ROOT)))


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Plataforma HERMES + motor de dedilhados")
    ap.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    ap.add_argument("--porta", "--port", type=int, default=int(os.environ.get("PORT", "8000")))
    ap.add_argument("--permitir-links-locais", action="store_true", help=argparse.SUPPRESS)  # só para testes
    a = ap.parse_args(argv)
    srv = make_server(a.host, a.porta, allow_private_urls=a.permitir_links_locais)
    print(f"HERMES + dedilhados em http://{'localhost' if a.host in ('127.0.0.1', '0.0.0.0') else a.host}:{a.porta}/")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
