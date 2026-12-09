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
  };
  const MAIOR = [0, 2, 4, 5, 7, 9, 11];
  const CORDAS = { G: { nome: "Sol", midi: 55, sul: "Sul G" }, D: { nome: "Ré", midi: 62, sul: "Sul D" },
                   A: { nome: "Lá", midi: 69, sul: "Sul A" }, E: { nome: "Mi", midi: 76, sul: "Sul E" } };
  const MIDI_MIN = 55, MIDI_MAX = 105;           // Sol3 (corda solta) a Lá7 — extensão útil do violino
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

  function gerarNotas(s) {                    // s = {tipo, tonica, oitavas, corda}
    const T = TIPOS[s.tipo];
    const tl = LETRAS.indexOf(s.tonica[0]);
    const inicio = inicioDe(s.tonica, s.corda);
    const n = s.oitavas;
    const sobe = [], desce = [];
    if (T.cromatica) {
      for (let k = 0; k <= 12 * n; k++) {
        const m = inicio + k, pc = m % 12;
        if (k % 12 === 0) { sobe.push(soletrar(tl, m)); continue; }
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
    maior: { titulo: "Maior", tipos: ["maior"] },
    menor: { titulo: "Menor", tipos: ["natural", "harmonica", "melodica"] },
    arpejos: { titulo: "Arpejos", tipos: ["arp_maior", "arp_menor"] },
    modos: { titulo: "Modos", tipos: ["jonio", "dorico", "frigio", "lidio", "mixolidio", "eolio", "locrio"] },
    cromatica: { titulo: "Cromática", tipos: ["cromatica"] },
    corda: { titulo: "Numa só corda", tipos: ["maior", "natural", "harmonica", "melodica", "arp_maior", "arp_menor", "dorico", "frigio", "lidio", "mixolidio", "locrio", "cromatica"] },
    completa: { titulo: "Escala completa", tipos: [] },
  };
  const cfg = { aba: "maior", tipo: "maior", tonica: "G", oitavas: 3, corda: "", figura: 2, bpm: 60,
                repetir: true, metronomo: false, contagem: true, bordao: false };
  try { Object.assign(cfg, JSON.parse(localStorage.getItem("hermes_escalas_cfg") || "{}")); } catch (e) {}
  // abrir directamente uma escala pedida pelo Plano de estudo: ?aba=…&tipo=…&tonica=…&oitavas=…
  try {
    const q = new URLSearchParams(location.search);
    ["aba", "tipo", "tonica"].forEach((k) => { if (q.get(k)) cfg[k] = q.get(k); });
    if (q.get("oitavas")) cfg.oitavas = Math.max(1, Math.min(4, parseInt(q.get("oitavas"), 10) || cfg.oitavas));
  } catch (e) {}
  if (!ABAS[cfg.aba]) cfg.aba = "maior";
  const guardar = () => { try { localStorage.setItem("hermes_escalas_cfg", JSON.stringify(cfg)); } catch (e) {} };

  // o que está a ser estudado: uma secção, ou a sequência da «Escala completa»
  function secoes() {
    if (cfg.aba !== "completa") {
      return [{ tipo: cfg.tipo, tonica: cfg.tonica, oitavas: cfg.oitavas, corda: cfg.corda }];
    }
    const rel = relativaMenor(cfg.tonica);
    const o = cfg.oitavas;
    return [["maior", cfg.tonica], ["arp_maior", cfg.tonica], ["natural", rel], ["arp_menor", rel],
            ["harmonica", rel], ["arp_menor", rel], ["melodica", rel], ["arp_menor", rel]]
      .map(([tipo, tonica]) => ({ tipo, tonica, oitavas: o, corda: "" }));
  }
  function oitavasValidas() {
    if (cfg.aba === "completa") {
      const a = oitavasPossiveis(cfg.tonica, ""), b = oitavasPossiveis(relativaMenor(cfg.tonica), "");
      return a.filter((k) => b.includes(k));
    }
    return oitavasPossiveis(cfg.tonica, cfg.corda);
  }

  function nomeSecao(s) {
    const T = TIPOS[s.tipo];
    if (T.cromatica) return `Escala cromática — ${nomePT(s.tonica)}`;
    if (T.modo !== undefined) return `${nomePT(s.tonica)} — modo ${T.nome}`;
    if (T.arp) return `Arpejo de ${nomePT(s.tonica)} ${T.arm === "menor" ? "menor" : "Maior"}`;
    return `${nomePT(s.tonica)} ${T.nome}`;
  }
  function tituloAtual() {
    const extra = [`${cfg.oitavas} oitava${cfg.oitavas > 1 ? "s" : ""}`, FIGURAS[cfg.figura].nome.toLowerCase(), `♩ = ${cfg.bpm}`];
    if (cfg.aba === "completa") {
      return { titulo: `${nomePT(cfg.tonica)} Maior — escala completa`,
               sub: [`com a relativa ${nomePT(relativaMenor(cfg.tonica))} menor`].concat(extra).join(" · ") };
    }
    if (cfg.corda) extra.unshift(`só na corda ${CORDAS[cfg.corda].nome} (${CORDAS[cfg.corda].sul})`);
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

  function desenharControlos() {
    botoes($("#abas"), Object.entries(ABAS).map(([k, a]) => [k, a.titulo]), cfg.aba, (k) => {
      cfg.aba = k;
      if (ABAS[k].tipos.length && !ABAS[k].tipos.includes(cfg.tipo)) cfg.tipo = ABAS[k].tipos[0];
      cfg.corda = k === "corda" ? (cfg.corda || "G") : "";
      mudou();
    });
    const tipos = ABAS[cfg.aba].tipos;
    $("#linha-tipo").style.display = tipos.length > 1 ? "" : "none";
    const rot = (t) => TIPOS[t].curto && cfg.aba !== "corda" ? TIPOS[t].curto : TIPOS[t].nome[0].toUpperCase() + TIPOS[t].nome.slice(1);
    botoes($("#tipos"), tipos.map((t) => [t, rot(t)]), cfg.tipo, (t) => { cfg.tipo = t; mudou(); });
    $("#linha-corda").style.display = cfg.aba === "corda" ? "" : "none";
    botoes($("#cordas"), Object.entries(CORDAS).map(([k, c]) => [k, `Corda ${c.nome}`]), cfg.corda, (k) => { cfg.corda = k; mudou(); });
    $("#info-completa").style.display = cfg.aba === "completa" ? "" : "none";
    botoes($("#tonicas"), TONICAS.map((t) => [t, nomePT(t)]), cfg.tonica, (t) => { cfg.tonica = t; mudou(); });
    const poss = oitavasValidas();
    if (!poss.includes(cfg.oitavas)) cfg.oitavas = poss[poss.length - 1];
    botoes($("#oitavas"), [1, 2, 3, 4].map((k) => [k, `${k} oitava${k > 1 ? "s" : ""}`]), cfg.oitavas,
      (k) => { cfg.oitavas = k; mudou(); }, (k) => !poss.includes(k));
    botoes($("#figuras"), [0.5, 1, 2, 3, 4].map((k) => [k, FIGURAS[k].nome]), cfg.figura, (k) => { cfg.figura = Number(k); mudou(); });
    $("#bpm").value = cfg.bpm; $("#bpm-num").textContent = cfg.bpm;
    ["repetir", "metronomo", "contagem", "bordao"].forEach((k) => { $("#" + k).checked = !!cfg[k]; });
    $("#tela-loop").classList.toggle("ativo", !!cfg.repetir);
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
    return { s, ultima, linhas, alt, arm, larg, extraLinha, util };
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
      let primeira = true;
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
          const fazer = (n, dur) => {
            const sn = new VF.StaveNote({ clef: "treble", keys: [n.chave], duration: dur, auto_stem: true });
            if (primeira && anotacao) {
              sn.addModifier(new VF.Annotation(anotacao).setFont("Georgia", 12, "italic")
                .setVerticalJustification(VF.Annotation.VerticalJustify.TOP), 0);
            }
            primeira = false;
            return sn;
          };
          if (c === "FIM") {
            const sn = fazer(p.ultima, k === 0.5 ? "w" : "h");
            vfNotas.push(sn);
            eventos.push({ midi: p.ultima.midi, nota: sn, dur: beat * (k === 0.5 ? 4 : 2), fim: true, tonica: p.s });
          } else {
            c.forEach((tempo) => {
              const g = tempo.map((n) => fazer(n, fig.dur));
              g.forEach((sn, j) => { vfNotas.push(sn); eventos.push({ midi: tempo[j].midi, nota: sn, dur: durNota }); });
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
      y += 10;
    });
    eventos.forEach((ev) => { ev.el = elementoDe(ev.nota); });
  }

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
    const txt = aTocar ? "■ Parar" : "▶ Tocar";
    ["#tocar", "#tela-tocar"].forEach((s) => { const b = $(s); b.textContent = txt; b.disabled = !pronto; b.classList.toggle("parar", aTocar); });
  }

  let marcada = null;
  function marcar(ev) {
    if (marcada) marcada.classList.remove("atual");
    marcada = ev && ev.el;
    if (marcada) marcada.classList.add("atual");
  }

  /* Reprodução.
   * Cada passagem agenda TODAS as suas notas com a hora exacta de áudio no instante em que começa
   * (tm + deslocamento). A repetição seguinte começa exactamente quando a última nota termina:
   * acabou a última nota, conta-se o seu valor e recomeça-se de imediato, sem pausa extra.
   * (O loop do Tone.Transport com loopStart/loopEnd perdia as primeiras notas de cada repetição.) */
  async function tocar() {
    if (!pronto) return;
    await Tone.start();
    parar();
    const T = Tone.Transport;
    const beat = 60 / cfg.bpm;
    let t = 0.15;
    if (cfg.contagem) {
      for (let i = 0; i < 4; i++) T.schedule((tm) => clique.triggerAttackRelease(i === 0 ? "C7" : "G6", 0.03, tm), t + i * beat);
      t += 4 * beat;
    }
    const inicio = t;
    // deslocamentos dentro de uma passagem
    let off = 0;
    const plano = eventos.map((ev, i) => {
      const x = { ev: ev, off: off, bordao: cfg.bordao && (i === 0 || eventos[i - 1].fim) };
      off += ev.dur;
      return x;
    });
    const duracao = off;                                  // fim exacto da última nota
    const passagem = (tm) => {
      plano.forEach((x) => {
        const ev = x.ev, quando = tm + x.off;
        violino.triggerAttackRelease(Tone.Frequency(ev.midi, "midi").toFrequency(), ev.dur * (ev.fim ? 1 : 1.04), quando, ev.fim ? 0.75 : 0.8);
        Tone.Draw.schedule(() => marcar(ev), quando);
        if (x.bordao) bordao.triggerAttack(Tone.Frequency(ev.midi, "midi").toFrequency(), quando);
      });
      if (cfg.metronomo) for (let b = 0, i = 0; b < duracao - 1e-6; b += beat, i++) {
        clique.triggerAttackRelease(i % 4 === 0 ? "C7" : "G6", 0.03, tm + b);
      }
      if (!cfg.repetir) Tone.Draw.schedule(() => parar(), tm + duracao);
    };
    if (cfg.repetir) T.scheduleRepeat(passagem, duracao, inicio);
    else T.scheduleOnce(passagem, inicio);
    T.start();
    aTocar = true;
    botoesTocar();
    estado(cfg.repetir ? "A tocar em repetição até carregar em Parar — toque junto." : "A tocar — toque junto.");
  }

  function parar() {
    const T = Tone.Transport;
    T.stop(); T.cancel(0); T.loop = false;
    if (violino) violino.releaseAll();                    // também cancela as notas já agendadas
    if (bordao) bordao.triggerRelease();
    if (clique || bordao) criarAuxiliares();              // descarta cliques/bordões agendados
    marcar(null);
    if (aTocar) estado("Parado.");
    aTocar = false;
    botoesTocar();
  }

  function mudou() {
    guardar();
    const estava = aTocar;
    parar();
    desenharControlos();
    desenharPartitura();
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
    const alternar = () => (aTocar ? parar() : tocar());
    $("#tocar").onclick = alternar;
    $("#tela-tocar").onclick = alternar;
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
      if (e.code === "Escape" && $("#palco").classList.contains("cheio")) sairTela();
    });
    estado("A carregar as gravações de violino…");
    botoesTocar();
    prepararSom();
    desenharControlos();
    desenharPartitura();
  }

  window.HermesEscalas = { gerarNotas, armacao, oitavasPossiveis, relativaMenor, secoes, cfg };
  document.addEventListener("DOMContentLoaded", ligar);
})();
