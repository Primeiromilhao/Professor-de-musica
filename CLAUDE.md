# HERMES Violin Lab — notas para o Claude

## Próximo trabalho pedido (ler primeiro)
1. `docs/PROXIMA_SESSAO_PLANO_DE_ESTUDO.md`: «Plano de estudo» a partir da partitura (música inteira ou
   trecho), com análise técnica e material recortado ao exercício exacto.
2. `docs/PROXIMA_SESSAO_PROFESSOR_AVALIADOR_PAGANINI.md`: escola virtual com um professor que **ouve**
   gravações (nota errada, desafinada ou baixa, ritmo, golpe de arco, fraseado, harmónicos, acordes), com
   causas prováveis e próximos passos. Primeira meta: **«Aquecimento Paganini»** (24 Caprichos), com
   pré-requisitos e métodos por capricho. Tem decisões pendentes do Bruno (§6).

## Modo económico (pedido do Bruno)
- Fazer os dois pedidos em **incrementos pequenos e verificáveis**, reutilizando o código existente; sem
  reescritas grandes; relatórios curtos.
- Ordem: 1.º o Plano de estudo (trecho → análise → lições exactas que já existem); 2.º o professor que ouve
  (começar por notas erradas, desafinadas e baixas).
- **Tarefas de pesquisa que podem ir para o GPT** (o Bruno cola o pedido no GPT e devolve o resultado como dados):
  ordem pedagógica dos 24 Caprichos com fontes; pré-requisitos de cada capricho; índice exercício → página
  dos métodos (Ševčík Op. 8/9, Kreutzer, Galamian/Flesch) com a edição usada. O Claude verifica esses dados
  contra os PDFs antes de os usar: nada entra sem evidência.

## Projecto
- Site público: `hermes.html` (GitHub Pages publica o ramo `main`); `index.html` só encaminha para `hermes.html`.
- Motor Python: `violin_annotator/` (OMR → dedilhado/arcadas → PDF anotado), servidor em `violin_annotator/server.py`.
  O GitHub Pages não executa o motor; localmente usa-se `INICIAR_HERMES.bat` ou `./iniciar_hermes.sh`.
- Dados: `08_DADOS/hermes_training_database_v2.json`. As alterações são feitas com `tools/hermes_db_migrate.py`
  (idempotente) e a Biblioteca de Mestres com `tools/build_masters_library.py`.
- Documentação: `docs/ARQUITETURA_ESTUDO.md`, `docs/AUDITORIA_HERMES_2026-11-19.md` e `violin_annotator/README.md`.

## Regras do utilizador
- Português (europeu). Não inventar compassos, dedilhados nem rotas pedagógicas: sem evidência, o estado é `PENDING_*`.
- Ševčík é a 1.ª rota de apoio. O professor tem a autoridade pedagógica: o HERMES regista evidências, não dá notas.
- Não contornar avisos legais, CAPTCHA, paywalls nem logins.
- Ficheiros em **UTF-8**: um commit anterior apagou acentos e colou saída de ferramentas no CSS.
  Verificar antes de juntar ao `main`.

## Testes
`python -m pytest -q` corre 101 testes, incluindo o E2E no navegador (`tests/e2e/hermes_e2e.js`) e o ensaio do
loop das Escalas (`tests/e2e/escalas_loop.js`, com Tone.js/VexFlow vindos do registo npm).
