# Próxima sessão — Escola virtual: professor que ouve + meta «Aquecimento Paganini»

> **Estado (9 dez. 2026) — V1 do «professor que ouve» feita e testada.** Feito:
> - no plano, «● Gravar» ou «⬆ Enviar gravação» → `POST /api/avaliar` (`violin_annotator/evaluate.py`);
> - YIN até ~3600 Hz, alinhamento com as notas do trecho, nota errada > desafinada (> 35 cents) > baixa/alta (15–35),
>   notas em falta, ritmo e tendências sistemáticas (por dedo e corda, bemóis/sustenidos, chegada de mudança) com
>   causas como hipótese; relatório «melhorar / evoluir / fazer»; evidência «avaliacao_automatica»;
> - testado com gravações sintéticas: limpa = 0 falsos erros; com erros = detecta a nota errada, a desafinada (+42) e
>   o 4.º dedo baixo (−21).
>
> Falta: gravações reais de violino para calibrar; cordas dobradas, acordes, harmónicos, golpe de arco e fraseado;
> meta Paganini (ordem e pré-requisitos com fontes); decisões do §6 (IA, gravações, fontes, autoridade).


> Pedido do Bruno (9 dez. 2026), registado para desenvolvimento futuro. Complementa
> `PROXIMA_SESSAO_PLANO_DE_ESTUDO.md`, que a meta Paganini também usa.

## 1. Visão

O HERMES passa a funcionar como **escola com um professor que ouve**, para quem **já sabe estudar**
(nível intermédio ou acima; não é para principiantes). Postura, braço e pega do arco **já têm de estar
resolvidos**: o HERMES não vê o aluno, só o ouve.

Objectivo do aluno: **ser um atleta do violino**, ou seja, nunca parar de estudar, com constância, didáctica e
evolução contínua.

## 2. O professor avaliador (pelo som)

Ciclo: **estudar → gravar o trecho → enviar ao HERMES → o HERMES ouve e analisa → correcções e próximos
passos → estudar → gravar de novo**.

Atitude pedida: avaliar com **sensatez humana**.
- O aluno é humano e intermédio; não se exige igualdade com a máquina.
- Dizer **o que melhorar, o que evoluir e o que fazer**, por prioridade.

### 2.1 O que medir (a partir da gravação, alinhada com a partitura)

| medida | como | notas |
|---|---|---|
| **nota errada** | alinhar as alturas tocadas com as notas da partitura (o OMR já lê as notas) | a falha mais grave |
| **nota desafinada** | desvio em cents em relação à nota certa, com tolerância humana | grave |
| **nota sistematicamente baixa/alta** | desvio consistente numa direcção (ex.: −15 cents em todo o lá♭) | o Bruno considera «afinada mas baixa» melhor do que desafinada; tratar como padrão a corrigir, com a causa provável |
| notas em falta ou a mais | alinhamento (ex.: DTW) entre o que foi tocado e a partitura | |
| ritmo e andamento | ataques das notas comparados com as durações | |
| clareza das notas | nitidez dos ataques e da articulação | «nota não está clara» |
| golpe de arco | envelope de amplitude e ataque por nota (détaché, martelé, spiccato…), dentro do que o som permite | «golpe não está bom» |
| fraseado | dinâmica ao longo da frase | «a frase não está clara» |
| cordas dobradas e acordes | afinação de cada voz (análise polifónica, mais difícil) | ver §2.3 |
| harmónicos | se o harmónico soou e na altura certa | também ensinar *como* se toca e estuda um harmónico |

Ordem de gravidade indicada pelo Bruno: **nota errada → nota desafinada → nota baixa** (a nota baixa mas
estável é o menor dos três problemas).

### 2.2 Diagnóstico com causa provável (o «senso crítico» pedido)

O professor deve relacionar o erro medido com uma causa técnica plausível e dizer o que fazer. Exemplos do
próprio Bruno:
- **Enarmonia e forma da mão:** lá♭ (pensado como 4.º dedo na corda Ré) tende a sair **mais baixo**
  do que sol♯ (3.º dedo, pensado em Lá maior). Em tonalidades com bemóis, «pensar tudo mais baixo»
  muda a colocação dos dedos.
- **Acordes de 3 e 4 notas baixos:** a mão e o pulso não acompanham o acorde. É preciso rodar e mover o
  pulso; com o pulso fixo o acorde não sai.
- **Nota baixa por posição do pulso:** por exemplo, «deixe o pulso mais virado».

Regra: a causa é apresentada como **hipótese** («talvez», «provável»), com a medição que a suporta. O HERMES
não vê o aluno e não afirma o que não pode medir.

### 2.3 Viabilidade técnica (a decidir na implementação)

- **Medições (no navegador ou no servidor do motor):**
  - altura monofónica: o detector actual não serve para Paganini, porque só vai até cerca de 1200 Hz e o violino chega a mais de 2600 Hz;
    usar pYIN/CREPE ou um equivalente;
  - ataques das notas, envelope de amplitude e alinhamento com a partitura por DTW;
  - harmónicos e cordas dobradas pedem análise polifónica, que é menos fiável e tem de ser marcada como tal.
- **«Senso crítico» / texto do professor:** um modelo de linguagem (ex.: Claude) pode transformar as medições
  num retorno como o de um professor. Mas **só sobre números realmente medidos**: o mesmo princípio do
  explicador do dedilhado, sem inventar. Precisa de servidor com chave de API (a chave **não** pode ficar no
  GitHub Pages) e de decisão sobre custos. Sem modelo, gerar um relatório por regras a partir das medições.
- **Gravações:** pelo microfone no site, ou ficheiro de áudio enviado. Privacidade: definir onde ficam guardadas.

## 3. Meta da escola: «Aquecimento Paganini» (24 Caprichos, Op. 1)

Paganini como **método de aquecimento diário**. Primeira meta: **manter e progredir nos 24 Caprichos**.

### 3.1 Ordem dos caprichos (por fazer: pesquisar e validar)

O Bruno indicou que normalmente se começa pelos n.º **16** e **18** e perguntou pelo 24 e por uma ordem de
dificuldade crescente. **Tarefa:** construir a ordem a partir de fontes pedagógicas verificáveis (edições e
professores) e registar a fonte de cada decisão. Não apresentar uma ordem como facto sem fonte.
Até lá, o estado é `PENDING_VALIDATION`.

### 3.2 Para cada capricho: pré-requisitos → método → estudo → gravação → avaliação

```
Capricho N
  └─ o que precisa de estar no lugar (pré-requisitos técnicos detectados na partitura +
     validados): cordas dobradas, escalas/arpejos, golpes de arco (ricochete, staccato volante…),
     extensões, harmónicos, acordes de 3–4 notas, mudanças rápidas…
  └─ para cada pré-requisito: MÉTODO + LIÇÃO EXACTA (o recorte do plano de estudo)
        ex.: cordas dobradas → Ševčík Op. 9 / Op. 1 Livro 4 (exercício exacto)
             escalas → Galamian / Flesch (a escala exacta e COMO estudar)
             arco → Ševčík Op. 2/3 (variante exacta)
  └─ estudo diário (aquecimento) → gravar o capricho ou o trecho → avaliação (§2) → próximo passo
```

Perguntas a que o plano tem de responder, como uma escola: *como estudar cordas dobradas? com que
método? que escala estudar e com que método? como estudar uma escala? como se toca e estuda um harmónico?*

### 3.3 Depois de Paganini

Wieniawski e outras obras tecnicamente exigentes seguem o mesmo modelo (meta → pré-requisitos →
métodos → estudo → gravação → avaliação). A meta da escola pode mudar no futuro, sem alterar a estrutura.

## 4. O que já existe e se reutiliza

- Avaliação por microfone, básica: `hermes_audio_assessment.js` e `hermes_placement_assessment.js`
  (altura por autocorrelação e cents; precisa de ser substituída ou ampliada).
- Notas da partitura (OMR), dedilhado e arcadas: `violin_annotator/`. São o «gabarito» com que se compara o que foi tocado.
- Lições exactas, cadernos Ševčík, grafo CVC (competência → problema → método) e Biblioteca de Mestres:
  `08_DADOS/`.
- Evidências e perfil: `hermes_study_store.js`. **Regra actual:** só o professor define o estado de uma
  competência.
  **A rever com o Bruno:** neste modelo «o avaliador é o sistema». Proposta: o HERMES regista avaliações
  com as medições e a sua justificação, marcadas como «avaliação automática», e o Bruno confirma ou
  corrige. Assim mantém-se a regra de não dar notas arbitrárias.

## 5. Ordem de implementação sugerida

1. Gravação (microfone ou ficheiro) e alinhamento com a partitura do trecho → relatório de notas erradas,
   desafinadas e baixas, com compasso e nota.
2. Detector de altura para todo o registo do violino, com testes sobre gravações de referência.
3. Causas prováveis por regras (enarmonia, padrão de nota baixa por corda/dedo, acordes).
4. Meta «Aquecimento Paganini»: ficha por capricho com pré-requisitos e lições exactas (dados com fonte).
5. Plano diário, histórico de gravações e evolução.
6. Texto do professor por um modelo de linguagem, ancorado nas medições (exige servidor e chave; decidir custos).

## 6. Decisões pendentes (do Bruno)

- Usar um modelo de linguagem (custo e chave no servidor) ou só relatórios por regras.
- Onde guardar as gravações (só no navegador, ou no servidor) e privacidade.
- Fontes para a ordem pedagógica dos caprichos.
- Como conciliar «avaliador = sistema» com a regra «o professor tem a autoridade» (proposta em §4).

## Estado (10 dez. 2026) — Paganini dentro do HERMES, por trechos (nível Iniciante)
- 24 Caprichos: edição Carl Fischer 1912 («Revised Edition», domínio público; Internet Archive
  `24capricestogeth00paga`, ~350 dpi) separada em `repertorio/paganini/Capricho_NN.pdf` (`tools/build_paganini.py`).
  A edição reordena por ordem de estudo: «Nº 1 (Nº 16)», «Nº 2 (Nº 5)»… → `08_DADOS/paganini_caprichos.json`
  (`ordemFischer`). Esta ordem publicada serve de base aos níveis seguintes.
- Iniciante = Capricho 16: «📖 Ver partitura» abre-o directamente; «🎯 Estudar trechos» → 4 trechos escolhidos pelo
  motor (`tools/build_paganini_trechos.py 16`): dificuldades, dedilhado sugerido (PDF), 2 exercícios de apoio,
  passos de estudo, escada de metrónomo com progresso. Regra: trechos primeiro, música inteira depois.
- Falta: replicar para os outros níveis (correr o construtor para cada capricho); notas do editor dos outros
  caprichos; andamento final de cada capricho (professor).
- Dedilhado em notas isoladas: «☝ Seleccionar notas» no visualizador; o motor analisa tudo e anota só essas notas.

## Estado em 11/12/2026 — área «Métodos»
- Escola → «📚 Métodos»: Ševčík e Dounis (base da escola), Kreutzer, Fiorillo, Dont, Schradieck, Flesch, Galamian.
  Dados em `08_DADOS/metodos_guia.json`, gerados por `tools/build_metodos_guia.py` (cada indicação com fonte; «proposta» = plano HERMES).
- PDFs juntados (domínio público): Kreutzer (Singer), Fiorillo (Kross), Dont Op. 37 e 35, Schradieck Livro 1.
  Páginas verificadas: Kreutzer 1–42, Fiorillo 1–36 (com o resumo de E. L. Winn, «How to Study Fiorillo», 1913), Dont Op. 37 1–24.
- Em cada trecho do Paganini aparece o cartão Dounis ao lado do Ševčík.
- PENDENTE: PDFs do Dounis (Op. 12, 20, 36) e do Flesch — o Bruno descarrega no IMSLP (aviso do site) e junta;
  páginas do Dont Op. 35 e do Schradieck; ligações Dont 37 ↔ Kreutzer por técnica.
