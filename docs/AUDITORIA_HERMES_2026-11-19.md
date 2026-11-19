# Auditoria do HERMES Violin Lab — 2026-11-19

Método: o código não foi dado como funcional por existir. A página pública (`hermes.html`) foi
aberta num navegador real (Playwright/Chromium) e todos os botões, concertos, sessões e lições
foram clicados automaticamente. Os erros JavaScript, os HTTP ≥ 400 e os downloads disparados
foram registados. As páginas das lições foram verificadas contra os próprios PDFs (OCR do
cabeçalho + inspecção visual).

## Estrutura encontrada

| área | ficheiros | estado |
|---|---|---|
| site público | `index.html` → `hermes.html` (+ `hermes_*.js/css`) | activo |
| aplicação antiga | `index_legacy.html` + `app.js` (192 KB), `repertoire_db.js`, `sevcik_db.js`, `curriculum_db.js`, `pdfSourceValidator.js`… | preservada, **não ligada** ao site público |
| dados | `08_DADOS/*.json` (treino v2, CVC, micro-labs, readiness, progressão…), `hermes_score_database_v1.json`, `repertoryCatalog.*` | várias bases sobrepostas |
| métodos | `methods/*.pdf` (Ševčík Op.1 L2–L4, Op.2 P1–P2, Wohlfahrt Op.45 L1) + 6 cadernos HERMES | sem Ševčík Op.1 **Livro 1** |
| motor de dedilhado | `violin_annotator/` (Python), `reference_library/`, `tests/` | funcional (testado) |
| deploy | `.github/workflows/pages.yml` (GitHub Pages, ramo `main`), `Dockerfile` | Pages só estático |

## Resultado do teste de cliques (antes das correcções)

| elemento | resultado |
|---|---|
| Início / Formação / Concertos / Estudos | abrem |
| **Plano** | não fazia nada: `hermes_study_progression_ui.js` não era carregado |
| **Laboratório** | erro JS: `HERMES_MICRO_LABS.openCatalog is not a function` |
| Avaliação | só muda o texto (placeholder) |
| cartões de concerto L2/L3 (coluna direita) | abriam apenas o painel genérico "camada musical" |
| **"Abrir lição exata"** (Rieding R35-A) | substituía a página por `methods/Sevcik_Op1_Book1.pdf` → **404** (ficheiro inexistente) |
| **cadernos Ševčík (Estudos)** | `location.href` para `raw.githubusercontent.com` → **download forçado** e saída do HERMES |
| concertos (18) | **nenhum** botão "Ver partitura"; nenhuma partitura de concerto no acervo |
| sessões | 54 sessões; todas com `needs_score_mapping` ou sem estado |

## Verificação das lições contra os PDFs

| lição | base dizia | PDF real | evidência |
|---|---|---|---|
| Op.2 P1 N.º1–6 | p.1, 1, 2, 5, 7–14, 15–20 | **confirmado** (+ fins: N.º3 p.2–4, N.º4 p.5–6) | cabeçalhos "No.1"… "No.6" |
| Op.1 L4 Ex.10 Sextas | p.11 | **p.21** | "9. 10. Sexten. Sixths." |
| Op.1 L4 Ex.12 Décimas | p.13 | **p.26** | "Dezimen. Tenths." |
| Op.1 L4 Ex.21 Harmónicos | p.38 | **p.39** | "21. Übungen in Flageolettönen" |
| Op.1 L4 Ex.23 Escalas em terças | p.31 | **p.41** | "23. Dur-Tonleitern in Terzen" |
| Op.1 L4 Ex.1 / Ex.19 | p.1 / p.36 | confirmado | "Octaves" / "19. Pizzicato" |
| Op.1 L1 Ex.1–5 | p.1–5 | **não verificável** | PDF não está no repositório |

Quatro lições marcadas "verified" abriam a página errada. Duas lições do Op.2 tinham a nota
"página ainda não verificada", que agora está confirmada.

## Classificação

1. **Funciona (testado):** shell visual; Formação; Concertos (navegação); Estudos (listagem); readiness L4+;
   motor de dedilhado (PDF/foto/link → PDF); servidor; 40 testes Python anteriores.
2. **Parcial:** sessões de concerto (problemas/métodos sem trecho mapeado); camada musical (texto genérico);
   cadernos Ševčík (bons PDFs, mas abertos de forma errada).
3. **Quebrado:** Plano; Laboratório; lição R35-A (404); 4 páginas de lição erradas; downloads forçados.
4. **Placeholder:** Avaliação; "Partitura de trabalho" na página inicial; análise harmónica/histórica idêntica em todos os concertos.
5. **Duplicado:** concertos/sessões em `08_DADOS/hermes_training_database_v2.json`, `hermes_score_database_v1.json`,
   `repertoryCatalog.detailed.json` e `repertoire_db.js`; duas aplicações (`hermes.html` e `index_legacy.html`).
6. **A reorganizar:** uma única fonte de verdade para obras/sessões (recomendado: `hermes_training_database_v2.json`).
7. **A preservar:** filosofia Ševčík-primeiro (confirmada: 54/54 sessões têm Ševčík como 1.ª opção); regra
   "só a lição exacta"; grafo CVC; registo de professores; motor de dedilhado.
8. **A corrigir antes de acrescentar:** os pontos 3 — todos corrigidos nesta sessão (ver relatório).

## Segurança do motor (antes)

- As redirecções HTTP eram seguidas sem validação: o SSRF era possível via redirect para a rede interna.
- Não havia prazo total de download, nem limite de páginas, de fotografias ou de píxeis.
- O servidor servia `/.git/` e o código-fonte.

Todos estes pontos foram corrigidos e têm testes.
