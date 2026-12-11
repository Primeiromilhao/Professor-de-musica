# -*- coding: utf-8 -*-
"""HERMES · ponte com o bot Executor (PC do Bruno), modo «🎻 Excertos Hermes (Escola)».

    from executor_excertos import enviar_excerto, listar, conferir_excerto, excluir_excerto

· enviar_excerto(caminho, legenda): copia a foto/PDF para 08_DADOS/excertos/entrada/ (+ .txt com o nome) e faz
  push para o main; o workflow «Excertos — entrada» transcreve, junta ao banco, publica e avisa no Telegram.
· listar(): excertos do banco (depois de git pull).
· conferir_excerto(id) / excluir_excerto(id): mudam o banco (funções de tools/telegram_excertos.py), commit e push.

O clone é HERMES_REPO ou a pasta acima de integracoes/. Só toca em 08_DADOS/excertos e excertos/.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

RAIZ = Path(os.environ.get("HERMES_REPO") or Path(__file__).resolve().parent.parent)
ENTRADA = RAIZ / "08_DADOS" / "excertos" / "entrada"
CAMINHOS = ["08_DADOS/excertos", "excertos"]
TIPOS = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
_TRANCA = threading.Lock()


def _tx():
    """tools/telegram_excertos.py do mesmo clone (ler_banco, gravar_banco, remover, conferir, SITE)."""
    ferramentas = str(RAIZ / "tools")
    if ferramentas not in sys.path:
        sys.path.insert(0, ferramentas)
    import telegram_excertos
    return telegram_excertos


def _git(*a: str, verificar: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(["git", *a], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=180)
    if verificar and r.returncode != 0:
        raise RuntimeError(f"git {a[0]}: {(r.stderr or r.stdout).strip()[:300]}")
    return r


def _puxar() -> None:
    _git("pull", "-q", "--rebase", "--autostash", "origin", "main")


def _gravar(msg: str) -> bool:
    """Commit só das pastas dos excertos e push para o main (tenta 4 vezes). False se não havia nada a gravar."""
    _git("add", "-A", "--", *CAMINHOS)
    if _git("diff", "--cached", "--quiet", "--", *CAMINHOS, verificar=False).returncode == 0:
        return False
    _git("-c", "user.name=HERMES Executor", "-c", "user.email=hermes-bot@users.noreply.github.com",
         "commit", "-qm", msg, "--", *CAMINHOS)
    for _ in range(4):
        if _git("push", "-q", "origin", "HEAD:main", verificar=False).returncode == 0:
            return True
        time.sleep(3)
        _puxar()
    raise RuntimeError("não consegui gravar no GitHub (push recusado 4 vezes)")


def _nome_ficheiro(legenda: str, ext: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "_", (legenda or "excerto").lower().encode("ascii", "ignore").decode()).strip("_")
    return f"{time.strftime('%Y%m%d_%H%M%S')}_{(base or 'excerto')[:30]}{ext}"


def enviar_excerto(caminho: str | Path, legenda: str = "") -> str:
    caminho, legenda = Path(caminho), (legenda or "").strip()
    ext = caminho.suffix.lower()
    if ext not in TIPOS:
        return f"❌ Tipo de ficheiro não aceite ({ext or 'sem extensão'}). Mande uma foto ou um PDF."
    with _TRANCA:
        _puxar()
        ENTRADA.mkdir(parents=True, exist_ok=True)
        destino = ENTRADA / _nome_ficheiro(legenda, ".jpg" if ext == ".jpeg" else ext)
        shutil.copyfile(caminho, destino)
        if legenda:
            destino.with_suffix(".txt").write_text(legenda + "\n", encoding="utf-8")
        _gravar(f"Excertos: entrada «{legenda or destino.name}» (bot Executor)")
    return (f"📤 Recebido{f' «{legenda}»' if legenda else ''} — já está no GitHub.\n"
            "O Hermes vai ler as notas (1–3 min) e aviso aqui quando estiver nos Excertos, por conferir.")


def listar() -> list[dict]:
    with _TRANCA:
        try:
            _puxar()
        except Exception:
            pass                       # sem rede: mostra o banco local
        return _tx().ler_banco()["excertos"]


def conferir_excerto(id_: str) -> str:
    tx = _tx()
    with _TRANCA:
        _puxar()
        banco = tx.ler_banco()
        e = tx.conferir(banco, id_, time.strftime("%d/%m/%Y"))
        if not e:
            return "Esse excerto já não existe."
        tx.gravar_banco(banco)
        _gravar(f"Excertos: «{e['titulo']}» conferido pelo Bruno")
    return f"✅ «{e['titulo']}» marcado como conferido."


def excluir_excerto(id_: str) -> str:
    tx = _tx()
    with _TRANCA:
        _puxar()
        banco = tx.ler_banco()
        e = tx.remover(banco, id_)
        if not e:
            return "Esse excerto já não existe."
        tx.gravar_banco(banco)
        _gravar(f"Excertos: «{e['titulo']}» excluído")
    return f"🗑 «{e['titulo']}» excluído (sai do site na próxima publicação)."
