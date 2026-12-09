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

## Propostas, trecho e indicação de corda (dez. 2026)

- **Duas propostas** em cada pedido (um PDF por proposta, separadores no visualizador):
  - **Mais confortável:** menos mudanças, sem extensões, mão estável; a referência é só uma sugestão.
  - **Escola / época:** segue com força os dedilhados das edições de referência da biblioteca. Onde não há
    referência, aplica regras gerais da época (barroco, clássico ou romântico). A época vem da obra
    identificada ou é escolhida pelo utilizador; quando não é identificada, o rótulo di-lo.
- **Dedo + corda:** cada nota leva o dedo (1–4, 0 = corda solta) e, ao lado, a corda em numeração romana
  (I = Mi, II = Lá, III = Ré, IV = Sol), por exemplo «4 II».
- **Linha de corda:** quando uma passagem fica 4 ou mais notas na mesma corda, aparece por baixo da pauta
  «III ·········┐» até à última nota nessa corda. Dentro da linha, as notas mostram só o dedo.
- **Só um trecho:** no visualizador, «✂ Seleccionar trecho» e arrastar sobre a partitura (pode haver
  vários). O motor analisa a música inteira e anota só o trecho.
- **Violino + piano:** só a pauta superior de cada sistema (o violino) é analisada.
- **Robustez:** uma nota fora da tessitura do violino (erro de leitura) já não interrompe a análise; fica
  assinalada para revisão.

API: `variantes=confortavel,escola`, `epoca=auto|barroco|classico|romantico`, `cordas=todas|mudancas`,
`trecho=[{"pagina":1,"x0":…,"y0":…,"x1":…,"y1":…}]` (fracções da página), `formato=json`. Com JSON, a
resposta traz `variantes[]` com `pdf_base64`, `validacao` e `resumo`.

CLI: `python -m violin_annotator partitura.pdf --propostas confortavel,escola --epoca auto --corda todas`

### Ligar o motor (o GitHub Pages não o executa)

- **Windows:** duplo clique em `INICIAR_HERMES.bat`. Na primeira vez instala as dependências (precisa do Python 3).
- **Mac/Linux:** `./iniciar_hermes.sh`.

Abre-se http://localhost:8000 com o HERMES completo e o dedilhado a funcionar.

### Referências: o que existe e o que não existe

O motor procura primeiro na **biblioteca de referências do HERMES** (`reference_library/`) e nos dedilhados
já impressos no PDF do utilizador. **Ainda não pesquisa na Internet**: o IMSLP e outros acervos exigem
aceitar avisos legais e as edições com dedilhado estão em digitalizações que teriam de ser lidas e
verificadas. Cada edição acrescentada à biblioteca (com licença verificada) melhora a proposta
«Escola / época» dessa obra.

## Na plataforma: botão «Fazer dedilhado»

No topo da plataforma HERMES (`hermes.html`) há um botão em destaque **🎻 Fazer dedilhado**.
Abre uma janela com três formas de entregar a partitura — a resposta é sempre um PDF para baixar:

| separador | o que faz |
|---|---|
| 📄 **PDF** | envia o PDF da partitura |
| 📷 **Foto** | uma ou várias fotos (uma por página); a iluminação é corrigida e a página endireitada |
| 🔗 **Link** | endereço de um PDF, ou de uma página web que o contenha (o sistema procura e descarrega o PDF) |

O motor corre em Python, por isso precisa do servidor ligado:

```bash
pip install -r requirements.txt            # + tesseract-ocr recomendado
python -m violin_annotator.server          # abre http://localhost:8000 (plataforma + motor)
```

No GitHub Pages (site estático) o botão aparece, mas o processamento exige um servidor: indique o
endereço em «Servidor de dedilhados», dentro da janela. Para alojar online use o `Dockerfile`
(qualquer serviço que corra contentores: Render, Railway, Fly.io, Cloud Run…).

API: `POST /api/dedilhado` (multipart: `ficheiro`, `url`, `perfil`, `paginas` ex. `7-14`, `contexto`)
→ `application/pdf`, com `X-Resumo` (JSON em base64: `resumo` + `validacao`). Mesmo em erro devolve
um PDF que explica o motivo.

### Validação (identificar a obra ≠ validar o dedilhado)

O resumo começa sempre por `ESTADO DO DEDILHADO:`, que pode ser `DEDILHADO NÃO VALIDADO` ou
`DEDILHADO PARCIALMENTE CORROBORADO POR REFERÊNCIA (não validado por professor)`. A seguir vêm a fonte,
a edição, quantas notas têm referência, a alternativa calculada e as limitações. O motor nunca declara
um dedilhado validado: `teacher_validated` é sempre `false`. A 1.ª página do PDF leva um aviso discreto
na margem.

### Segurança das entradas

| risco | protecção |
|---|---|
| SSRF | só `http(s)`; nomes internos (`localhost`, `*.local`, `*.internal`, sem domínio) e IPs não-globais são recusados; **cada redirecção é validada antes de ligar** (máx. 5) |
| tamanho | 60 MB por download (Content-Length e leitura), 80 MB por upload, 20 fotos, 60 megapíxeis por imagem (verificado no cabeçalho, antes de descodificar), 60 páginas |
| tempo | 30 s por operação de rede, 90 s no total por download |
| tipos | detecção pelos bytes iniciais (PDF/JPEG/PNG/…), não pela extensão |
| servidor | não serve `/.git`, ficheiros ocultos, `tools/`, `tests/` nem o código-fonte; ficheiros temporários em `TemporaryDirectory` (apagados no fim) |
| protecções de terceiros | 401/402/403, CAPTCHA, paywalls e avisos legais (IMSLP) **não são contornados**: o utilizador recebe um PDF que explica o que fazer |

Limitação conhecida: um ataque de DNS rebinding entre a validação e a ligação não está totalmente
excluído (o `urllib` resolve o nome de novo). Para um servidor público, recomenda-se também uma
regra de saída na rede (egress).

### Fotografias

Por ordem: EXIF (o OpenCV respeita a orientação), perspectiva (4 cantos da folha), rotação de
90°/180° (pelas linhas do pentagrama e pelo OSD do Tesseract quando há texto), sombras, inclinação.
A música nunca é binarizada nem apagada para melhorar o OCR; o texto só é mascarado fora das linhas
do pentagrama e com confiança ≥ 75.

No IMSLP o PDF só é entregue depois de aceitar o aviso de direitos de autor no navegador: o
sistema não aceita esse aviso em nome do utilizador; nesse caso cole o endereço directo do PDF.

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
| `inputs.py` | foto → PDF (iluminação/endireitar), link → PDF (página web ou directo) |
| `service.py` | PDF/foto/link → PDF anotado, sempre um PDF |
| `server.py` | servidor da plataforma + API |

## Biblioteca de referências

`reference_library/<id>/meta.json` + `transcription.txt` (+ `score.musicxml` canónico).
Cada entrada declara `license_class` (`PUBLIC_DOMAIN`, `ACADEMIC_DATASET`, `PRIVATE_USER`,
`METADATA_ONLY`), `category` (`HISTORICA`, `PEDAGOGICA`, `PERFORMATIVA`, `EMPIRICA`,
`COMPUTACIONAL`) e `derived_from` (cópias/revisões contam como uma só linhagem).
Entradas `METADATA_ONLY` nunca guardam notas.

Formato de transcrição: `NOTA:duração[:fDEDO][:sCORDA][:pPOSIÇÃO][:down|up][:(|)]`, `|` = barra.

## Testes

```bash
python -m pytest -q          # 94 testes (inclui E2E no navegador e loop das Escalas): OMR, identificação, referências, dedo, corda,
                             # posição, mudança, arco, PDF, preservação visual, foto, link, servidor
python tests/make_fixtures.py   # regenera os PDFs de teste (requer LilyPond)
```
