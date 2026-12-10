# Próxima sessão — «Plano de estudo» a partir da partitura

> **Estado (9 dez. 2026) — V1 feita e testada.** Feito:
> - botão «📋 Plano de estudo» → partitura → «a música inteira» ou «só um trecho» (o trecho exclui o resto);
> - `violin_annotator/plan.py` e `POST /api/plano`: tonalidade, escala e oitavas (abre `escalas.html` já configurado),
>   posições, mudanças, extensões, arpejos, cromatismos, cordas dobradas, notas rápidas, ligaduras longas e cruzamentos;
> - relatório mão esquerda / arco / postura e passos com «porquê» e a página exacta verificada, com «Ver só este exercício»;
> - novas lições indexadas por OCR: Ševčík Op. 1 L2 (posições 2–7) e L3 (mudanças, arpejos, cromática).
>
> Falta: recortar uma ZONA dentro da página; indexar Kreutzer, Galamian, Flesch, Op. 8 e Op. 9 (PDFs não estão no acervo);
> fontes da Internet em domínio público.


> Pedido do Bruno (9 dez. 2026), registado para a próxima sessão de desenvolvimento.
> **Objectivo:** estudar excertos e obras **com método**. O HERMES recebe a música que o aluno quer tocar,
> analisa o que ela exige e entrega um plano com **só o material necessário**: a lição exacta, a página exacta,
> o exercício exacto. Nunca o livro inteiro.

## 1. Fluxo pedido

```
PLANO DE ESTUDO
  └─ 1. Entrada da partitura (uma de quatro):
        a) subir PDF          b) subir FOTO (ex.: a passagem difícil)
        c) colar LINK do PDF  d) escolher uma obra que já está no banco de dados do HERMES
  └─ 2. Pergunta: «Analisar a MÚSICA INTEIRA ou um TRECHO?»
        • Música inteira → plano para a obra toda.
        • Trecho → o aluno selecciona a parte (rectângulo sobre a partitura, como já existe no
          visualizador: «✂ Seleccionar trecho»). A análise usa SÓ o trecho: o resto da música é excluído.
  └─ 3. Análise técnica do que foi seleccionado (ver §2)
  └─ 4. Plano de estudo «mastigado» (ver §3), com o material recortado ao exercício ou à página exacta
  └─ 5. Relatório: o que vigiar na mão esquerda, na mão direita/arco, no ombro/postura (ver §4)
  └─ 6. Estudar o material → voltar ao trecho (o ciclo de estudo que já existe nas sessões)
```

Nota: no fluxo de dedilhado actual o trecho é ANOTADO, mas a música inteira é analisada para dar contexto.
**No plano de estudo a regra é a contrária:** o trecho seleccionado é o ÚNICO material analisado.

## 2. Análise técnica (o que a música pede)

A partir das notas lidas (OMR já existente em `violin_annotator/omr.py`) e do dedilhado calculado
(`fingering.py`, que já dá cordas, posições e mudanças):

- **Tonalidade e escalas:** maior/menor (natural, harmónica, melódica), arpejos e, se houver, cromatismos.
  Resultado: «precisa da escala de X maior em N oitavas até à posição P».
- **Mão esquerda:** posições usadas e mudanças (de onde para onde, com que dedo); extensões; cordas
  dobradas (terças, sextas, oitavas…); trilos/ornamentos; afinação de intervalos difíceis.
- **Mão direita / arco:** golpes (detaché, legato, martelé, spiccato, sautillé… quando o OMR os vir),
  ligaduras longas (distribuição do arco, que já é calculada em `bowing.py`), cruzamentos de corda,
  dinâmicas.
- **Coordenação, ritmo e velocidade:** figuras rápidas, andamento, padrões rítmicos.
- **Postura/ombro:** só indicações gerais ligadas ao que foi detectado (ex.: posições altas → ombro e
  polegar). Nunca um diagnóstico do aluno: o HERMES não vê o aluno.

## 3. O plano: material exacto, não livros inteiros

Para cada necessidade técnica encontrada, o plano indica e **abre só o recorte**:

| necessidade | exemplo de material | o que o HERMES mostra |
|---|---|---|
| escala | Galamian / Flesch / Hřímalý, escala de X maior | só essa escala (página ou zona da página) |
| mão esquerda | Ševčík Op. 8 (mudanças de posição), exercício N | só o exercício N |
| arco | Ševčík Op. 2, variante N | só a variante / o exercício |
| estudo | Kreutzer N.º 8 | **página inteira** se o plano pedir o estudo todo; senão **só os compassos** que trabalham o problema do trecho |
| virtuosismo | Paganini, Capricho N | idem: trecho ou página conforme a necessidade |

Regras:
- **Primeiro o que já existe no HERMES:** métodos em `methods/`, lições verificadas em `methodLessons` e
  cadernos Ševčík em `08_DADOS/hermes_training_database_v2.json`. Ševčík continua a ser a 1.ª rota de apoio.
- **Recorte ao exercício:** um PDF com 10 estudos deve mostrar só o estudo pedido. É preciso indexar
  cada método por exercício (página, e se possível a zona da página), com evidência, como já se fez
  para o Ševčík Op. 2 P1 e o Op. 1 L4 (OCR dos cabeçalhos: ver `tools/hermes_db_migrate.py`).
  O visualizador já abre numa página e destaca um intervalo; falta poder recortar uma zona dentro da página.
- **Internet, quando o HERMES não tem o estudo:** procurar edições em domínio público (IMSLP, Mutopia,
  bibliotecas digitais) e trazer o trecho ou a página necessária. **Limites legais:** não contornar avisos
  do IMSLP, CAPTCHA, paywalls nem logins; registar a fonte e a licença (classes já definidas em
  `references.py`); se não for possível descarregar, dar a ligação e pedir ao aluno que carregue o PDF.
  Pede uma decisão: o servidor do motor precisa de acesso à Internet e de uma política de cache
  (guardar ou não os PDFs descarregados).
- **Sem inventar:** cada recomendação diz porquê, com base no que foi detectado («mudança 1.ª→3.ª
  posição na corda Lá nos compassos 4–5 → Ševčík Op. 8 n.º X»). Se o HERMES não tiver um exercício
  adequado indexado, diz isso em vez de propor um genérico.

## 4. Relatório para o aluno (e para o professor)

Secções: **Mão esquerda · Mão direita/arco · Postura/ombro · Escalas · Plano por ordem · Retorno ao trecho**.
Cada ponto liga o «onde» (compasso/nota do trecho) ao «porquê» e ao «estudar». Usa o
`evidenceSchema` e o `studentProfileSchema` já existentes: o HERMES regista o que foi feito; o
professor avalia.

## 5. O que já existe e se reutiliza

- Entradas PDF / foto / link e a selecção de trecho no visualizador: `hermes_score_viewer.js` e `violin_annotator/inputs.py`.
- Leitura das notas, armação, ligaduras e durações: `violin_annotator/omr.py`.
- Dedilhado, cordas, posições e mudanças: `fingering.py`; arcadas: `bowing.py`.
- Lições exactas e páginas verificadas, cadernos Ševčík e o visualizador que abre na página da lição:
  `hermes_training_ui_v2.js` e a base de treino.
- Mapa de competências, grafo CVC e Biblioteca de Mestres:
  `08_DADOS/hermes_cvc_graph_v1.json` e `08_DADOS/hermes_biblioteca_mestres_v1.json`.
- Página de escalas (Flesch/Galamian/Hřímalý com som): `escalas.html`, que poderá abrir directamente na escala pedida.

## 6. Ordem de implementação sugerida

1. Ecrã «Plano de estudo»: carregar partitura → «Música inteira / Trecho» → selecção → analisar.
2. API `POST /api/plano` (só trecho, ou música inteira) → relatório JSON + PDF: análise técnica (§2) a partir do OMR, do dedilhado e das arcadas.
3. Índice exercício→página→zona para os métodos que já estão em `methods/`, com evidência;
   tabela necessidade técnica → exercício, curada e verificável.
4. Recorte no visualizador: mostrar só a zona do exercício, com «Baixar este exercício» em PDF recortado.
5. Ligação a `escalas.html` para a escala exacta.
6. Pesquisa em fontes de domínio público (depois de decidida a política de rede e de cache).
7. Testes: trecho vs música inteira; o material devolvido é só o exercício certo; nada inventado.

## 7. Critério de aceitação

«Subo uma foto de uma passagem, escolho *Trecho*, selecciono a passagem → recebo um relatório (mão
esquerda, arco, postura, escala) e uma lista ordenada de exercícios. Cada um abre **só o exercício** (ou a
página, quando o estudo inteiro é necessário), com a razão. No fim volto à passagem.»

## Estado (10 dez. 2026) — só o exercício pedido
- `tools/build_exercise_zones.py` → `08_DADOS/exercise_zones.json`: zona de cada exercício numerado dentro da página
  (pautas + número do cabeçalho por OCR; só quando o n+1 também foi confirmado). Cobertura actual: Op. 1 L. 2 = 12
  exercícios, L. 3 = 2, Op. 2 P. 1 = 0 (variantes de arco ainda por numerar → `PENDING`).
- O Plano indica «Comece pelo n.º X» só quando a zona é mesmo a primeira da secção; o visualizador mostra só esse
  recorte, com «Mostrar página inteira» e «Como estudar» (nota do acervo).
- Falta: subir a cobertura do OCR; escolher o exercício pelo conteúdo do trecho (não só o primeiro); instruções
  impressas do Ševčík por exercício.
