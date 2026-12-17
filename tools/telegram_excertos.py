"""HERMES · bot do Telegram para os Excertos particulares (pedido do Bruno, 11/12/2026).

Corre no GitHub Actions (.github/workflows/telegram_excertos.yml), sem o PC:
  · «/excertos» mostra o menu: ➕ Adicionar · 📚 Os meus excertos · 🗑 Excluir
  · uma FOTO ou PDF enviada pelo dono vira um excerto: o Claude transcreve-o nota a nota para o formato de
    08_DADOS/excertos/excertos.json, a imagem fica em excertos/<id>.jpg, faz-se commit no main e o site é
    publicado de novo. O excerto entra marcado «por conferir» até o Bruno carregar em ✅ Conferido.
  · excluir: escolhe o excerto pelo nome, confirma, e sai do banco e do site.

Segredos (Settings → Secrets → Actions): TELEGRAM_TOKEN (do @BotFather), TELEGRAM_DONO (o número do Bruno no
Telegram; o bot diz qual é), ANTHROPIC_API_KEY. Só o dono pode mexer no banco.
"""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from fractions import Fraction
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BANCO = RAIZ / "08_DADOS" / "excertos" / "excertos.json"
PASTA_IMG = RAIZ / "excertos"
SITE = "https://primeiromilhao.github.io/Professor-de-musica/excertos.html"
MODELO = "claude-opus-5-5"

# ------------------------------------------------------------------ formato dos compassos (o mesmo do site)
NOTA = re.compile(r"^[A-G](#|b)?[0-9]$")
DURACOES = {1, 2, 3, 4, 6, 8, 12, 16}            # semicolcheias que o site sabe desenhar
TERCINA = Fraction(2, 3)                         # ":t" = semicolcheia de tercina (3 no lugar de 2)
# 17/12: ":2t" = colcheia de tercina (3 numa semínima), ":4t" = semínima de tercina (3 numa mínima)
TERCINAS = {"t": TERCINA, "2t": 2 * TERCINA, "4t": 4 * TERCINA}
ARMACOES = {"C", "G", "D", "A", "E", "B", "F#", "C#", "F", "Bb", "Eb", "Ab", "Db", "Gb", "Cb"}


def duracao_compasso(txt: str) -> Fraction:
    """Soma das durações (em semicolcheias) de um compasso; erro se houver algo que o site não lê."""
    total, gracas_pendentes = Fraction(0), 0
    for tok in txt.split():
        if tok.startswith("~"):
            if not NOTA.match(tok[1:]):
                raise ValueError(f"apogiatura inválida «{tok}»")
            gracas_pendentes += 1
            continue
        tok = tok[:-1] if tok.endswith("-") else tok
        corpo, _, d = tok.partition(":")
        if d in TERCINAS:
            dur = TERCINAS[d]
        else:
            try:
                dur = int(d) if d else 1
            except ValueError:
                raise ValueError(f"duração «{d}» inválida em «{tok}»") from None
        if dur not in DURACOES and dur not in TERCINAS.values():
            raise ValueError(f"duração {dur} não suportada em «{tok}»")
        if corpo != "r":
            for n in corpo.split("+"):
                if not NOTA.match(n):
                    raise ValueError(f"nota inválida «{n}»")
        total += dur
        gracas_pendentes = 0
    if gracas_pendentes:
        raise ValueError("apogiatura no fim do compasso, sem nota a seguir")
    return total


def validar(ex: dict) -> list[str]:
    """Erros do excerto (lista vazia = o site consegue desenhá-lo e tocá-lo)."""
    erros = []
    for campo in ("titulo", "compositor", "tonalidade", "armacao", "tempo", "compassos"):
        if not ex.get(campo):
            erros.append(f"falta o campo «{campo}»")
    if erros:
        return erros
    if ex["armacao"] not in ARMACOES:
        erros.append(f"armação «{ex['armacao']}» desconhecida (use a tonalidade MAIOR com a mesma armação: F, Bb, D…)")
    for n, a in (ex.get("armacoes") or {}).items():
        if a not in ARMACOES or not str(n).isdigit() or not 1 < int(n) <= len(ex["compassos"]):
            erros.append(f"mudança de armação inválida em «armacoes»: {n} → {a}")
    try:
        num, den = (int(x) for x in ex["tempo"])
        cheio = num * 16 // den
    except Exception:
        return erros + ["«tempo» deve ser [numerador, denominador], ex.: [2, 4]"]
    comps = ex["compassos"]
    for i, c in enumerate(comps, 1):
        try:
            d = duracao_compasso(c)
        except ValueError as e:
            erros.append(f"compasso {i}: {e}")
            continue
        incompleto_ok = i == 1 or i == len(comps)        # anacruse / último compasso
        if d > cheio or (d < cheio and not incompleto_ok):
            erros.append(f"compasso {i}: soma {d} semicolcheias, devia somar {cheio}")
    return erros


def armacao_por_compasso(ex: dict) -> list[str]:
    """A armação que vale em cada compasso (a música pode mudar de tonalidade a meio)."""
    muda, a, out = {int(k): v for k, v in (ex.get("armacoes") or {}).items()}, ex["armacao"], []
    for n in range(1, len(ex["compassos"]) + 1):
        a = muda.get(n, a)
        out.append(a)
    return out


def slug(txt: str) -> str:
    s = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return (s or "excerto")[:36]


# ------------------------------------------------------------------ banco
def ler_banco() -> dict:
    return json.loads(BANCO.read_text(encoding="utf-8"))


def gravar_banco(b: dict) -> None:
    BANCO.write_text(json.dumps(b, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def adicionar(banco: dict, ex: dict, imagem: bytes, hoje: str) -> dict:
    """Junta o excerto ao banco e grava a imagem. Devolve o excerto como ficou guardado."""
    ids = {e["id"] for e in banco["excertos"]}
    base = slug(ex["titulo"])
    novo, k = base, 2
    while novo in ids:
        novo, k = f"{base}_{k}", k + 1
    PASTA_IMG.mkdir(exist_ok=True)
    (PASTA_IMG / f"{novo}.jpg").write_bytes(imagem)
    guardado = {
        "id": novo,
        "titulo": ex["titulo"], "compositor": ex["compositor"], "tonalidade": ex["tonalidade"],
        "armacao": ex["armacao"], "tempo": [int(x) for x in ex["tempo"]],
        "bpm": int(ex.get("bpm") or 60), "bpmFinal": int(ex["bpmFinal"]) if ex.get("bpmFinal") else None,
        "repeticao": bool(ex.get("repeticao")),
        "imagem": f"excertos/{novo}.jpg",
        "fonte": f"transcrição automática (Claude) da imagem enviada pelo Bruno no Telegram ({hoje}) — POR CONFERIR",
        "estado": "PENDING_CONFERENCIA",
        "duvidas": [str(d) for d in (ex.get("duvidas") or [])],
        "pedalTonica": (ex.get("pedalTonica") or "D")[:1].upper(),
        "compassos": list(ex["compassos"]),
    }
    if ex.get("linhas") and sum(ex["linhas"]) == len(ex["compassos"]):
        guardado["linhas"] = list(ex["linhas"])            # compassos em cada pauta da foto
    if ex.get("armacoes"):
        guardado["armacoes"] = {str(k): v for k, v in ex["armacoes"].items()}      # mudanças de armação a meio
    if guardado["bpmFinal"] is None:
        del guardado["bpmFinal"]
    banco["excertos"].append(guardado)
    return guardado


def remover(banco: dict, id_: str) -> dict | None:
    for i, e in enumerate(banco["excertos"]):
        if e["id"] == id_:
            banco["excertos"].pop(i)
            img = RAIZ / e.get("imagem", "")
            if e.get("imagem", "").startswith("excertos/") and img.is_file():
                img.unlink()
            return e
    return None


def conferir(banco: dict, id_: str, hoje: str) -> dict | None:
    for e in banco["excertos"]:
        if e["id"] == id_:
            e["estado"] = "CONFERIDO"
            e["fonte"] = re.sub(r" — POR CONFERIR$", "", e.get("fonte", "")) + f"; ouvida e conferida pelo Bruno ({hoje})"
            return e
    return None


# ------------------------------------------------------------------ transcrição (Claude)
INSTRUCOES = """És um copista de música. Transcreve o excerto para violino da imagem, compasso a compasso, sem inventar nada.
Responde só com um objecto JSON (sem texto à volta), com estes campos:
 "titulo": nome da obra e da secção (ex.: "Czardas — Allegro vivo"); usa a legenda do Bruno se houver;
   sem legenda nem nome escrito na imagem, NÃO adivinhes a obra: "Excerto sem nome — <tonalidade>" e compositor "Por identificar";
 "compositor"; "tonalidade" em português (ex.: "Ré menor");
 "armacao": a tonalidade MAIOR com a mesma armação de clave (Ré menor → "F"; Sol menor → "Bb"; sem acidentes → "C");
 "armacoes": só se a armação MUDAR a meio (barra dupla e armação nova): {"5": "G"} = a partir do 5.º compasso DESTA lista
   vale a armação de Sol maior; usa as mesmas letras de "armacao". Vê o início de cada pauta: se a armação for outra, mudou;
 "tempo": [numerador, denominador]; "bpm": andamento inicial de estudo por semínima (lento, ~metade do final);
 "bpmFinal": andamento da obra por semínima (se estiver escrito ou for conhecido; senão omite);
 "repeticao": true se o trecho tem barras de repetição; "pedalTonica": letra da tónica (ex.: "D");
 "compassos": lista de strings, uma por compasso, no formato:
   notas em inglês com oitava científica (C4 = dó central; A4 = lá 440): "C5", "F#4", "Bb5";
   ESCREVE SEMPRE a altura real que soa (aplica a armação e os acidentes do compasso: em Ré menor um si é "Bb4");
   duração em semicolcheias depois de ":" (omitida = 1 semicolcheia): colcheia ":2", colcheia pontuada ":3",
   semínima ":4", semínima pontuada ":6", mínima ":8", mínima pontuada ":12", semibreve ":16";
   pausa = "r:N"; acorde = "G3+D4"; apogiatura (nota pequena) = "~X" imediatamente antes da nota principal;
   "-" no fim de uma nota = ligada (prolongação) à seguinte;
   cada compasso tem de somar exactamente o tamanho do compasso (2/4 = 8 semicolcheias), excepto anacruse ou fim;
   se houver 8va, escreve as notas uma oitava acima; tercinas (um 3 por cima ou por baixo do grupo): de semicolcheias = ":t" (seis = uma semínima),
   de colcheias = ":2t" (três = uma semínima), de semínimas = ":4t" (três = uma mínima); a tercina pode começar numa nota ligada;
   outras quiálteras não existem neste formato: aproxima e diz em "duvidas";
 "duvidas": lista curta (português europeu) de leituras incertas, com o número do compasso.
Exemplo de compasso em 2/4: "~C5 ~D5 C5 B4 C5 E5 G5 Bb5 G5 E5" (duas apogiaturas e oito semicolcheias)."""


class ClaudeIndisponivel(RuntimeError):
    """O Claude não respondeu (sem sessão, sem rede, limite): a foto está boa e deve ser tentada outra vez."""


def _perguntar_cli(mensagens: list[dict], sistema: str = "") -> str:
    """Claude Code do PC («claude -p»), sem chave da API e sem nenhuma ferramenta: só vê a imagem e responde.
    HERMES_CLAUDE_CONFIG = pasta da sessão a usar (o bot Executor indica a da Editora)."""
    exe = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("ANTHROPIC", "CLAUDE"))}
    if os.environ.get("HERMES_CLAUDE_CONFIG"):
        env["CLAUDE_CONFIG_DIR"] = os.environ["HERMES_CLAUDE_CONFIG"]
    # uma só mensagem: a imagem e, nas correcções, a resposta anterior com os erros
    blocos = []
    for m in mensagens:
        c = m["content"]
        if m["role"] == "assistant":
            blocos.append({"type": "text", "text": "A tua resposta anterior foi:\n" + str(c)})
        else:
            blocos += c if isinstance(c, list) else [{"type": "text", "text": c}]
    entrada = json.dumps({"type": "user", "message": {"role": "user", "content": blocos}}) + "\n"
    try:
        r = subprocess.run([exe, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
                            "--model", MODELO, "--strict-mcp-config", "--tools", "", "--system-prompt", sistema or INSTRUCOES],
                           input=entrada, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=900, env=env, cwd=env.get("CLAUDE_CONFIG_DIR") or None,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ClaudeIndisponivel(str(e)[:200]) from e
    for linha in reversed(r.stdout.splitlines()):
        try:
            d = json.loads(linha)
        except ValueError:
            continue
        if isinstance(d, dict) and d.get("type") == "result":
            if d.get("is_error") or not d.get("result"):
                raise ClaudeIndisponivel(str(d.get("result") or d.get("subtype"))[:200])
            return d["result"].strip()
    raise ClaudeIndisponivel((r.stderr or r.stdout or "sem resposta").strip()[:200])


def achar_pautas(a) -> list[tuple[float, float, float]]:
    """(y da linha de cima, y da de baixo, espaço) de cada pauta DIREITA da imagem (cinzentos). Procura 5 filas
    escuras igualmente separadas e mais claras no meio. Foto torta ou de 2 pautas coladas: lista vazia."""
    import numpy as np

    d = 255 - np.quantile(a, 0.68, axis=1)           # só conta a fila escura em ~70 % da largura: as linhas da pauta
    n, cand = len(d), []
    for e in np.arange(8, min(90, n / 4.2), 0.25):
        ys = np.arange(0, n - 4 * e - 1)
        linhas = np.stack([d[np.rint(ys + m * e).astype(int)] for m in range(5)])
        meios = np.stack([d[np.rint(ys + (m + 0.5) * e).astype(int)] for m in range(4)])
        nota = linhas.min(axis=0) - meios.max(axis=0)
        for k in np.flatnonzero(nota > 25):
            cand.append((float(nota[k] + 0.2 * linhas[:, k].mean()), float(ys[k]), float(e)))
    pautas = []
    for _, y, e in sorted(cand, reverse=True):
        if all(y > b + e or y + 4 * e < c - e for c, b, _ in pautas):
            pautas.append((y, y + 4 * e, e))
    return sorted(pautas)


def preparar_imagem(conteudo: bytes) -> tuple[bytes, str, bool]:
    """Amplia as fotos pequenas (recortes de ecrã) e, quando as pautas estão direitas, desenha uma régua: linhas
    vermelhas finas nas linhas suplementares e o nome de cada linha (clave de sol) à esquerda. Sem a régua, as
    notas agudas saíam uma terceira ao lado (16/12). Devolve (imagem, tipo, tem_régua)."""
    import io

    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    im = Image.open(io.BytesIO(conteudo)).convert("RGB")
    k = max(1, min(4, round(2400 / im.width)))
    if k > 1:
        im = im.resize((im.width * k, im.height * k), Image.LANCZOS)
    pautas = achar_pautas(np.asarray(im.convert("L")))
    if pautas:
        e = pautas[0][2]
        margem, topo = round(e * 4), round(e * 4)
        novo = Image.new("RGB", (im.width + margem, im.height + topo), "white")
        novo.paste(im, (margem, topo))
        des, letra = ImageDraw.Draw(novo), ImageFont.load_default(size=max(10, round(e * 0.85)))
        for cima, baixo, e in pautas:
            for m, nome in enumerate(("F5", "D5", "B4", "G4", "E4")):
                des.text((4, topo + cima + m * e), nome, fill=(0, 0, 200), font=letra, anchor="lm")
            for m, nome in enumerate(("A5", "C6", "E6", "G6"), 1):
                y = topo + cima - m * e
                des.line([(margem, y), (novo.width, y)], fill=(255, 120, 120), width=1)
                des.text((4, y), nome, fill=(200, 0, 0), font=letra, anchor="lm")
            for m, nome in enumerate(("C4", "A3"), 1):
                y = topo + baixo + m * e
                des.line([(margem, y), (novo.width, y)], fill=(255, 120, 120), width=1)
                des.text((4, y), nome, fill=(200, 0, 0), font=letra, anchor="lm")
        im = novo
    out = io.BytesIO()
    im.save(out, "PNG")
    if out.tell() > 4_500_000:                     # limite do Claude por imagem: 5 MB
        out = io.BytesIO()
        im.save(out, "JPEG", quality=88)
        return out.getvalue(), "image/jpeg", bool(pautas)
    return out.getvalue(), "image/png", bool(pautas)


REGUA = (" A imagem tem uma régua acrescentada por mim, que não faz parte da música: o nome de cada LINHA está escrito à "
         "esquerda (azul = linhas da pauta, vermelho = linhas suplementares, prolongadas a vermelho; nomes sem acidentes, "
         "em clave de sol). Lê a altura de cada cabeça por essa régua: em cima de uma linha é o nome dela, entre duas "
         "linhas é a nota do meio. Depois aplica a armação e os acidentes.")


def juntar_folha(imagens: list[bytes]) -> tuple[bytes, list[list[int]]]:
    """Várias fotos, pela ordem dada, numa folha só (de cima para baixo). Devolve (jpg, [[y0, y1, largura], …])."""
    import io

    from PIL import Image, ImageOps

    ims = [ImageOps.exif_transpose(Image.open(io.BytesIO(b))).convert("RGB") for b in imagens]
    larg = min(2000, max(i.width for i in ims))
    ims = [i.resize((round(i.width * k), round(i.height * k)), Image.LANCZOS)
           for i in ims for k in (min(larg / i.width, 1.8),)]
    folga = round(larg * 0.02)
    folha = Image.new("RGB", (larg, sum(i.height for i in ims) + folga * (len(ims) - 1)), "white")
    y, cortes = 0, []
    for i in ims:
        folha.paste(i, (0, y))
        cortes.append([y, y + i.height, i.width])
        y += i.height + folga
    out = io.BytesIO()
    folha.save(out, "JPEG", quality=90)
    return out.getvalue(), cortes


def _partes(folha: bytes, cortes: list[list[int]]) -> list[tuple[bytes, str, bool]]:
    """Cada foto da folha, separada e ampliada: a folha inteira chegava ao leitor pequena de mais."""
    import io

    from PIL import Image

    im, r = Image.open(io.BytesIO(folha)), []
    for y0, y1, larg in cortes:
        b = io.BytesIO()
        im.crop((0, y0, larg, y1)).save(b, "PNG")
        r.append(preparar_imagem(b.getvalue()))
    return r


def transcrever(conteudo: bytes, tipo: str, legenda: str = "", cortes: list | None = None) -> dict:
    """cortes: a imagem é uma folha feita de várias fotos (juntar_folha) e lê-se como uma música só.
    Com ANTHROPIC_API_KEY usa a API; sem ela, o Claude Code instalado no PC."""
    cliente = None
    if os.environ.get("ANTHROPIC_API_KEY"):
        import anthropic

        cliente = anthropic.Anthropic()
    regua, partes = False, _partes(conteudo, cortes) if cortes else []
    if tipo != "application/pdf" and not partes:
        try:
            conteudo, tipo, regua = preparar_imagem(conteudo)
        except Exception as e:             # sem Pillow/numpy: segue com a imagem original
            print("aviso: não preparei a imagem:", e)
    if tipo == "application/pdf":
        bloco = {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                                 "data": base64.standard_b64encode(conteudo).decode()}}
    else:
        bloco = {"type": "image", "source": {"type": "base64", "media_type": tipo,
                                              "data": base64.standard_b64encode(conteudo).decode()}}
    pedido = "Transcreve este excerto." + (f" Legenda do Bruno: «{legenda}»." if legenda else "") + (REGUA if regua else "")
    blocos = [bloco]
    if partes:
        blocos = []
        for n, (b, t, _) in enumerate(partes, 1):
            blocos += [{"type": "text", "text": f"Foto {n} de {len(partes)}:"},
                       {"type": "image", "source": {"type": "base64", "media_type": t,
                                                    "data": base64.standard_b64encode(b).decode()}}]
        pedido = (f"Estas {len(partes)} fotos são UM SÓ excerto, por esta ordem: a música continua de uma para a outra. "
                  "Devolve um único JSON com todos os compassos seguidos. Clave, armação e compasso que não se repitam numa "
                  "foto são os da anterior. Se um compasso ficar cortado entre duas fotos, junta as duas metades; se a mesma "
                  "pauta aparecer em duas fotos, escreve-a só uma vez (e diz em \"duvidas\")."
                  + (f" Nome dado pelo Bruno: «{legenda}»." if legenda else "") + (REGUA if any(p[2] for p in partes) else ""))
    mensagens = [{"role": "user", "content": [*blocos, {"type": "text", "text": pedido}]}]
    ultimo = None
    for _ in range(3):
        if cliente:
            r = cliente.beta.messages.create(
                model=MODELO, max_tokens=16000, system=INSTRUCOES, messages=mensagens,
                output_config={"effort": "high"},
                betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            )
            if r.stop_reason == "refusal":
                raise RuntimeError("o modelo recusou transcrever esta imagem")
            resposta = r.content
            texto = "".join(b.text for b in r.content if b.type == "text").strip()
        else:
            resposta = texto = _perguntar_cli(mensagens)
        m = re.search(r"\{.*\}", texto, re.S)
        try:
            ex = json.loads(m.group(0)) if m else None
        except json.JSONDecodeError:
            ex = None
        erros = ["a resposta não é um JSON válido"] if ex is None else validar(ex)
        if not erros:
            return ex
        ultimo = erros
        mensagens += [{"role": "assistant", "content": resposta},
                      {"role": "user", "content": "Há erros, corrige e devolve o JSON completo:\n- " + "\n- ".join(erros[:20])}]
    raise RuntimeError("a transcrição não ficou válida: " + "; ".join(ultimo[:5]))


def pdf_para_jpg(pdf: bytes) -> bytes:
    import fitz

    doc = fitz.open(stream=pdf, filetype="pdf")
    return doc[0].get_pixmap(dpi=150).tobytes("jpg")


# ------------------------------------------------------------------ GitHub (commit no main + publicar o site)
def publicar(msg: str) -> None:
    def git(*a):
        subprocess.run(["git", *a], cwd=RAIZ, check=True)
    git("add", "-A", "08_DADOS/excertos", "excertos")
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=RAIZ).returncode == 0:
        return
    git("-c", "user.name=HERMES Telegram", "-c", "user.email=hermes-bot@users.noreply.github.com", "commit", "-qm", msg)
    for _ in range(4):
        if subprocess.run(["git", "push", "-q", "origin", "HEAD:main"], cwd=RAIZ).returncode == 0:
            break
        git("pull", "-q", "--rebase", "origin", "main")
    else:
        raise RuntimeError("não consegui gravar no GitHub")
    repo, tok = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if repo and tok:      # um push feito pelo bot não dispara o workflow das Pages: pede-o explicitamente
        req = urllib.request.Request(f"https://api.github.com/repos/{repo}/actions/workflows/pages.yml/dispatches",
                                     data=b'{"ref":"main"}', method="POST",
                                     headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"})
        try:
            urllib.request.urlopen(req, timeout=30).read()
        except Exception as e:
            print("aviso: não consegui pedir a publicação das Pages:", e)


# ------------------------------------------------------------------ Telegram
class Telegram:
    def __init__(self, token: str):
        self.base = f"https://api.telegram.org/bot{token}/"
        self.ficheiros = f"https://api.telegram.org/file/bot{token}/"

    def chamar(self, metodo: str, t_http: int = 60, **dados):
        corpo = json.dumps(dados).encode()
        req = urllib.request.Request(self.base + metodo, data=corpo, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=t_http) as r:
            j = json.load(r)
        if not j.get("ok"):
            raise RuntimeError(f"Telegram {metodo}: {j}")
        return j["result"]

    def enviar(self, chat, texto, botoes=None):
        d = {"chat_id": chat, "text": texto, "parse_mode": "HTML", "disable_web_page_preview": True}
        if botoes:
            d["reply_markup"] = {"inline_keyboard": botoes}
        return self.chamar("sendMessage", **d)

    def baixar(self, file_id: str) -> bytes:
        f = self.chamar("getFile", file_id=file_id)
        with urllib.request.urlopen(self.ficheiros + f["file_path"], timeout=120) as r:
            return r.read()


MENU = [[{"text": "➕ Adicionar excerto", "callback_data": "add"}],
        [{"text": "📚 Os meus excertos", "callback_data": "lista"}],
        [{"text": "🗑 Excluir excerto", "callback_data": "del"}]]


def esc(t: str) -> str:
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def tratar(tg: Telegram, u: dict, dono: str, hoje: str) -> None:
    msg = u.get("message") or (u.get("callback_query") or {}).get("message") or {}
    de = (u.get("message") or u.get("callback_query") or {}).get("from", {})
    chat = msg.get("chat", {}).get("id")
    if chat is None:
        return
    if str(de.get("id")) != str(dono):
        tg.enviar(chat, "Este bot é privado (HERMES Violin Lab)." if dono else
                  f"O seu número no Telegram é <b>{de.get('id')}</b>. Ponha-o no segredo TELEGRAM_DONO do GitHub "
                  "para o bot passar a obedecer-lhe.")
        return

    cb = u.get("callback_query")
    if cb:
        tg.chamar("answerCallbackQuery", callback_query_id=cb["id"])
        d = cb.get("data", "")
        banco = ler_banco()
        if d == "add":
            tg.enviar(chat, "Mande a <b>foto</b> (ou o <b>PDF</b>) do excerto. Se quiser, escreva o nome na legenda "
                            "(ex.: «Czardas — Allegro vivo»). Eu transcrevo, guardo e publico no site.")
        elif d == "lista":
            if not banco["excertos"]:
                tg.enviar(chat, "Ainda não há excertos.", MENU)
            else:
                tg.enviar(chat, "Os seus excertos (toque para estudar):",
                          [[{"text": ("🕓 " if e.get("estado") == "PENDING_CONFERENCIA" else "🎻 ") + e["titulo"][:60],
                             "url": f"{SITE}#{e['id']}"}] for e in banco["excertos"]])
        elif d == "del":
            if not banco["excertos"]:
                tg.enviar(chat, "Não há excertos para excluir.")
            else:
                tg.enviar(chat, "Qual excerto quer excluir?",
                          [[{"text": "🗑 " + e["titulo"][:60], "callback_data": "x:" + e["id"]}] for e in banco["excertos"]]
                          + [[{"text": "Cancelar", "callback_data": "nada"}]])
        elif d.startswith("x:"):
            e = next((e for e in banco["excertos"] if e["id"] == d[2:]), None)
            if e:
                tg.enviar(chat, f"Excluir <b>{esc(e['titulo'])}</b>? Sai do banco e do site.",
                          [[{"text": "Sim, excluir", "callback_data": "xs:" + e["id"]},
                            {"text": "Não", "callback_data": "nada"}]])
        elif d.startswith("xs:"):
            e = remover(banco, d[3:])
            if e:
                gravar_banco(banco)
                publicar(f"Excertos: excluído «{e['titulo']}» (pedido no Telegram)")
                tg.enviar(chat, f"🗑 <b>{esc(e['titulo'])}</b> foi excluído. O site actualiza-se em 1–2 minutos.", MENU)
        elif d.startswith("ok:"):
            e = conferir(banco, d[3:], hoje)
            if e:
                gravar_banco(banco)
                publicar(f"Excertos: «{e['titulo']}» conferido pelo Bruno")
                tg.enviar(chat, f"✅ <b>{esc(e['titulo'])}</b> marcado como conferido.")
        return

    m = u["message"]
    foto, doc = m.get("photo"), m.get("document")
    if foto or doc:
        if doc and not (doc.get("mime_type", "").startswith("image/") or doc.get("mime_type") == "application/pdf"):
            tg.enviar(chat, "Só consigo ler fotos (JPG/PNG) ou PDF.")
            return
        tg.enviar(chat, "⏳ Recebi. A transcrever nota a nota (1 a 3 minutos)…")
        try:
            fid = foto[-1]["file_id"] if foto else doc["file_id"]
            dados = tg.baixar(fid)
            tipo = "image/jpeg" if foto else doc["mime_type"]
            ex = transcrever(dados, tipo, m.get("caption", ""))
            imagem = pdf_para_jpg(dados) if tipo == "application/pdf" else dados
            banco = ler_banco()
            e = adicionar(banco, ex, imagem, hoje)
            gravar_banco(banco)
            publicar(f"Excertos: novo «{e['titulo']}» (enviado no Telegram)")
        except Exception as erro:
            tg.enviar(chat, f"❌ Não consegui: {esc(str(erro))[:500]}\nTente uma foto mais nítida, de frente, com a pauta inteira.")
            return
        duv = "".join(f"\n• {esc(x)}" for x in e["duvidas"][:8])
        tg.enviar(chat, f"🎻 <b>{esc(e['titulo'])}</b> — {esc(e['compositor'])}, {esc(e['tonalidade'])}, "
                        f"{len(e['compassos'])} compassos.\nJá está no site (1–2 minutos para aparecer). "
                        "Ouça-o ao lado da foto: se as notas estiverem certas, carregue em ✅."
                        + (f"\n\nLeituras incertas:{duv}" if duv else ""),
                  [[{"text": "▶ Estudar agora", "url": f"{SITE}#{e['id']}"}],
                   [{"text": "✅ Conferido (notas certas)", "callback_data": "ok:" + e["id"]}],
                   [{"text": "🗑 Excluir (ficou mal)", "callback_data": "xs:" + e["id"]}]])
        return
    tg.enviar(chat, "<b>Excertos particulares</b> — o que quer fazer?", MENU)


def main() -> int:
    token = os.environ.get("TELEGRAM_TOKEN")
    if not token:
        print("sem TELEGRAM_TOKEN: nada a fazer")
        return 0
    dono = os.environ.get("TELEGRAM_DONO", "").strip()
    duracao = int(os.environ.get("DURACAO", "270"))
    hoje = time.strftime("%d/%m/%Y")
    tg = Telegram(token)
    try:
        tg.chamar("setMyCommands", commands=[{"command": "excertos", "description": "Menu dos excertos"},
                                              {"command": "adicionar", "description": "Adicionar excerto (foto ou PDF)"},
                                              {"command": "excluir", "description": "Excluir excerto"}])
    except Exception as e:
        print("aviso setMyCommands:", e)
    fim, offset = time.time() + duracao, None
    while time.time() < fim:
        espera = max(1, min(50, int(fim - time.time())))
        try:
            ups = tg.chamar("getUpdates", t_http=espera + 15, offset=offset, timeout=espera,
                            allowed_updates=["message", "callback_query"])
        except Exception as e:
            print("getUpdates falhou:", e)
            time.sleep(5)
            continue
        for u in ups:
            offset = u["update_id"] + 1
            # comandos de texto viram os botões do menu
            txt = ((u.get("message") or {}).get("text") or "").strip().lower()
            if txt.startswith("/adicionar"):
                u = {"callback_query": {"id": None, "data": "add", "from": u["message"]["from"], "message": u["message"]}}
            elif txt.startswith("/excluir"):
                u = {"callback_query": {"id": None, "data": "del", "from": u["message"]["from"], "message": u["message"]}}
            try:
                if u.get("callback_query") and u["callback_query"]["id"] is None:
                    cbq = u["callback_query"]
                    cbq["id"] = "0"
                    tratar(_SemResposta(tg), u, dono, hoje)
                else:
                    tratar(tg, u, dono, hoje)
            except Exception as e:
                print("erro ao tratar", u.get("update_id"), e)
    if offset is not None:      # confirma ao Telegram o que já foi tratado
        try:
            tg.chamar("getUpdates", offset=offset, timeout=0)
        except Exception:
            pass
    return 0


class _SemResposta:
    """Comandos de texto passam pelo mesmo caminho dos botões, sem responder a um callback que não existe."""
    def __init__(self, tg):
        self.tg = tg

    def chamar(self, metodo, **d):
        return None if metodo == "answerCallbackQuery" else self.tg.chamar(metodo, **d)

    def enviar(self, *a, **k):
        return self.tg.enviar(*a, **k)

    def __getattr__(self, n):
        return getattr(self.tg, n)


# ------------------------------------------------------------------ caixa de entrada (fotos deixadas pelo bot Executor do PC)
ENTRADA = BANCO.parent / "entrada"
TIPOS = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".pdf": "application/pdf"}


def avisar(texto: str, botoes=None) -> None:
    """Mensagem para o Bruno pelo bot Executor (só sendMessage: não interfere com o Executor a ler as mensagens)."""
    tok, dono = os.environ.get("TELEGRAM_AVISO_TOKEN"), os.environ.get("TELEGRAM_DONO")
    if tok and dono:
        try:
            Telegram(tok).enviar(dono, texto, botoes)
        except Exception as e:
            print("aviso Telegram falhou:", e)


def processar_entrada(entrada: Path | None = None) -> list[dict]:
    """Transcreve cada imagem/PDF de 08_DADOS/excertos/entrada (nome opcional num .txt com o mesmo nome),
    junta-a ao banco, apaga-a da entrada e publica. Devolve os excertos criados."""
    entrada = entrada or BANCO.parent / "entrada"
    hoje, feitos, mexidos = time.strftime("%d/%m/%Y"), [], 0
    for f in sorted(entrada.glob("*")) if entrada.is_dir() else []:
        tipo = TIPOS.get(f.suffix.lower())
        if not tipo:
            continue
        nome_txt = f.with_suffix(".txt")
        legenda = nome_txt.read_text(encoding="utf-8").strip() if nome_txt.exists() else ""
        try:
            dados = f.read_bytes()
            ex = transcrever(dados, tipo, legenda)
            banco = ler_banco()
            e = adicionar(banco, ex, pdf_para_jpg(dados) if tipo == "application/pdf" else dados, hoje)
            gravar_banco(banco)
            feitos.append(e)
        except Exception as erro:
            avisar(f"❌ Excertos: não consegui ler «{esc(legenda or f.name)}»: {esc(str(erro))[:300]}")
            print("falhou", f.name, erro)
        f.unlink()
        mexidos += 1
        if nome_txt.exists():
            nome_txt.unlink()
    if mexidos:
        publicar("Excertos: " + (", ".join(f"novo «{e['titulo']}»" for e in feitos) or "entrada sem excertos válidos"))
    for e in feitos:
        duv = "".join(f"\n• {esc(x)}" for x in e["duvidas"][:8])
        avisar(f"🎻 <b>{esc(e['titulo'])}</b> já está nos Excertos ({len(e['compassos'])} compassos, por conferir)."
               + (f"\n\nLeituras incertas:{duv}" if duv else ""),
               [[{"text": "▶ Estudar agora", "url": f"{SITE}#{e['id']}"}]])
    return feitos


if __name__ == "__main__":
    if "--entrada" in sys.argv:
        processar_entrada()
        sys.exit(0)
    sys.exit(main())
