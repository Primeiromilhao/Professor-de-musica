/* HERMES — Estudo de Escalas (09/12/2026)
 * Escalas maiores, menores (natural, harmónica, melódica), modos, cromática, arpejos, escalas numa só corda e
 * «Escala completa» (escala + arpejo + relativa menor nas 3 formas + arpejos), no estilo de Flesch / Galamian /
 * Hřímalý: sobe e desce, 1 a 4 oitavas. A partitura cabe inteira numa folha A4 no ecrã (e em ecrã inteiro).
 * Som: gravações reais de violino (Philharmonia Orchestra, via tonejs-instruments) com Tone.Sampler —
 * o andamento só muda o tempo entre as notas, nunca o som. Cada parte toca sozinha, em loop, até carregar em Parar.
 */
(function () {
  "use strict";
  const VF = Vex.Flow;
  const $$ = (q) => Array.from(document.querySelectorAll(q));

  // ------------------------------------------------------------------ teoria
  const LETRAS = ["C", "D", "E", "F", "G", "A", "B"];
  const NAT = [0, 2, 4, 5, 7, 9, 11];
  const NOME_PT = { C: "Dó", D: "Ré", E: "Mi", F: "Fá", G: "Sol", A: "Lá", B: "Si" };
  const ACID_PT = { "": "", "#": "♯", b: "♭", "##": "𝄪", bb: "𝄫" };
  const ACID_DE = { 0: "", 1: "#", 2: "##", "-1": "b", "-2": "bb" };
  const TONICAS = ["C", "C#", "Db", "D", "D#", "Eb", "E", "F", "F#", "Gb", "G", "G#", "Ab", "A", "A#", "Bb", "B"];

  const TIPOS = {
    maior:      { nome: "Maior", asc: [0, 2, 4, 5, 7, 9, 11], arm: "maior" },
    natural:    { nome: "menor natural", curto: "Natural", asc: [0, 2, 3, 5, 7, 8, 10], arm: "menor" },
    harmonica:  { nome: "menor harmónica", curto: "Harmónica", asc: [0, 2, 3, 5, 7, 8, 11], arm: "menor" },
    melodica:   { nome: "menor melódica", curto: "Melódica", asc: [0, 2, 3, 5, 7, 9, 11], desc: [0, 2, 3, 5, 7, 8, 10], arm: "menor" },
    jonio:      { nome: "Jónio",      asc: [0, 2, 4, 5, 7, 9, 11], modo: 0 },
    dorico:     { nome: "Dórico",     asc: [0, 2, 3, 5, 7, 9, 10], modo: 1 },
    frigio:     { nome: "Frígio",     asc: [0, 1, 3, 5, 7, 8, 10], modo: 2 },
    lidio:      { nome: "Lídio",      asc: [0, 2, 4, 6, 7, 9, 11], modo: 3 },
    mixolidio:  { nome: "Mixolídio",  asc: [0, 2, 4, 5, 7, 9, 10], modo: 4 },
    eolio:      { nome: "Eólio",      asc: [0, 2, 3, 5, 7, 8, 10], modo: 5 },
    locrio:     { nome: "Lócrio",     asc: [0, 1, 3, 5, 6, 8, 10], modo: 6 },
    cromatica:  { nome: "Cromática", cromatica: true },
    arp_maior:  { nome: "arpejo maior", curto: "Arpejo maior", arp: [0, 4, 7], arm: "maior" },
    arp_menor:  { nome: "arpejo menor", curto: "Arpejo menor", arp: [0, 3, 7], arm: "menor" },
    // 12/12 — Sistema de Escalas de Flesch e mudanças de posição (mão esquerda)
    tercas:     { nome: "Maior em terças quebradas", curto: "Terças quebradas", tercas: true, asc: [0, 2, 4, 5, 7, 9, 11], arm: "maior" },
    fl_arpejos: { nome: "arpejos sobre a tónica (Flesch)", curto: "Arpejos (Flesch)", flArp: true, arm: "maior" },
    fl_cromatica: { nome: "cromática (Flesch)", cromatica: true, flesch: true },
    mud_mesmo:  { nome: "mudança com o mesmo dedo", curto: "Mesmo dedo", mudanca: "mesmo", arm: "maior" },
    mud_antigo: { nome: "mudança pelo dedo antigo (nota-guia)", curto: "Dedo antigo (nota-guia)", mudanca: "antigo", arm: "maior" },
    mud_novo:   { nome: "mudança pelo dedo novo", curto: "Dedo novo", mudanca: "novo", arm: "maior" },
  };
  const MAIOR = [0, 2, 4, 5, 7, 9, 11];
  const CORDAS = { G: { nome: "Sol", midi: 55, sul: "Sul G" }, D: { nome: "Ré", midi: 62, sul: "Sul D" },
                   A: { nome: "Lá", midi: 69, sul: "Sul A" }, E: { nome: "Mi", midi: 76, sul: "Sul E" } };
  const MIDI_MIN = 55, MIDI_MAX = 108;           // Sol3 (corda solta) a Dó8 — topo da corda Mi (escalas de 4 oitavas)
  const ARMACOES_OK = new Set(["C","G","D","A","E","B","F#","C#","F","Bb","Eb","Ab","Db","Gb","Cb",
    "Am","Em","Bm","F#m","C#m","G#m","D#m","A#m","Dm","Gm","Cm","Fm","Bbm","Ebm","Abm"]);

  const acidVal = (a) => ({ "": 0, "#": 1, "##": 2, b: -1, bb: -2 })[a];
  const parte = (t) => ({ letra: t[0], acid: t.slice(1) });
  const pcDe = (t) => { const p = parte(t); return (NAT[LETRAS.indexOf(p.letra)] + acidVal(p.acid) + 12) % 12; };
  const nomePT = (t) => { const p = parte(t); return NOME_PT[p.letra] + ACID_PT[p.acid]; };

  function soletrar(letraIdx, midi) {
    const li = ((letraIdx % 7) + 7) % 7;
    const letra = LETRAS[li];
    let d = ((midi % 12) - NAT[li] + 12) % 12;
    if (d > 6) d -= 12;
    const oit = Math.floor((midi - NAT[li] - d) / 12) - 1;
    return { midi, chave: `${letra.toLowerCase()}${ACID_DE[d]}/${oit}` };
  }

  function relativaMenor(tonica) {          // 6.º grau da maior, bem soletrado (Sol → Mi, Si♭ → Sol, Fá♯ → Ré♯)
    const li = (LETRAS.indexOf(tonica[0]) + 5) % 7;
    const pc = (pcDe(tonica) + 9) % 12;
    let d = (pc - NAT[li] + 12) % 12; if (d > 6) d -= 12;
    return LETRAS[li] + ACID_DE[d];
  }

  function armacao(tonica, tipo) {
    const T = TIPOS[tipo];
    if (T.cromatica) return "C";
    let k;
    if (T.modo !== undefined) {               // modos: armação da escala maior «mãe»
      const p = parte(tonica);
      const li = (LETRAS.indexOf(p.letra) - T.modo + 7) % 7;
      const pc = (pcDe(tonica) - MAIOR[T.modo] + 12) % 12;
      let d = (pc - NAT[li] + 12) % 12; if (d > 6) d -= 12;
      k = LETRAS[li] + ACID_DE[d];
    } else k = tonica + (T.arm === "menor" ? "m" : "");
    return ARMACOES_OK.has(k) ? k : "C";
  }

  function inicioDe(tonica, corda) {
    const base = corda ? CORDAS[corda].midi : MIDI_MIN;
    return base + ((pcDe(tonica) - base) % 12 + 12) % 12;      // tónica mais grave ≥ corda solta / Sol3
  }

  // Flesch, «Sistema de Escalas»: arpejos que começam todos na tónica (verificado no exercício «numa corda» de
  // Dó Maior, ed. Carl Fischer 1942): menor, Maior, 6/3, 6/4, 6/4 menor, 7.ª diminuta, 7.ª da dominante → resolve
  // na subdominante (mínima). Os acidentes aparecem a meio da escala — é o que o aluno deve ouvir e perceber.
  const FL_ACORDES = [
    { nome: "menor", n: [[0, 0], [3, 2], [7, 4]] }, { nome: "Maior", n: [[0, 0], [4, 2], [7, 4]] },
    { nome: "6/3", n: [[0, 0], [4, 2], [9, 5]] }, { nome: "6/4", n: [[0, 0], [5, 3], [9, 5]] },
    { nome: "6/4 menor", n: [[0, 0], [5, 3], [8, 5]] }, { nome: "7.ª diminuta", n: [[0, 0], [3, 1], [6, 3], [9, 5]] },
    { nome: "7.ª da dominante", n: [[0, 0], [4, 2], [7, 4], [10, 6]] },
  ];
  function flArpejos(tl, inicio, n) {
    const out = [];
    FL_ACORDES.forEach((A) => {
      const k = A.n.length;
      const nota = (i) => soletrar(tl + A.n[i % k][1] + 7 * Math.floor(i / k), inicio + 12 * Math.floor(i / k) + A.n[i % k][0]);
      for (let i = 0; i <= k * n; i++) out.push(nota(i));
      for (let i = k * n - 1; i >= 1; i--) out.push(nota(i));
    });
    out.push(soletrar(tl + 3, inicio + 5));
    return out;
  }
  // terças quebradas (Flesch): Dó Mi Ré Fá Mi Sol … e a descer Mi Dó Ré Si … Mi Dó
  function tercasQuebradas(tl, inicio, n, asc) {
    const g = (i) => soletrar(tl + i, inicio + 12 * Math.floor(i / 7) + asc[i % 7]);
    const out = [];
    for (let i = 0; i <= 7 * n; i++) out.push(g(i), g(i + 2));
    for (let i = 7 * n; i >= 0; i--) out.push(g(i + 2), g(i));
    return out;
  }
  // Mudanças de posição numa corda (escala maior da tónica). Dedo k na posição p = (p + k − 1).ª nota acima da corda
  // solta. A → B → A com os três tipos de mudança (Ševčík Op. 8; Flesch e Galamian: dedo antigo / dedo novo):
  //   mesmo dedo: o dedo desliza a distância toda;   dedo antigo: desliza até à nota-guia e pousa o novo;
  //   dedo novo: o novo dedo sai da posição antiga e desliza até à nota. «gl» = o que o som tem de fazer.
  const ROM = ["", "I", "II", "III", "IV", "V", "VI", "VII"];
  function mudancas(s) {
    const T = TIPOS[s.tipo], corda = CORDAS[s.corda || "A"];
    const [p1, p2] = String(s.pos || "1-3").split("-").map(Number);
    const tpc = pcDe(s.tonica), tl = LETRAS.indexOf(s.tonica[0]);
    const esc = [];
    for (let m = corda.midi + 1; esc.length < 20; m++) {
      const g = MAIOR.indexOf((m - tpc + 120) % 12);
      if (g >= 0) esc.push(soletrar(tl + g, m));
    }
    const f = (dedo, pos) => Object.assign({}, esc[pos + dedo - 2], { dedo, pos });
    const out = [];
    const ultimo = T.mudanca === "mesmo" ? 4 : 3;
    for (let k = 1; k <= ultimo; k++) {
      const A = f(k, p1), B = f(T.mudanca === "mesmo" ? k : k + 1, p2);
      let ida, volta;
      if (T.mudanca === "mesmo") {
        ida = [{ gl: { fim: B.midi }, linha: 1 }, {}]; volta = [{ gl: { fim: A.midi }, linha: 1 }, {}];
      } else if (T.mudanca === "antigo") {
        const g1 = f(k, p2), g2 = f(k + 1, p1);
        ida = [{ gl: { fim: g1.midi }, linha: 1 }, { graca: g1.chave }]; volta = [{ gl: { fim: g2.midi }, linha: 1 }, { graca: g2.chave }];
      } else {
        const g1 = f(k + 1, p1), g2 = f(k, p2);
        ida = [{ linha: 1 }, { gl: { ini: g1.midi }, graca: g1.chave }]; volta = [{ linha: 1 }, { gl: { ini: g2.midi }, graca: g2.chave }];
      }
      out.push(Object.assign({}, A, ida[0]), Object.assign({}, B, ida[1], volta[0]), Object.assign({}, A, volta[1]));
    }
    return out;
  }

  function gerarNotas(s) {                    // s = {tipo, tonica, oitavas, corda}
    const T = TIPOS[s.tipo];
    const tl = LETRAS.indexOf(s.tonica[0]);
    const inicio = inicioDe(s.tonica, s.corda);
    const n = s.oitavas;
    if (T.flArp) return { notas: flArpejos(tl, inicio, n), inicio };
    if (T.tercas) return { notas: tercasQuebradas(tl, inicio, n, T.asc), inicio };
    if (T.mudanca) return { notas: mudancas(s), inicio };
    const sobe = [], desce = [];
    if (T.cromatica) {
      for (let k = 0; k <= 12 * n; k++) {
        const m = inicio + k, pc = m % 12;
        if (k % 12 === 0) { sobe.push(soletrar(tl, m)); continue; }
        if (T.flesch && k % 12 === 10) { sobe.push(soletrar(tl + 6, m)); continue; }        // Flesch: 7.º grau baixado a subir
        const nat = NAT.indexOf(pc);
        sobe.push(nat >= 0 ? soletrar(nat, m) : soletrar(NAT.indexOf(pc - 1), m));            // sustenidos a subir
      }
      for (let k = 12 * n - 1; k >= 0; k--) {
        const m = inicio + k, pc = m % 12;
        if (k % 12 === 0) { desce.push(soletrar(tl, m)); continue; }
        const nat = NAT.indexOf(pc);
        desce.push(nat >= 0 ? soletrar(nat, m) : soletrar(NAT.indexOf((pc + 1) % 12), m));    // bemóis a descer
      }
    } else if (T.arp) {
      const LET = [0, 2, 4];
      const nota = (i) => soletrar(tl + LET[i % 3] + 7 * Math.floor(i / 3), inicio + 12 * Math.floor(i / 3) + T.arp[i % 3]);
      for (let i = 0; i <= 3 * n; i++) sobe.push(nota(i));
      for (let i = 3 * n - 1; i >= 0; i--) desce.push(nota(i));
    } else {
      const alt = (asc) => (i) => inicio + 12 * Math.floor(i / 7) + (asc ? T.asc : (T.desc || T.asc))[i % 7];
      const pa = alt(true), pd = alt(false);
      for (let i = 0; i <= 7 * n; i++) sobe.push(soletrar(tl + i, pa(i)));
      for (let i = 7 * n - 1; i >= 0; i--) desce.push(soletrar(tl + i, pd(i)));
    }
    return { notas: sobe.concat(desce), inicio };
  }

  function oitavasPossiveis(tonica, corda) {
    const inicio = inicioDe(tonica, corda);
    const teto = corda ? Math.min(CORDAS[corda].midi + 26, MIDI_MAX) : MIDI_MAX;   // ~2 oitavas numa corda
    const r = [];
    for (let k = 1; k <= 4; k++) if (inicio + 12 * k <= teto) r.push(k);
    return r;
  }

  // ------------------------------------------------------------------ estado
  const FIGURAS = { 0.5: { nome: "Mínimas", dur: "h" }, 1: { nome: "Semínimas", dur: "q" },
                    2: { nome: "Colcheias", dur: "8" }, 3: { nome: "Tercinas", dur: "8" }, 4: { nome: "Semicolcheias", dur: "16" } };
  const ABAS = {
    maior: { titulo: "Maior", tipos: ["maior", "tercas"] },
    menor: { titulo: "Menor", tipos: ["natural", "harmonica", "melodica"] },
    arpejos: { titulo: "Arpejos", tipos: ["arp_maior", "arp_menor"] },
    modos: { titulo: "Modos", tipos: ["jonio", "dorico", "frigio", "lidio", "mixolidio", "eolio", "locrio"] },
    cromatica: { titulo: "Cromática", tipos: ["cromatica"] },
    corda: { titulo: "Numa só corda", tipos: ["maior", "natural", "harmonica", "melodica", "arp_maior", "arp_menor", "dorico", "frigio", "lidio", "mixolidio", "locrio", "cromatica"] },
    mudancas: { titulo: "Mudanças de posição", tipos: ["mud_mesmo", "mud_antigo", "mud_novo"] },
    completa: { titulo: "Escala completa", tipos: [] },
  };
  const cfg = { aba: "maior", tipo: "maior", tonica: "G", oitavas: 3, corda: "", figura: 2, bpm: 60,
                repetir: true, metronomo: false, contagem: true, bordao: false,
                vaivem: true, modelo: "hermes", flParte: "corda", pos: "1-3", arco: "", pedal: "", pedalOit: 3, pedalVol: -18, ded: 0, trechosGuardados: null };
  try { Object.assign(cfg, JSON.parse(localStorage.getItem("hermes_escalas_cfg") || "{}")); } catch (e) {}
  // abrir directamente uma escala pedida pelo Plano de estudo: ?aba=…&tipo=…&tonica=…&oitavas=…
  try {
    const q = new URLSearchParams(location.search);
    ["aba", "tipo", "tonica"].forEach((k) => { if (q.get(k)) cfg[k] = q.get(k); });
    if (q.get("oitavas")) cfg.oitavas = Math.max(1, Math.min(4, parseInt(q.get("oitavas"), 10) || cfg.oitavas));
    // o pedido do link aplica-se UMA vez: tira-se do endereço para que, ao actualizar, volte tudo como o Bruno deixou
    if (["aba", "tipo", "tonica", "oitavas"].some((k) => q.has(k))) {
      ["aba", "tipo", "tonica", "oitavas"].forEach((k) => q.delete(k));
      const resto = q.toString();
      history.replaceState(null, "", location.pathname + (resto ? "?" + resto : "") + location.hash);
      try { localStorage.setItem("hermes_escalas_cfg", JSON.stringify(cfg)); } catch (e) {}
    }
  } catch (e) {}
  if (!ABAS[cfg.aba]) cfg.aba = "maior";
  const guardar = () => { try { localStorage.setItem("hermes_escalas_cfg", JSON.stringify(cfg)); } catch (e) {} };

  // ------------------------------------------------------------------ arcadas (mão direita, 12/12)
  // Combinações de ligaduras e golpes de arco aplicáveis a QUALQUER escala/arpejo. O som muda com o golpe:
  // duração real da nota (gate) e força do ataque (vel). Sem arcada escolhida o som é o de sempre.
  const ARCADAS = {
    "": { nome: "Sem indicação", txt: "Como antes: sem ligaduras nem golpe marcado." },
    det: { nome: "Détaché", g: [{ n: 1, golpe: "det" }], txt: "Uma nota por arco, sem acento, som igual de nota para nota; arco no meio." },
    lig2: { nome: "Ligado 2", g: [{ n: 2, lig: 1 }], txt: "2 notas num só arco; muda de arco sem acento." },
    lig4: { nome: "Ligado 4", g: [{ n: 4, lig: 1 }], txt: "4 notas num só arco." },
    lig8: { nome: "Ligado 8", g: [{ n: 8, lig: 1 }], txt: "8 notas num arco: dividir o arco por igual." },
    lig16: { nome: "Ligado 16", g: [{ n: 16, lig: 1 }], txt: "16 notas num arco: arco lento e ponto de contacto estável." },
    oitava: { nome: "Uma oitava por arco", esp: "oitava", txt: "Cada oitava num arco (muda de arco na tónica)." },
    subida: { nome: "Sobe num arco, desce noutro", esp: "subida", txt: "O objectivo: a subida inteira num arco e a descida noutro. Dividir o arco pelo número de notas." },
    s1l3: { nome: "1 separada + 3 ligadas", g: [{ n: 1 }, { n: 3, lig: 1 }], txt: "Combinação das variantes de arco (Ševčík Op. 2, Kreutzer n.º 2)." },
    l3s1: { nome: "3 ligadas + 1 separada", g: [{ n: 3, lig: 1 }, { n: 1 }], txt: "Combinação das variantes de arco (Ševčík Op. 2, Kreutzer n.º 2)." },
    s2l2: { nome: "2 separadas + 2 ligadas", g: [{ n: 1 }, { n: 1 }, { n: 2, lig: 1 }], txt: "Combinação das variantes de arco (Ševčík Op. 2, Kreutzer n.º 2)." },
    l2s2: { nome: "2 ligadas + 2 separadas", g: [{ n: 2, lig: 1 }, { n: 1 }, { n: 1 }], txt: "Combinação das variantes de arco (Ševčík Op. 2, Kreutzer n.º 2)." },
    mart: { nome: "Martelé", g: [{ n: 1, golpe: "mart" }], txt: "Morder a corda (pressão) antes de mover, arco rápido, parar entre as notas." },
    stac4: { nome: "Staccato (4 por arco)", g: [{ n: 4, lig: 1, golpe: "stac" }], txt: "Várias notas curtas no mesmo arco, paradas pela pressão do arco." },
    spic: { nome: "Spiccato", g: [{ n: 1, golpe: "spic" }], txt: "O arco cai e salta da corda: notas curtas, perto do meio do arco." },
    port4: { nome: "Portato (4 por arco)", g: [{ n: 4, lig: 1, golpe: "port" }], txt: "Notas no mesmo arco, separadas por um pequeno apoio sem parar o arco (louré)." },
  };
  const SOM_GOLPE = { leg: { gate: 1.04, v1: 0.8, v: 0.62 }, det: { gate: 0.9, v1: 0.8, v: 0.8 }, mart: { gate: 0.5, v1: 1, v: 1 },
                      spic: { gate: 0.28, v1: 0.78, v: 0.78 }, stac: { gate: 0.42, v1: 0.8, v: 0.7 }, port: { gate: 0.86, v1: 0.75, v: 0.66 } };
  const NOME_GOLPE = { det: "détaché", mart: "martelé", spic: "spicc.", stac: "stacc.", port: "portato" };
  function aplicarArcada(corpo, tonPc) {
    const A = ARCADAS[cfg.arco];
    if (!cfg.arco || !A || !corpo.length) return null;
    const grupos = [];
    if (A.esp === "subida") {
      let iMax = 0;
      corpo.forEach((n, i) => { if (n.midi > corpo[iMax].midi) iMax = i; });
      grupos.push({ a: 0, b: iMax, lig: 1 });
      if (iMax + 1 < corpo.length) grupos.push({ a: iMax + 1, b: corpo.length - 1, lig: 1 });
    } else if (A.esp === "oitava") {
      let a = 0;
      for (let i = 1; i < corpo.length; i++) if (corpo[i].midi % 12 === tonPc) { grupos.push({ a, b: i - 1, lig: 1 }); a = i; }
      grupos.push({ a, b: corpo.length - 1, lig: 1 });
    } else {
      for (let i = 0, k = 0; i < corpo.length; k++) {
        const g = A.g[k % A.g.length];
        grupos.push({ a: i, b: Math.min(i + g.n, corpo.length) - 1, lig: g.lig, golpe: g.golpe });
        i += g.n;
      }
    }
    const info = [];
    grupos.forEach((g, gi) => {
      const golpe = g.golpe || (g.lig ? "leg" : "det"), S = SOM_GOLPE[golpe];
      for (let i = g.a; i <= g.b; i++) {
        info[i] = { gi, ini: i === g.a, lig: !!g.lig && g.b > g.a, golpe, arco: gi % 2 ? "V" : "⊓",
                    gate: golpe === "leg" && i === g.b ? 1 : S.gate, vel: i === g.a ? S.v1 : S.v };
      }
    });
    return { grupos, info, golpeFinal: grupos.length % 2 ? "V" : "⊓" };
  }

  // o que está a ser estudado: uma secção, ou a sequência da «Escala completa»
  function secoes() {
    if (cfg.modelo === "flesch") {
      const umaCorda = cfg.flParte !== "oitavas";
      const corda = umaCorda ? (cfg.corda || "G") : "";
      const o = umaCorda ? 1 : cfg.oitavas;
      return ["maior", "fl_arpejos", "tercas", "fl_cromatica"].map((tipo) => ({ tipo, tonica: cfg.tonica, oitavas: o, corda }));
    }
    if (cfg.aba === "mudancas") {
      return [{ tipo: cfg.tipo, tonica: cfg.tonica, oitavas: 1, corda: cfg.corda || "A", pos: cfg.pos || "1-3" }];
    }
    if (cfg.aba !== "completa") {
      return [{ tipo: cfg.tipo, tonica: cfg.tonica, oitavas: cfg.oitavas, corda: cfg.aba === "corda" ? cfg.corda : "" }];
    }
    const rel = relativaMenor(cfg.tonica);
    const o = cfg.oitavas;
    return [["maior", cfg.tonica], ["arp_maior", cfg.tonica], ["natural", rel], ["arp_menor", rel],
            ["harmonica", rel], ["arp_menor", rel], ["melodica", rel], ["arp_menor", rel]]
      .map(([tipo, tonica]) => ({ tipo, tonica, oitavas: o, corda: "" }));
  }
  function oitavasValidas() {
    if (cfg.modelo === "flesch") {
      if (cfg.flParte !== "oitavas") return [1];
      return oitavasPossiveis(cfg.tonica, "").filter((k) => inicioDe(cfg.tonica, "") + 12 * k + 4 <= MIDI_MAX);
    }
    if (cfg.aba === "mudancas") return [1];
    if (cfg.aba === "completa") {
      const a = oitavasPossiveis(cfg.tonica, ""), b = oitavasPossiveis(relativaMenor(cfg.tonica), "");
      return a.filter((k) => b.includes(k));
    }
    return oitavasPossiveis(cfg.tonica, cfg.aba === "corda" ? cfg.corda : "");   // a corda só limita no separador «Numa só corda»
  }

  function nomeSecao(s) {
    const T = TIPOS[s.tipo];
    if (T.flArp) return `Arpejos sobre ${nomePT(s.tonica)}: menor · Maior · 6/3 · 6/4 · 6/4 menor · 7.ª dim. · 7.ª dom.`;
    if (T.tercas) return `${nomePT(s.tonica)} Maior em terças quebradas`;
    if (T.mudanca) return `${nomePT(s.tonica)} Maior — ${T.nome}`;
    if (T.cromatica && T.flesch) return `Escala cromática a partir de ${nomePT(s.tonica)} (Flesch)`;
    if (T.cromatica) return `Escala cromática — ${nomePT(s.tonica)}`;
    if (T.modo !== undefined) return `${nomePT(s.tonica)} — modo ${T.nome}`;
    if (T.arp) return `Arpejo de ${nomePT(s.tonica)} ${T.arm === "menor" ? "menor" : "Maior"}`;
    return `${nomePT(s.tonica)} ${T.nome}`;
  }
  function tituloAtual() {
    const extra = [`${cfg.oitavas} oitava${cfg.oitavas > 1 ? "s" : ""}`, FIGURAS[cfg.figura].nome.toLowerCase(), `♩ = ${cfg.bpm}`];
    if (cfg.arco && ARCADAS[cfg.arco]) extra.push(`arcada: ${ARCADAS[cfg.arco].nome}`);
    if (cfg.modelo === "flesch") {
      const parte = cfg.flParte !== "oitavas" ? `1–4 · numa só corda (${CORDAS[cfg.corda || "G"].nome})` : `5–8 · ${cfg.oitavas} oitavas`;
      return { titulo: `${nomePT(cfg.tonica)} Maior — Sistema de Escalas de Flesch`, sub: [parte].concat(extra.slice(1)).join(" · ") };
    }
    if (cfg.aba === "mudancas") {
      const [p1, p2] = String(cfg.pos || "1-3").split("-").map(Number);
      return { titulo: `Mudanças de posição — ${TIPOS[cfg.tipo].curto}`,
               sub: [`${nomePT(cfg.tonica)} Maior`, `corda ${CORDAS[cfg.corda || "A"].nome}`, `${ROM[p1]} ↔ ${ROM[p2]} posição`].concat(extra.slice(1)).join(" · ") };
    }
    if (cfg.aba === "completa") {
      return { titulo: `${nomePT(cfg.tonica)} Maior — escala completa`,
               sub: [`com a relativa ${nomePT(relativaMenor(cfg.tonica))} menor`].concat(extra).join(" · ") };
    }
    if (cfg.corda && cfg.aba === "corda") extra.unshift(`só na corda ${CORDAS[cfg.corda].nome} (${CORDAS[cfg.corda].sul})`);
    if (cfg.tipo === "melodica") extra.push("sobe melódica, desce natural");
    return { titulo: nomeSecao(secoes()[0]), sub: extra.join(" · ") };
  }

  // ------------------------------------------------------------------ interface
  const $ = (s) => document.querySelector(s);
  function botoes(el, itens, atual, aoEscolher, desativados) {
    el.innerHTML = "";
    itens.forEach(([v, rot]) => {
      const b = document.createElement("button");
      b.type = "button"; b.textContent = rot; b.className = "chip" + (String(v) === String(atual) ? " ativo" : "");
      if (desativados && desativados(v)) { b.disabled = true; b.title = "Fora da extensão do violino"; }
      b.onclick = () => aoEscolher(v);
      el.appendChild(b);
    });
  }

  const POSICOES = ["1-2", "1-3", "1-4", "1-5", "2-4", "3-5"];
  function desenharControlos() {
    const fl = cfg.modelo === "flesch";
    botoes($("#modelos"), [["hermes", "HERMES (como antes)"], ["flesch", "Flesch — Sistema de Escalas"]], fl ? "flesch" : "hermes", (k) => {
      cfg.modelo = k;
      if (k === "flesch" && cfg.flParte !== "oitavas") cfg.corda = cfg.corda || "G";
      mudou();
    });
    $("#info-modelo").textContent = fl
      ? "Cada tonalidade como no Flesch: escala, arpejos sobre a tónica (com os acidentes a meio), terças quebradas e cromática. Tonalidades maiores, verificadas no Sistema de Escalas (ed. 1942); menores: pendente de verificação."
      : "Escalas, arpejos, modos e mudanças como no HERMES.";
    $("#linha-abas").style.display = fl ? "none" : "";
    $("#linha-flesch").style.display = fl ? "" : "none";
    botoes($("#flpartes"), [["corda", "1–4 · Numa só corda"], ["oitavas", "5–8 · Várias oitavas"]], cfg.flParte === "oitavas" ? "oitavas" : "corda", (k) => {
      cfg.flParte = k; if (k === "corda") cfg.corda = cfg.corda || "G";
      if (k === "oitavas") { const v = oitavasValidas(); cfg.oitavas = v.includes(3) ? 3 : v[v.length - 1]; }      // Flesch: 3 oitavas
      mudou();
    });
    $("#linha-pos").style.display = !fl && cfg.aba === "mudancas" ? "" : "none";
    botoes($("#posicoes"), POSICOES.map((k) => { const [a, b] = k.split("-").map(Number); return [k, `${ROM[a]} ↔ ${ROM[b]}`]; }), cfg.pos || "1-3", (k) => { cfg.pos = k; mudou(); });
    $("#info-mud").textContent = ({
      mud_mesmo: "O mesmo dedo desliza a distância toda — ouça o glissando e acerte a chegada.",
      mud_antigo: "Dedo antigo: desliza até à nota-guia (nota pequena) e só então pousa o dedo novo (mudança clássica).",
      mud_novo: "Dedo novo: o dedo novo sai da posição antiga e desliza até à nota (mudança expressiva).",
    })[cfg.tipo] || "";
    $("#linha-oitavas").style.display = cfg.aba === "mudancas" && !fl || fl && cfg.flParte !== "oitavas" ? "none" : "";
    botoes($("#arcadas"), Object.entries(ARCADAS).map(([k, a]) => [k, a.nome]), cfg.arco || "", (k) => { cfg.arco = k; mudou(); });
    $("#info-arco").textContent = (ARCADAS[cfg.arco || ""] || ARCADAS[""]).txt;
    botoes($("#abas"), Object.entries(ABAS).map(([k, a]) => [k, a.titulo]), cfg.aba, (k) => {
      cfg.aba = k;
      if (ABAS[k].tipos.length && !ABAS[k].tipos.includes(cfg.tipo)) cfg.tipo = ABAS[k].tipos[0];
      cfg.corda = k === "corda" ? (cfg.corda || "G") : k === "mudancas" ? (cfg.corda || "A") : "";
      mudou();
    });
    const tipos = ABAS[cfg.aba].tipos;
    $("#linha-tipo").style.display = tipos.length > 1 && !fl ? "" : "none";
    const rot = (t) => TIPOS[t].curto && cfg.aba !== "corda" ? TIPOS[t].curto : TIPOS[t].nome[0].toUpperCase() + TIPOS[t].nome.slice(1);
    botoes($("#tipos"), tipos.map((t) => [t, rot(t)]), cfg.tipo, (t) => { cfg.tipo = t; mudou(); });
    $("#linha-corda").style.display = fl ? (cfg.flParte !== "oitavas" ? "" : "none") : (cfg.aba === "corda" || cfg.aba === "mudancas" ? "" : "none");
    botoes($("#cordas"), Object.entries(CORDAS).map(([k, c]) => [k, `Corda ${c.nome}`]), cfg.corda, (k) => { cfg.corda = k; mudou(); });
    $("#info-completa").style.display = cfg.aba === "completa" && !fl ? "" : "none";
    botoes($("#tonicas"), TONICAS.map((t) => [t, nomePT(t)]), cfg.tonica, (t) => { cfg.tonica = t; mudou(); });
    const poss = oitavasValidas();
    const fixo = fl ? cfg.flParte !== "oitavas" : cfg.aba === "mudancas";     // 1 oitava fixa: não mexer na escolha do aluno
    if (!fixo && !poss.includes(cfg.oitavas)) cfg.oitavas = poss[poss.length - 1];
    botoes($("#oitavas"), [1, 2, 3, 4].map((k) => [k, `${k} oitava${k > 1 ? "s" : ""}`]), cfg.oitavas,
      (k) => { cfg.oitavas = k; mudou(); }, (k) => !poss.includes(k));
    botoes($("#figuras"), [0.5, 1, 2, 3, 4].map((k) => [k, FIGURAS[k].nome]), cfg.figura, (k) => { cfg.figura = Number(k); mudou(); });
    $("#bpm").value = cfg.bpm; $("#bpm-num").textContent = cfg.bpm;
    ["repetir", "metronomo", "contagem", "bordao"].forEach((k) => { $("#" + k).checked = !!cfg[k]; });
    $("#tela-loop").classList.toggle("ativo", !!cfg.repetir);
    $("#idaVolta").checked = !!cfg.vaivem; $("#tela-ida").classList.toggle("ativo", !!cfg.vaivem); $("#bt-ida").classList.toggle("ativo", !!cfg.vaivem);
  }

  // ------------------------------------------------------------------ partitura (VexFlow) numa folha A4
  let LW = 1000;                         // largura lógica da folha; a altura A4 é LW × 297/210
  const A4 = 297 / 210;
  let eventos = [];        // [{midi, nota, dur(s), fim}]

  function armacaoN(arm) {
    const sus = { G: 1, D: 2, A: 3, E: 4, B: 5, "F#": 6, "C#": 7, Em: 1, Bm: 2, "F#m": 3, "C#m": 4, "G#m": 5, "D#m": 6, "A#m": 7 };
    const bem = { F: 1, Bb: 2, Eb: 3, Ab: 4, Db: 5, Gb: 6, Cb: 7, Dm: 1, Gm: 2, Cm: 3, Fm: 4, Bbm: 5, Ebm: 6, Abm: 7 };
    return sus[arm] || bem[arm] || 0;
  }

  function planearSecao(s) {               // compassos e linhas de uma secção (sem desenhar)
    const { notas } = gerarNotas(s);
    const k = cfg.figura;
    const porTempo = k >= 1 ? k : 1;
    const corpo = notas.slice(0, -1), ultima = notas[notas.length - 1];
    const tempos = [];
    for (let i = 0; i < corpo.length; i += porTempo) tempos.push(corpo.slice(i, i + porTempo));
    const tpc = k === 0.5 ? 2 : 4;
    const compassos = [];
    for (let i = 0; i < tempos.length; i += tpc) compassos.push(tempos.slice(i, i + tpc));
    compassos.push("FIM");
    const arm = armacao(s.tonica, s.tipo);
    const larguraNota = { 0.5: 46, 1: 36, 2: 27, 3: 26, 4: 22 }[k];
    const larg = (c) => (c === "FIM" ? 70 : 24 + c.flat().length * larguraNota);
    const extraLinha = 40 + 22 * armacaoN(arm);
    const util = LW - 40 - extraLinha;
    // 1.º passo: quantas linhas são precisas (enche cada linha); 2.º: reparte por igual nesse nº de linhas
    const total = compassos.reduce((a, c) => a + larg(c), 0);
    let G = 1, sm = 0;
    compassos.forEach((c) => { const w = larg(c); if (sm && sm + w > util) { G++; sm = 0; } sm += w; });
    const alvo = total / G;
    const linhas = [];
    let atual = [], soma = 0;
    compassos.forEach((c) => {
      const w = larg(c);
      if (atual.length && (soma + w > util || (soma + w / 2 > alvo && linhas.length < G - 1))) { linhas.push(atual); atual = []; soma = 0; }
      atual.push(c); soma += w;
    });
    if (atual.length) linhas.push(atual);
    const passo = (m) => Math.round((m - 77) * 7 / 12);
    const alt = linhas.map((l) => {
      const ms = l.flatMap((c) => (c === "FIM" ? [ultima] : c.flat())).map((x) => x.midi);
      return { cima: Math.max(0, passo(Math.max(...ms))) * 5 + 28,
               baixo: Math.max(0, Math.round((64 - Math.min(...ms)) * 7 / 12)) * 5 + 22 };
    });
    return { s, ultima, linhas, alt, arm, larg, extraLinha, util, corpo, arco: aplicarArcada(corpo, pcDe(s.tonica)) };
  }

  function desenharPartitura() {
    const caixa = $("#partitura");
    caixa.innerHTML = "";
    const lista = secoes();
    const completa = lista.length > 1;
    const k = cfg.figura;
    const fig = FIGURAS[k];
    const CAB = 110, TIT = completa ? 34 : 0;
    // escolhe a folha mais «estreita» (notas maiores) em que tudo ainda cabe numa página A4
    let planos, altura;
    for (let w = 560; w <= 2400; w += 40) {
      LW = w;
      planos = lista.map(planearSecao);
      altura = CAB + planos.reduce((a, p) => a + TIT + p.alt.reduce((b, x) => b + x.cima + 40 + x.baixo, 0) + 10, 0) + 30;
      if (altura <= LW * A4) break;
    }
    const H = Math.max(Math.round(LW * A4), altura);

    const renderer = new VF.Renderer(caixa, VF.Renderer.Backends.SVG);
    renderer.resize(LW, H);
    const ctx = renderer.getContext();
    const svg = caixa.querySelector("svg");
    svg.setAttribute("viewBox", `0 0 ${LW} ${H}`);
    svg.setAttribute("preserveAspectRatio", "xMidYMin meet");
    svg.removeAttribute("width"); svg.removeAttribute("height");
    svg.style.width = "100%"; svg.style.height = "100%";
    $("#folha").style.aspectRatio = `${LW} / ${H}`;

    const { titulo, sub } = tituloAtual();
    const texto = (t, x, y, tam, estilo, cor) => {
      const el = document.createElementNS("http://www.w3.org/2000/svg", "text");
      el.setAttribute("x", x); el.setAttribute("y", y); el.setAttribute("text-anchor", "middle");
      el.setAttribute("font-family", "Georgia, 'Times New Roman', serif"); el.setAttribute("font-size", tam);
      if (estilo) el.setAttribute("font-style", estilo);
      el.setAttribute("font-weight", estilo === "bold" ? "700" : "400");
      el.setAttribute("fill", cor || "#111");
      el.textContent = t; svg.appendChild(el);
    };
    texto(titulo, LW / 2, 52, 30, "bold");
    texto(sub, LW / 2, 82, 16, "italic", "#555");

    eventos = [];
    const beat = 60 / cfg.bpm;
    const durNota = beat / (k >= 1 ? k : 0.5);
    let y = CAB;
    planos.forEach((p, pi) => {
      if (completa) { texto(`${pi + 1}. ${nomeSecao(p.s)}`, LW / 2, y + 20, 17, "bold", "#7a3e12"); y += TIT; }
      const anotacao = p.s.corda ? CORDAS[p.s.corda].sul : "";
      let primeira = true, ic = 0, posAnt = 0;
      const vfDe = [], linhaDe = [];
      const golpe0 = p.arco && p.arco.info[0] && NOME_GOLPE[p.arco.info[0].golpe];
      p.linhas.forEach((linha, li) => {
        y += p.alt[li].cima;
        const ws = linha.map(p.larg);
        const somaW = ws.reduce((a, b) => a + b, 0);
        const ultimaLinha = li === p.linhas.length - 1;
        const esticar = ultimaLinha && somaW < p.util * 0.5 ? 1 : Math.min(p.util / somaW, 1.8);
        let x = 20;
        linha.forEach((c, ci) => {
          const w = ws[ci] * esticar + (ci === 0 ? p.extraLinha : 0);
          const st = new VF.Stave(x, y - 40, w);
          if (ci === 0) { st.addClef("treble"); if (p.arm !== "C") st.addKeySignature(p.arm); }
          if (c === "FIM") st.setEndBarType(pi === planos.length - 1 ? VF.Barline.type.END : VF.Barline.type.DOUBLE);
          st.setContext(ctx).draw();
          const vfNotas = [], grupos = [];
          const fazer = (n, dur, fim) => {
            const sn = new VF.StaveNote({ clef: "treble", keys: [n.chave], duration: dur, auto_stem: true });
            const topo = [primeira && anotacao, primeira && golpe0].filter(Boolean).join("  ");
            if (topo) {
              sn.addModifier(new VF.Annotation(topo).setFont("Georgia", 12, "italic")
                .setVerticalJustification(VF.Annotation.VerticalJustify.TOP), 0);
            }
            primeira = false;
            const i = fim ? p.corpo.length : ic++;
            sn._ic = i; vfDe[i] = sn; linhaDe[i] = li;
            const a = !fim && p.arco && p.arco.info[i];
            if (a && a.ini) sn.addModifier(new VF.Articulation(a.arco === "V" ? "a|" : "am").setPosition(VF.Modifier.Position.ABOVE), 0);
            if (fim && p.arco) sn.addModifier(new VF.Articulation(p.arco.golpeFinal === "V" ? "a|" : "am").setPosition(VF.Modifier.Position.ABOVE), 0);
            const lado = sn.getStemDirection() === 1 ? VF.Modifier.Position.BELOW : VF.Modifier.Position.ABOVE;   // junto à cabeça
            const marca = (c) => sn.addModifier(new VF.Articulation(c).setPosition(lado), 0);
            if (a && (a.golpe === "spic" || a.golpe === "stac" || a.golpe === "port")) marca("a.");
            if (a && a.golpe === "port") marca("a-");
            if (a && a.golpe === "mart") marca("a>");
            if (n.dedo) {
              sn.addModifier(new VF.Annotation(String(n.dedo)).setFont("Arial", 11, "bold")
                .setVerticalJustification(VF.Annotation.VerticalJustify.TOP), 0);
              if (n.pos !== posAnt) sn.addModifier(new VF.Annotation(ROM[n.pos]).setFont("Georgia", 11, "italic")
                .setVerticalJustification(VF.Annotation.VerticalJustify.BOTTOM), 0);
              posAnt = n.pos;
            }
            if (n.graca) {
              const gn = new VF.GraceNote({ keys: [n.graca], duration: "16", slash: false });
              sn.addModifier(new VF.GraceNoteGroup([gn], false), 0);
            }
            return sn;
          };
          if (c === "FIM") {
            const sn = fazer(p.ultima, k === 0.5 ? "w" : "h", true);
            vfNotas.push(sn);
            eventos.push({ midi: p.ultima.midi, nota: sn, dur: beat * (k === 0.5 ? 4 : 2), fim: true, tonica: p.s, corda: p.s.corda, gl: p.ultima.gl });
          } else {
            c.forEach((tempo) => {
              const g = tempo.map((n) => fazer(n, fig.dur));
              g.forEach((sn, j) => { vfNotas.push(sn); eventos.push({ midi: tempo[j].midi, nota: sn, dur: durNota, corda: p.s.corda, gl: tempo[j].gl,
                                                                     arco: p.arco ? p.arco.info[sn._ic] : undefined }); });
              grupos.push(g);
            });
          }
          const tuplets = k === 3 ? grupos.filter((g) => g.length === 3).map((g) => new VF.Tuplet(g, { num_notes: 3, notes_occupied: 2 })) : [];
          const beams = k >= 2 ? grupos.filter((g) => g.length > 1).map((g) => new VF.Beam(g)) : [];
          const voz = new VF.Voice({ num_beats: 4, beat_value: 4 }).setMode(VF.Voice.Mode.SOFT);
          voz.addTickables(vfNotas);
          VF.Accidental.applyAccidentals([voz], p.arm);
          new VF.Formatter().joinVoices([voz]).formatToStave([voz], st);
          voz.draw(ctx, st);
          beams.forEach((b) => b.setContext(ctx).draw());
          tuplets.forEach((t) => t.setContext(ctx).draw());
          x += w;
        });
        y += 40 + p.alt[li].baixo;
      });
      // ligaduras de arco (por linha) e linhas de glissando das mudanças
      if (p.arco) p.arco.grupos.forEach((g) => {
        if (g.b <= g.a || !g.lig) return;
        let a = g.a;
        for (let i = g.a + 1; i <= g.b + 1; i++) {
          if (i > g.b || linhaDe[i] !== linhaDe[a]) {
            if (i - 1 > a && vfDe[a] && vfDe[i - 1]) {
              try { new VF.Curve(vfDe[a], vfDe[i - 1], { cps: [{ x: 0, y: 14 }, { x: 0, y: 14 }] }).setContext(ctx).draw(); } catch (e) {}
            }
            a = i;
          }
        }
      });
      p.corpo.concat([p.ultima]).forEach((n, i) => {
        const A = vfDe[i], B = vfDe[i + 1];
        if (!n.linha || !A || !B || linhaDe[i] !== linhaDe[i + 1]) return;
        try {
          const ya = A.getYs()[0], yb = B.getYs()[0];
          ctx.save(); ctx.setLineWidth(1.3); ctx.beginPath();
          ctx.moveTo(A.getAbsoluteX() + 14, ya); ctx.lineTo(B.getAbsoluteX() - (B.modifiers.some((m) => m instanceof VF.GraceNoteGroup) ? 22 : 4), yb);
          ctx.stroke(); ctx.restore();
        } catch (e) {}
      });
      y += 10;
    });
    eventos.forEach((ev, i) => {
      ev.el = elementoDe(ev.nota);
      if (ev.el) { ev.el.style.cursor = "pointer"; ev.el.addEventListener("click", () => clicarNota(i)); }
    });
    // trechos guardados (11/12, Bruno: ao voltar à página fica tudo como estava) — só se for a mesma escala
    const g = cfg.trechosGuardados;
    trechos = g && g.sig === assinatura() ? g.lista.filter((t) => t.a < eventos.length && t.b < eventos.length) : [];
    primeiraSel = null; pintarTrechos();
    if (dedOpcao) desenharDedilhado();
  }
  function assinatura() {
    const base = [cfg.aba, cfg.tipo, cfg.tonica, cfg.oitavas, cfg.corda, cfg.figura];
    if (cfg.modelo === "flesch") base.push("flesch", cfg.flParte);
    if (cfg.aba === "mudancas") base.push(cfg.pos);
    return base.join("|");
  }
  function guardarTrechos() { cfg.trechosGuardados = trechos.length ? { sig: assinatura(), lista: trechos.slice() } : null; guardar(); }

  function elementoDe(nota) {
    try { const e = nota.getSVGElement && nota.getSVGElement(); if (e) return e; } catch (e) {}
    try { return document.getElementById("vf-" + nota.getAttribute("id")); } catch (e) { return null; }
  }

  // ------------------------------------------------------------------ som
  const URL_AMOSTRAS = "https://nbrosowsky.github.io/tonejs-instruments/samples/violin/";
  const AMOSTRAS = ["G3", "A3", "C4", "E4", "G4", "A4", "C5", "E5", "G5", "A5", "C6", "E6", "G6", "A6", "C7"];
  let violino = null, clique = null, bordao = null, pronto = false, aTocar = false;

  function prepararSom() {
    const reverb = new Tone.Reverb({ decay: 2.4, preDelay: 0.02, wet: 0.22 }).toDestination();
    const eq = new Tone.EQ3({ low: -2, mid: 0, high: -3 }).connect(reverb);
    violino = new Tone.Sampler({
      urls: Object.fromEntries(AMOSTRAS.map((n) => [n, n + ".mp3"])),
      baseUrl: URL_AMOSTRAS, attack: 0.015, release: 0.35,
      onload: () => { pronto = true; estado("Som de violino real carregado — pronto a tocar."); botoesTocar(); },
      onerror: () => estado("Não consegui carregar as gravações do violino (sem internet?)."),
    }).connect(eq);
    criarAuxiliares();
  }

  // Metrónomo e bordão: recriados ao parar, para cancelar os cliques já agendados no futuro.
  function criarAuxiliares() {
    if (clique) clique.dispose();
    if (bordao) bordao.dispose();
    clique = new Tone.Synth({ oscillator: { type: "triangle" }, envelope: { attack: 0.001, decay: 0.05, sustain: 0, release: 0.01 }, volume: -12 }).toDestination();
    bordao = new Tone.Synth({ oscillator: { type: "sine" }, envelope: { attack: 0.6, decay: 0, sustain: 1, release: 0.8 }, volume: -22 }).toDestination();
  }

  function estado(t) { $("#estado").textContent = t; }
  function botoesTocar() {
    const txt = !aTocar ? "▶ Tocar" : pausado ? "▶ Continuar" : "⏸ Pausar";
    ["#tocar", "#tela-tocar"].forEach((s) => { const b = $(s); b.textContent = txt; b.disabled = !pronto; b.classList.toggle("parar", aTocar && !pausado); });
    $$(".bt-parar, .bt-inicio").forEach((b) => { b.disabled = !aTocar; });
  }

  let marcada = null;
  function marcar(ev) {
    if (marcada) marcada.classList.remove("atual");
    marcada = ev && ev.el;
    if (marcada) marcada.classList.add("atual");
  }

  /* Reprodução (10/12, Bruno: «se eu parar, ele não para»).
   * Antes cada passagem agendava as notas directamente no relógio de áudio e o Parar não as conseguia cancelar.
   * Agora CADA nota é um evento do Tone.Transport: Parar cancela tudo na hora, Pausar congela no sítio e
   * Continuar segue de onde ficou; «⏮ Do início» recomeça. Com trechos seleccionados, só esses tocam, em loop. */
  let pausado = false;
  function sequencia() {
    if (!trechos.length) return eventos;
    const out = [];
    trechos.forEach((t) => { for (let i = Math.min(t.a, t.b); i <= Math.max(t.a, t.b); i++) out.push(eventos[i]); });
    return cfg.vaivem ? out.concat(out.slice().reverse()) : out;
  }
  // Uma nota do violino. Com «gl» (mudança de posição) a própria gravação desliza: a velocidade de leitura da amostra
  // sobe/desce até à nota de chegada (fim) ou parte da posição antiga até à nota (ini) — o glissando ouve-se.
  function tocarNota(midi, dur, tm, vel, gl, durPlena) {
    const f = Tone.Frequency(midi, "midi").toFrequency();
    if (!gl) { violino.triggerAttackRelease(f, dur, tm, vel); return; }
    violino.triggerAttack(f, tm, vel);
    const lista = violino._activeSources && violino._activeSources.get(midi);
    const src = lista && lista[lista.length - 1];
    if (src && src.playbackRate) {
      const r = src.playbackRate.getValueAtTime(tm), desliza = Math.min(0.3, durPlena * 0.4);
      if (gl.fim !== undefined) {
        src.playbackRate.setValueAtTime(r, tm + durPlena - desliza);
        src.playbackRate.exponentialRampToValueAtTime(r * Math.pow(2, (gl.fim - midi) / 12), tm + durPlena * 0.98);
      }
      if (gl.ini !== undefined) {
        src.playbackRate.setValueAtTime(r * Math.pow(2, (gl.ini - midi) / 12), tm);
        src.playbackRate.exponentialRampToValueAtTime(r, tm + desliza);
      }
      window.__glissandos = (window.__glissandos || 0) + 1;
    }
    violino.triggerRelease(f, tm + Math.max(dur, gl.fim !== undefined ? durPlena * 0.98 : dur));
  }

  async function tocar() {
    if (!pronto) return;
    await Tone.start();
    parar();
    const T = Tone.Transport;
    const beat = 60 / cfg.bpm;
    const comTrechos = trechos.length > 0;
    const repetir = cfg.repetir || comTrechos;            // trechos ficam SEMPRE em loop até Parar
    let t = 0.15;
    if (cfg.contagem) {
      for (let i = 0; i < 4; i++) T.schedule((tm) => clique.triggerAttackRelease(i === 0 ? "C7" : "G6", 0.03, tm), t + i * beat);
      t += 4 * beat;
    }
    const inicio = t;
    const seq = sequencia();
    let off = 0;
    const plano = seq.map((ev, i) => {
      // nota final de secção dentro de um trecho: só o valor normal (o loop não fica à espera)
      const dur = comTrechos && ev.fim ? beat : ev.dur;
      const x = { ev, off, dur, bordao: cfg.bordao && (i === 0 || seq[i - 1].fim) };
      off += dur;
      return x;
    });
    const duracao = off;
    const agendar = (quando, fn) => (repetir ? T.scheduleRepeat(fn, duracao, quando) : T.schedule(fn, quando));
    plano.forEach((x) => {
      agendar(inicio + x.off, (tm) => {
        const a = x.ev.arco;
        tocarNota(x.ev.midi, x.dur * (a ? a.gate : x.ev.fim ? 1 : 1.04), tm, a ? a.vel : x.ev.fim ? 0.75 : 0.8, x.ev.gl, x.dur);
        Tone.Draw.schedule(() => marcar(x.ev), tm);
        if (x.bordao) bordao.triggerAttack(Tone.Frequency(x.ev.midi, "midi").toFrequency(), tm);
      });
    });
    if (cfg.metronomo) for (let b = 0, i = 0; b < duracao - 1e-6; b += beat, i++) {
      const forte = i % 4 === 0;
      agendar(inicio + b, (tm) => clique.triggerAttackRelease(forte ? "C7" : "G6", 0.03, tm));
    }
    if (!repetir) T.schedule((tm) => Tone.Draw.schedule(() => parar(), tm), inicio + duracao);
    T.start();
    aTocar = true; pausado = false;
    botoesTocar();
    estado(comTrechos ? `A tocar SÓ a selecção (${seq.length} notas${cfg.vaivem ? ", ida e volta" : ""}), em loop — Parar para sair.`
                      : repetir ? "A tocar em repetição até carregar em Parar — toque junto." : "A tocar — toque junto.");
  }

  function pausar() {                                     // congela no sítio (Continuar segue daqui)
    if (!aTocar || pausado) return;
    Tone.Transport.pause();
    if (violino) violino.releaseAll();
    if (bordao) bordao.triggerRelease();
    pausado = true;
    botoesTocar();
    estado("Em pausa — «▶ Continuar» segue daqui; «⏮ Do início» recomeça.");
  }
  function continuar() {
    if (!pausado) return;
    Tone.Transport.start();
    pausado = false;
    botoesTocar();
    estado("A tocar — toque junto.");
  }

  function parar() {
    const T = Tone.Transport;
    T.stop(); T.cancel(0); T.loop = false;
    if (violino) violino.releaseAll();
    if (bordao) bordao.triggerRelease();
    if (clique || bordao) criarAuxiliares();
    marcar(null);
    if (aTocar) estado("Parado.");
    aTocar = false; pausado = false;
    botoesTocar();
  }

  // ------------------------------------------------------------------ trechos (10/12, Bruno)
  // «✂ Seleccionar trecho»: toque na 1.ª nota e na última — o trecho fica marcado. Pode juntar vários: tocam na
  // ordem em que os seleccionou, sempre em loop, até Parar. «🧹 Limpar trechos» volta à escala inteira.
  // 11/12 (Bruno): «☝ Nota a nota» — cada toque junta UMA nota, pela ordem em que é tocada (saltos, cordas
  // diferentes). Uma nota solta é um trecho com a = b. «⇄ Ida e volta»: a selecção e depois ao contrário.
  let trechos = [], selecionando = false, primeiraSel = null, modoSel = "trecho";
  function clicarNota(i) {
    if (!selecionando) return;
    if (modoSel === "nota") {
      trechos.push({ a: i, b: i });
      guardarTrechos();
      pintarTrechos();
      if (dedOpcao) desenharDedilhado();
      estado(`${trechos.length} escolha(s). Continue a tocar nas notas, pela ordem que quer estudar, ou carregue em «▶ Tocar».`);
      return;
    }
    if (primeiraSel === null) {
      primeiraSel = i;
      pintarTrechos();
      estado("Agora toque na ÚLTIMA nota do trecho.");
      return;
    }
    trechos.push({ a: primeiraSel, b: i });
    guardarTrechos();
    primeiraSel = null;
    const estava = aTocar && !pausado;
    pintarTrechos();
    estado(`Trecho ${trechos.length} marcado. Toque noutra nota para juntar outro trecho, ou em «▶ Tocar».`);
    if (dedOpcao) desenharDedilhado();
    if (estava) tocar();
  }
  function pintarTrechos() {
    eventos.forEach((ev) => ev.el && ev.el.classList.remove("trecho", "trecho-ini"));
    trechos.forEach((t) => { for (let i = Math.min(t.a, t.b); i <= Math.max(t.a, t.b); i++) eventos[i].el && eventos[i].el.classList.add("trecho"); });
    if (primeiraSel !== null && eventos[primeiraSel].el) eventos[primeiraSel].el.classList.add("trecho-ini");
    const n = $("#trechos-n"); if (n) n.textContent = trechos.length ? `${trechos.length} trecho(s) seleccionado(s)` : "";
    $$(".bt-sel").forEach((b) => b.classList.toggle("ativo", selecionando && (b.dataset.modo || "trecho") === modoSel));
    // número de ordem por cima do início de cada escolha (ajuda a ver os saltos)
    $$("#partitura .ordem-sel").forEach((e) => e.parentNode.removeChild(e));
    trechos.forEach((t, k) => {
      const el = eventos[t.a] && eventos[t.a].el; if (!el || !el.getBBox) return;
      try {
        const bb = el.getBBox(), tx = document.createElementNS("http://www.w3.org/2000/svg", "text");
        tx.setAttribute("x", bb.x + bb.width / 2); tx.setAttribute("y", bb.y - 4); tx.setAttribute("class", "ordem-sel");
        tx.setAttribute("text-anchor", "middle"); tx.textContent = k + 1; el.parentNode.appendChild(tx);
      } catch (e) {}
    });
  }
  function alternarSelecao(modo) {
    modo = modo === "nota" ? "nota" : "trecho";
    selecionando = !(selecionando && modoSel === modo); modoSel = modo; primeiraSel = null;
    if (selecionando && aTocar && !pausado) pausar();
    pintarTrechos();
    estado(!selecionando ? "Selecção terminada."
      : modo === "nota" ? "Nota a nota: toque em cada nota, pela ordem que quer estudar (pode saltar e mudar de corda)."
      : "Seleccionar trecho: toque na PRIMEIRA nota do trecho.");
  }
  function limparTrechos() {
    const estava = aTocar && !pausado;
    trechos = []; primeiraSel = null; selecionando = false;
    guardarTrechos();
    pintarTrechos();
    if (dedOpcao) desenharDedilhado();
    estado("Trechos limpos — volta a tocar a escala inteira.");
    if (estava) tocar(); else parar();
  }
  // 11/12 (Bruno): «limpar última» — tira só a última escolha (ou a 1.ª nota de um trecho ainda por fechar)
  function limparUltima() {
    if (primeiraSel !== null) { primeiraSel = null; pintarTrechos(); estado("1.ª nota do trecho tirada."); return; }
    if (!trechos.length) { estado("Não há escolhas para tirar."); return; }
    const estava = aTocar && !pausado;
    trechos.pop(); guardarTrechos(); pintarTrechos();
    if (dedOpcao) desenharDedilhado();
    estado(trechos.length ? `Última escolha tirada — ficam ${trechos.length}.` : "Sem escolhas — volta a tocar a escala inteira.");
    if (estava) tocar();
  }

  // ------------------------------------------------------------------ dedilhado (10/12, Bruno: 2 opções)
  // O motor analisa o trecho (ou a escala inteira) e escolhe corda/posição/dedo por programação dinâmica:
  //   Opção A — posições baixas, cordas soltas permitidas, poucas mudanças de posição (dedilhado «escolar»).
  //   Opção B — sem cordas soltas, fica mais tempo na mesma corda, sobe de posição (estilo Flesch/Galamian).
  const CORDAS_V = [{ n: "G", m: 55 }, { n: "D", m: 62 }, { n: "A", m: 69 }, { n: "E", m: 76 }];
  const BASE_POS = [0, 1, 3, 5, 7, 8, 10, 12, 13, 15];     // meio-tom do 1.º dedo em cada posição (1.ª a 9.ª)
  const ROMANO = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"];
  let dedOpcao = [1, 2].includes(cfg.ded) ? cfg.ded : 0;
  function candidatos(ev) {
    const out = [];
    CORDAS_V.forEach((c, si) => {
      if (ev.corda && ev.corda !== c.n) return;
      const off = ev.midi - c.m;
      if (off < 0 || off > 21) return;
      if (off === 0) out.push({ s: si, f: 0, p: 0 });
      for (let p = 1; p < BASE_POS.length; p++) {
        for (let f = 1; f <= 4; f++) {
          // 1.ª posição na corda Sol: Lá/Lá♭ = 1 · Si/Si♭ = 2 · Dó/Dó♯ = 3 · Ré = 4 (meio-tons 1–2, 3–4, 5–6, 7–8)
          const lo = BASE_POS[p] + 2 * (f - 1);
          if (off >= lo && off <= lo + 1) out.push({ s: si, f, p });
        }
      }
    });
    return out.length ? out : [{ s: 0, f: 0, p: 0, impossivel: true }];
  }
  function custo(c, op) {
    if (op === 1) return c.f === 0 ? 0.4 : c.p * 0.9;
    return c.f === 0 ? 6 : c.p * 0.15;
  }
  function transicao(a, b, mesmaNota, op) {
    let k = 0;
    if (a.f && b.f && a.p !== b.p) k += 3 + Math.abs(a.p - b.p) * (op === 1 ? 1 : 0.5);   // mudança de posição
    k += Math.abs(a.s - b.s) * (op === 1 ? 0.6 : 2.5);                                    // cruzar cordas
    if (!mesmaNota && a.f && a.f === b.f && a.s === b.s) k += 2.5;                         // mesmo dedo seguido
    return k;
  }
  function dedilhar(seq, op) {
    if (!seq.length) return [];
    const C = seq.map(candidatos);
    let melhor = C[0].map((c) => ({ v: custo(c, op), de: -1 }));
    const hist = [melhor];
    for (let i = 1; i < seq.length; i++) {
      const mesma = seq[i].midi === seq[i - 1].midi;
      melhor = C[i].map((c) => {
        let v = Infinity, de = 0;
        C[i - 1].forEach((a, j) => { const x = hist[i - 1][j].v + transicao(a, c, mesma, op); if (x < v) { v = x; de = j; } });
        return { v: v + custo(c, op), de };
      });
      hist.push(melhor);
    }
    let j = hist[hist.length - 1].reduce((b, x, k, arr) => (x.v < arr[b].v ? k : b), 0);
    const res = [];
    for (let i = seq.length - 1; i >= 0; i--) { res[i] = C[i][j]; j = hist[i][j].de; }
    return res;
  }
  function desenharDedilhado() {
    const svg = $("#partitura svg");
    if (!svg) return;
    const velho = svg.querySelector("#dedilhado"); if (velho) velho.remove();
    $$(".bt-ded").forEach((b) => b.classList.toggle("ativo", Number(b.dataset.op) === dedOpcao));
    if (!dedOpcao) return;
    const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
    g.id = "dedilhado";
    const grupos = trechos.length
      ? trechos.map((t) => eventos.slice(Math.min(t.a, t.b), Math.max(t.a, t.b) + 1))
      : [eventos];
    grupos.forEach((seq) => {
      const res = dedilhar(seq, dedOpcao);
      let posAnt = -1, cordaAnt = -1;
      seq.forEach((ev, i) => {
        const c = res[i];
        if (!ev.el || !c) return;
        let bb; try { bb = ev.el.getBBox(); } catch (e) { return; }
        const t = document.createElementNS("http://www.w3.org/2000/svg", "text");
        t.setAttribute("x", bb.x + bb.width / 2); t.setAttribute("y", bb.y - 4);
        t.setAttribute("text-anchor", "middle"); t.setAttribute("font-size", "13");
        t.setAttribute("font-family", "Georgia, serif"); t.setAttribute("font-weight", "700");
        t.setAttribute("fill", dedOpcao === 1 ? "#1b5e20" : "#0d47a1");
        let txt = c.impossivel ? "?" : String(c.f);
        if (c.f && c.p !== posAnt) txt += " " + ROMANO[c.p];                     // posição quando muda
        if (c.s !== cordaAnt && (dedOpcao === 2 || c.f === 0)) txt += " " + ["Sol", "Ré", "Lá", "Mi"][c.s];
        t.textContent = txt;
        g.appendChild(t);
        if (c.f) posAnt = c.p;
        cordaAnt = c.s;
      });
    });
    svg.appendChild(g);
    estado(dedOpcao === 1 ? "Dedilhado — Opção A: posições baixas, cordas soltas, poucas mudanças (número = dedo, romano = posição)."
                          : "Dedilhado — Opção B: sem cordas soltas, mais na mesma corda, sobe de posição (estilo Flesch/Galamian).");
  }
  function escolherDedilhado(op) { dedOpcao = dedOpcao === op ? 0 : op; cfg.ded = dedOpcao; guardar(); desenharDedilhado(); if (!dedOpcao) estado("Dedilhado escondido."); }

  // ------------------------------------------------------------------ pedal / diapasão (11/12, Bruno)
  // Som contínuo, independente da escala: Lá 440 (diapasão), as 7 notas naturais ou a tónica da escala.
  // A escolha fica guardada; ao voltar à página o pedal religa-se no primeiro toque (o navegador não deixa
  // começar som sem um gesto do utilizador).
  const PEDAIS = [["diap", "🎼 Lá 440 (diapasão)"]].concat(LETRAS.map((l) => [l, NOME_PT[l]])).concat([["tonica", "Tónica da escala"]]);
  let pedalSom = null, pedalLigado = false;
  function midiPedal() {
    if (cfg.pedal === "diap") return 69;
    const oit = Number(cfg.pedalOit) === 4 ? 4 : 3;
    const pc = cfg.pedal === "tonica" ? pcDe(cfg.tonica) : NAT[LETRAS.indexOf(cfg.pedal)];
    return 12 * (oit + 1) + pc;
  }
  function nomePedal() {
    if (cfg.pedal === "diap") return "Lá 440 Hz (diapasão)";
    const n = cfg.pedal === "tonica" ? nomePT(cfg.tonica) : NOME_PT[cfg.pedal];
    return n + (Number(cfg.pedalOit) === 4 ? " médio" : " grave") + (cfg.pedal === "tonica" ? " (tónica)" : "");
  }
  function criarPedal() {
    if (pedalSom) pedalSom.dispose();
    const vol = new Tone.Volume(Number(cfg.pedalVol)).toDestination();
    if (cfg.pedal === "diap") {
      pedalSom = new Tone.Synth({ oscillator: { type: "sine" }, envelope: { attack: 0.08, decay: 0, sustain: 1, release: 0.3 } });
      pedalSom.connect(vol);
    } else {
      const filtro = new Tone.Filter(1100, "lowpass").connect(vol);
      pedalSom = new Tone.Synth({ oscillator: { type: "fatsawtooth", count: 3, spread: 12 },
                                  envelope: { attack: 0.4, decay: 0, sustain: 1, release: 0.6 }, volume: -8 });
      pedalSom.connect(filtro);
    }
    pedalSom._vol = vol;
  }
  async function ligarPedal() {
    if (!cfg.pedal || !window.Tone) return;
    try { await Tone.start(); } catch (e) {}
    criarPedal();
    pedalSom.triggerAttack(Tone.Frequency(midiPedal(), "midi").toFrequency());
    pedalLigado = true; desenharPedal();
  }
  function desligarPedal() {
    if (pedalSom) { try { pedalSom.triggerRelease(); } catch (e) {} const s = pedalSom; setTimeout(() => s.dispose(), 900); pedalSom = null; }
    pedalLigado = false; desenharPedal();
  }
  function escolherPedal(k) {
    if (cfg.pedal === k && pedalLigado) { cfg.pedal = ""; guardar(); desligarPedal(); return; }
    cfg.pedal = k; guardar(); desligarPedal(); ligarPedal();
  }
  function desenharPedal() {
    const el = $("#pedais"); if (!el) return;
    botoes(el, PEDAIS.map(([k, t]) => [k, k === "tonica" ? `Tónica (${nomePT(cfg.tonica)})` : t]), pedalLigado ? cfg.pedal : "", escolherPedal);
    botoes($("#pedal-oit"), [[3, "Grave"], [4, "Médio"]], Number(cfg.pedalOit), (k) => {
      cfg.pedalOit = Number(k); guardar(); if (pedalLigado && cfg.pedal !== "diap") { desligarPedal(); ligarPedal(); } else desenharPedal();
    });
    $("#pedal-vol").value = cfg.pedalVol;
    $("#pedal-estado").textContent = pedalLigado ? `🔊 Pedal: ${nomePedal()} — toque de novo para desligar.`
      : cfg.pedal ? `Pedal guardado (${nomePedal()}): toque em qualquer sítio da página para o religar.`
      : "Som contínuo para afinar contra ele, a tocar ou não a escala. Toque de novo para desligar.";
    $("#bloco-pedal").classList.toggle("pedal-on", pedalLigado);
  }

  function mudou() {
    guardar();
    if (pedalLigado && cfg.pedal === "tonica") { desligarPedal(); ligarPedal(); }
    const estava = aTocar;
    parar();
    desenharControlos();
    desenharPartitura();
    desenharPedal();
    if (estava) tocar();
  }

  // ------------------------------------------------------------------ ecrã inteiro
  async function telaInteira() {
    const palco = $("#palco");
    try { if (!document.fullscreenElement) await palco.requestFullscreen(); } catch (e) {}
    palco.classList.add("cheio");
  }
  async function sairTela() {
    try { if (document.fullscreenElement) await document.exitFullscreen(); } catch (e) {}
    $("#palco").classList.remove("cheio");
  }

  // ------------------------------------------------------------------ arranque
  function ligar() {
    const alternar = () => (!aTocar ? tocar() : pausado ? continuar() : pausar());
    $("#tocar").onclick = alternar;
    $("#tela-tocar").onclick = alternar;
    $$(".bt-parar").forEach((b) => { b.onclick = parar; });
    $$(".bt-inicio").forEach((b) => { b.onclick = () => tocar(); });
    $$(".bt-sel").forEach((b) => { b.onclick = () => alternarSelecao(b.dataset.modo); });
    const ida = () => { cfg.vaivem = !cfg.vaivem; guardar(); $("#idaVolta").checked = cfg.vaivem; $("#tela-ida").classList.toggle("ativo", cfg.vaivem); $("#bt-ida").classList.toggle("ativo", cfg.vaivem);
      if (aTocar && !pausado) tocar(); estado(cfg.vaivem ? "Ida e volta: a selecção e depois de trás para a frente." : "Só de ida."); };
    $("#idaVolta").onchange = ida; $("#tela-ida").onclick = ida; $("#bt-ida").onclick = ida;
    $$(".bt-limpar").forEach((b) => { b.onclick = limparTrechos; });
    $$(".bt-ultima").forEach((b) => { b.onclick = limparUltima; });
    $$(".bt-ded").forEach((b) => { b.onclick = () => escolherDedilhado(Number(b.dataset.op)); });
    $("#tela-loop").onclick = () => { cfg.repetir = !cfg.repetir; mudou(); };
    $("#tela-sair").onclick = sairTela;
    $("#tela-abrir").onclick = telaInteira;
    $("#tela-abrir2").onclick = telaInteira;
    document.addEventListener("fullscreenchange", () => { if (!document.fullscreenElement) $("#palco").classList.remove("cheio"); });
    const bpm = $("#bpm");
    bpm.oninput = () => { $("#bpm-num").textContent = bpm.value; };
    bpm.onchange = () => { cfg.bpm = Number(bpm.value); mudou(); };
    $("#menos").onclick = () => { cfg.bpm = Math.max(30, cfg.bpm - 2); mudou(); };
    $("#mais").onclick = () => { cfg.bpm = Math.min(200, cfg.bpm + 2); mudou(); };
    ["repetir", "metronomo", "contagem", "bordao"].forEach((k) => { $("#" + k).onchange = (e) => { cfg[k] = e.target.checked; mudou(); }; });
    $("#imprimir").onclick = () => window.print();
    document.addEventListener("keydown", (e) => {
      if (e.code === "Space" && !/INPUT/.test(document.activeElement.tagName)) { e.preventDefault(); document.activeElement.blur(); alternar(); }
      if (e.code === "Escape" && aTocar) parar();
      if (e.code === "Escape" && $("#palco").classList.contains("cheio")) sairTela();
    });
    $("#pedal-vol").oninput = (e) => { cfg.pedalVol = Number(e.target.value); if (pedalSom) pedalSom._vol.volume.rampTo(cfg.pedalVol, 0.1); };
    $("#pedal-vol").onchange = guardar;
    // ao voltar: o pedal guardado religa-se no primeiro toque; a posição da página é reposta
    if (cfg.pedal) document.addEventListener("pointerdown", function religar(e) {
      document.removeEventListener("pointerdown", religar, true);
      if (!pedalLigado && cfg.pedal && !(e.target.closest && e.target.closest("#pedais"))) ligarPedal();
    }, true);
    const pos = () => { try { sessionStorage.setItem("hermes_escalas_scroll", String(window.scrollY)); } catch (e) {} };
    window.addEventListener("pagehide", pos);
    document.addEventListener("visibilitychange", () => { if (document.hidden) pos(); });
    estado("A carregar as gravações de violino…");
    botoesTocar();
    prepararSom();
    desenharControlos();
    desenharPartitura();
    desenharPedal();
    try { const y = Number(sessionStorage.getItem("hermes_escalas_scroll")); if (y > 0) requestAnimationFrame(() => window.scrollTo(0, y)); } catch (e) {}
  }

  window.HermesEscalas = { gerarNotas, armacao, oitavasPossiveis, relativaMenor, secoes, cfg,
    tocar, pausar, continuar, parar, clicarNota, escolherPedal, desligarPedal, midiPedal, pedalLigado: () => pedalLigado, alternarSelecao, limparTrechos, escolherDedilhado, dedilhar,
    estadoTeste: () => ({ aTocar, pausado, trechos: trechos.slice(), seq: sequencia().length, eventos: eventos.length,
                          agendados: Tone.Transport._timeline ? Tone.Transport._timeline.length : null,
                          transport: Tone.Transport.state, dedilhado: $$("#dedilhado text").map((t) => t.textContent) }) };
  document.addEventListener("DOMContentLoaded", ligar);
})();
