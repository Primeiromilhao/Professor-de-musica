# Arquitectura do estudo no HERMES

> Tecnologia invisível. Pedagogia visível. Música no centro.

## Cadeia pedagógica

```
OBRA → MOVIMENTO → SESSÃO → TRECHO → MEDIDAS → PROBLEMA → COMPETÊNCIA
     → DEDILHADO (motor) → MÉTODO → EXERCÍCIO → PRÁTICA → RETORNO AO TRECHO → EVIDÊNCIA
```

Tudo vive na base existente `08_DADOS/hermes_training_database_v2.json` (sem nova base). As
alterações foram feitas por `tools/hermes_db_migrate.py`, que é auditável e idempotente.

| nível | campo | regra |
|---|---|---|
| obra | `concerts[].score` = `{localPdf, edition, sourcePage, licenseStatus}` | sem cópia local, `localPdf: null` |
| obra | `concerts[].mappingStatus` | `PENDING_SCORE_MAPPING` enquanto não houver edição confirmada |
| sessão | `sessions[].excerpt` = `{movement, description, measures, edition, page, status}` | **compassos só com edição confirmada** |
| sessão | `problems`, `competencies` (mapa de competências), `cvc` (grafo CVC) | ligação por tabela fixa, sem inferência |
| sessão | `support[]` (1.ª opção = Ševčík) → `methodLessons` | páginas sincronizadas com a lição verificada |
| sessão | `fingering` = `{status: NAO_GERADO …}` | proposta gerada a pedido, nunca "validada" automaticamente |
| sessão | `studyCycle` | `trecho → problema → competencia → dedilhado → metodo → exercicio → retorno` |
| lição | `verification` = `{status: VERIFIED_PDF_PAGE \| FILE_NOT_IN_REPOSITORY, evidence}` | evidência textual da página |
| raiz | `competencyMap` (15 competências pedidas + resistência) | ligação ao CVC só quando o nó existe |
| raiz | `studentProfileSchema` | `authority: professor` — o HERMES nunca atribui estados |
| raiz | `evidenceSchema` | evidência = o que foi feito; não é nota |

## Componentes no navegador

| módulo | papel |
|---|---|
| `hermes_score_viewer.js` | **visualizador interno** (PDF.js 3.11.174 incluído em `vendor/`, `isEvalSupported:false`). Separadores *Original / Com dedilhado*, foco nas páginas da lição/trecho, «Baixar PDF» separado, «Fazer dedilhado» integrado |
| `hermes_study_store.js` | IndexedDB: `obra:<id>::original` e `obra:<id>::anotado` (o original nunca é substituído); evidências e perfil (só o professor escreve) |
| `hermes_training_ui_v2.js` (v3) | Formação / Estudos / Concertos; cada sessão mostra o ciclo completo |
| `hermes_dedilhado.js` | botão «🎻 Fazer dedilhado» + `HermesDedilhado.request()` reutilizado pelo visualizador e pelas sessões |

## Robô de dedilhado dentro do sistema

```
Sessão (ex.: Rieding R35-B, problema: arco + musicalidade)
  └─ 1 · Trecho: «Ver partitura» → visualizador (edição do aluno, guardada só no navegador)
  └─ 3 · Dedilhado: «Fazer dedilhado do trecho» → motor (páginas do trecho, contexto obra/sessão)
        → PDF anotado + validação {status, fonte, edição, cobertura da referência, alternativa, limitações}
        → guardado como versão «Com dedilhado», ao lado do original
        → evidência «dedilhado_gerado» ligada à sessão
  └─ 4 · Método → exercício: «Ver lição exacta» → visualizador na página verificada
  └─ 5/6 · Prática e retorno: registos do aluno + «Voltar ao trecho»
```

API: `POST /api/dedilhado` (multipart: `ficheiro`, `url`, `perfil`, `paginas`, `contexto`). A
resposta é sempre um PDF; o cabeçalho `X-Resumo` (JSON em base64) traz `resumo` e `validacao`.

## Validação do dedilhado (identificar ≠ validar)

| estado | quando |
|---|---|
| `DEDILHADO NÃO VALIDADO` | sem referência para a partitura (tudo calculado) |
| `DEDILHADO PARCIALMENTE CORROBORADO POR REFERÊNCIA (não validado por professor)` | há referência em parte das notas e a proposta coincide nelas |
| *(validado)* | só o professor pode marcar — `teacher_validated` é sempre `false` no motor |

## Biblioteca de Mestres

`08_DADOS/hermes_biblioteca_mestres_v1.json` é gerada por `tools/build_masters_library.py` e segue a cadeia
PROBLEMA → MESTRE → MÉTODO → EXERCÍCIO → APLICAÇÃO:

- **exercícios:** só as lições que existem, com a página e o estado de verificação;
- **aplicações:** as sessões que já citam cada lição;
- **professores de referência** (Bosísio, Baldini, Micheletti, Cármelo de los Santos…): ficam `PENDENTE_CURADORIA`, sem materiais inventados;
- **rotas problema → exercício:** só co-ocorrências marcadas como tal (`observedInSessions`); as rotas curadas ficam em `curatedRoutes`, vazio até o professor as definir.

## Futuro (estrutura pronta, sem implementação de avaliação automática)

- Perfil do aluno: `HERMES_STORE.setCompetencyStatus(id, estado, "professor", nota, evidências)` recusa outro autor.
- Resumo semanal: agregação das evidências por sessão/competência — apresentado ao professor, que interpreta.
