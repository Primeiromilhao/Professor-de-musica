# -*- coding: utf-8 -*-
"""HERMES · ponte com o bot Executor (PC do Bruno), modo «🎻 Excertos Hermes (Escola)».

    from executor_excertos import enviar_excerto, listar, conferir_excerto, excluir_excerto

· enviar_excerto(caminho, legenda): copia a foto/PDF para 08_DADOS/excertos/entrada/ (+ .txt com o nome) e faz
  push para o main (cópia de segurança).
· processar_pendentes(avisar): lê NESTE PC (Claude Code) tudo o que está na entrada, junta ao banco e publica.
  16/12: antes era o GitHub a ler, mas sem a chave ANTHROPIC_API_KEY saltava o passo e ninguém era avisado.
  Nada entra no banco sem o corretor (tools/corretor_notas.py) conferir a montagem com a foto; o que ficar em dúvida vai
  para a_confirmar e o Bruno decide no Telegram (resolver_duvida).
  avisar(texto, id ou None, foto=None) é chamado por cada foto; id começado por «?» = dúvida por decidir. Se o Claude não responder, a foto fica na entrada.
· listar(): excertos do banco (depois de git pull).
· conferir_excerto(id) / excluir_excerto(id): mudam o banco (funções de tools/telegram_excertos.py), commit e push.

O clone é HERMES_REPO ou a pasta acima de integracoes/. Só toca em 08_DADOS/excertos e excertos/.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

RAIZ = Path(os.environ.get("HERMES_REPO") or Path(__file__).resolve().parent.parent)
ENTRADA = RAIZ / "08_DADOS" / "excertos" / "entrada"
CONFIRMAR = ENTRADA.parent / "a_confirmar"
CAMINHOS = ["08_DADOS/excertos", "excertos"]
TIPOS = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
_TRANCA = threading.Lock()            # git e banco
_LER = threading.Lock()               # uma leitura de cada vez (demora minutos: não prende a _TRANCA)
_AVISADOS: set[str] = set()           # fotos à espera do Claude já comunicadas ao Bruno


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
    return f"{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:4]}_{(base or 'excerto')[:30]}{ext}"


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
            "Vou ler as notas agora (1–5 min por foto) e aviso aqui quando estiver nos Excertos, por conferir.")


def enviar_juntos(caminhos: list[Path], nome: str = "") -> str:
    """Várias fotos/PDF, pela ordem dada → uma folha e um excerto só."""
    import fitz

    nome, imagens = (nome or "").strip(), []
    for c in map(Path, caminhos):
        if c.suffix.lower() == ".pdf":
            with fitz.open(c) as doc:
                imagens += [p.get_pixmap(dpi=200).tobytes("png") for p in doc]
        else:
            imagens.append(c.read_bytes())
    if len(imagens) > 20:
        return "❌ São mais de 20 páginas. Faça dois excertos."
    folha, cortes = _tx().juntar_folha(imagens)
    with _TRANCA:
        _puxar()
        ENTRADA.mkdir(parents=True, exist_ok=True)
        destino = ENTRADA / _nome_ficheiro(nome, ".jpg")
        destino.with_suffix(".json").write_text(json.dumps({"nome": nome, "cortes": cortes}, ensure_ascii=False), encoding="utf-8")
        if nome:
            destino.with_suffix(".txt").write_text(nome + "\n", encoding="utf-8")
        destino.write_bytes(folha)
        _gravar(f"Excertos: entrada «{nome or destino.name}» ({len(imagens)} fotos juntas, bot Executor)")
    return (f"🧩 Juntei {len(imagens)} fotos numa folha só{f': «{nome}»' if nome else ''}. Já está no GitHub.\n"
            "O Hermes vai ler tudo seguido (pode levar 5–15 min) e aviso aqui quando estiver pronto.")


def renomear_excerto(id_: str, nome: str) -> str:
    tx, nome = _tx(), " ".join(nome.split())[:90]
    with _TRANCA:
        _puxar()
        banco = tx.ler_banco()
        e = next((x for x in banco["excertos"] if x["id"] == id_), None)
        if not e or not nome:
            return "Esse excerto já não existe." if nome else "O nome ficou vazio; não mudei nada."
        e["titulo"] = nome
        tx.gravar_banco(banco)
        _gravar(f"Excertos: nome «{nome}»")
    return f"✏️ O excerto chama-se agora «{nome}». No site aparece em 1–2 minutos."


def pendentes() -> list[Path]:
    return sorted(f for f in ENTRADA.glob("*") if f.suffix.lower() in TIPOS) if ENTRADA.is_dir() else []


def _fotos(dados: bytes, tipo: str, cortes: list | None) -> list[bytes]:
    """As fotos/páginas, uma a uma e no tamanho original, para o corretor medir."""
    import io

    from PIL import Image
    if tipo == "application/pdf":
        import fitz
        with fitz.open(stream=dados, filetype="pdf") as doc:
            return [p.get_pixmap(dpi=300).tobytes("png") for p in doc]
    if not cortes:
        return [dados]
    im, out = Image.open(io.BytesIO(dados)), []
    for y0, y1, larg in cortes:
        b = io.BytesIO()
        im.crop((0, y0, larg, y1)).save(b, "PNG")
        out.append(b.getvalue())
    return out


def _guardar_duvida(f: Path, ex: dict, imagem: bytes, rel: dict, erros: list) -> None:
    """A foto sai da fila e fica em a_confirmar, com a montagem, até o Bruno decidir."""
    with _TRANCA:
        _puxar()
        CONFIRMAR.mkdir(parents=True, exist_ok=True)
        (CONFIRMAR / f"{f.stem}.json").write_text(json.dumps(
            {"excerto": ex, "erros": erros, "motivo": rel["motivo"], "conferidos": rel["conferidos"],
             "duvidas": [{k: d[k] for k in ("compasso", "motivo", "montado", "lido")} for d in rel["duvidas"]]}, ensure_ascii=False, indent=1), encoding="utf-8")
        (CONFIRMAR / f"{f.stem}.jpg").write_bytes(imagem)
        for g in (f, f.with_suffix(".txt"), f.with_suffix(".json")):
            g.unlink(missing_ok=True)
        _gravar(f"Excertos: «{ex['titulo']}» à espera de confirmação")


def _mostrar_duvida(chave: str, ex: dict, rel: dict, avisar) -> None:
    import corretor_notas

    pasta = RAIZ / "10_LOGS" / "excertos_duvidas"
    pasta.mkdir(parents=True, exist_ok=True)
    for k, d in enumerate(rel["duvidas"][:6]):
        if d["foto"] or d["montado"]:
            g = pasta / f"{chave}_{k}.png"
            g.write_bytes(corretor_notas.lado_a_lado(d))
            avisar(f"Compasso {d['compasso'] or 'a mais na foto'}: {d['motivo']}", None, foto=g)
    n, falta = len(ex["compassos"]), len(rel["duvidas"])
    if not falta:                                          # a foto não dá para conferir
        avisar(f"✋ «{ex['titulo']}» não foi para o Hermes. {rel['motivo']}", "?" + chave)
        return
    avisar(f"✋ «{ex['titulo']}»: {len(rel['conferidos'])} de {n} compassos conferem com a foto. Não consegui confirmar {falta}"
           + (" (mostrei os primeiros 6)" if falta > 6 else "") + ", por isso ainda não foi para o Hermes.\n\nVeja as imagens acima: em cima está a "
           "foto, em baixo o que montei. Se estiver tudo igual, carregue em publicar.", "?" + chave)


def resolver_duvida(chave: str, publicar: bool) -> tuple[str, str | None]:
    """Decisão do Bruno sobre um excerto em a_confirmar → (mensagem, id se foi publicado)."""
    tx = _tx()
    with _TRANCA:
        _puxar()
        f = next((x for x in CONFIRMAR.glob("*.json") if x.stem == chave), None)
        if not f:
            return "Esse excerto já foi tratado.", None
        d = json.loads(f.read_text(encoding="utf-8"))
        ex, img = d["excerto"], f.with_suffix(".jpg")
        if publicar and d.get("erros"):
            return "❌ Não dá para publicar: " + "; ".join(d["erros"][:4]) + ".\nMande uma foto mais nítida desse trecho.", None
        id_ = None
        if publicar:
            banco = tx.ler_banco()
            ex["duvidas"] = [f"compasso {x['compasso']}: {x['motivo']}" for x in d["duvidas"]]
            id_ = tx.adicionar(banco, ex, img.read_bytes(), time.strftime("%d/%m/%Y"))["id"]
            tx.gravar_banco(banco)
        f.unlink()
        img.unlink(missing_ok=True)
        _gravar(f"Excertos: «{ex['titulo']}» " + ("publicado com a confirmação do Bruno" if publicar else "recusado pelo Bruno"))
    return (f"🎻 «{ex['titulo']}» publicado. Aparece no site em 1–2 minutos." if publicar else f"🗑 «{ex['titulo']}» não foi publicado."), id_


def processar_pendentes(avisar=lambda texto, id_=None, foto=None: None) -> int:
    """Lê as fotos da entrada, uma a uma. Devolve quantos excertos entraram no banco."""
    tx, feitos = _tx(), 0
    import corretor_notas                 # 16/12 (Bruno): nada se publica sem o corretor conferir com a foto
    with _LER:
        for f in pendentes():
            txt, jun = f.with_suffix(".txt"), f.with_suffix(".json")
            legenda = txt.read_text(encoding="utf-8").strip() if txt.exists() else ""
            nome = legenda or f.name
            dados, tipo = f.read_bytes(), tx.TIPOS[f.suffix.lower()]
            try:
                j = json.loads(jun.read_text(encoding="utf-8")) if jun.exists() else {}
                ex = tx.transcrever(dados, tipo, legenda, j.get("cortes"))
                if j.get("nome"):
                    ex["titulo"] = j["nome"]             # o nome que o Bruno deu fica tal e qual
                if not legenda and ex["titulo"].startswith("Excerto sem nome"):      # distinguir várias fotos sem nome
                    h = re.match(r"\d{4}(\d\d)(\d\d)_(\d\d)(\d\d)(\d\d)", f.name)
                    if h:
                        ex["titulo"] += " ({1}/{0} {2}:{3}:{4})".format(*h.groups())
                imagem = tx.pdf_para_jpg(dados) if tipo == "application/pdf" else dados
                avisar(f"🔎 «{ex['titulo']}»: montei {len(ex['compassos'])} compassos. Agora vou conferi-los com a foto, nota por nota.", None)
                rel = corretor_notas.conferir(ex, _fotos(dados, tipo, j.get("cortes")), tx._perguntar_cli, tx.duracao_compasso)
                ex = rel["excerto"]
                erros = [] if rel["ok"] else tx.validar(ex)
            except tx.ClaudeIndisponivel as erro:
                if f.name not in _AVISADOS:
                    _AVISADOS.add(f.name)
                    avisar(f"⏳ «{nome}»: o Claude não respondeu ({str(erro)[:150]}). A foto está guardada e volto a "
                           "tentar sozinho.", None)
                continue
            except Exception as erro:             # leitura impossível: sai da fila, mas a foto não se apaga
                with _TRANCA:
                    _puxar()
                    fora = ENTRADA.parent / "nao_lidos"
                    fora.mkdir(exist_ok=True)
                    for g in (f, txt, jun):
                        if g.exists():
                            g.replace(fora / g.name)
                    _gravar(f"Excertos: não foi possível ler «{nome}»")
                avisar(f"❌ Não consegui ler «{nome}»: {str(erro)[:250]}\nMande uma foto mais nítida, com a pauta inteira.",
                       None)
                continue
            if not rel["ok"]:                     # não ficou provado: espera pela decisão do Bruno, fora do Hermes
                _guardar_duvida(f, ex, imagem, rel, erros)
                _AVISADOS.discard(f.name)
                _mostrar_duvida(f.stem, ex, rel, avisar)
                continue
            with _TRANCA:
                _puxar()
                if not f.exists():                # já tratada noutro lado
                    continue
                banco = tx.ler_banco()
                e = tx.adicionar(banco, ex, imagem, time.strftime("%d/%m/%Y"))
                tx.gravar_banco(banco)
                f.unlink()
                txt.unlink(missing_ok=True)
                jun.unlink(missing_ok=True)
                _gravar(f"Excertos: novo «{e['titulo']}» (lido no PC)")
            feitos += 1
            _AVISADOS.discard(f.name)
            cor = "".join(f"\n• compasso {n}" for n, _, _ in rel["corrigidos"][:12])
            avisar(f"🎻 «{e['titulo']}» já está nos Excertos. Conferi os {len(e['compassos'])} compassos com a foto, nota por nota. "
                   "Aparece no site em 1–2 minutos." + (f"\n\nAo conferir, corrigi pela foto:{cor}" if cor else ""), e["id"])
    return feitos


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
