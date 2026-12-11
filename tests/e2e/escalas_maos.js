/* Escalas — mão direita e mão esquerda (12/12):
 *   modelo Flesch (Sol Maior), arcadas com som diferente por golpe, mudanças de posição com glissando.
 *   node tests/e2e/escalas_maos.js <URL_BASE> <Tone.js> <vexflow.js> <beep.wav>
 * Imprime JSON com o que foi gerado e ouvido. */
const { chromium } = require("playwright");
const fs = require("fs");
const [, , BASE, TONE, VEXFLOW, BEEP] = process.argv;
(async () => {
  const b = await chromium.launch({ args: ["--autoplay-policy=no-user-gesture-required"] });
  const ctx = await b.newContext();
  const tone = fs.readFileSync(TONE, "utf8") + `
;(function(){const P=Tone.Sampler.prototype,o=P.triggerAttackRelease;window.__notes=[];
P.triggerAttackRelease=function(n,d,t,v){window.__notes.push({m:Math.round(Tone.Frequency(n).toMidi()),d:Tone.Time(d).toSeconds(),v});return o.apply(this,arguments)};})();`;
  await ctx.route(/cdnjs\.cloudflare\.com\/.*Tone\.js/, (r) => r.fulfill({ body: tone, contentType: "application/javascript" }));
  await ctx.route(/cdn\.jsdelivr\.net\/npm\/vexflow/, (r) => r.fulfill({ path: VEXFLOW, contentType: "application/javascript" }));
  await ctx.route(/tonejs-instruments\/samples/, (r) => r.fulfill({ path: BEEP, contentType: "audio/wav" }));
  await ctx.addInitScript(() => localStorage.setItem("hermes_escalas_cfg", JSON.stringify({ aba: "maior", tipo: "maior", tonica: "G",
    oitavas: 1, figura: 2, bpm: 120, repetir: false, contagem: false, metronomo: false, bordao: false })));
  const p = await ctx.newPage();
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  await p.goto(BASE + "/escalas.html");
  await p.waitForFunction(() => !document.querySelector("#tocar").disabled, null, { timeout: 30000 });
  const out = {};
  const ouvir = async (ms) => {
    await p.evaluate(() => { window.__notes.length = 0; window.__glissandos = 0; });
    await p.click("#tocar"); await p.waitForTimeout(ms); await p.evaluate(() => HermesEscalas.parar());
    return p.evaluate(() => ({ notas: window.__notes.slice(), gliss: window.__glissandos || 0 }));
  };
  // Flesch, Sol Maior, numa corda
  await p.click('#modelos button:nth-child(2)');
  out.flesch = await p.evaluate(() => HermesEscalas.secoes().map((s) => HermesEscalas.gerarNotas(s).notas.map((n) => n.chave).join(" ")));
  await p.click('#modelos button:nth-child(1)');
  // arcadas: legato vs spiccato vs martelé
  const arco = async (nome) => {
    const i = await p.$$eval("#arcadas button", (x, nome) => x.findIndex((e) => e.textContent === nome) + 1, nome);
    await p.click(`#arcadas button:nth-child(${i})`);
    return (await ouvir(1500)).notas;
  };
  out.ligado4 = await arco("Ligado 4");
  out.spiccato = await arco("Spiccato");
  out.martele = await arco("Martelé");
  await arco("Sem indicação");
  // mudanças de posição (dedo antigo, I ↔ III na corda Sol)
  const ab = await p.$$eval("#abas button", (x) => x.findIndex((e) => /Mudan/.test(e.textContent)) + 1);
  await p.click(`#abas button:nth-child(${ab})`);
  await p.click("#cordas button:nth-child(1)");
  await p.click("#tipos button:nth-child(2)");
  out.mudanca = await p.evaluate(() => HermesEscalas.gerarNotas(HermesEscalas.secoes()[0]).notas.map((n) => ({ k: n.chave, dedo: n.dedo, pos: n.pos, gl: n.gl || null })));
  out.mudancaSom = await ouvir(3000);
  out.errors = errors;
  console.log(JSON.stringify(out));
  await b.close();
})();
