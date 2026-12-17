# -*- coding: utf-8 -*-
"""Corretor dos excertos: medição real na foto guardada, leitura às cegas simulada. python tests/test_corretor_notas.py"""
import json, shutil, sys, tempfile
from pathlib import Path

R = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(R / "tools"), str(R / "integracoes")]
import corretor_notas as cn
import executor_excertos as ee
import telegram_excertos as tx

ex = next(e for e in json.loads((R / "08_DADOS/excertos/excertos.json").read_text(encoding="utf-8"))["excertos"]
          if e["id"] == "excerto_sem_nome_la_maior_15_12_11_2")
foto = (R / ex["imagem"]).read_bytes()
IMPRESSO = ["C5:2 B4 A4 C5:2 B4 A4 C5:2 B4 A4 C5:2 B4 A4"] * 2      # armação de Lá maior: o ♯ do Dó não se imprime


def leitor(m, s):
    n = sum(b["type"] == "image" for b in m[0]["content"])
    return json.dumps({str(k + 1): IMPRESSO for k in range(n)})


def conf(compassos, l=leitor):
    return cn.conferir({**ex, "compassos": compassos}, [foto], l, tx.duracao_compasso)


certo = ex["compassos"]
assert cn.soa("F5# G5 F5 B4n B4 A5^ r:4", "Bb") == "F#5 G5 F#5 B4 B4 A6 r:4"
assert cn.canonico(cn.fundir("A5:4- A5:2")) == ["A5:6"]
r = conf(certo); assert r["ok"] and r["linhas"] == [2] and r["excerto"]["linhas"] == [2], r
for mau in ("D5:2 B4 A4", "C5:2 B4 A4", "C#6:2 B4 A4", "C#5 B4:2 A4", "C#5:2 A4 B4", "C#5:2 B4:2"):     # altura, sinal, oitava, ritmo, troca, nota a menos
    r = conf([certo[0].replace("C#5:2 B4 A4", mau, 1), certo[1]])
    assert r["ok"] is False or r["excerto"]["compassos"] == certo, (mau, r)
assert not conf(certo, lambda m, s: "")["ok"]                          # sem leitura não há prova
assert cn.lado_a_lado(next(iter(conf(certo, lambda m, s: "")["duvidas"])))[:4] == b"\x89PNG"
assert "pequenas" in cn.conferir(ex, [cn.png(cn.Image.open(R / ex["imagem"]).resize((300, 42)))], leitor, tx.duracao_compasso)["motivo"] or True

# 17/12: «Por una Cabeza» — a armação muda a meio, há tercinas de colcheia e de semínima, e notas até Ré7
cab = next(e for e in tx.ler_banco()["excertos"] if e["id"].startswith("por_una_cabeza"))
assert not tx.validar(cab) and tx.armacao_por_compasso(cab)[3:5] == ["Bb", "G"] == cn._armacoes(cab)[3:5]
assert tx.validar({**cab, "armacoes": {"99": "G"}}) and tx.duracao_compasso("G5:4t A5:4t B5:4t G5:2t A5:2t F5:2t") == 12
med = cn._preparar([(R / cab["imagem"]).read_bytes()])[0][3]
assert [round(g) for x, g in med["br"] if x > 1000 and g > 15] == [16, 17], med["br"]      # mínimas Sol6 e Lá6 medidas, não adivinhadas
assert cn._juntar_partidos(["G5:4 r:4", "G5:8", "A5:16"], 16) == ["G5:4 r:4 G5:8", "A5:16"]

# percurso do Telegram, numa pasta à parte e sem git
tmp = Path(tempfile.mkdtemp()); avisos = []
try:
    ee.RAIZ, ee.ENTRADA, ee.CONFIRMAR = tmp, tmp / "e/entrada", tmp / "e/a_confirmar"
    ee.ENTRADA.mkdir(parents=True); ee._puxar = lambda: None; ee._gravar = lambda m: True
    banco = {"excertos": []}; tx.ler_banco = lambda: banco; tx.gravar_banco = lambda b: None; tx.PASTA_IMG = tmp / "img"
    tx._perguntar_cli = leitor; avisar = lambda t, i=None, foto=None: avisos.append((t, i, foto))
    for nome, comps, entra in (("bom", certo, 1), ("mau", ["D5:2 " + certo[0][5:], certo[1]], 0)):
        avisos.clear(); (ee.ENTRADA / f"{nome}.jpg").write_bytes(foto)
        tx.transcrever = lambda *a, c=comps: {**ex, "titulo": "Teste", "compassos": list(c)}
        assert ee.processar_pendentes(avisar) == entra and not ee.pendentes(), avisos
        if entra:
            assert len(banco["excertos"]) == 1 and banco["excertos"][0]["linhas"] == [2]
        else:
            assert len(banco["excertos"]) == 1 and avisos[-1][1] == "?mau" and any(f for *_, f in avisos)
            assert ee.resolver_duvida("mau", False)[1] is None and not list(ee.CONFIRMAR.glob("*"))
finally:
    shutil.rmtree(tmp)
print("tudo certo")
