# Assistente de Dedilhados e Arcadas (V1)

**Entrega um PDF de violino → recebe o mesmo PDF anotado** com dedilhados, cordas,
posições, mudanças de posição e arcadas.

```bash
pip install -r requirements.txt          # + apt install tesseract-ocr (recomendado)
python -m violin_annotator partitura.pdf -o saida --perfil pedagogico
```

Saída (pasta `saida/`):

| ficheiro | conteúdo |
|---|---|
| `*_original.pdf` | cópia byte-a-byte do PDF entregue (nunca é alterado) |
| `*_anotado.pdf` | a mesma partitura com as anotações sobrepostas + página final de legenda/resumo |
| `*_auditoria.json` | auditoria de cada decisão: referência, fonte, confiança, custos, alternativas, explicações |
| `*_solucao.musicxml` | representação musical interna com a solução (dedos, cordas, arcos) |

Opções: `--perfil pedagogico|tecnico|cantabile|concerto`, `--beam 50` (K do Beam Search),
`--paginas 3,4`, `--armacao 2` (forçar armação), `--tempo 96`.

## Leitura das anotações

| visual | significado |
|---|---|
| **1 2 3 4 / 0** (azul) | dedo (0 = corda solta) |
| **1** (vermelho) | dedo diferente do impresso na edição (motivo na auditoria) |
| **I II III IV** (verde, por baixo) | corda: I = Mi, II = Lá, III = Ré, IV = Sol |
| **3ª** + linha (laranja) | posição de chegada e linha de mudança de posição |
| ⊓ / V (roxo) | arco para baixo / para cima |
| **?** (vermelho) | leitura incerta — confirmar na partitura |

## Fluxo

```
PDF ─► OMR mínimo (pentagramas, cabeças, hastes, vigas, acidentes, ligaduras, barras,
       dedilhados já impressos)  — cada nota com confiança
    ─► identificação (melodia: Smith-Waterman sobre intervalos + texto do PDF/OCR)
    ─► referência encontrada?
         sim → grelha canónica corrige o OMR; dedilhados das edições = hipótese forte
               (comparação por linhagem/categoria; validação física; pode ser rejeitada)
         não → cálculo puro
    ─► Beam Search (K=50) mão esquerda: corda, dedo, posição, mudanças
    ─► Beam Search do arco com conservação espacial (talão 0 … ponta 1)
    ─► PDF anotado + auditoria + MusicXML
```

## Módulos

| módulo | função |
|---|---|
| `omr.py` | leitura do PDF (raster a 300 dpi) para notas com confiança |
| `references.py` | biblioteca, classes de licença, identificação, alinhamento, consenso entre edições |
| `violin.py` | modelo do violino (cordas, posições, alcance de cada dedo) |
| `fingering.py` | motor de dedilhado (Beam Search, perfis, custos explícitos) |
| `bowing.py` | motor de arcadas (direcção, distribuição, retomadas, divisão de ligaduras) |
| `explain.py` | explicações geradas **apenas** a partir de custos calculados |
| `annotate.py` | desenho vectorial das anotações sobre o PDF original |
| `pipeline.py` | ciclo completo |

## Biblioteca de referências

`reference_library/<id>/meta.json` + `transcription.txt` (+ `score.musicxml` canónico).
Cada entrada declara `license_class` (`PUBLIC_DOMAIN`, `ACADEMIC_DATASET`, `PRIVATE_USER`,
`METADATA_ONLY`), `category` (`HISTORICA`, `PEDAGOGICA`, `PERFORMATIVA`, `EMPIRICA`,
`COMPUTACIONAL`) e `derived_from` (cópias/revisões contam como uma só linhagem).
Entradas `METADATA_ONLY` nunca guardam notas.

Formato de transcrição: `NOTA:duração[:fDEDO][:sCORDA][:pPOSIÇÃO][:down|up][:(|)]`, `|` = barra.

## Testes

```bash
python -m pytest -q          # 30 testes: OMR, identificação, referências, dedo, corda,
                             # posição, mudança, arco, PDF e preservação visual
python tests/make_fixtures.py   # regenera os PDFs de teste (requer LilyPond)
```
