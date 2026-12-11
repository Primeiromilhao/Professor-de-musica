#!/usr/bin/env python3
"""Publica as correcções de notas enviadas pelo botão «📤 Enviar correcções» do leitor de áudio.

Entrada: o JSON copiado ({"pub:<pdf sem .pdf>:<página>": {"<compasso>|<tempo>": [midi…] | "x"}}).
Saída: 08_DADOS/livros_lidos/<pdf sem .pdf>/p<N>.cor.json (junta às que já existem).
Uso: python tools/publicar_correcoes.py correcoes.json
"""
import json, sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "08_DADOS" / "livros_lidos"


def main(caminho):
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    for chave, cor in dados.items():
        if not chave.startswith("pub:"):
            continue
        base, pag = chave[4:].rsplit(":", 1)
        pasta = OUT / base
        if not (pasta.resolve().is_relative_to(OUT.resolve()) and pasta.is_dir() and pag.isdigit()):
            print("ignorado:", chave)
            continue
        f = pasta / f"p{pag}.cor.json"
        atual = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        for k, v in cor.items():
            if v == "x" or (isinstance(v, list) and all(isinstance(m, int) and 40 <= m <= 110 for m in v)):
                atual[k] = v
        f.write_text(json.dumps(atual, ensure_ascii=False, sort_keys=True), encoding="utf-8")
        print(f, len(atual), "correcções")


if __name__ == "__main__":
    main(sys.argv[1])
