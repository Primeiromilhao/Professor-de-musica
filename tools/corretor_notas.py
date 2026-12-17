# -*- coding: utf-8 -*-
"""HERMES · corretor: confere o excerto MONTADO com a FOTO, nota por nota, antes de publicar (pedido do Bruno, 17/12/2026).

Duas provas que não dependem uma da outra; um compasso só fica conferido se as duas concordarem com a montagem:
 1. MEDIÇÃO (medir_notas.py, sem IA): a altura de cada cabeça de nota na foto, contando linhas e linhas suplementares.
 2. LEITURA ÀS CEGAS: o leitor recebe cada linha ampliada, sem saber o que foi montado, e diz o que está IMPRESSO
    (nota, sinal à esquerda, duração). Os sinais da armação e do compasso são contas feitas aqui.
Nas ALTURAS manda a medição (a leitura engana-se nas notas muito agudas); no RITMO e nos SINAIS manda a leitura. Uma nota
que não se conseguiu medir só passa se a leitura disser a mesma. O que não ficar provado é relido sozinho, maior; se ainda
assim não houver prova, o compasso fica em dúvida e o excerto não se publica sem o Bruno ver. Testes: tests/test_corretor_notas.py
"""
from __future__ import annotations

import base64
import difflib
import io
import json
import re
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

import medir_notas as mn
from medir_notas import ABAIXO, ACIMA, S, degrau

ESP_MINIMO = 4.6                          # píxeis entre linhas na foto: abaixo disto não se vê, inventa-se
ORD = "FCGDAEB"
DURS = ("1", "2", "3", "4", "6", "8", "12", "16", "t", "2t", "4t")
ARM = {"C": 0, "G": 1, "D": 2, "A": 3, "E": 4, "B": 5, "F#": 6, "C#": 7, "F": -1, "Bb": -2, "Eb": -3, "Ab": -4, "Db": -5,
       "Gb": -6, "Cb": -7}
SISTEMA = """És um copista de música. Recebes trechos ampliados de UMA pauta de violino (clave de sol) e dizes só o que está IMPRESSO. Não corrijas, não completes, não adivinhes a obra.
À esquerda de cada trecho há uma régua minha: o nome de cada LINHA (azul = linhas da pauta; vermelho = linhas suplementares, prolongadas a tracejado). Em cima da linha é esse nome; entre duas linhas é a nota do meio.
Responde só com JSON: {"1": ["compasso", "compasso"], "2": [...]} — a chave é o número do trecho; cada compasso é uma string com as notas separadas por espaço:
 nota = letra inglesa + oitava da POSIÇÃO na pauta, SEM aplicar armação nem acidentes anteriores: "F5";
 se houver um sinal impresso mesmo à esquerda dessa cabeça, junta-o a seguir: "F5#", "B4b", "E5n" (bequadro), "F5x" (dobrado sustenido). Só se o vires impresso nessa nota;
 se a nota está debaixo de um sinal 8va, acrescenta "^": "A5^";
 duração em semicolcheias depois de ":" (omitida = 1): colcheia ":2", colcheia com ponto ":3", semínima ":4", com ponto ":6", mínima ":8", ":12", semibreve ":16"; tercina (grupo com um 3 impresso): de semicolcheias ":t", de colcheias ":2t", de semínimas ":4t" em cada nota do grupo;
 pausa "r:N"; acorde "G3+D4:4" (de baixo para cima); apogiatura (nota pequena) "~X" antes da principal; "-" no fim = ligada por ligadura de prolongação à mesma nota seguinte;
 cabeça que não consegues ver bem: "?";
 só se houver uma ARMAÇÃO de clave impressa antes das notas do compasso (no início da pauta ou depois de uma barra dupla), começa a string desse compasso por ela: "[1#]", "[3#]", "[2b]"; armação vazia depois da clave: "[0]". Uma armação no fim da pauta, sem notas a seguir, não conta.
Se a pauta do trecho NÃO for de clave de sol (viola, piano…), responde para esse trecho só ["OUTRA CLAVE"].
Um compasso cortado pela margem do trecho também conta: escreve as notas que lá estão. Ignora dedilhados, arcadas, letras e números."""


# ------------------------------------------------------------------ o que está escrito ↔ o que soa
def _partes(tok: str):
    """'~C5', 'F#4:2-', 'G3+D4:4', 'r:4' → (graça, [notas], duração, ligada)."""
    g, lig = tok.startswith("~"), tok.endswith("-")
    corpo, _, d = tok.lstrip("~").rstrip("-").partition(":")
    return g, ([] if corpo == "r" else corpo.split("+")), d or "1", lig


def soa(compasso: str, armacao: str) -> str | None:
    """Passa o que está impresso (F5#, B4n, A5^) ao formato do site (altura real). None se houver algo por ler."""
    n, est, out = ARM[armacao], {}, []
    base = {l: ("#" if l in ORD[:n] else "") if n >= 0 else ("b" if l in ORD[n:] else "") for l in "CDEFGAB"}
    for tok in compasso.split():
        g, notas, d, lig = _partes(tok)
        if d not in DURS:                                       # fusas e outras durações que o site não desenha
            return None
        r = []
        for q in notas:
            m = re.fullmatch(r"([A-G])(\d)(#|b|n|x|bb)?(\^)?", q)
            if not m or m[3] in ("x", "bb"):
                return None
            k = (m[1], m[2])
            if m[3]:
                est[k] = "" if m[3] == "n" else m[3]
            r.append(m[1] + est.get(k, base[m[1]]) + str(int(m[2]) + (1 if m[4] else 0)))
        corpo = "+".join(r) if notas else "r"
        out.append(("~" if g else "") + corpo + ("" if d == "1" else ":" + d) + ("-" if lig else ""))
    return " ".join(out)


def fundir(compasso: str) -> str:
    """A5:4- A5:2 → A5:6. Duas notas ligadas soam como uma."""
    out = []
    for tok in compasso.split():
        g, notas, d, lig = _partes(tok)
        if out and not g and not d.endswith("t") and notas and out[-1].endswith("-"):
            _, n0, d0, _ = _partes(out[-1])
            if n0 == notas and not d0.endswith("t"):
                out[-1] = "+".join(notas) + f":{int(d0) + int(d)}" + ("-" if lig else ""); continue
        out.append(tok)
    return " ".join(out)


def canonico(compasso: str) -> list[str]:
    """Para comparar: acordes por ordem, pausas seguidas somadas, sem as marcas que não mudam nada."""
    out = []
    for tok in compasso.split():
        g, notas, d, lig = _partes(tok)
        if not notas and out and out[-1].startswith("r:") and not (d + out[-1]).endswith("t") and not d.endswith("t"):
            out[-1] = f"r:{int(out[-1][2:]) + int(d)}"
            continue
        corpo = "+".join(sorted(notas, key=degrau)) if notas else "r"
        out.append(("~" if g else "") + corpo + ("" if g else ":" + d))
    return out


def alturas(compasso: str, escrito: str | None = None) -> list[tuple[int, bool]]:
    """[(degrau, obrigatória)]. Apogiaturas e cabeças brancas (mínimas) não têm de aparecer na medição."""
    out = []
    for tok in (escrito or compasso).split():
        g, notas, d, _ = _partes(tok)
        for q in sorted(notas, key=lambda q: degrau(re.sub(r"[^A-G0-9]", "", q))):
            out.append((degrau(re.sub(r"[^A-G0-9]", "", q)), d.endswith("t") or not g and int(d) < 8))
    return out


# ------------------------------------------------------------------ prova 1: medição
def cotejar(cab: list, notas: list[tuple[int, bool]]) -> dict:
    """Alinha as cabeças medidas [(x, degrau ou nan)] com as notas escritas. Devolve o estado de cada nota ('certa', 'trocada',
    'nan' = há cabeça mas não se mediu, 'falta'), o x de cada uma e as cabeças a mais [(x, nota seguinte)]."""
    M = [h[1] if abs(h[1] - round(h[1])) <= .42 else float("nan") for h in [(x, g if g == g else 99.5) for x, g in cab]]   # a meio de dois degraus: não se sabe
    n, m = len(notas), len(M)
    c = np.full((n + 1, m + 1), 1e9); v = np.zeros((n + 1, m + 1), int); c[0, 0] = 0
    for i in range(n + 1):
        for j in range(m + 1):
            if i and j:
                h = M[j - 1]
                p = .25 if h != h else (0 if abs(h - notas[i - 1][0]) <= .42 else 1.5)
                if c[i - 1, j - 1] + p < c[i, j]: c[i, j], v[i, j] = c[i - 1, j - 1] + p, 1
            falta = 1 if i and notas[i - 1][1] else .05
            if i and c[i - 1, j] + falta < c[i, j]: c[i, j], v[i, j] = c[i - 1, j] + falta, 2
            if j:
                # um sinal (♭ ♯ ♮) colado à esquerda da nota seguinte às vezes parece uma cabeça: custa menos largá-lo
                sinal = j < m and cab[j][0] - cab[j - 1][0] < 2.1 * S and (M[j - 1] != M[j - 1] or M[j] != M[j] or abs(M[j - 1] - M[j]) <= 1.6)
                if c[i, j - 1] + (.4 if sinal else 1) < c[i, j]: c[i, j], v[i, j] = c[i, j - 1] + (.4 if sinal else 1), 4 if sinal else 3
    est, xs, mais, i, j = ["falta"] * n, [None] * n, [], n, m
    while i or j:
        if v[i, j] == 1:
            i, j = i - 1, j - 1; h = M[j]; xs[i] = cab[j][0]
            est[i] = "nan" if h != h else "certa" if abs(h - notas[i][0]) <= .42 else "trocada"
        elif v[i, j] == 2: i -= 1
        else:
            j -= 1
            if v[i, j + 1] == 3 and M[j] == M[j] and all(o for _, o in notas[max(0, i - 1):i + 1]): mais.append((cab[j][0], i))
    return {"est": est, "x": xs, "mais": mais}


def _por_acorde(cab: list) -> list:
    """Cabeças na mesma haste (quase o mesmo x) lêem-se de baixo para cima, como se escrevem os acordes."""
    out = []
    for h in cab:
        if out and h[0] - out[-1][0][0] < .75 * S: out[-1].append(h)
        else: out.append([h])
    return [h for g in out for h in sorted(g, key=lambda h: h[3] if h[3] == h[3] else 99)]


def _impresso(compasso: str, arm: str) -> list[str]:
    """O sinal que teria de estar impresso antes de cada nota do compasso ('' = nenhum)."""
    n, est, out = ARM[arm], {}, []
    for tok in compasso.split():
        for q in sorted(_partes(tok)[1], key=degrau):
            base = ("#" if q[0] in ORD[:n] else "") if n >= 0 else ("b" if q[0] in ORD[n:] else "")
            k = (q[0], q[-1]); out.append("" if q[1:-1] == est.get(k, base) else q[1:-1] or "n"); est[k] = q[1:-1]
    return out


def _ritmo(compasso: str) -> list:
    return [(_partes(x)[0], len(_partes(x)[1]), x.rpartition(":")[2] if ":" in x else "") for x in canonico(compasso)]


def por_provar(compasso: str, est: list[str], leituras: list[str], arm: str) -> str:
    """'' se tudo o que está no compasso ficou provado pela medição e por, pelo menos, uma leitura às cegas."""
    boas = [(l, soa(l, arm)) for l in leituras]
    boas = [(l, s) for l, s in boas if s and _ritmo(s) == _ritmo(compasso)]
    if not boas: return "ritmo"
    notas = lambda c: [q for tok in c.split() for q in sorted(_partes(tok)[1], key=lambda q: degrau(re.sub(r"[^A-G0-9]", "", q)))]
    E, sinal = notas(compasso), _impresso(compasso, arm)
    for k, q in enumerate(E):
        if any(notas(s)[k] == q for _, s in boas): continue                     # lida igual
        if est[k] == "certa" and any((re.search(r"[#bn]", notas(l)[k][1:]) or [""])[0] == sinal[k] for l, _ in boas): continue
        return "nota"
    return ""


# ------------------------------------------------------------------ imagens para o leitor e para o Bruno
def trecho(t, x0: float, x1: float, escala: float = 1.0) -> Image.Image:
    x0, x1, e = max(0, int(x0)), min(t.shape[1], int(x1)), S * escala
    im = Image.fromarray((255 - t[:, x0:x1] * 255).astype(np.uint8)).convert("RGB")
    im = im.resize((int(im.width * escala), int(im.height * escala)), Image.LANCZOS)
    marg = int(3 * e); o = Image.new("RGB", (im.width + marg, im.height), "white"); o.paste(im, (marg, 0))
    d, f = ImageDraw.Draw(o), ImageFont.load_default(size=int(.85 * e))
    for k, nome in enumerate(("E4", "G4", "B4", "D5", "F5", "A5", "C6", "E6", "G6", "B6", "D7")):
        y, sup = (ACIMA + 4 - k) * e, k > 4
        d.text((4, y), nome, fill=(200, 0, 0) if sup else (0, 0, 200), font=f, anchor="lm")
        if sup:
            for x in range(marg, o.width, 14): d.line([(x, y), (x + 4, y)], fill=(255, 150, 150))
    for k, nome in ((1, "C4"), (2, "A3")):
        y = (ACIMA + 4 + k) * e; d.text((4, y), nome, fill=(200, 0, 0), font=f, anchor="lm")
        for x in range(marg, o.width, 14): d.line([(x, y), (x + 4, y)], fill=(255, 150, 150))
    return o.crop((0, int(1.5 * e), o.width, int((ACIMA + 4 + ABAIXO - 2.5) * e)))


def png(im: Image.Image) -> bytes:
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


def _sem_armacao(txt: str) -> str:
    return re.sub(r"\[[^\]]*\]\s*", "", txt)


def _ligar(c: str, leituras: list[str], arm: str) -> str:
    """As ligaduras de prolongação que a leitura viu na foto, postas na montagem (as notas já estão conferidas)."""
    T = c.split()
    for s in (soa(_sem_armacao(x), arm) for x in leituras):
        if not s or canonico(s) != canonico(c) or len(s.split()) != len(T): continue
        T = [t + "-" if u.endswith("-") and not t.endswith("-") else t for t, u in zip(T, s.split())]
    return " ".join(T)


def _nome(g: int) -> str:
    """Degrau medido → nome da linha ou espaço (0 = E4)."""
    n = g + 2 + 28
    return "CDEFGAB"[n % 7] + str(n // 7)


def _juntar_partidos(L: list[str], cheio) -> list[str]:
    """O leitor às vezes parte um compasso em dois: metades seguidas que somam um compasso certo voltam a ser um."""
    def dur(c):
        t = Fraction(0)
        for tok in _sem_armacao(c).split():
            g, _, d, _ = _partes(tok)
            if d not in DURS: return Fraction(99)
            if not g: t += Fraction(2 * int(d[:-1] or 1), 3) if d.endswith("t") else int(d)
        return t
    out = []
    for c in L:
        if out and dur(c) < cheio and dur(out[-1]) < cheio and dur(out[-1]) + dur(c) == cheio and not c.startswith("["): out[-1] += " " + c
        else: out.append(c)
    return out


def ler_as_cegas(trechos: list[Image.Image], perguntar, dicas: list[str] | None = None) -> list[list[str]]:
    """O que está impresso em cada trecho. Falha de leitura = lista vazia (fica em dúvida, nunca conferido)."""
    def ler(a):
        blocos, grupo, out = [], trechos[a:a + 4], []
        for k, im in enumerate(grupo, 1):
            blocos += [{"type": "text", "text": f"Trecho {k}: " + (dicas[a + k - 1] if dicas else "")},
                       {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                    "data": base64.standard_b64encode(png(im)).decode()}}]
        blocos.append({"type": "text", "text": f"Escreve o que está impresso em cada um dos {len(grupo)} trechos."})
        j = {}
        for _ in range(2):
            m = re.search(r"\{.*\}", perguntar([{"role": "user", "content": blocos}], SISTEMA) or "", re.S)
            try:
                j = json.loads(m.group(0)) if m else {}
            except ValueError:
                j = {}
            if isinstance(j, dict) and all(isinstance(j.get(str(k)), list) for k in range(1, len(grupo) + 1)): break
        for k in range(1, len(grupo) + 1):
            L = j.get(str(k)) if isinstance(j, dict) else None
            out.append([" ".join(x.split()) for x in L if isinstance(x, str)] if isinstance(L, list) else [])
        return out

    with ThreadPoolExecutor(3) as ex:                          # três grupos ao mesmo tempo: a conferência demora um terço
        return [x for g in ex.map(ler, range(0, len(trechos), 4)) for x in g]


# ------------------------------------------------------------------ o excerto inteiro
def _preparar(imagens: list[bytes]):
    """Uma entrada por pauta da foto, com as suas casas (compassos) pelas barras."""
    L, menor = [], 99.
    for b in imagens:
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(b))).convert("RGB")
        folha = mn.recortar_folha(im)
        for t, barras, (x0, x1), p in mn.tiras(im):
            menor = min(menor, p["esp"] * folha.width / 2200)
            ini = x0 + 2.2 * S
            lim = [ini] + [x for x in barras if x > ini + 3 * S]
            if not barras or x1 - barras[-1] > 2.6 * S: lim.append(x1 + .5 * S)
            L.append({"t": t, "lim": lim, "x1": x1, "certa": p["certa"], "cab": _por_acorde(mn.cabecas(t, ini + S, x1 + S)),
                      "br": [h for h in mn.brancas(t, ini + S, x1 + S) if h[1] > 8.6 or h[1] < -.6]})
    return L, menor


def _alinhar(A: list, B: list, custo) -> list[tuple[int | None, int | None]]:
    n, m = len(A), len(B); c = np.zeros((n + 1, m + 1)); c[:, 0] = np.arange(n + 1) * .6; c[0] = np.arange(m + 1) * .6
    K = [[custo(a, b) for b in B] for a in A]
    for i in range(1, n + 1):
        for j in range(1, m + 1): c[i, j] = min(c[i - 1, j - 1] + K[i - 1][j - 1], c[i - 1, j] + .6, c[i, j - 1] + .6)
    out, i, j = [], n, m
    while i or j:
        if i and j and abs(c[i, j] - c[i - 1, j - 1] - K[i - 1][j - 1]) < 1e-9: i, j = i - 1, j - 1; out.append((i, j))
        elif i and abs(c[i, j] - c[i - 1, j] - .6) < 1e-9: i -= 1; out.append((i, None))
        else: j -= 1; out.append((None, j))
    return out[::-1]


def conferir(ex: dict, imagens: list[bytes], perguntar, duracao, registo=lambda m: None) -> dict:
    """Confere a montagem `ex` com as fotos. perguntar(mensagens, sistema) → texto; duracao(compasso) → semicolcheias.

    Devolve {"ok", "excerto" (com os compassos que a foto corrigiu), "linhas", "conferidos", "corrigidos", "duvidas":
    [{"compasso", "motivo", "foto": png, "montado", "lido"}], "motivo"}. Só ok=True pode ir para o Hermes."""
    ex = {**ex, "compassos": list(ex["compassos"])}
    res = {"ok": False, "excerto": ex, "linhas": [], "conferidos": [], "corrigidos": [], "duvidas": [], "motivo": ""}
    P, menor = _preparar(imagens)
    if not P:
        return {**res, "motivo": "Não encontrei pautas nesta foto. Mande uma mais de perto, direita e com boa luz."}
    if menor < ESP_MINIMO:
        return {**res, "motivo": "As notas estão pequenas de mais na foto para eu as conferir. Mande-a em partes (2 ou 3 pautas por "
                                 "foto) ou como ficheiro, sem o Telegram a encolher."}
    num, den = ex["tempo"]; cheio = Fraction(num * 16, den); C = ex["compassos"]; A = _armacoes(ex)
    # --- prova 2: cada pauta, ampliada, em trechos que acabam em barras
    T, onde = [], []
    for n, p in enumerate(P):
        corte, a = [], 0
        for k in range(1, len(p["lim"])):
            if p["lim"][k] - p["lim"][a] > 1150 and k - 1 > a: corte.append((a, k - 1)); a = k - 1
        corte.append((a, len(p["lim"]) - 1))
        for a, b in corte:
            T.append(trecho(p["t"], 0 if a == 0 else p["lim"][a] - .4 * S, p["lim"][b] + .6 * S)); onde.append((n, a, b))
    registo(f"{len(P)} pautas, {len(T)} trechos para ler às cegas")
    lido = []                                 # (pauta, x0, x1, escrito)
    for g, ((n, a, b), L) in enumerate(zip(onde, ler_as_cegas(T, perguntar))):
        lim = P[n]["lim"][a:b + 1]; L = _juntar_partidos(L, cheio)
        com = {"p": n, "g": g, "gx": (lim[0], lim[-1])}
        certo = len(L) == len(lim) - 1
        for k, txt in enumerate(L):
            x = (lim[k], lim[k + 1]) if certo else (lim[0], lim[-1])
            lido.append({**com, "x": x, "txt": txt, "casa": certo})
        if not L:
            lido += [{**com, "x": (lim[k], lim[k + 1]), "txt": "?", "casa": True} for k in range(len(lim) - 1)]
    lido = [l for l in lido if "CLAVE" not in l["txt"].upper()]
    if not lido:
        return {**res, "motivo": "Não encontrei nenhuma pauta de violino (clave de sol) nesta foto."}
    for l in lido:                            # «[2b] G5 …»: a armação impressa, lida às cegas
        m = re.match(r"\[(\d)([#b]?)\]\s*", l["txt"]); l["txt"] = re.sub(r"\[[^\]]*\]\s*", "", l["txt"])
        l["lida"] = None if not m or (m[1] != "0" and not m[2]) else int(m[1]) * (-1 if m[2] == "b" else 1)
    # a armação pode mudar a meio: primeiro casam-se os compassos só pela posição das notas, depois é que se aplicam os sinais
    nu = lambda c: [re.sub("[#b]", "", x) for x in canonico(c)]
    K = [nu(c) for c in C]; R = [nu(soa(l["txt"], "C") or "r") for l in lido]
    pares = _alinhar(K, R, lambda a, b: 1 - difflib.SequenceMatcher(None, a, b, False).ratio())
    de = {j: i for i, j in pares if j is not None}
    a = A[0]
    for j, l in enumerate(lido): a = l["arm"] = A[de[j]] if de.get(j) is not None else a
    # --- prova 1: as cabeças de cada trecho contra tudo o que lá devia estar (assim não importa se falhou uma barra)
    for g in sorted({l["g"] for l in lido}):
        js = [j for j, l in enumerate(lido) if l["g"] == g]; p, (x0, x1) = P[lido[js[0]]["p"]], lido[js[0]]["gx"]
        if any(not lido[j]["casa"] for j in js):              # barras por achar: onde está cada compasso, pelas notas lidas
            q = [alturas(soa(lido[j]["txt"], "C") or "") for j in js]; r = cotejar([(h[0], h[3]) for h in p["cab"] if x0 < h[0] < x1], [z for y in q for z in y]); k = 0
            meio = []
            for y in q:
                xs = [x for x, e in zip(r["x"][k:k + len(y)], r["est"][k:k + len(y)]) if x is not None]; meio.append(xs); k += len(y)
            for y, j in enumerate(js):
                if not meio[y]: continue
                ant = max(meio[y - 1]) if y and meio[y - 1] else None; seg = min(meio[y + 1]) if y + 1 < len(js) and meio[y + 1] else None
                # até perto da nota vizinha: cabem as pausas e as mínimas, que não se medem
                lido[j]["xl"] = (x0 if not y else max(min(meio[y]) - 3 * S, ant + .7 * S) if ant else min(meio[y]) - 1.8 * S,
                                 x1 if y == len(js) - 1 else seg - 1.2 * S if seg else max(meio[y]) + 1.5 * S)
        partes = [alturas(C[de[j]] if de.get(j) is not None else soa(lido[j]["txt"], lido[j]["arm"]) or "") for j in js]
        r = cotejar([(h[0], h[3]) for h in p["cab"] if x0 < h[0] < x1], [q for q in partes for q in q])
        k = 0
        for j, q in zip(js, partes):
            xs = [x for x in r["x"][k:k + len(q)] if x is not None]
            lido[j].update(est=r["est"][k:k + len(q)], mais=sum(k <= i < k + len(q) or (i == k + len(q) and j == js[-1]) for _, i in r["mais"]))
            if not lido[j]["casa"] and lido[j].get("xl"): lido[j]["x"] = lido[j]["xl"]
            elif not lido[j]["casa"] and xs: lido[j]["x"] = (min(xs) - 1.8 * S, max(xs) + 1.5 * S)
            k += len(q)

    def medir(l, compasso, pausas=False):
        """(estado das notas, tudo bem?) de um compasso só, contra as cabeças que lhe pertencem."""
        r = cotejar([(h[0], h[3]) for h in P[l["p"]]["cab"] if l["x"][0] < h[0] < l["x"][1]], alturas(compasso))
        # uma pausa às vezes mede-se como cabeça: só se desculpa nas leituras guiadas, que viram a medição e dizem que é pausa
        desculpa = sum(not _partes(t)[1] for t in compasso.split()) if pausas else 0
        return r["est"], len(r["mais"]) <= desculpa and "trocada" not in r["est"] and P[l["p"]]["certa"]

    def brancas(l, c):
        """Mínimas e semibreves fora da pauta, medidas pelo buraco da cabeça: 'sim' (todas certas), '?' (não se viu), 'nao'."""
        quer = [g for tok in c.split() for _, n, d, _ in (_partes(tok),) if d in ("8", "12", "16") for g in map(degrau, n) if g > 8.6 or g < -.6]
        ha = [g for x, g in P[l["p"]]["br"] if l["x"][0] < x < l["x"][1]]; r = "sim"
        livres = [h for h in ha if all(abs(h - g) > .42 for g in quer)]          # as que já têm a sua nota não contradizem as outras
        for g in quer:
            if any(abs(g - h) <= .42 for h in ha): continue
            if any((h > 8) == (g > 8) for h in livres if abs(h - g) < 4): return "nao"
            r = "?"
        return r

    def duvida(i, l, motivo, outro=""):
        foto = None
        if l: foto = png(trecho(P[l["p"]]["t"], l["x"][0] - .5 * S, l["x"][1] + .5 * S, 1.4))
        res["duvidas"].append({"compasso": None if i is None else i + 1, "motivo": motivo, "foto": foto,
                               "montado": "" if i is None else C[i], "lido": outro})

    def muitas(est, c):                                       # notas por medir a mais: a medição não provou nada
        return sum(e in ("falta", "nan") and o for e, (_, o) in zip(est, alturas(c))) > max(1, .55 * len(est))

    def soma(i, c):
        return _dur(duracao, c) == cheio or i in (0, len(C) - 1) and 0 < _dur(duracao, c) <= cheio

    falta = []
    usados = [j for i, j in pares if i is not None and j is not None]
    for i, j in pares:
        if i is None:
            if usados and min(usados) < j < max(usados):
                duvida(None, lido[j], "Há um compasso na foto que não está na montagem.", soa(lido[j]["txt"], lido[j]["arm"]) or lido[j]["txt"])
            continue                                           # música antes ou depois do excerto: não faz mal
        if j is None:
            duvida(i, None, "Este compasso está na montagem, mas não o encontrei na foto."); continue
        l = lido[j]; E, L, arm = C[i], [l["txt"]], l["arm"]
        for s in [x for x in (soa(l["txt"], arm),) if x and "-" in x]:          # igual de som, mas a foto tem a nota escrita em duas ligadas
            if canonico(fundir(s)) == canonico(fundir(E)) and canonico(s) != canonico(E):
                E = C[i] = s; l["est"], bem = medir(l, E); l["mais"] = not bem
        est, bem = l["est"], not l["mais"] and "trocada" not in l["est"] and P[l["p"]]["certa"]
        if bem and brancas(l, E) == "sim" and soma(i, E) and not muitas(est, E) and not por_provar(E, est, L, arm):
            C[i] = _ligar(E, L, arm); res["conferidos"].append(i + 1); continue
        falta.append((i, l, L))

    def recorte(l, folga, escala):
        return trecho(P[l["p"]]["t"], l["x"][0] - .3 * S, l["x"][1] + folga * S, escala)

    def fechar(i, boa, L, arm):
        boa = _ligar(boa, L, arm)
        if canonico(boa) != canonico(C[i]): res["corrigidos"].append((i + 1, C[i], boa))
        C[i] = boa; res["conferidos"].append(i + 1)

    # --- não ficou provado: cada um desses compassos sozinho, maior
    registo(f"{len(falta)} compassos a reler ampliados")
    resto = []
    for (i, l, L), z in zip(falta, ler_as_cegas([recorte(l, .5, 1.6) for _, l, _ in falta], perguntar)):
        z = _juntar_partidos(z, cheio)
        L += [_sem_armacao(z[0])] if len(z) == 1 else []
        E, arm = C[i], l["arm"]; vistas = [x for x in (soa(x, arm) for x in L) if x]; boa = None
        for c in [E, *vistas[::-1]]:
            est, bem = medir(l, c)
            if not soma(i, c) or not bem or brancas(l, c) != "sim" or muitas(est, c) or por_provar(c, est, L, arm): continue
            # para corrigir a montagem é preciso mais: todas as notas medidas e, se forem duas leituras, o mesmo ritmo nas duas
            if c is E or (all(e == "certa" or not o for e, (_, o) in zip(est, alturas(c))) and len(vistas) == 2
                          and _ritmo(vistas[0]) == _ritmo(vistas[1])):
                boa = c; break
        if boa is None: resto.append((i, l, L))
        else: fechar(i, boa, L, arm)
    # --- 17/12: o que sobra lê-se com as alturas MEDIDAS à vista (o leitor só decide ritmo e sinais), duas vezes e a tamanhos
    # diferentes. Só serve se duas leituras derem o mesmo, a soma bater certo e a medição não disser o contrário.
    if resto: registo(f"{len(resto)} compassos a ler com a medição")
    dicas = []
    for i, l, _ in resto:
        M = [h[3] for h in P[l["p"]]["cab"] if l["x"][0] < h[0] < l["x"][1]]
        dicas.append("um só compasso" + ("" if i in (0, len(C) - 1) else f", que soma exactamente {cheio} semicolcheias") + ". Medi com régua a posição das "
                     "cabeças pretas, da esquerda para a direita: " + " ".join("?" if m != m else _nome(round(m)) for m in M)
                     + "; cabeças brancas fora da pauta: " + (" ".join(_nome(round(g)) for x, g in P[l["p"]]["br"] if l["x"][0] < x < l["x"][1]) or "nenhuma medida")
                     + ". Podem faltar cabeças brancas e notas muito agudas, e um sinal pode ter sido medido como cabeça. Diz o compasso inteiro, com o "
                       "ritmo (vê bem as barras, os pontos e os 3 das tercinas) e os sinais impressos.")
    Z = ler_as_cegas([recorte(l, .5, e) for e in (1.6, 2.2) for _, l, _ in resto], perguntar, dicas * 2)
    # quando as duas não coincidem, uma terceira desempata
    chave = lambda z: [canonico(soa(_sem_armacao(x), "C") or "r") for x in _juntar_partidos(z, cheio)]
    N = len(resto); dif = [k for k in range(N) if chave(Z[k]) != chave(Z[k + N])]
    Z3 = dict(zip(dif, ler_as_cegas([recorte(resto[k][1], .5, 1.9) for k in dif], perguntar, [dicas[k] for k in dif])))
    for k, (i, l, L) in enumerate(resto):
        arm, guiadas = l["arm"], []
        for z in (Z[k], Z[k + N], *([Z3[k]] if k in Z3 else [])):
            z = _juntar_partidos(z, cheio)
            if len(z) == 1 and soa(_sem_armacao(z[0]), arm): guiadas.append(soa(_sem_armacao(z[0]), arm))
        vistas = [x for x in (soa(x, arm) for x in L) if x]; boa = None
        votos = {}                                             # leituras possíveis (soma certa e sem contrariar a medição)
        for x in guiadas + vistas:
            if soma(i, x) and medir(l, x, True)[1] and brancas(l, x) != "nao": votos[str(canonico(x))] = votos.get(str(canonico(x)), 0) + 1
        for q, c in enumerate(guiadas):
            outra = max([v for x, v in votos.items() if x != str(canonico(c))] or [0])
            if outra and not (outra == 1 and votos.get(str(canonico(c)), 0) >= 3): continue      # há outra leitura igualmente possível: pergunta-se
            est, bem = medir(l, c, True); igual = [canonico(x) for x in guiadas[:q] + guiadas[q + 1:] + vistas]
            if soma(i, c) and bem and not muitas(est, c) and canonico(c) in igual and (
                    brancas(l, c) == "sim" or brancas(l, c) == "?" and all(canonico(c) == x for x in igual)): boa = c; break
        if boa: fechar(i, boa, L, arm); continue
        for q, c in enumerate(guiadas):                        # em dúvida, mas é melhor do que a montagem: é esta que se mostra
            est, bem = medir(l, c)
            if soma(i, c) and bem and brancas(l, c) != "nao" and not muitas(est, c) and (canonico(c) in [canonico(x) for x in guiadas[q + 1:]] or len(guiadas) == 1): C[i] = _ligar(c, L, arm); break
        est, _ = medir(l, C[i])
        duvida(i, l, "A foto mostra uma nota diferente da montada." if "trocada" in est else
               "O tempo do compasso não bate certo." if not soma(i, C[i]) else "Não consegui confirmar este compasso com a foto.",
               (guiadas or vistas or [""])[-1])
    for k, c in enumerate(C):                 # "-" só entre duas notas iguais seguidas: o resto são arcadas, não prolongações
        T = c.split(); prox = C[k + 1].split()[:1] if k + 1 < len(C) else []
        C[k] = " ".join(t[:-1] if t.endswith("-") and (_partes(t)[1] != _partes((T[n + 1:n + 2] or prox or ["r"])[0])[1]) else t for n, t in enumerate(T))
    res["conferidos"].sort(); res["corrigidos"].sort(); res["duvidas"].sort(key=lambda d: d["compasso"] or 999)
    # --- a armação de cada parte tem de ser a que está impressa (senão todos os sinais dessa parte saem errados)
    votos = {}
    for j, l in enumerate(lido):
        if l["lida"] is not None and de.get(j) is not None:
            ini = next(k for k in range(de[j], -1, -1) if k == 0 or A[k] != A[k - 1])
            votos.setdefault(ini, []).append((l["lida"], j))
    for ini, v in sorted(votos.items()):
        if sum(x == ARM[A[ini]] for x, _ in v) * 2 < len(v):
            x, j = next((x, j) for x, j in v if x != ARM[A[ini]])
            duvida(de[j], lido[j], f"A armação da foto parece ter {abs(x)} {'bemóis' if x < 0 else 'sustenidos'} e a montagem tem outra.")
            if de[j] + 1 in res["conferidos"]: res["conferidos"].remove(de[j] + 1)
    # --- mesmas linhas da foto
    cont = {}
    for i, j in pares:
        if i is not None and j is not None: cont[lido[j]["p"]] = cont.get(lido[j]["p"], 0) + 1
    res["linhas"] = [cont[k] for k in sorted(cont)]
    if sum(res["linhas"]) == len(C): ex["linhas"] = res["linhas"]
    else: ex.pop("linhas", None)
    res["ok"] = not res["duvidas"] and len(res["conferidos"]) == len(C)
    res["motivo"] = ("Todos os compassos conferem com a foto." if res["ok"] else
                     f"{len(res['duvidas'])} compasso(s) por confirmar em {len(C)}.")
    return res


def _armacoes(ex: dict) -> list[str]:
    muda, a, out = {int(k): v for k, v in (ex.get("armacoes") or {}).items()}, ex["armacao"], []
    for n in range(1, len(ex["compassos"]) + 1):
        a = muda.get(n, a); out.append(a)
    return out


def _dur(duracao, c):
    try:
        return duracao(c)
    except ValueError:
        return Fraction(-1)


# ------------------------------------------------------------------ lado a lado para o Bruno
NOMES = {"C": "Dó", "D": "Ré", "E": "Mi", "F": "Fá", "G": "Sol", "A": "Lá", "B": "Si"}
TEMPO = {"1": "♬", "2": "♪", "3": "♪.", "4": "♩", "6": "♩.", "8": "mín.", "12": "mín.", "16": "sem.", "t": "♬3", "2t": "♪3", "4t": "♩3"}


def _fonte(tam: int):
    for f in ("seguisym.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, tam)
        except OSError:
            pass
    return ImageFont.load_default(size=tam)


def desenhar(compasso: str) -> Image.Image:
    """A montagem de um compasso, em pauta simples: cabeças na altura certa, sinais, duração e nome de cada nota."""
    toks = compasso.split(); E, passo = 22, 78
    im = Image.new("RGB", (70 + passo * max(1, len(toks)), 17 * E), "white"); d = ImageDraw.Draw(im); y0 = 11 * E
    f, p = _fonte(22), _fonte(17)
    for k in range(5): d.line([(10, y0 - k * E), (im.width - 10, y0 - k * E)], fill="black", width=2)
    for k, tok in enumerate(toks):
        g, notas, dur, lig = _partes(tok); x = 60 + k * passo; r = E * (.36 if g else .5)
        for q in notas:
            s = degrau(q); y = y0 - s * E / 2
            for s2 in [*range(10, s + 1, 2), *range(-2, s - 1, -2)]:
                d.line([(x - E, y0 - s2 * E / 2), (x + E, y0 - s2 * E / 2)], fill="black", width=2)
            d.ellipse([x - 1.25 * r, y - r, x + 1.25 * r, y + r], fill=None if dur in ("8", "12", "16") else "black", outline="black", width=3)
            if q[1:-1]: d.text((x - 2.1 * E, y), {"#": "♯", "b": "♭"}[q[1:-1]], fill="black", font=f, anchor="lm")
        d.text((x, y0 + 3.1 * E), TEMPO.get(dur, dur) + ("‿" if lig else ""), fill=(90, 90, 90), font=p, anchor="mm")
        nome = "pausa" if not notas else " ".join(NOMES[q[0]] + {"#": "♯", "b": "♭"}.get(q[1:-1], "") for q in notas)
        d.text((x, y0 + 4.3 * E), nome, fill=(0, 0, 160), font=p, anchor="mm")
    return im


def lado_a_lado(d: dict) -> bytes:
    """Uma dúvida de conferir(): em cima a foto, em baixo a montagem."""
    peças = [("FOTO", Image.open(io.BytesIO(d["foto"])).convert("RGB") if d["foto"] else None),
             ("MONTAGEM", desenhar(d["montado"]) if d["montado"] else None)]
    peças = [(n, i) for n, i in peças if i]
    larg = max(i.width for _, i in peças); peças = [(n, i.resize((larg, i.height * larg // i.width)) if i.width > .5 * larg else i) for n, i in peças]
    o = Image.new("RGB", (larg, sum(i.height + 40 for _, i in peças)), "white"); y = 0
    for n, i in peças:
        ImageDraw.Draw(o).text((10, y + 6), n, fill=(180, 0, 0), font=_fonte(24)); o.paste(i, (0, y + 40)); y += i.height + 40
    return png(o)
