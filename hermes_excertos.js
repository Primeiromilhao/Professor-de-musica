/* HERMES · Excertos particulares (11/12, pedido do Bruno)
 * Os trechos de músicas que o Bruno está a estudar, com o mesmo mecanismo das Escalas: violino real (lá = 440),
 * andamento, arcadas (golpes de arco com som diferente), variações de ritmo, loop, pedal de afinação e
 * «estudar só um pedaço». As notas vêm de 08_DADOS/excertos/excertos.json (transcrição conferida na foto). */
(function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const $$ = (s) => Array.from(document.querySelectorAll(s));
  const NAT = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
  const NOME = { C: "Dó", D: "Ré", E: "Mi", F: "Fá", G: "Sol", A: "Lá", B: "Si" };

  // ---------------------------------------------------------------- golpes de arco (os mesmos das Escalas)
  const ARCADAS = {
    "": { nome: "Sem indicação", txt: "Cada nota com o som de sempre." },
    det: { nome: "Détaché", g: [{ n: 1, golpe: "det" }], txt: "Uma nota por arco, sem acento, som igual de nota para nota; arco no meio." },
    lig2: { nome: "Ligado 2", g: [{ n: 2, lig: 1 }], txt: "2 notas num só arco." },
    lig4: { nome: "Ligado 4", g: [{ n: 4, lig: 1 }], txt: "4 notas num só arco." },
    lig8: { nome: "Ligado 8", g: [{ n: 8, lig: 1 }], txt: "8 notas num arco: dividir o arco por igual." },
    s1l3: { nome: "1 separada + 3 ligadas", g: [{ n: 1 }, { n: 3, lig: 1 }], txt: "Variante clássica de arco (Ševčík Op. 2, Kreutzer n.º 2)." },
    l3s1: { nome: "3 ligadas + 1 separada", g: [{ n: 3, lig: 1 }, { n: 1 }], txt: "Variante clássica de arco (Ševčík Op. 2, Kreutzer n.º 2)." },
    l2s2: { nome: "2 ligadas + 2 separadas", g: [{ n: 2, lig: 1 }, { n: 1 }, { n: 1 }], txt: "Variante clássica de arco." },
    mart: { nome: "Martelé", g: [{ n: 1, golpe: "mart" }], txt: "Morder a corda antes de mover, arco rápido, parar entre as notas." },
    spic: { nome: "Spiccato", g: [{ n: 1, golpe: "spic" }], txt: "O arco cai e salta da corda: notas curtas, perto do meio do arco." },
    stac4: { nome: "Staccato (4 por arco)", g: [{ n: 4, lig: 1, golpe: "stac" }], txt: "Várias notas curtas no mesmo arco." },
    port4: { nome: "Portato (4 por arco)", g: [{ n: 4, lig: 1, golpe: "port" }], txt: "Notas no mesmo arco com um pequeno apoio, sem parar o arco." },
  };
  const SOM_GOLPE = { leg: { gate: 1.04, v1: 0.8, v: 0.62 }, det: { gate: 0.9, v1: 0.8, v: 0.8 }, mart: { gate: 0.5, v1: 1, v: 1 },
                      spic: { gate: 0.28, v1: 0.78, v: 0.78 }, stac: { gate: 0.42, v1: 0.8, v: 0.7 }, port: { gate: 0.86, v1: 0.75, v: 0.66 } };
  const RITMOS = {
    "": { nome: "Como está escrito", txt: "" },
    lc: { nome: "Pontuado: longa–curta", txt: "Cada par de semicolcheias fica colcheia pontuada + fusa: a nota longa dá tempo para preparar a seguinte." },
    cl: { nome: "Pontuado: curta–longa", txt: "Ao contrário: a 1.ª curta, a 2.ª longa. Juntas, as duas variantes limpam a passagem." },
  };

  const cfg = { id: "", bpm: null, arco: "", ritmo: "", repetir: true, contagem: true, metronomo: false, pedal: "", sel: {} };
  try { Object.assign(cfg, JSON.parse(localStorage.getItem("hermes_excertos_cfg") || "{}")); } catch (e) {}
  const guardar = () => { try { localStorage.setItem("hermes_excertos_cfg", JSON.stringify(cfg)); } catch (e) {} };

  let TODOS = [], BANCO = [], EX = null, notas = [], eventos = [], selA = null, escolhendo = false, modoSel = "grupo";
  // 11/12 (Bruno): como nas Escalas — vários grupos de notas e/ou notas soltas, tocados pela ordem escolhida, em loop
  const grupos = () => { if (!EX) return []; let g = cfg.sel[EX.id]; if (g && !Array.isArray(g)) g = cfg.sel[EX.id] = [g]; return g || []; };

  // ---------------------------------------------------------------- leitura de um compasso do banco
  function lerNota(t) {
    const m = /^([A-G])(#|b)?(\d)$/.exec(t);
    if (!m) throw new Error("nota inválida: " + t);
    const alt = m[2] === "#" ? 1 : m[2] === "b" ? -1 : 0;
    return { letra: m[1], alt, oit: +m[3], midi: 12 * (+m[3] + 1) + NAT[m[1]] + alt,
             chave: m[1].toLowerCase() + (m[2] || "") + "/" + m[3], nome: NOME[m[1]] + (alt > 0 ? "♯" : alt < 0 ? "♭" : "") + m[3] };
  }
  function lerCompasso(txt, num) {
    const out = [];
    let gracas = [];
    txt.trim().split(/\s+/).forEach((tok) => {
      if (tok[0] === "~") { gracas.push(lerNota(tok.slice(1))); return; }
      let liga = false;
      if (tok.endsWith("-")) { liga = true; tok = tok.slice(0, -1); }
      const [corpo, d] = tok.split(":");
      // tercinas (3 no tempo de 2): ":t" semicolcheias, ":2t" colcheias, ":4t" semínimas
      const tri = !!d && d.endsWith("t"), escrita = tri ? +(d.slice(0, -1) || 1) : +(d || 1);
      const dur = tri ? escrita * 2 / 3 : escrita;
      if (corpo === "r") { out.push({ pausa: true, dur, tri, escrita, c: num }); return; }
      const ns = corpo.split("+").map(lerNota);
      out.push({ ns, midi: ns.map((n) => n.midi), dur, tri, escrita, gracas, liga, c: num });
      gracas = [];
    });
    return out;
  }

  // ---------------------------------------------------------------- arcada sobre as notas que soam
  function aplicarArcada(sons) {
    const A = ARCADAS[cfg.arco];
    if (!cfg.arco || !A || !sons.length) return [];
    const grupos = [];
    for (let i = 0, k = 0; i < sons.length; k++) {
      const g = A.g[k % A.g.length];
      grupos.push({ a: i, b: Math.min(i + g.n, sons.length) - 1, lig: g.lig, golpe: g.golpe });
      i += g.n;
    }
    const info = [];
    grupos.forEach((g, gi) => {
      const golpe = g.golpe || (g.lig ? "leg" : "det"), S = SOM_GOLPE[golpe];
      for (let i = g.a; i <= g.b; i++) {
        info[i] = { ini: i === g.a, fim: i === g.b, lig: !!g.lig && g.b > g.a, golpe, arco: gi % 2 ? "V" : "⊓",
                    gate: golpe === "leg" && i === g.b ? 1 : S.gate, vel: i === g.a ? S.v1 : S.v };
      }
    });
    return info;
  }

  // ---------------------------------------------------------------- partitura (VexFlow)
  const DUR = { 1: ["16", 0], 2: ["8", 0], 3: ["8", 1], 4: ["q", 0], 6: ["q", 1], 8: ["h", 0], 12: ["h", 1], 16: ["w", 0] };
  function elementoDe(n) {
    try { const e = n.getSVGElement && n.getSVGElement(); if (e) return e; } catch (e) {}
    return null;
  }
  const prolonga = (n) => {                                // a nota está mesmo ligada à seguinte, com a mesma altura
    const m = n && n.liga ? notas[notas.indexOf(n) + 1] : null;
    return !!(m && !m.pausa && m.midi.join() === n.midi.join());
  };
  function desenhar() {
    const VF = Vex.Flow, caixa = $("#partitura");
    caixa.innerHTML = "";
    if (!EX) return;
    const comps = EX.compassos.map((t, i) => lerCompasso(t, i + 1));
    notas = comps.flat();
    const sons = notas.filter((n) => !n.pausa);
    const info = aplicarArcada(sons);
    sons.forEach((n, i) => { n.arco = info[i]; n.i = i; });
    const denso = comps.some((c) => c.length > 14);      // ex.: tercinas (24 notas por compasso) → menos compassos por linha
    const POR_LINHA = window.innerWidth < 700 ? (denso ? 1 : 2) : (denso ? 2 : 3), LH = Array.isArray(EX.linhas) ? 175 : 140;
    // 16/12: «linhas» = compassos em cada pauta da foto; no computador e tablet o desenho fica com as mesmas linhas
    const daFoto = window.innerWidth >= 700 && Array.isArray(EX.linhas) && EX.linhas.reduce((a, x) => a + x, 0) === comps.length ? EX.linhas : null;
    const lugar = [];                                    // [linha, coluna, compassos nessa linha] de cada compasso
    if (daFoto) daFoto.forEach((n, l) => { for (let k = 0; k < n; k++) lugar.push([l, k, n]); });
    else comps.forEach((c, i) => lugar.push([Math.floor(i / POR_LINHA), i % POR_LINHA, POR_LINHA]));
    // folha mais larga quando a pauta da foto tem muitas notas, e cada compasso com a largura das suas notas
    const peso = comps.map((c) => Math.max(5, c.length) + 2.5), soma = {}, antes = [];
    lugar.forEach(([l], i) => { antes[i] = soma[l] || 0; soma[l] = antes[i] + peso[i]; });
    const LW = daFoto ? Math.max(860, Math.round(Math.max(...Object.values(soma)) * 25) + 110) : 860;
    const linhas = lugar.length ? lugar[lugar.length - 1][0] + 1 : 0;
    const H = 110 + linhas * LH;
    const r = new VF.Renderer(caixa, VF.Renderer.Backends.SVG);
    r.resize(LW, H);
    const ctx = r.getContext(), svg = caixa.querySelector("svg");
    svg.setAttribute("viewBox", `0 0 ${LW} ${H}`); svg.removeAttribute("width"); svg.removeAttribute("height");
    svg.style.width = "100%"; svg.style.height = "auto";
    const texto = (t, x, y, tam, peso) => {
      const el = document.createElementNS("http://www.w3.org/2000/svg", "text");
      el.setAttribute("x", x); el.setAttribute("y", y); el.setAttribute("text-anchor", "middle");
      el.setAttribute("font-family", "Georgia, serif"); el.setAttribute("font-size", tam); el.setAttribute("font-weight", peso || 400);
      el.textContent = t; svg.appendChild(el);
    };
    texto(EX.titulo, LW / 2, 40, 24, 700);
    texto(EX.compositor + " · " + EX.tonalidade + (cfg.arco ? " · " + ARCADAS[cfg.arco].nome : ""), LW / 2, 66, 15);
    // 17/12: a armação pode mudar a meio («armacoes»: {"5": "G"} = a partir do 5.º compasso)
    let armAgora = EX.armacao || "C";
    const arms = comps.map((c, i) => (armAgora = (EX.armacoes || {})[i + 1] || armAgora));
    const vfDe = [], linhaDe = [];
    eventos = [];
    comps.forEach((c, ci) => {
      const [li, col, nl] = lugar[ci], util = LW - 40 - 70;
      const extra = col === 0 ? 70 : 0, w = daFoto ? util * peso[ci] / soma[li] : util / nl;
      const x = 20 + (col === 0 ? 0 : 70 + (daFoto ? util * antes[ci] / soma[li] : col * w)), y = 90 + li * LH;
      const st = new VF.Stave(x, y, w + extra);
      if (col === 0) { st.addClef("treble"); if (arms[ci] !== "C") st.addKeySignature(arms[ci]); }
      else if (arms[ci] !== arms[ci - 1]) st.addKeySignature(arms[ci], arms[ci - 1]);
      if (ci === 0) st.addTimeSignature(EX.tempo.join("/"));
      if (EX.repeticao && ci === 0) st.setBegBarType(VF.Barline.type.REPEAT_BEGIN);
      if (ci === comps.length - 1) st.setEndBarType(EX.repeticao ? VF.Barline.type.REPEAT_END : VF.Barline.type.END);
      if (arms[ci + 1] && arms[ci + 1] !== arms[ci]) st.setEndBarType(VF.Barline.type.DOUBLE);
      st.setContext(ctx).draw();
      const vn = c.map((n) => {
        const [d, dots] = DUR[n.escrita] || ["16", 0];
        const sn = n.pausa ? new VF.StaveNote({ keys: ["b/4"], duration: d + "r", dots })
                           : new VF.StaveNote({ keys: n.ns.map((k) => k.chave), duration: d, dots, auto_stem: true });
        if (dots) VF.Dot.buildAndAttach([sn], { all: true });
        if (!n.pausa) {
          if (n.gracas.length) {
            const gs = n.gracas.map((g) => new VF.GraceNote({ keys: [g.chave], duration: n.gracas.length > 1 ? "32" : "8", slash: n.gracas.length === 1 }));
            const gg = new VF.GraceNoteGroup(gs, true);
            if (gs.length > 1) gg.beamNotes();
            sn.addModifier(gg, 0);
          }
          const a = n.arco;
          if (a && a.ini) sn.addModifier(new VF.Articulation(a.arco === "V" ? "a|" : "am").setPosition(VF.Modifier.Position.ABOVE), 0);
          const lado = sn.getStemDirection() === 1 ? VF.Modifier.Position.BELOW : VF.Modifier.Position.ABOVE;
          if (a && (a.golpe === "spic" || a.golpe === "stac" || a.golpe === "port")) sn.addModifier(new VF.Articulation("a.").setPosition(lado), 0);
          if (a && a.golpe === "mart") sn.addModifier(new VF.Articulation("a>").setPosition(lado), 0);
          vfDe[n.i] = sn; linhaDe[n.i] = li;
        }
        n.vf = sn;
        return sn;
      });
      // tercinas: cada 3 notas ":t" seguidas formam um grupo (antes de as pôr na voz, para contar o tempo certo)
      const tercinas = [];
      for (let k = 0; k < c.length; ) {
        // fecha o grupo quando a soma dá um valor inteiro (também com figuras misturadas: semínima + colcheia)
        let f = k, soma3 = 0;
        while (c[f] && c[f].tri) { soma3 += c[f++].dur; if (Math.abs(soma3 - Math.round(soma3)) < 1e-6) break; }
        if (f > k + 1) { tercinas.push(new VF.Tuplet(vn.slice(k, f), { num_notes: 3, notes_occupied: 2 })); k = f; } else k++;
      }
      const voz = new VF.Voice({ num_beats: EX.tempo[0], beat_value: EX.tempo[1] }).setMode(VF.Voice.Mode.SOFT);
      voz.addTickables(vn);
      VF.Accidental.applyAccidentals([voz], arms[ci]);
      const beams = VF.Beam.generateBeams(vn.filter((s, k) => !c[k].pausa), { groups: [new VF.Fraction(1, 4)] });
      new VF.Formatter().joinVoices([voz]).formatToStave([voz], st);
      voz.draw(ctx, st);
      beams.forEach((b) => b.setContext(ctx).draw());
      tercinas.forEach((t) => t.setContext(ctx).draw());
    });
    // 17/12: ligaduras de prolongação (duas notas iguais que soam como uma)
    sons.forEach((n, i) => {
      if (!prolonga(n)) return;
      const idx = n.ns.map((_, k) => k), t = (a, b) => new VF.StaveTie({ first_note: a, last_note: b, first_indices: idx, last_indices: idx }).setContext(ctx).draw();
      try {
        if (linhaDe[i] === linhaDe[i + 1]) t(vfDe[i], vfDe[i + 1]);
        else { t(vfDe[i], null); t(null, vfDe[i + 1]); }
      } catch (e) {}
    });
    // ligaduras de arco (por linha)
    let a0 = null;
    sons.forEach((n, i) => {
      const a = n.arco;
      if (!a || !a.lig) return;
      if (a.ini) a0 = i;
      if (a.fim && a0 !== null) {
        let s = a0;
        for (let k = a0 + 1; k <= i + 1; k++) {
          if (k > i || linhaDe[k] !== linhaDe[s]) {
            if (k - 1 > s) { try { new VF.Curve(vfDe[s], vfDe[k - 1], { cps: [{ x: 0, y: 14 }, { x: 0, y: 14 }] }).setContext(ctx).draw(); } catch (e) {} }
            s = k;
          }
        }
        a0 = null;
      }
    });
    notas.forEach((n) => {
      n.el = elementoDe(n.vf);
      if (!n.pausa && n.el) { n.el.style.cursor = "pointer"; n.el.addEventListener("click", () => clicarNota(n.i)); }
    });
    pintarSel();
  }

  // ---------------------------------------------------------------- som
  const URL_AMOSTRAS = "https://nbrosowsky.github.io/tonejs-instruments/samples/violin/";
  const AMOSTRAS = ["G3", "A3", "C4", "E4", "G4", "A4", "C5", "E5", "G5", "A5", "C6", "E6", "G6", "A6", "C7"];
  let violino = null, clique = null, pedal = null, pronto = false, aTocar = false, geracao = 0, inicio = 0;
  function estado(t) { $("#estado").textContent = t; const b = $("#estado-barra"); if (b) b.textContent = t; }
  function prepararSom() {
    const reverb = new Tone.Reverb({ decay: 2.4, preDelay: 0.02, wet: 0.22 }).toDestination();
    const eq = new Tone.EQ3({ low: -2, mid: 0, high: -3 }).connect(reverb);
    violino = new Tone.Sampler({
      urls: Object.fromEntries(AMOSTRAS.map((n) => [n, n + ".mp3"])), baseUrl: URL_AMOSTRAS, attack: 0.015, release: 0.35,
      onload: () => { pronto = true; $("#tocar").disabled = false; estado("Som de violino real carregado — pronto a tocar."); },
      onerror: () => estado("Não consegui carregar as gravações do violino (sem internet?)."),
    }).connect(eq);
    clique = new Tone.Synth({ oscillator: { type: "triangle" }, envelope: { attack: 0.001, decay: 0.05, sustain: 0, release: 0.01 }, volume: -12 }).toDestination();
  }
  function marcar(n) {
    $$("#partitura .atual").forEach((e) => e.classList.remove("atual"));
    if (n && n.el) n.el.classList.add("atual");
  }
  // duração (em semicolcheias) de cada nota, já com a variação de ritmo (pares de semicolcheias no mesmo tempo)
  function duracoes() {
    const d = notas.map((n) => n.dur);
    if (!cfg.ritmo) return d;
    let pos = 0;
    for (let i = 0; i < notas.length; i++) {
      const n = notas[i], m = notas[i + 1];
      if (pos % 2 === 0 && n.dur === 1 && m && m.dur === 1 && !n.pausa && !m.pausa && n.c === m.c) {
        d[i] = cfg.ritmo === "lc" ? 1.5 : 0.5; d[i + 1] = cfg.ritmo === "lc" ? 0.5 : 1.5;
        pos += 2; i++; continue;
      }
      pos += n.dur;
      if (m && m.c !== n.c) pos = 0;
    }
    return d;
  }
  function plano() {
    const d = duracoes(), gs = grupos(), out = [];
    let off = 0;
    const juntar = (pa, pb, so) => {
      for (let k = pa; k <= pb; k++) {
        const dur = so ? Math.max(d[k], 4) : d[k];        // nota solta: pelo menos uma semínima, para ouvir a afinação
        out.push({ n: notas[k], off, dur }); off += dur;
      }
    };
    if (!gs.length) juntar(0, notas.length - 1, false);
    gs.forEach((g) => {
      const pa = notas.findIndex((n) => n.i === Math.min(g.a, g.b)), pb = notas.findIndex((n) => n.i === Math.max(g.a, g.b));
      if (pa >= 0 && pb >= 0) juntar(pa, pb, pa === pb);
    });
    return { lista: out, total: off };
  }
  async function tocar() {
    if (!pronto || !EX) return;
    await Tone.start();
    parar();
    const ger = geracao;      // um evento já calculado antes de Parar não toca no recomeço
    inicio = Tone.now();
    const T = Tone.Transport, beat = 60 / cfg.bpm, sc = beat / 4;      // semicolcheia
    const { lista, total } = plano();
    const comSel = grupos().length > 0, repetir = cfg.repetir || comSel;
    let t = 0.2;
    if (cfg.contagem) {
      for (let i = 0; i < EX.tempo[0] * 2; i++) T.schedule((tm) => clique.triggerAttackRelease(i % EX.tempo[0] === 0 ? "C7" : "G6", 0.03, tm), t + i * beat);
      t += EX.tempo[0] * 2 * beat;
    }
    const dur = total * sc, agendar = (q, fn) => (repetir ? T.scheduleRepeat(fn, dur, q) : T.schedule(fn, q));
    lista.forEach((x, k) => {
      if (x.n.pausa) return;
      // nota ligada à seguinte: soa até ao fim da seguinte
      let len = x.dur * sc;
      const segue = (j) => lista[j + 1] && prolonga(lista[j].n) && notas.indexOf(lista[j + 1].n) === notas.indexOf(lista[j].n) + 1;
      if (k && segue(k - 1)) return;                       // já está a soar desde a anterior
      for (let j = k; segue(j); j++) len += lista[j + 1].dur * sc;
      agendar(t + x.off * sc, (tm) => {
        if (ger !== geracao || tm < inicio - 0.001) return;
        const a = x.n.arco, g = x.n.gracas.length;
        x.n.gracas.forEach((gr, j) => violino.triggerAttackRelease(Tone.Frequency(gr.midi, "midi").toFrequency(), 0.05,
                                                                    Math.max(0, tm - (g - j) * 0.055), 0.7));
        x.n.midi.forEach((m) => violino.triggerAttackRelease(Tone.Frequency(m, "midi").toFrequency(), len * (a ? a.gate : 0.95), tm, a ? a.vel : 0.8));
        Tone.Draw.schedule(() => marcar(x.n), tm);
      });
    });
    if (cfg.metronomo) for (let b = 0, i = 0; b < dur - 1e-6; b += beat, i++) {
      const forte = i % EX.tempo[0] === 0;
      agendar(t + b, (tm) => clique.triggerAttackRelease(forte ? "C7" : "G6", 0.03, tm));
    }
    if (!repetir) T.schedule((tm) => Tone.Draw.schedule(() => parar(), tm), t + dur);
    T.start();
    aTocar = true;
    $("#tocar").textContent = "■ Parar";
    estado(comSel ? "A tocar SÓ o pedaço escolhido, em loop — Parar para sair." : repetir ? "A tocar em loop — toque junto." : "A tocar — toque junto.");
  }
  function parar() {
    const T = Tone.Transport;
    geracao++;
    T.stop(); T.cancel(0);
    if (violino) violino.releaseAll();
    marcar(null);
    if (aTocar) estado("Parado.");
    aTocar = false;
    $("#tocar").textContent = "▶ Tocar";
  }
  function ligarPedal(k) {
    if (pedal) { pedal.triggerRelease(); pedal.dispose(); pedal = null; }
    cfg.pedal = cfg.pedal === k ? "" : k; guardar(); botoes();
    if (!cfg.pedal) return;
    Tone.start().then(() => {
      pedal = new Tone.Synth({ oscillator: { type: "sine" }, envelope: { attack: 0.4, decay: 0, sustain: 1, release: 0.6 }, volume: -20 }).toDestination();
      const midi = cfg.pedal === "diap" ? 69 : 50 + ((NAT[EX.pedalTonica || "D"] - 2 + 12) % 12);
      pedal.triggerAttack(Tone.Frequency(midi, "midi").toFrequency());
    });
  }

  // ---------------------------------------------------------------- estudar só um pedaço
  function clicarNota(i) {
    if (!escolhendo) { escolhendo = true; modoSel = "nota"; selA = null; }   // tocar numa nota já a escolhe (nota a nota)
    const gs = grupos();
    if (modoSel === "nota") {
      const ja = gs.findIndex((g) => g.a === i && g.b === i);
      if (ja >= 0) { gs.splice(ja, 1); cfg.sel[EX.id] = gs; guardar(); pintarSel(); estado(`Nota tirada. ${gs.length} escolha(s).`); if (aTocar) tocar(); return; }
      gs.push({ a: i, b: i }); cfg.sel[EX.id] = gs; guardar(); pintarSel();
      estado(`${gs.length} escolha(s). Continue a tocar nas notas que quer estudar (pela ordem), ou em «▶ Tocar».`);
      if (aTocar) tocar();
      return;
    }
    if (selA === null) { selA = i; pintarSel(); estado("Agora toque na ÚLTIMA nota do grupo."); return; }
    gs.push({ a: selA, b: i }); cfg.sel[EX.id] = gs; selA = null; guardar(); pintarSel();
    estado(`Grupo ${gs.length} marcado. Toque noutra nota para juntar outro grupo, ou em «▶ Tocar» (loop).`);
    if (aTocar) tocar();
  }
  function pintarSel() {
    const gs = grupos();
    notas.forEach((n) => n.el && n.el.classList.remove("trecho", "trecho-ini"));
    gs.forEach((g) => notas.forEach((n) => { if (!n.pausa && n.el && n.i >= Math.min(g.a, g.b) && n.i <= Math.max(g.a, g.b)) n.el.classList.add("trecho"); }));
    if (selA !== null) { const n = notas.find((x) => x.i === selA); if (n && n.el) n.el.classList.add("trecho-ini"); }
    const nn = gs.reduce((s, g) => s + Math.abs(g.b - g.a) + 1, 0);
    // 11/12 (Bruno): número de ordem por cima de cada escolha, para ver se saltou alguma nota
    $$("#partitura .ordem-sel").forEach((e) => e.remove());
    gs.forEach((g, k) => {
      const n = notas.find((x) => x.i === g.a), el = n && n.el;
      if (!el || !el.getBBox) return;
      try {
        const bb = el.getBBox(), tx = document.createElementNS("http://www.w3.org/2000/svg", "text");
        tx.setAttribute("x", bb.x + bb.width / 2); tx.setAttribute("y", bb.y - 6); tx.setAttribute("class", "ordem-sel");
        tx.setAttribute("text-anchor", "middle"); tx.textContent = k + 1; el.parentNode.appendChild(tx);
      } catch (e) {}
    });
    $$(".sel-n").forEach((e) => (e.textContent = gs.length ? `${gs.length} escolha(s) · ${nn} nota(s)` : ""));
    $$(".bt-sel").forEach((b) => b.classList.toggle("ativo", escolhendo && b.dataset.modo === modoSel));
  }
  function alternarSelecao(modo) {
    escolhendo = !(escolhendo && modoSel === modo); modoSel = modo; selA = null;
    if (escolhendo && aTocar) parar();
    pintarSel();
    estado(!escolhendo ? "" : modo === "nota" ? "☝ Toque em cada nota que quer estudar (pode ser uma só, ou várias soltas)."
                                              : "✂ Toque na PRIMEIRA nota do grupo e depois na ÚLTIMA. Pode marcar vários grupos.");
  }
  function limparUltima() {
    if (selA !== null) { selA = null; pintarSel(); estado("1.ª nota do grupo tirada."); return; }
    const gs = grupos();
    if (!gs.length) { estado("Não há escolhas para tirar."); return; }
    gs.pop(); cfg.sel[EX.id] = gs; if (!gs.length) delete cfg.sel[EX.id]; guardar(); pintarSel();
    estado(gs.length ? `Última escolha tirada — ficam ${gs.length}.` : "Sem escolhas — volta a tocar o excerto inteiro.");
    if (aTocar) tocar();
  }
  function limparSel() {
    if (EX) delete cfg.sel[EX.id]; selA = null; guardar(); pintarSel();
    estado("Volta a tocar o excerto inteiro."); if (aTocar) tocar();
  }

  // ---------------------------------------------------------------- controlos
  function chips(el, itens, atual, fn) {
    el.innerHTML = "";
    itens.forEach(([k, nome]) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = "chip" + (k === atual ? " ativo" : ""); b.textContent = nome;
      b.onclick = () => fn(k); el.appendChild(b);
    });
  }
  function botoes() {
    chips($("#excertos"), BANCO.map((e) => [e.id, (e.estado === "PENDING_CONFERENCIA" ? "🕓 " : "") + e.titulo.split(" — ")[0] + " — " + e.compositor]), cfg.id, escolherExcerto);
    chips($("#arcadas"), Object.entries(ARCADAS).map(([k, v]) => [k, v.nome]), cfg.arco, (k) => { cfg.arco = k; mudou(); });
    chips($("#ritmos"), Object.entries(RITMOS).map(([k, v]) => [k, v.nome]), cfg.ritmo, (k) => { cfg.ritmo = k; mudou(); });
    chips($("#pedais"), [["diap", "🎼 Lá 440"], ["tonica", "Tónica (" + NOME[(EX && EX.pedalTonica) || "D"] + ")"]], cfg.pedal, ligarPedal);
    $("#info-arco").textContent = ARCADAS[cfg.arco].txt;
    $("#info-ritmo").textContent = RITMOS[cfg.ritmo].txt;
    if (EX) {
      $("#meta").textContent = `${EX.compositor} · ${EX.tonalidade} · ${EX.tempo.join("/")} · ${EX.compassos.length} compassos · ${EX.fonte}`;
      const av = $("#aviso-exc");
      if (av) {
        const pend = EX.estado === "PENDING_CONFERENCIA", duv = EX.duvidas || [];
        av.hidden = !pend && !duv.length;
        av.innerHTML = (pend ? "<b>🕓 Por conferir:</b> transcrição automática — ouça ao lado da foto antes de confiar. " : "") +
          (duv.length ? "Leituras incertas: " + duv.map((x) => String(x).replace(/[<&]/g, "")).join(" · ") : "");
      }
      if (EX && location.hash.slice(1) !== EX.id) history.replaceState(null, "", "#" + EX.id);
      $("#foto").src = EX.imagem;
      $("#info-bpm").textContent = EX.bpmFinal ? `Começar devagar; subir aos poucos (só depois de 3 vezes limpas). Andamento da obra ≈ ♩ = ${EX.bpmFinal}.` : "";
    }
    $("#bpm").value = cfg.bpm; $("#bpm-num").textContent = cfg.bpm;
    ["repetir", "contagem", "metronomo"].forEach((k) => { $("#" + k).checked = !!cfg[k]; });
  }
  function mudou() { guardar(); const estava = aTocar; desenhar(); botoes(); if (estava) tocar(); }
  function escolherExcerto(id) {
    parar();
    const antes = cfg.id;
    EX = BANCO.find((e) => e.id === id) || BANCO.find((e) => e.id === cfg.id) || BANCO[0];
    cfg.id = EX ? EX.id : "";
    if (!cfg.bpm || antes !== cfg.id) cfg.bpm = (EX && EX.bpm) || 60;
    selA = null; escolhendo = false;
    guardar(); desenhar(); botoes();
  }
  function bpm(v) {
    cfg.bpm = Math.max(30, Math.min(200, Math.round(v))); guardar(); botoes();
    if (aTocar) tocar();
  }

  async function ligar() {
    try { TODOS = (await (await fetch("08_DADOS/excertos/excertos.json", { cache: "no-store" })).json()).excertos || []; }
    catch (e) { estado("Não consegui abrir o banco de excertos."); return; }
    filtrar();
    ligarExcluir();
    $("#tocar").onclick = () => (aTocar ? parar() : tocar());
    $$(".bt-parar").forEach((b) => (b.onclick = parar));
    $("#menos").onclick = () => bpm(cfg.bpm - 2);
    $("#mais").onclick = () => bpm(cfg.bpm + 2);
    $("#bpm").oninput = (e) => bpm(+e.target.value);
    ["repetir", "contagem", "metronomo"].forEach((k) => { $("#" + k).onchange = (e) => { cfg[k] = e.target.checked; guardar(); if (aTocar) tocar(); }; });
    $$(".bt-sel").forEach((b) => (b.onclick = () => alternarSelecao(b.dataset.modo)));
    $$(".bt-limpar").forEach((b) => (b.onclick = limparSel));
    $$(".bt-ultima").forEach((b) => (b.onclick = limparUltima));
    $$(".bt-tocar2").forEach((b) => (b.onclick = () => (aTocar ? parar() : tocar())));
    window.addEventListener("hashchange", () => { const id = location.hash.slice(1); if (id && (!EX || id !== EX.id)) escolherExcerto(id); });
    document.addEventListener("keydown", (e) => {
      if (e.code === "Space" && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); aTocar ? parar() : tocar(); }
    });
    escolherExcerto(decodeURIComponent(location.hash.slice(1)) || cfg.id);
    if (cfg.pedal) { const k = cfg.pedal; cfg.pedal = ""; botoes();   // o som só começa depois de um toque (regra dos navegadores)
      document.addEventListener("pointerdown", () => ligarPedal(k), { once: true }); }
    if (window.Tone) prepararSom(); else estado("O motor de som não carregou (sem internet?).");
  }
  // ---------------------------------------------------------------- excluir excertos (11/12, Bruno)
  // Os excertos já estudados saem da lista. Fica guardado neste aparelho; «Repor» volta a mostrá-los.
  const lerOcultos = () => { try { return JSON.parse(localStorage.getItem("hermes_excertos_ocultos") || "[]"); } catch (e) { return []; } };
  const gravarOcultos = (l) => { try { localStorage.setItem("hermes_excertos_ocultos", JSON.stringify(l)); } catch (e) {} };
  function filtrar() {
    const oc = lerOcultos();
    BANCO = TODOS.filter((e) => !oc.includes(e.id));
  }
  function painelExcluir() {
    const pn = $("#excluir-painel"), oc = lerOcultos();
    const linha = (e, ocultado) =>
      `<label class="exc-item"><input type="checkbox" value="${e.id}"><img src="${e.imagem}" alt=""><span><b>${e.titulo.replace(/</g, "&lt;")}</b><br>` +
      `<small>${e.compositor.replace(/</g, "&lt;")}${ocultado ? " · excluído" : ""}</small></span></label>`;
    const vis = TODOS.filter((e) => !oc.includes(e.id)), esc = TODOS.filter((e) => oc.includes(e.id));
    pn.innerHTML = (vis.length ? "<p class=\"info\">Marque os excertos que já não quer na lista:</p>" + vis.map((e) => linha(e, false)).join("") +
        '<button type="button" class="chip exc-ok">🗑 Excluir os marcados</button> ' : "<p class=\"info\">Não há excertos na lista.</p>") +
      '<button type="button" class="chip exc-fechar">Fechar</button>' +
      (esc.length ? '<details class="exc-repor"><summary>Excluídos (' + esc.length + ") — repor</summary>" + esc.map((e) => linha(e, true)).join("") +
        '<button type="button" class="chip exc-voltar">↩ Repor os marcados</button></details>' : "");
    pn.hidden = false;
    pn.querySelector(".exc-fechar").onclick = () => { pn.hidden = true; };
    const marcados = (sel) => [...pn.querySelectorAll(sel + " input:checked")].map((i) => i.value);
    const ok = pn.querySelector(".exc-ok");
    if (ok) ok.onclick = () => {
      const ids = [...pn.querySelectorAll(":scope > .exc-item input:checked")].map((i) => i.value);
      if (!ids.length) { alert("Marque primeiro o excerto (ou os excertos) a excluir."); return; }
      const nomes = TODOS.filter((e) => ids.includes(e.id)).map((e) => "• " + e.titulo).join("\n");
      if (!confirm("Excluir da lista?\n\n" + nomes)) return;
      gravarOcultos([...new Set(lerOcultos().concat(ids))]); depois();
    };
    const volta = pn.querySelector(".exc-voltar");
    if (volta) volta.onclick = () => { const ids = marcados(".exc-repor"); gravarOcultos(lerOcultos().filter((x) => !ids.includes(x))); depois(); };
    function depois() {
      filtrar();
      if (!BANCO.length) { parar(); EX = null; cfg.id = ""; guardar(); desenhar(); botoes(); $("#meta").textContent = "Não há excertos na lista."; }
      else escolherExcerto(BANCO.some((e) => e.id === cfg.id) ? cfg.id : BANCO[0].id);
      painelExcluir();
    }
  }
  function ligarExcluir() { const b = $("#bt-excluir"); if (b) b.onclick = () => ($("#excluir-painel").hidden ? painelExcluir() : ($("#excluir-painel").hidden = true)); }

  window.HermesExcertos = { tocar, parar, plano, notas: () => notas, cfg, redesenhar: () => { desenhar(); botoes(); } };
  document.addEventListener("DOMContentLoaded", ligar);
})();
