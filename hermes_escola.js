/* HERMES · Escola Paganini — plano de evolução por níveis (10/12/2026).
   Regra da escola (pedido do Bruno): 1.º o aquecimento Paganini; ao lado, os métodos base (escalas, dedos,
   mudanças, arco, cordas duplas) que preparam esse Paganini; para subir de nível faz-se uma PROVA: grava-se o
   trecho, o HERMES ouve e diz se passa, se está quase ou se ainda não. Depois de Paganini, Wieniawski.
   Cada item abre a partitura no HERMES (visualizador); aí selecciona-se o trecho → «Analisar e preparar estudo».
   Ordem dos caprichos: Paganini não os ordenou por dificuldade. Desde 10/12 os níveis seguem a ordem de estudo da
   edição Carl Fischer (1912), «Nº 1 (Nº 16)», «Nº 2 (Nº 5)»…, ajustável pelo professor. */
(function () {
  "use strict";

  var LOCAL = {   // PDFs que já estão no HERMES
    op1l1: "methods/Sevcik_Op1_Book1.pdf", op1l2: "methods/Sevcik_Op1_Book2.pdf", op1l3: "methods/Sevcik_Op1_Book3.pdf",
    op1l4: "methods/Sevcik_Op1_Book4.pdf", op2p1: "methods/Sevcik_Op2_Part1.pdf", op2p2: "methods/Sevcik_Op2_Part2.pdf",
    wohl: "methods/Wohlfahrt_Op45_Book1.pdf", arco: "methods/hermes/sevcik/HERMES_Sevcik_Arco_Base.pdf",
    tercas: "methods/hermes/sevcik/HERMES_Sevcik_Duplas_Tercas.pdf", sextas: "methods/hermes/sevcik/HERMES_Sevcik_Duplas_Sextas.pdf",
    oitavas: "methods/hermes/sevcik/HERMES_Sevcik_Duplas_Oitavas.pdf", decimas: "methods/hermes/sevcik/HERMES_Sevcik_Duplas_Decimas.pdf",
    quartas: "methods/hermes/sevcik/HERMES_Sevcik_Duplas_Quartas.pdf"
  };
  // Partituras que o aluno junta (IMSLP pede verificação humana: descarrega-se uma vez e guarda-se no HERMES)
  var OBRAS = {
    paganini_op1: { nome: "Paganini — 24 Caprichos Op. 1 (volume completo)", onde: "https://imslp.org/wiki/24_Caprices_for_Solo_Violin,_Op.1_(Paganini,_Niccol%C3%B2)" },
    kreutzer_42: { nome: "Kreutzer — 42 Estudos", onde: "https://imslp.org/wiki/42_%C3%89tudes_ou_caprices_(Kreutzer,_Rodolphe)" },
    rode_24: { nome: "Rode — 24 Caprichos", onde: "https://imslp.org/wiki/24_Caprices_for_Violin_(Rode,_Pierre)" },
    dont_35: { nome: "Dont — 24 Estudos e Caprichos Op. 35", onde: "https://imslp.org/wiki/24_%C3%89tudes_et_caprices,_Op.35_(Dont,_Jakob)" },
    schradieck_1: { nome: "Schradieck — Escola de Técnica, Livro 1", onde: "https://imslp.org/wiki/The_School_of_Violin_Technics_(Schradieck,_Henry)" },
    flesch_escalas: { nome: "Flesch — Sistema de Escalas (ou Galamian)", onde: "" },
    sevcik_op8: { nome: "Ševčík Op. 8 — Mudanças de posição", onde: "https://imslp.org/wiki/Changes_of_Position_and_Preparatory_Scale_Studies,_Op.8_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)" },
    sevcik_op9: { nome: "Ševčík Op. 9 — Cordas duplas", onde: "https://imslp.org/wiki/Preparatory_Studies_in_Double-Stopping,_Op.9_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)" },
    wieniawski_10: { nome: "Wieniawski — L'École moderne Op. 10", onde: "https://imslp.org/wiki/L'%C3%89cole_moderne,_Op.10_(Wieniawski,_Henryk)" },
    wieniawski_22: { nome: "Wieniawski — Concerto n.º 2 Op. 22", onde: "https://imslp.org/wiki/Violin_Concerto_No.2,_Op.22_(Wieniawski,_Henryk)" }
  };
  // técnica de cada capricho: o que já estava no HERMES + o que o editor da edição Fischer (1912) escreve antes de cada um
  var DESC = {
    16: ["détaché rápido, cruzamento de cordas, sol menor", "Por trechos; ritmos (pontuado e ao contrário); subir o metrónomo por degraus."],
    5: ["arpejos rápidos; staccato lançado para cima e para baixo (ed. Fischer)", "Por blocos de 8 notas, com paragem; depois juntar."],
    11: ["acordes de 3 notas (Andante) e Presto com arco firme e agarrado (ed. Fischer)", "Acordes parados, com a corda do meio a sustentar; depois o Presto por trechos."],
    10: ["staccato volante, arco lançado (ed. Fischer)", "Staccato lento em cordas soltas; depois o trecho."],
    15: ["staccato posato (ed. Fischer)", "Golpe parado e claro, nota a nota; depois o trecho."],
    21: ["melodia Amoroso e staccato volante no Presto (ed. Fischer)", "Melodia com som cantado; o Presto por trechos."],
    22: ["Marcato; no Minore, staccato volante e semicolcheias no meio do arco, saltadas (ed. Fischer)", "O golpe em cordas soltas; depois o trecho."],
    7: ["Moderato assai (ver o que o motor encontrou em «Estudar trechos»)", "Por trechos, com dedo-guia nas mudanças."],
    14: ["acordes de 3 e 4 notas, marcha", "Acorde quebrado 2+2, chegar com o arco já na corda; pulso e mão rodam com o acorde."],
    13: ["terças cromáticas descendentes («riso do diabo»)", "Terças de duas em duas, com paragem; depois deslizar mantendo a forma da mão."],
    12: ["Allegro sempre legato: mudanças de corda com precisão (ed. Fischer)", "Cruzamentos lentos com o braço por níveis."],
    9: ["«A caça»: cordas duplas que imitam flauta e trompa", "Cada voz sozinha; depois juntas, com a voz de cima a cantar."],
    8: ["cordas duplas com clareza e afinação perfeita (ed. Fischer)", "Cordas duplas lentas com bordão."],
    1: ["arpejos em ricochete pelas 4 cordas", "Primeiro os acordes parados; depois arpejo legato; por fim o ricochete."],
    23: ["oitavas e secção rápida", "Oitavas lentas e depois a secção em blocos."],
    6: ["trilo/tremolo com melodia: força e independência dos dedos (ed. Fischer)", "Melodia sozinha; depois com o tremolo, devagar."],
    19: ["acentos fortes; passagens na corda Sol (ed. Fischer)", "Corda Sol: mudanças com o mesmo dedo, devagar."],
    18: ["«Corrente» na corda Sol; terças lançadas (ed. Fischer)", "Terças no meio do arco, leve e lançado."],
    2: ["arco saltado no meio, só com o pulso; som claro nas mudanças de corda (ed. Fischer)", "Cruzamentos lentos; som claro em cada corda."],
    3: ["oitavas (início e fim)", "Oitavas lentas com bordão; mudanças com o 1.º dedo a guiar."],
    20: ["melodia sobre bordão de ré (cordas duplas), depois secção rápida", "Ouvir a voz de cima sozinha; depois com o bordão."],
    4: ["acordes de 3 notas, Maestoso (ed. Fischer)", "Acordes sem levantar o arco; clareza e afinação."],
    17: ["escalas cromáticas «pérola»; oitavas na secção central", "Escalas cromáticas lentas com o mesmo dedilhado."],
    24: ["tema e variações: pizzicato de mão esquerda, oitavas, décimas, ricochete", "Uma variação por semana; tema sempre como aquecimento."]
  };
  function capD(n) { return cap(n, DESC[n][0], DESC[n][1]); }
  function cap(n, foco, como) {
    return { id: "c" + n, tipo: "peca", titulo: "Paganini — Capricho n.º " + n, obra: ["paganini_c" + (n < 10 ? "0" : "") + n, "paganini_op1"],
      capricho: n, foco: foco, como: como };
  }
  var AQ_BASE = [
    { id: "esc", tipo: "aquecimento", min: 8, titulo: "Escala de 3 oitavas + arpejos (tonalidade da peça do nível)", escalas: true, obra: ["flesch_escalas"],
      como: "Lenta, com nota pedal; depois 2, 3 e 4 notas por arco. Afinar cada nota com a corda solta." },
    { id: "s11", tipo: "aquecimento", min: 6, titulo: "Ševčík Op. 1, Livro 1 — independência dos dedos", local: "op1l1",
      como: "Dedos que não tocam ficam pousados. Sem tensão no polegar. ♩=60, depois subir 4 bpm." },
    { id: "s13", tipo: "aquecimento", min: 6, titulo: "Ševčík Op. 1, Livro 3 — mudanças de posição", local: "op1l3",
      como: "Ouvir a nota de chegada antes de mudar; deslizar no dedo antigo; o polegar acompanha a mão." },
    { id: "s21", tipo: "aquecimento", min: 8, titulo: "Ševčík Op. 2, Parte 1 — arcadas (détaché, martelé, staccato)", local: "op2p1",
      como: "Uma variante por dia, sempre na mesma nota de partida; som limpo antes de velocidade." }
  ];
  var NIVEIS = [
    { id: "N0", nome: "Fundação para Paganini", objetivo: "Mão esquerda segura em todas as posições, golpes de arco básicos e escalas de 3 oitavas afinadas.",
      aquecimentoPaganini: "c16",
      aquecimento: AQ_BASE.concat([{ id: "schr", tipo: "aquecimento", min: 6, titulo: "Schradieck, Livro 1 — agilidade", obra: ["schradieck_1"],
        como: "Muito lento e legato; dedos a cair com peso, levantar rápido." }]),
      metodos: [
        { id: "wohl", tipo: "metodo", titulo: "Wohlfahrt Op. 45 — estudos de base", local: "wohl", como: "Um estudo por semana; ler, dedilhar e gravar." },
        { id: "k2", tipo: "metodo", titulo: "Kreutzer — Estudo n.º 2 (variantes de arco)", obra: ["kreutzer_42"], como: "Détaché no meio do arco; depois martelé e staccato, como as variantes do Ševčík Op. 2." },
        { id: "arco", tipo: "metodo", titulo: "Ševčík — Arco base (HERMES)", local: "arco", como: "Distribuição do arco e ponto de contacto; espelho para ver o arco paralelo." }
      ],
      pecas: [], prova: [{ ref: "k2", titulo: "Kreutzer n.º 2 — primeira página", criterio: "detache" }] },
    // Níveis 1–5: ordem de estudo da edição Carl Fischer (1912) — «Nº 1 (Nº 16)», «Nº 2 (Nº 5)»… — cerca de 5 por nível
    { id: "N1", nome: "Primeiros caprichos", objetivo: "Caprichos 5, 11, 10 e 15 (n.º 2–5 da edição Fischer): arpejos rápidos, acordes, staccato lançado e posato.",
      aquecimentoPaganini: "c16", aquecimento: AQ_BASE,
      metodos: [
        { id: "op2p1b", tipo: "metodo", titulo: "Ševčík Op. 2, Parte 1 — golpes de arco (détaché, staccato)", local: "op2p1", como: "Arco curto no meio; mudança de corda com o pulso, não com o braço." },
        { id: "op1l4", tipo: "metodo", titulo: "Ševčík Op. 1, Livro 4 — cordas duplas e acordes", local: "op1l4", como: "Primeiro cada voz sozinha, depois juntas; afinar com o bordão." }
      ],
      pecas: [5, 11, 10, 15].map(capD),
      prova: [{ ref: "c5", titulo: "Capricho 5 — trechos e 1.ª página" }, { ref: "c15", titulo: "Capricho 15 — trechos e 1.ª página" }] },
    { id: "N2", nome: "Golpes lançados e cordas duplas", objetivo: "Caprichos 21, 22, 7, 14 e 13 (n.º 6–10 da edição Fischer).",
      aquecimentoPaganini: "c5", aquecimento: AQ_BASE,
      metodos: [
        { id: "tercas", tipo: "metodo", titulo: "Ševčík — Cordas duplas: terças (HERMES)", local: "tercas", como: "Dedo de baixo pousado como guia; afinar a terça e só depois andar." },
        { id: "sextas", tipo: "metodo", titulo: "Ševčík — Cordas duplas: sextas (HERMES)", local: "sextas", como: "Mão em bloco; ouvir a voz de baixo." },
        { id: "op9", tipo: "metodo", titulo: "Ševčík Op. 9 — cordas duplas preparatórias", obra: ["sevcik_op9"], como: "Um exercício por dia, lento, sem vibrato." }
      ],
      pecas: [21, 22, 7, 14, 13].map(capD),
      prova: [{ ref: "c14", titulo: "Capricho 14 — trechos e 1.ª página" }, { ref: "c13", titulo: "Capricho 13 — trechos e 1.ª página" }] },
    { id: "N3", nome: "Legato, cordas duplas e arpejos", objetivo: "Caprichos 12, 9, 8, 1 e 23 (n.º 11–15 da edição Fischer).",
      aquecimentoPaganini: "c21", aquecimento: AQ_BASE,
      metodos: [
        { id: "oitavas", tipo: "metodo", titulo: "Ševčík — Cordas duplas: oitavas (HERMES)", local: "oitavas", como: "1.º e 4.º dedos em bloco; afinar pela nota de baixo." },
        { id: "op2p2", tipo: "metodo", titulo: "Ševčík Op. 2, Parte 2 — arcadas avançadas (ricochete)", local: "op2p2", como: "Deixar o arco saltar sozinho; controlar a altura do salto com o peso do braço." },
        { id: "dont", tipo: "metodo", titulo: "Dont Op. 35 — estudos preparatórios", obra: ["dont_35"], como: "O estudo que treina a técnica do capricho do nível." }
      ],
      pecas: [12, 9, 8, 1, 23].map(capD),
      prova: [{ ref: "c9", titulo: "Capricho 9 — trechos e 1.ª página" }, { ref: "c1", titulo: "Capricho 1 — trechos e 1.ª página" }] },
    { id: "N4", nome: "Corda Sol, oitavas e resistência", objetivo: "Caprichos 6, 19, 18, 2 e 3 (n.º 16–20 da edição Fischer).",
      aquecimentoPaganini: "c12", aquecimento: AQ_BASE,
      metodos: [
        { id: "decimas", tipo: "metodo", titulo: "Ševčík — Cordas duplas: décimas (HERMES)", local: "decimas", como: "Extensão a partir do 1.º dedo; não puxar a mão para trás." },
        { id: "op8", tipo: "metodo", titulo: "Ševčík Op. 8 — mudanças de posição", obra: ["sevcik_op8"], como: "Mudanças rápidas e limpas, sem glissando audível." },
        { id: "rode", tipo: "metodo", titulo: "Rode — 24 Caprichos", obra: ["rode_24"], como: "Um por quinzena: afinação e som em posições altas." }
      ],
      pecas: [6, 19, 18, 2, 3].map(capD),
      prova: [{ ref: "c6", titulo: "Capricho 6 — trechos e 1.ª página" }, { ref: "c3", titulo: "Capricho 3 — trechos e 1.ª página" }] },
    { id: "N5", nome: "Caprichos de concerto", objetivo: "Caprichos 20, 4, 17 e 24 (n.º 21–24 da edição Fischer).",
      aquecimentoPaganini: "c6", aquecimento: AQ_BASE,
      metodos: [{ id: "quartas", tipo: "metodo", titulo: "Ševčík — Cordas duplas: quartas (HERMES)", local: "quartas", como: "Quartas são as mais difíceis de afinar: dedo plano sobre as duas cordas." }],
      pecas: [20, 4, 17, 24].map(capD),
      prova: [{ ref: "c17", titulo: "Capricho 17 — trechos e 1.ª página" }, { ref: "c24", titulo: "Capricho 24 — tema e 3 variações" }] },
    { id: "N6", nome: "Wieniawski", objetivo: "Depois de Paganini aprovado: L'École moderne e o Concerto n.º 2, com Paganini como aquecimento diário.",
      aquecimentoPaganini: "c24", aquecimento: AQ_BASE,
      metodos: [{ id: "w10", tipo: "metodo", titulo: "Wieniawski — L'École moderne Op. 10", obra: ["wieniawski_10"], como: "O n.º 1 prepara o golpe de arco de vários caprichos." }],
      pecas: [{ id: "w22", tipo: "peca", titulo: "Wieniawski — Concerto n.º 2 Op. 22", obra: ["wieniawski_22"], foco: "repertório de concerto", como: "1.º andamento por secções; cada passagem difícil vira trecho de estudo." }],
      prova: [{ ref: "w22", titulo: "Concerto n.º 2 — exposição" }] }
  ];
  var FONTES = [
    ["Paganini — 24 Caprices, Revised Edition, Carl Fischer 1912 (ordem de estudo usada nos níveis 1–5)", "https://archive.org/details/24capricestogeth00paga"],
    ["Wikipedia — 24 Caprichos (sem ordem de dificuldade)", "https://en.wikipedia.org/wiki/24_Caprices_for_Solo_Violin_(Paganini)"],
    ["Violinist.com — entrevista a Rachel Barton Pine (13, 14, 16, 20 entre os mais acessíveis)", "https://www.violinist.com/blog/laurie/201010/11702"],
    ["Violinist.com — Julia Fischer sobre os caprichos", "https://www.violinist.com/blog/laurie/20176/21223"]
  ];
  var CRIT = { aprovado: 85, quase: 70, maxErradas: 5 };   // % de notas afinadas; % máx. de notas erradas

  // ---------- progresso (servidor: o mesmo no tablet e no telemóvel; cópia local se não houver servidor) ----------
  var KEY = "hermes:escola:v1", P = null, BIB = {}, LIDAS = {}, PAG = {}, TRECHOS = {}, GUIA = null;
  function vazio() { return { nivel: "N0", aquecimento: {}, provas: [], aprovados: {}, paginas: {}, trechos: {} }; }
  function carregar() {
    try { P = JSON.parse(localStorage.getItem(KEY) || "null"); } catch (e) { P = null; }
    P = Object.assign(vazio(), P || {});
    return Promise.all([
      // 24 Caprichos já dentro do HERMES (edição Carl Fischer 1912, domínio público) e os trechos preparados
      fetch("08_DADOS/paganini_caprichos.json").then(function (r) { return r.ok ? r.json() : {}; })
        .then(function (d) { PAG = {}; (d.caprichos || []).forEach(function (c) { PAG[c.capricho] = c; }); PAG._fonte = d.fonte; }).catch(function () {}),
      fetch("08_DADOS/paganini_trechos.json").then(function (r) { return r.ok ? r.json() : {}; })
        .then(function (d) { TRECHOS = d || {}; }).catch(function () {}),
      fetch("08_DADOS/metodos_guia.json").then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) { GUIA = d; }).catch(function () {}),
      fetch("/api/progresso", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : {}; })
        .then(function (s) { if (s && s.atualizado && (!P.atualizado || s.atualizado > P.atualizado)) P = Object.assign(vazio(), s); }).catch(function () {}),
      fetch("/api/biblioteca", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : {}; })
        .then(function (b) { BIB = {}; (b.ids || []).forEach(function (i) { BIB[i] = true; }); }).catch(function () {})
        .then(function () { return fetch("/api/livros", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : {}; }); })
        .then(function (l) { LIDAS = {}; ((l && l.livros) || []).forEach(function (x) { LIDAS[x.pdf] = x; }); }).catch(function () {})
    ]);
  }
  function guardar() {
    P.atualizado = new Date().toISOString();
    try { localStorage.setItem(KEY, JSON.stringify(P)); } catch (e) {}
    fetch("/api/progresso", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(P) }).catch(function () {});
  }
  function hoje() { var d = new Date(); return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  function nomeNivel(id) { return id === "N0" ? "Iniciante" : id.replace("N", "Nível "); }
  function nivel(id) { return NIVEIS.filter(function (n) { return n.id === id; })[0] || NIVEIS[0]; }
  function itemPorId(id) {
    for (var i = 0; i < NIVEIS.length; i++) {
      var n = NIVEIS[i], todos = n.aquecimento.concat(n.metodos, n.pecas);
      for (var j = 0; j < todos.length; j++) if (todos[j].id === id) return todos[j];
    }
    var m = /^c(\d+)$/.exec(id); return m ? cap(+m[1], "", "") : null;
  }
  // onde está a partitura deste item: {url, pagina} ou {falta: obraId}
  function fonte(it) {
    if (it.local) return { url: LOCAL[it.local], pagina: 1 };
    if (it.capricho && PAG[it.capricho]) return { url: PAG[it.capricho].pdf, pagina: 1 };
    var obras = it.obra || [];
    for (var i = 0; i < obras.length; i++) {
      if (BIB[obras[i]]) {
        var pg = (P.paginas[obras[i]] || {})[it.ref || it.id];
        var precisaPagina = obras[i] === "paganini_op1" && !pg;
        return { url: "03_REPERTORIO/ESCOLA/" + obras[i] + ".pdf", pagina: pg || 1, obra: obras[i], precisaPagina: precisaPagina };
      }
    }
    return { falta: obras[obras.length - 1] || null };
  }

  // ---------- interface ----------
  var el = null, sel = null;
  function abrir(nv, secao) {
    carregar().then(function () {
      if (!el) {
        el = document.createElement("div"); el.id = "hes"; el.className = "hes-overlay";
        document.body.appendChild(el);
        el.addEventListener("click", clique);
        el.addEventListener("change", mudanca);
      }
      el.hidden = false;
      sel = nv || sel || P.nivel;
      desenhar();
      if (secao === "prova") { var pv = el.querySelector(".hes-prova"); if (pv) pv.scrollIntoView({ block: "start" }); }
    });
  }
  function fechar() { if (el) el.hidden = true; }

  function estadoNivel(n) {
    var prov = n.prova || [];
    var ok = prov.filter(function (p) { return P.aprovados[p.ref]; }).length;
    return { ok: ok, total: prov.length, aprovado: prov.length > 0 && ok === prov.length };
  }
  function desbloqueado(n) {
    var i = NIVEIS.indexOf(n);
    return i === 0 || estadoNivel(NIVEIS[i - 1]).aprovado || NIVEIS.indexOf(nivel(P.nivel)) >= i;
  }

  function desenhar() {
    var n = nivel(sel), en = estadoNivel(n), atual = nivel(P.nivel);
    var feitos = P.aquecimento[hoje()] || [];
    var h = '<div class="hes-painel"><header class="hes-cab"><div><small>HERMES · ESCOLA PAGANINI</small>' +
      '<h2>Plano de evolução</h2><p>O seu nível: <b>' + esc(atual.id + " · " + atual.nome) + '</b>. Regra da escola: 1.º aquecimento Paganini, ' +
      'com os métodos base ao lado; para subir de nível, faz a prova e o HERMES ouve.</p></div>' +
      '<div class="hes-cab-bt"><button type="button" class="hes-btn" data-a="metodos">📚 Métodos</button>' +
      '<button type="button" class="hes-fechar" data-a="fechar">Fechar</button></div></header>' +
      '<nav class="hes-niveis">' + NIVEIS.map(function (x) {
        var e = estadoNivel(x), lock = !desbloqueado(x);
        return '<button type="button" data-a="nivel" data-n="' + x.id + '" class="' + (x.id === sel ? "ativo " : "") + (e.aprovado ? "feito " : "") + (lock ? "fechado" : "") + '">' +
          '<b>' + nomeNivel(x.id) + (e.aprovado ? " ✓" : lock ? " 🔒" : "") + '</b><span>' + esc(x.nome) + '</span></button>';
      }).join("") + '</nav>' +
      '<section class="hes-corpo">' +
      '<div class="hes-objetivo"><h3>' + esc(nomeNivel(n.id) + " — " + n.nome) + '</h3><p>' + esc(n.objetivo) + '</p>' +
      (desbloqueado(n) ? "" : '<p class="hes-aviso">🔒 Este nível abre quando passar a prova do nível anterior. Pode ver o conteúdo e já ir estudando.</p>') +
      '<div class="hes-barra"><span style="width:' + Math.round(100 * en.ok / Math.max(1, en.total)) + '%"></span></div>' +
      '<small>Prova: ' + en.ok + ' de ' + en.total + ' peças aprovadas</small></div>';

    // 1 · aquecimento
    var aq = (n.aquecimentoPaganini ? [Object.assign({}, itemPorId(n.aquecimentoPaganini), { id: "aqp_" + n.aquecimentoPaganini, tipo: "aquecimento", min: 10,
      titulo: "Aquecimento Paganini — " + itemPorId(n.aquecimentoPaganini).titulo.replace("Paganini — ", ""),
      como: "Por trechos: 1.º os trechos difíceis («🎯 Estudar trechos»: dedilhado sugerido, metrónomo, exercícios de apoio); " +
        "quando estiverem dominados, junta-se a música inteira, devagar.", ref: n.aquecimentoPaganini })] : []).concat(n.aquecimento);
    var minutos = aq.reduce(function (s, x) { return s + (x.min || 0); }, 0);
    var feitosN = aq.filter(function (x) { return feitos.indexOf(x.id) >= 0; }).length;
    h += '<div class="hes-bloco"><h4>1 · Aquecimento de hoje <small>(' + minutos + ' min · ' + feitosN + '/' + aq.length + ' feito' + (feitosN === aq.length ? " — parabéns!" : "") + ')</small></h4>' +
      '<p class="hes-nota">Pela ordem. Toque em «Abrir partitura»; para estudar um pedaço, «✂ Seleccionar trecho» → «🎯 Analisar e preparar estudo».</p>' +
      aq.map(function (it, i) { return cartao(it, i + 1, feitos.indexOf(it.id) >= 0); }).join("") + '</div>';
    // 2 · métodos
    h += '<div class="hes-bloco"><h4>2 · Métodos base deste nível</h4>' + n.metodos.map(function (it) { return cartao(it); }).join("") + '</div>';
    // 3 · peças
    if (n.pecas.length) h += '<div class="hes-bloco"><h4>3 · Peças do nível</h4>' + n.pecas.map(function (it) { return cartao(it); }).join("") + '</div>';
    // 4 · prova
    h += '<div class="hes-bloco hes-prova"><h4>4 · Prova para passar de nível</h4>' +
      '<p class="hes-nota">Como funciona: abra a peça → «✂ Seleccionar trecho» (o trecho da prova) → «🎯 Analisar e preparar estudo» → ' +
      'em baixo, «🎙 Gravar para a prova». O HERMES ouve: <b>aprovado</b> com ≥' + CRIT.aprovado + '% das notas afinadas e ≤' + CRIT.maxErradas +
      '% de notas erradas; <b>quase</b> a partir de ' + CRIT.quase + '%. Em cordas duplas só a voz de cima é avaliada (por agora).</p>' +
      '<p class="hes-nota">Ainda não sabe em que nível começar? <button type="button" class="hes-btn sec" data-a="nivelamento">🎙 Prova de nivelamento inicial</button></p>' +
      n.prova.map(function (p) {
        var it = itemPorId(p.ref) || { id: p.ref, titulo: p.titulo }, ts = P.provas.filter(function (x) { return x.ref === p.ref; });
        var ult = ts[ts.length - 1];
        return '<div class="hes-cartao ' + (P.aprovados[p.ref] ? "ok" : "") + '"><div class="hes-tit"><b>' + esc(p.titulo) + '</b>' +
          (P.aprovados[p.ref] ? '<span class="hes-selo ok">✓ Aprovado em ' + esc(P.aprovados[p.ref]) + '</span>'
            : ult ? '<span class="hes-selo ' + (ult.resultado === "quase" ? "quase" : "nao") + '">Última: ' + ult.pct + '% — ' + (ult.resultado === "quase" ? "quase" : "ainda não") + '</span>' : '<span class="hes-selo">Por fazer</span>') +
          '</div><div class="hes-botoes">' + botaoAbrir(it, "prova", p) + '</div></div>';
      }).join("") + '</div>';
    // 5 · evolução ; 6 · o meu repertório (todos os PDFs que o Bruno junta — 10/12)
    h += evolucao() + repertorio() + '<div class="hes-bloco hes-fontes"><h4>Fontes da ordem dos caprichos</h4><ul>' +
      FONTES.map(function (f) { return '<li><a href="' + f[1] + '" target="_blank" rel="noopener">' + esc(f[0]) + '</a></li>'; }).join("") +
      '</ul><p class="hes-nota">Paganini não ordenou os caprichos; os níveis seguem a ordem de estudo da edição Fischer (1912). O professor pode mudar.</p></div>';
    h += '</section></div>';
    el.innerHTML = h;
  }

  function cartao(it, num, feito) {
    var f = fonte(it);
    return '<div class="hes-cartao' + (feito ? " ok" : "") + '"><div class="hes-tit">' + (num ? '<span class="hes-num">' + num + '</span>' : "") +
      '<b>' + esc(it.titulo) + '</b>' + (it.min ? '<span class="hes-min">' + it.min + ' min</span>' : "") + '</div>' +
      (it.foco ? '<p class="hes-foco">Técnica: ' + esc(it.foco) + '</p>' : "") +
      (it.como ? '<p class="hes-como">Como estudar: ' + esc(it.como) + '</p>' : "") +
      (it.capricho && PAG[it.capricho] && PAG[it.capricho].notaEditor ? '<p class="hes-como">Nota do editor (ed. Fischer 1912, p. ' +
        PAG[it.capricho].notaEditor.pagina + '): ' + esc(PAG[it.capricho].notaEditor.texto) + '</p>' : "") +
      '<div class="hes-botoes">' + botaoAbrir(it) +
      (it.capricho && TRECHOS[it.capricho] ? '<button type="button" class="hes-btn" data-a="trechos" data-c="' + it.capricho + '">🎯 Estudar trechos (' +
        TRECHOS[it.capricho].trechos.length + ')</button>' : "") +
      (it.escalas ? '<a class="hes-btn sec" href="escalas.html">🎼 Escalas do HERMES (áudio e loop)</a>' : "") +
      (it.tipo === "aquecimento" ? '<button type="button" class="hes-btn ' + (feito ? "feito" : "sec") + '" data-a="feito" data-id="' + it.id + '">' + (feito ? "✓ Feito hoje" : "Marcar como feito hoje") + '</button>' : "") +
      '</div>' + (f.precisaPagina ? paginaInput(f.obra, it) : "") + '</div>';
  }
  function paginaInput(obra, it) {
    return '<label class="hes-pag">Página onde começa no volume: <input type="number" min="1" data-pag-obra="' + obra + '" data-pag-item="' + (it.ref || it.id) + '" placeholder="ex.: 12"></label>';
  }
  function botaoAbrir(it, modo, prova) {
    var f = fonte(it.ref ? itemPorId(it.ref) : it);
    if (f.url) return '<button type="button" class="hes-btn" data-a="abrir" data-id="' + (it.ref || it.id) + '"' + (modo ? ' data-prova="' + prova.ref + '" data-pt="' + esc(prova.titulo) + '"' : "") + '>' +
      (modo ? "🎓 Fazer a prova" : "📖 Ver partitura") + (f.precisaPagina ? " (p. 1)" : "") + '</button>';
    var o = OBRAS[f.falta] || { nome: "esta partitura", onde: "" };
    return '<span class="hes-falta">Ainda não está no HERMES: <b>' + esc(o.nome) + '</b></span>' +
      '<label class="hes-btn sec hes-up">➕ Juntar o PDF ao HERMES<input type="file" accept="application/pdf,.pdf" data-up="' + f.falta + '" hidden></label>' +
      (o.onde ? '<a class="hes-btn sec" href="' + o.onde + '" target="_blank" rel="noopener">Onde descarregar</a>' : "");
  }

  // ---------- trechos difíceis prontos a estudar (pedido do Bruno, 10/12) ----------
  var trechosVer = null, metro = null;
  function trechoPorId(id) { var d = TRECHOS[trechosVer]; return d && d.trechos.filter(function (t) { return t.id === id; })[0]; }
  function iniciarMetro(bpm) {
    pararMetro();
    var AC = window.AudioContext || window.webkitAudioContext; if (!AC) return;
    var ctx = new AC(), prox = ctx.currentTime + 0.1, n = 0;
    var tick = function () {
      while (prox < ctx.currentTime + 0.2) {
        var o = ctx.createOscillator(), g = ctx.createGain();
        o.frequency.value = n % 3 === 0 ? 1500 : 1000; g.gain.setValueAtTime(0.35, prox); g.gain.exponentialRampToValueAtTime(0.001, prox + 0.05);
        o.connect(g); g.connect(ctx.destination); o.start(prox); o.stop(prox + 0.06);
        prox += 60 / bpm; n++;
      }
    };
    metro = { bpm: bpm, ctx: ctx, id: setInterval(tick, 50) }; tick();
  }
  function pararMetro() { if (metro) { clearInterval(metro.id); metro.ctx.close(); metro = null; } }
  function desenharTrechos() {
    var d = TRECHOS[trechosVer]; if (!d) return;
    var feitos = d.trechos.filter(function (t) { return (P.trechos[t.id] || 0) >= d.escada.length; }).length;
    var h = '<div class="hes-painel"><header class="hes-cab"><div><small>HERMES · ESCOLA PAGANINI</small>' +
      '<h2>Capricho ' + trechosVer + ' — trechos difíceis</h2><p>1.º estudam-se estes trechos; quando os ' + d.trechos.length +
      ' estiverem dominados, junta-se a música inteira. Trechos escolhidos pelo motor (OMR + análise técnica); o professor pode trocá-los.</p></div>' +
      '<button type="button" class="hes-fechar" data-a="trechos-voltar">← Voltar à Escola</button></header><section class="hes-corpo">' +
      '<div class="hes-objetivo"><div class="hes-barra"><span style="width:' + Math.round(100 * feitos / d.trechos.length) + '%"></span></div>' +
      '<small>' + feitos + ' de ' + d.trechos.length + ' trechos no último degrau do metrónomo' +
      (feitos === d.trechos.length ? ' — <b>agora monte a música inteira</b> («📖 Ver partitura»), devagar.' : '') + '</small></div>';
    h += d.trechos.map(function (t, i) {
      var grau = P.trechos[t.id] || 0;
      return '<div class="hes-bloco hes-trecho"><h4>' + esc(t.titulo) + ' <small>· página ' + t.pagina + '</small></h4>' +
        '<div class="hes-botoes"><button type="button" class="hes-btn" data-a="t-ouvir" data-t="' + t.id + '">🔊 Ouvir trecho</button>' +
        '<button type="button" class="hes-btn" data-a="t-ver" data-t="' + t.id + '">👁 Ver trecho</button>' +
        '<button type="button" class="hes-btn" data-a="t-ded" data-t="' + t.id + '">🎻 Dedilhado sugerido</button></div>' +
        '<p class="hes-foco">O que o torna difícil: ' + esc(t.encontrado.slice(0, 4).join(" ")) + '</p>' +
        '<p class="hes-nota"><b>Exercícios para preparar este trecho</b> (só os ' + t.exercicios.length + ' que mais pesam):</p>' +
        t.exercicios.map(function (e) {
          return '<div class="hes-cartao"><div class="hes-tit"><b>' + esc(e.methodLabel + " · " + e.exercise) + '</b></div>' +
            '<p class="hes-como">Porquê: ' + esc(e.why) + ' · PDF p. ' + esc(e.page) + (e.pageEnd ? "–" + esc(e.pageEnd) : "") + '</p>' +
            '<div class="hes-botoes"><button type="button" class="hes-btn sec" data-a="t-ex" data-method="' + esc(e.method) + '" data-lesson="' + esc(e.lessonId) +
            '" data-tt="' + esc(t.titulo) + '" data-zone="' + esc(e.zone ? JSON.stringify(e.zone) : "") + '" data-how="' + esc(e.how || "") + '">📖 ' +
            (e.zone ? "Ver só o n.º " + esc(e.zone.n) : "Ver o exercício") + '</button></div></div>';
        }).join("") + cartaoDounis() +
        '<p class="hes-nota"><b>Como estudar</b></p><ol class="hes-passos">' + t.como.map(function (c) { return "<li>" + esc(c) + "</li>"; }).join("") + '</ol>' +
        '<p class="hes-nota"><b>Metrónomo</b> (♩) — degrau actual: ' + (grau ? "♩=" + d.escada[grau - 1] + " dominado" : "começar") + '</p><div class="hes-metro">' +
        d.escada.map(function (b, k) {
          var on = metro && metro.bpm === b;
          return '<button type="button" class="hes-btn ' + (k < grau ? "feito" : on ? "" : "sec") + '" data-a="metro" data-bpm="' + b + '">' + (on ? "■ " : "") + b + '</button>';
        }).join("") + '</div>' +
        (grau < d.escada.length ? '<button type="button" class="hes-btn" data-a="t-subir" data-t="' + t.id + '">✓ 3× limpo a ♩=' + d.escada[grau] + ' — subir</button>' :
          '<span class="hes-selo ok">✓ Trecho dominado</span>') + '</div>';
    }).join("");
    h += '<div class="hes-bloco hes-fontes"><p class="hes-nota">Partitura: ' + esc((PAG._fonte || {}).edicao || "") + ' — <a href="' + esc((PAG._fonte || {}).url || "#") +
      '" target="_blank" rel="noopener">fonte</a> (domínio público). ' + esc(d.metodo) + '</p></div></section></div>';
    el.innerHTML = h;
    el.querySelector(".hes-corpo").scrollTop = 0;
  }

  function evolucao() {
    var dias = [], d = new Date();
    for (var i = 13; i >= 0; i--) { var x = new Date(d); x.setDate(d.getDate() - i); var k = x.getFullYear() + "-" + ("0" + (x.getMonth() + 1)).slice(-2) + "-" + ("0" + x.getDate()).slice(-2); dias.push([k, (P.aquecimento[k] || []).length]); }
    var ativos = dias.filter(function (x) { return x[1] > 0; }).length;
    var porPeca = {};
    P.provas.forEach(function (p) { (porPeca[p.ref] = porPeca[p.ref] || []).push(p); });
    var linhas = Object.keys(porPeca).map(function (r) {
      var l = porPeca[r], a = l[0].pct, b = l[l.length - 1].pct, t = l.length < 2 ? "1.ª gravação" : b > a + 2 ? "↑ a evoluir (+" + (b - a) + ")" : b < a - 2 ? "↓ a descer (" + (b - a) + ")" : "→ estável";
      return '<tr><td>' + esc((itemPorId(r) || { titulo: r }).titulo) + '</td><td>' + l.length + '</td><td>' + l.map(function (x) { return x.pct + "%"; }).join(" · ") + '</td><td>' + t + '</td></tr>';
    }).join("");
    return '<div class="hes-bloco"><h4>5 · A minha evolução</h4>' +
      '<p>Aquecimento feito em <b>' + ativos + ' dos últimos 14 dias</b>' + (ativos >= 10 ? " — constância de atleta 💪" : ativos >= 5 ? " — bom, falta constância" : " — o atleta não pára: todos os dias") + '.</p>' +
      '<div class="hes-dias">' + dias.map(function (x) { return '<span class="' + (x[1] ? "on" : "") + '" title="' + x[0] + '">' + x[0].slice(8) + '</span>'; }).join("") + '</div>' +
      (linhas ? '<table class="hes-tab"><tr><th>Peça</th><th>Gravações</th><th>Notas afinadas</th><th>Tendência</th></tr>' + linhas + '</table>' : '<p class="hes-nota">Ainda sem gravações de prova.</p>') + '</div>';
  }

  // ---------- área «Métodos» (pedido do Bruno, 11/12): como estudar cada método, sequência e ligações ----------
  var metodoVer = null, voltarDe = null;
  function fonteTxt(id) {
    if (!id) return "";
    if (id === "proposta") return '<span class="hes-selo">proposta HERMES</span>';
    var f = GUIA && GUIA.fontes[id]; if (!f) return "";
    return f[1] ? ' <a class="hes-fonte" href="' + esc(f[1]) + '" target="_blank" rel="noopener" title="' + esc(f[0]) + '">[fonte]</a>'
      : ' <span class="hes-fonte" title="' + esc(f[0]) + '">[' + esc(f[0].split(" — ")[0]) + ']</span>';
  }
  function cartaoDounis() {
    var m = GUIA && GUIA.metodos.filter(function (x) { return x.id === "dounis"; })[0]; if (!m) return "";
    return '<div class="hes-cartao"><div class="hes-tit"><b>Dounis · mudanças de posição</b><span class="hes-selo">base da escola, com o Ševčík</span></div>' +
      '<p class="hes-como">Antes do trecho: exercícios de mudança do Dounis (Daily Dozen (A)/(B), devagar, som forte; parar na tensão). PDF por juntar.</p>' +
      '<div class="hes-botoes"><button type="button" class="hes-btn sec" data-a="metodo" data-m="dounis" data-de="trechos">📚 Como estudar Dounis</button></div></div>';
  }
  /* 11/12: combinações lição a lição — abre só a lição (zona do PDF), com as outras lições ao lado */
  function optsLicao(L) {
    var n = (L.titulo.split("n.º ")[1] || L.titulo);
    return { title: L.titulo + (L.sub ? " — " + L.sub : ""), original: { url: L.pdf, name: L.pdf.split("/").pop(), kind: "pdf" },
      page: L.pagina, pageEnd: L.paginaFim || L.pagina, rangeLabel: L.titulo,
      zone: { n: n, page: L.pagina, pageEnd: L.paginaFim || L.pagina, y0: L.y0 || 0, y1: L.y1 == null ? 1 : L.y1 },
      how: L.porque || "", allowUpload: false, returnLabel: "Voltar aos métodos", storeKey: "metodo:" + L.metodo };
  }
  function cartaoCombo(c, i) {
    return '<div class="hes-cartao hes-combo"><div class="hes-tit"><b>🔗 ' + esc(c.titulo) + '</b></div><ol class="hes-passos">' +
      c.licoes.map(function (L, k) {
        return '<li><button type="button" class="hes-btn sec" data-a="combo" data-c="' + i + '" data-k="' + k + '">📖 ' + esc(L.titulo) + '</button>' +
          (L.sub ? ' <small>' + esc(L.sub) + '</small>' : "") + ' — ' + esc(L.porque) + fonteTxt(L.fonte) + '</li>';
      }).join("") + '</ol>' + (c.pendente ? '<p class="hes-falta">' + esc(c.pendente) + '</p>' : "") +
      '<div class="hes-botoes"><button type="button" class="hes-btn" data-a="combo" data-c="' + i + '" data-k="0">▶ Abrir as ' + c.licoes.length + ' lições juntas</button></div></div>';
  }
  function blocoCombos(filtro) {
    var cs = (GUIA.combinacoes || []).map(function (c, i) { return [c, i]; }).filter(function (x) {
      return !filtro || x[0].licoes.some(function (L) { return L.metodo === filtro; }); });
    return '<div class="hes-bloco"><h4>Estudar junto — lição exacta</h4>' + (cs.length ? '<p class="hes-nota">Cada botão abre só essa lição; no topo do leitor passa para as outras lições da combinação e pode ouvi-las.</p>' +
      cs.map(function (x) { return cartaoCombo(x[0], x[1]); }).join("") : '<p class="hes-falta">Ainda não há combinação lição a lição com fonte para este método — PENDENTE.</p>') + '</div>';
  }

  function desenharMetodos() {
    var G = GUIA; if (!G) { el.innerHTML = '<div class="hes-painel"><p>Guia dos métodos indisponível.</p></div>'; return; }
    var m = metodoVer && G.metodos.filter(function (x) { return x.id === metodoVer; })[0];
    var h = '<div class="hes-painel hes-metodos"><header class="hes-cab"><div><small>HERMES · MÉTODOS</small><h2>' + (m ? esc(m.nome) : "Métodos — como estudar") + '</h2>' +
      '<p>' + esc(m ? m.treina : G.principio) + '</p></div><button type="button" class="hes-fechar" data-a="metodos-voltar">← ' +
      (voltarDe === "trechos" ? "Voltar aos trechos" : m ? "Todos os métodos" : "Voltar à Escola") + '</button></header><section class="hes-corpo">';
    if (!m) {
      h += G.metodos.map(function (x) {
        return '<div class="hes-cartao"><div class="hes-tit"><b>' + esc(x.nome) + '</b>' + (x.base ? '<span class="hes-selo ok">base da escola</span>' : "") +
          (x.livros.length ? '<span class="hes-selo">PDF no HERMES</span>' : '<span class="hes-selo">PDF por juntar</span>') + '</div>' +
          '<p class="hes-como">' + esc(x.treina) + '</p><div class="hes-botoes"><button type="button" class="hes-btn" data-a="metodo" data-m="' + x.id + '">Como estudar</button></div></div>';
      }).join("") + blocoCombos(null);
    } else {
      h += '<div class="hes-bloco"><h4>Livros</h4>' + m.livros.map(function (l, i) {
        return '<div class="hes-botoes"><button type="button" class="hes-btn" data-a="m-pdf" data-m="' + m.id + '" data-i="' + i + '" data-p="1">📖 ' + esc(l.titulo) + '</button></div>';
      }).join("") + (m.falta ? '<p class="hes-falta">' + esc(m.falta) + fonteTxt(m.fonteFalta) + '</p>' : "") + '</div>' +
        '<div class="hes-bloco"><h4>Como estudar</h4><ul class="hes-passos">' + m.como.map(function (c) { return "<li>" + esc(c[0]) + fonteTxt(c[1]) + "</li>"; }).join("") + '</ul>' +
        '<p class="hes-nota"><b>Sequência:</b> ' + esc(m.sequencia) + fonteTxt(m.seqFonte) + '</p></div>';
      (m.licoesLivros || []).forEach(function (LL) {          // Ševčík: exercícios por livro, só a zona do exercício
        var ultg = null;
        h += '<div class="hes-bloco"><h4>Exercícios — ' + esc(LL.titulo) + '</h4>' + LL.licoes.map(function (l) {
          var cab = l.grupo !== ultg ? '<p class="hes-nota"><b>' + esc(l.grupo) + '</b></p>' : ""; ultg = l.grupo;
          return cab + '<button type="button" class="hes-btn sec hes-ex" data-a="m-pdf" data-m="' + m.id + '" data-i="' + LL.livro + '" data-p="' + l.pagina +
            '" data-f="' + l.paginaFim + '" data-y0="' + l.y0 + '" data-y1="' + l.y1 + '" data-n="' + l.n + '">n.º ' + l.n + '</button>' + (l.nota ? ' <small class="hes-exnota">' + esc(l.nota) + '</small><br>' : "");
        }).join("") + '</div>';
      });
      if (m.licoes) {
        var ult = null;
        h += '<div class="hes-bloco"><h4>Lições' + (m.licoesTitulo ? " — " + esc(m.licoesTitulo) : "") + '</h4>' + m.licoes.map(function (l, k) {
          var cab = l.grupo && l.grupo !== ult ? '<p class="hes-nota"><b>' + esc(l.grupo) + '</b></p>' : ""; ult = l.grupo || ult;
          var prox = m.licoes[k + 1];
          return cab + '<div class="hes-cartao hes-licao"><div class="hes-tit"><b>N.º ' + l.n + '</b><small> · PDF p. ' + l.pagina + '</small></div>' +
            (l.nota ? '<p class="hes-como">' + esc(l.nota) + fonteTxt(l.fonte) + '</p>' : "") +
            '<div class="hes-botoes"><button type="button" class="hes-btn sec" data-a="m-pdf" data-m="' + m.id + '" data-i="0" data-p="' + l.pagina + '" data-f="' + (l.paginaFim || (prox && prox.pagina > l.pagina ? prox.pagina - 1 : l.pagina)) + '"' +
              (l.y0 != null ? ' data-y0="' + l.y0 + '" data-y1="' + l.y1 + '"' : "") + ' data-n="' + l.n + '">📖 Abrir n.º ' + l.n + '</button>' +
              (l.variantes ? '<button type="button" class="hes-btn sec" data-a="m-pdf" data-m="' + m.id + '" data-i="0" data-p="' + l.variantes.pagina + '" data-f="' + l.variantes.paginaFim +
                '" data-y0="' + l.variantes.y0 + '" data-y1="' + l.variantes.y1 + '" data-n="' + l.n + ' — variantes">🎛 Variantes para praticar</button>' : "") +
            (prox ? '<span class="hes-nota">depois: n.º ' + prox.n + '</span>' : "") + '</div></div>';
        }).join("") + '</div>';
      }
      h += blocoCombos(m.id);
    }
    h += '</section></div>';
    el.innerHTML = h; el.querySelector(".hes-corpo").scrollTop = 0;
  }

  function clique(e) {
    var b = e.target.closest("[data-a]"); if (!b) return;
    var a = b.dataset.a;
    if (a === "fechar") return fechar();
    if (a === "nivelamento") { fechar(); var pn = document.getElementById("hermes-placement-panel"); if (pn) pn.scrollIntoView({ behavior: "smooth" }); return; }
    if (a === "nivel") { sel = b.dataset.n; desenhar(); el.querySelector(".hes-corpo").scrollTop = 0; return; }
    if (a === "feito") {
      var k = hoje(), l = P.aquecimento[k] = P.aquecimento[k] || [], i = l.indexOf(b.dataset.id);
      if (i >= 0) l.splice(i, 1); else l.push(b.dataset.id);
      guardar(); desenhar(); return;
    }
    if (a === "repert") {
      var u = "03_REPERTORIO/ESCOLA/" + b.dataset.f + ".pdf";
      if (window.HERMES_VIEWER) window.HERMES_VIEWER.open({ title: b.dataset.f.replace(/^IMSLP\d+-PMLP\d+-/, "").replace(/_/g, " "),
        original: { url: u, name: b.dataset.f + ".pdf", kind: "pdf" }, allowUpload: false, returnLabel: "Voltar à Escola", storeKey: "escola:rep:" + b.dataset.f });
      return;
    }
    if (a === "metodos") { voltarDe = null; metodoVer = null; desenharMetodos(); return; }
    if (a === "metodo") { if (b.dataset.de) { voltarDe = b.dataset.de; pararMetro(); } metodoVer = b.dataset.m; desenharMetodos(); return; }
    if (a === "metodos-voltar") {
      if (voltarDe === "trechos") { voltarDe = null; metodoVer = null; desenharTrechos(); return; }
      if (metodoVer) { metodoVer = null; desenharMetodos(); return; }
      desenhar(); return;
    }
    if (a === "m-pdf") {
      var M = GUIA.metodos.filter(function (x) { return x.id === b.dataset.m; })[0], Lv = M && M.livros[+b.dataset.i];
      if (!Lv || !window.HERMES_VIEWER) return;
      var pz = +b.dataset.p || 1, fz = +b.dataset.f || pz;
      window.HERMES_VIEWER.open({ title: M.nome + (b.dataset.n ? (M.livros.length > 1 ? " " + Lv.titulo.split(" — ")[0] : "") + " · n.º " + b.dataset.n : " · " + Lv.titulo), original: { url: Lv.pdf, name: Lv.pdf.split("/").pop(), kind: "pdf" },
        page: pz, pageEnd: b.dataset.n ? fz : null, zone: b.dataset.n ? { n: b.dataset.n, page: pz, pageEnd: fz, y0: +(b.dataset.y0 || 0), y1: b.dataset.y1 ? +b.dataset.y1 : 1 } : null,
        allowUpload: false, returnLabel: "Voltar aos métodos", storeKey: "metodo:" + M.id });
      return;
    }
    if (a === "combo") {
      var C = (GUIA.combinacoes || [])[+b.dataset.c], kk = +b.dataset.k || 0; if (!C || !window.HERMES_VIEWER) return;
      var irmas = C.licoes.map(function (L) { return { label: L.titulo, opts: optsLicao(L) }; });
      window.HERMES_VIEWER.open(Object.assign({}, irmas[kk].opts, { irmas: irmas, irmaAtiva: kk, subtitle: C.titulo }));
      return;
    }
    if (a === "trechos") { trechosVer = +b.dataset.c; desenharTrechos(); return; }
    if (a === "trechos-voltar") { trechosVer = null; pararMetro(); desenhar(); return; }
    if (a === "t-ver" || a === "t-ded") {
      var T = trechoPorId(b.dataset.t); if (!T || !window.HERMES_VIEWER) return;
      window.HERMES_VIEWER.open({ title: "Capricho " + trechosVer + " · " + T.titulo, subtitle: "Edição Carl Fischer (1912) · trecho escolhido pelo HERMES",
        original: { url: T.pdfTrecho, name: T.id + ".pdf", kind: "pdf" },
        variants: [{ id: "dedilhado", label: "Dedilhado sugerido", url: T.pdfDedilhado, name: T.id + "_dedilhado.pdf", kind: "pdf" }],
        show: a === "t-ded" ? "dedilhado" : "original", allowUpload: false, returnLabel: "Voltar aos trechos" });
      return;
    }
    if (a === "t-ouvir") {
      var TO = trechoPorId(b.dataset.t), pc = PAG[trechosVer]; if (!TO || !pc || !window.HERMES_VIEWER) return;
      pararMetro();
      window.HERMES_VIEWER.open({ title: "Capricho " + trechosVer, original: { url: pc.pdf, name: pc.pdf.split("/").pop(), kind: "pdf" },
        page: TO.pagina, allowUpload: false, returnLabel: "Voltar aos trechos", storeKey: "escola:c" + trechosVer });
      // o estudo do trecho (áudio, andamento, vozes) abre logo sobre a partitura
      window.HERMES_VIEWER.estudar({ pagina: TO.pagina, x0: 0, x1: 1, y0: TO.y0, y1: TO.y1 });
      return;
    }
    if (a === "t-ex") {
      var TU = window.HERMES_TRAINING_UI; if (!TU) return;
      TU.openLesson(b.dataset.method, b.dataset.lesson, { sessionTitle: "Capricho " + trechosVer + " · " + b.dataset.tt,
        zone: b.dataset.zone ? JSON.parse(b.dataset.zone) : null, how: b.dataset.how || null });
      return;
    }
    if (a === "metro") { var bpm = +b.dataset.bpm; if (metro && metro.bpm === bpm) pararMetro(); else iniciarMetro(bpm); desenharTrechos(); return; }
    if (a === "t-subir") {
      var tid = b.dataset.t, cur = P.trechos[tid] || 0, L = TRECHOS[trechosVer].escada;
      P.trechos[tid] = Math.min(L.length, cur + 1); guardar(); desenharTrechos(); return;
    }
    if (a === "abrir") {
      var id = b.dataset.id, it = itemPorId(id) || {}, f = fonte(it);
      if (!f.url || !window.HERMES_VIEWER) return;
      window.HERMES_ESCOLA_PROVA = b.dataset.prova ? { ref: b.dataset.prova, titulo: b.dataset.pt, nivel: sel } : null;
      window.HERMES_VIEWER.open({ title: b.dataset.prova ? "Prova · " + b.dataset.pt : it.titulo, original: { url: f.url, name: f.url.split("/").pop(), kind: "pdf" },
        page: f.pagina, allowUpload: false, returnLabel: "Voltar à Escola", storeKey: "escola:" + id });
    }
  }
  function mudanca(e) {
    var inp = e.target;
    if (inp.dataset.pagObra) {
      var o = P.paginas[inp.dataset.pagObra] = P.paginas[inp.dataset.pagObra] || {};
      o[inp.dataset.pagItem] = Math.max(1, +inp.value || 1); guardar(); desenhar(); return;
    }
    if (inp.dataset.upLivre && inp.files && inp.files[0]) {
      inp.dataset.up = inp.files[0].name.replace(/\.pdf$/i, "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^A-Za-z0-9_-]+/g, "_").slice(0, 60) || "partitura";
    }
    if (inp.dataset.up && inp.files && inp.files[0]) {
      var lab = inp.closest("label"); lab.firstChild.textContent = "⏳ A guardar…";
      fetch("/api/biblioteca?id=" + encodeURIComponent(inp.dataset.up), { method: "POST", headers: { "Content-Type": "application/pdf" }, body: inp.files[0] })
        .then(function (r) { return r.json(); })
        .then(function (j) { if (!j.ok) throw new Error(j.erro || "falhou"); BIB[inp.dataset.up] = true; desenhar(); })
        .catch(function (x) { lab.firstChild.textContent = "Falhou: " + (x.message || x) + " — tentar outra vez"; });
    }
  }

  function repertorio() {
    var conhecidos = function (i) { return OBRAS[i] || /^paganini_c\d\d$/.test(i); };
    var meus = Object.keys(BIB).filter(function (i) { return !conhecidos(i); }).sort();
    return '<div class="hes-bloco"><h4>6 · O meu repertório</h4>' +
      '<p class="hes-nota">Concertos, estudos e músicas que juntou. Todos abrem na área de estudo: áudio, metrónomo, trechos, variações de ritmo e arcada, dedilhado e gravação com avaliação. ' +
      'O HERMES lê cada página uma vez; depois o áudio de qualquer trecho é imediato.</p>' +
      (meus.length ? meus.map(function (i) {
        var url = "03_REPERTORIO/ESCOLA/" + i + ".pdf", L = LIDAS[url];
        var est = L ? (L.lidas >= L.paginas ? "✓ todas as páginas lidas" : L.lidas + " de " + L.paginas + " páginas lidas") : "";
        return '<div class="hes-cartao"><div class="hes-tit"><b>' + esc(i.replace(/^IMSLP\d+-PMLP\d+-/, "").replace(/_/g, " ")) + '</b>' +
          (est ? '<span class="hes-selo">' + esc(est) + '</span>' : "") + '</div><div class="hes-botoes">' +
          '<button type="button" class="hes-btn" data-a="repert" data-f="' + esc(i) + '">📖 Abrir e estudar</button></div></div>';
      }).join("") : '<p class="hes-nota">Ainda não juntou nenhuma partitura.</p>') +
      '<label class="hes-btn sec hes-up">➕ Juntar um PDF (concerto, estudo, música)<input type="file" accept="application/pdf,.pdf" data-up-livre="1" hidden></label></div>';
  }

  // chamado pelo painel do trecho quando a gravação foi avaliada
  function registarProva(r) {
    var ctx = window.HERMES_ESCOLA_PROVA; if (!ctx || !r || !r.summary) return null;
    var s = r.summary, tot = Math.max(1, s.expected);
    var pct = Math.round(100 * s.in_tune / tot), err = Math.round(100 * s.wrong / tot);
    var res = pct >= CRIT.aprovado && err <= CRIT.maxErradas ? "aprovado" : pct >= CRIT.quase ? "quase" : "nao";
    return carregar().then(function () {
      P.provas.push({ data: hoje(), ref: ctx.ref, nivel: ctx.nivel, pct: pct, erradas: err, resultado: res });
      if (res === "aprovado") {
        P.aprovados[ctx.ref] = P.aprovados[ctx.ref] || hoje();
        var n = nivel(ctx.nivel), i = NIVEIS.indexOf(n);
        if (estadoNivel(n).aprovado && NIVEIS[i + 1] && NIVEIS.indexOf(nivel(P.nivel)) <= i) P.nivel = NIVEIS[i + 1].id;
      }
      guardar(); if (el && !el.hidden) desenhar();
      return { resultado: res, pct: pct, erradas: err, titulo: ctx.titulo, nivelAgora: nivel(P.nivel) };
    });
  }

  // 10/12: hermes.html?abrir=<pdf>&p=<página>&titulo=… abre o PDF na área central de estudo
  (function () {
    var q = new URLSearchParams(location.search), u = q.get("abrir");
    if (!u || !/\.pdf$/i.test(u) || /^[a-z]+:/i.test(u) || u.indexOf("..") >= 0) return;
    var tenta = function (n) {
      if (!window.HERMES_VIEWER) { if (n < 40) setTimeout(function () { tenta(n + 1); }, 250); return; }
      window.HERMES_VIEWER.open({ title: q.get("titulo") || u.split("/").pop(), original: { url: u, name: u.split("/").pop(), kind: "pdf" },
        page: +q.get("p") || 1, allowUpload: false });
    };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { tenta(0); }); else tenta(0);
  })();

  window.HERMES_ESCOLA = { open: abrir, close: fechar, registarProva: registarProva, criterio: CRIT, _niveis: NIVEIS };
})();
