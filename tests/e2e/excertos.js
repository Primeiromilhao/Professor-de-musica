/* Ensaio dos Excertos particulares (Czardas): desenha, toca, muda andamento, arcada e ritmo; pedaço escolhido.
 *   node tests/e2e/excertos.js <URL_BASE> <Tone.js> <vexflow.js> <beep.wav>
 * Imprime JSON com as notas agendadas em cada cenário. */
const { chromium } = require("playwright");
const fs = require("fs");
const [, , BASE, TONE, VEXFLOW, BEEP] = process.argv;
(async () => {
  const b = await chromium.launch({ args: ["--autoplay-policy=no-user-gesture-required"] });
  const ctx = await b.newContext();
  const tone = fs.readFileSync(TONE, "utf8") + `
;(function(){const P=Tone.Sampler.prototype,o=P.triggerAttackRelease;window.__notes=[];
P.triggerAttackRelease=function(n,d,t,v){window.__notes.push({m:Math.round(Tone.Frequency(n).toMidi()),t:(t===undefined?Tone.now():Tone.Time(t).toSeconds()),d:Tone.Time(d).toSeconds(),v:v});return o.apply(this,arguments)};})();`;
  await ctx.route(/cdnjs\.cloudflare\.com\/.*Tone\.js/, (r) => r.fulfill({ body: tone, contentType: "application/javascript" }));
  await ctx.route(/cdn\.jsdelivr\.net\/npm\/vexflow/, (r) => r.fulfill({ path: VEXFLOW, contentType: "application/javascript" }));
  await ctx.route(/tonejs-instruments\/samples/, (r) => r.fulfill({ path: BEEP, contentType: "audio/wav" }));
  const p = await ctx.newPage();
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  await p.goto(BASE + "/excertos.html");
  await p.waitForFunction(() => !document.querySelector("#tocar").disabled, null, { timeout: 30000 });
  const out = { errors };
  await p.mouse.click(5, 5);
  await p.waitForTimeout(300);
  out.motor = await p.evaluate(() => { const b = document.querySelector("#motor-som"); return b && [b.className, b.textContent]; });
  out.desenho = await p.evaluate(() => ({ notas: document.querySelectorAll("#partitura .vf-stavenote").length,
    gracas: HermesExcertos.notas().filter((n) => n.gracas && n.gracas.length).length, foto: document.querySelector("#foto").getAttribute("src"),
    chips: document.querySelectorAll("#excertos .chip").length }));
  const ensaio = async (cfg, ms) => {
    await p.evaluate((c) => { Object.assign(HermesExcertos.cfg, c); HermesExcertos.redesenhar(); }, cfg);
    await p.evaluate(() => { window.__notes = []; });
    await p.evaluate(() => HermesExcertos.tocar());
    await p.waitForTimeout(ms);
    const n = await p.evaluate(() => window.__notes);
    await p.evaluate(() => HermesExcertos.parar());
    return n;
  };
  const base = { contagem: false, metronomo: false, repetir: false, ritmo: "", arco: "" };
  out.escrito = await ensaio({ ...base, bpm: 200 }, 6500);
  out.lento = await ensaio({ ...base, bpm: 100 }, 2500);
  out.spic = await ensaio({ ...base, bpm: 200, arco: "spic" }, 2500);
  out.lig4 = await ensaio({ ...base, bpm: 200, arco: "lig4" }, 2500);
  out.lc = await ensaio({ ...base, bpm: 100, ritmo: "lc" }, 2500);
  // arcada redesenha a partitura com sinais de arco
  const nEl = () => p.evaluate(() => document.querySelectorAll("#partitura svg *").length);
  const antes = await nEl();
  await p.click("#arcadas .chip:nth-child(3)");
  out.sinais = (await nEl()) - antes;
  await p.click("#arcadas .chip:nth-child(1)");
  // pedaço: notas 8 a 11 (c. 2–3), em loop
  await p.click(".bt-sel");
  const sons = await p.evaluate(() => HermesExcertos.notas().filter((n) => !n.pausa).map((n) => n.midi[0]));
  for (const k of [8, 11]) await p.evaluate((k) => HermesExcertos.notas().filter((n) => !n.pausa)[k].el.dispatchEvent(new MouseEvent("click")), k);
  await p.evaluate(() => { HermesExcertos.cfg.bpm = 200; HermesExcertos.cfg.ritmo = ""; });
  await p.evaluate(() => { window.__notes = []; });
  await p.evaluate(() => HermesExcertos.tocar());
  await p.waitForTimeout(2500);
  out.pedaco = await p.evaluate(() => window.__notes);
  out.pedacoEsperado = sons.slice(8, 12);
  await p.evaluate(() => HermesExcertos.parar());
  // ☝ nota a nota: duas notas soltas, cada uma com pelo menos uma semínima, em loop
  await p.click(".bt-limpar");
  await p.click('.bt-sel[data-modo="nota"]');
  for (const k of [3, 20]) await p.evaluate((k) => HermesExcertos.notas().filter((n) => !n.pausa)[k].el.dispatchEvent(new MouseEvent("click")), k);
  await p.evaluate(() => { window.__notes = []; });
  await p.evaluate(() => HermesExcertos.tocar());
  await p.waitForTimeout(1800);
  out.soltas = await p.evaluate(() => window.__notes);
  out.soltasEsperado = [sons[3], sons[20]];
  out.selTexto = await p.evaluate(() => document.querySelector(".sel-n").textContent);
  out.numeros = await p.evaluate(() => [...document.querySelectorAll("#partitura .ordem-sel")].map((t) => t.textContent));
  await p.evaluate(() => HermesExcertos.parar());
  await p.click(".bt-ultima");
  out.depoisUltima = await p.evaluate(() => [document.querySelector(".sel-n").textContent, document.querySelectorAll("#partitura .ordem-sel").length]);
  await p.evaluate(() => HermesExcertos.parar());
  // minimizar uma área: fica só o título com a escolha; continua minimizada depois de recarregar
  await p.click("#arcadas .chip:nth-child(3)");
  const bloco = (await p.$("#arcadas")).evaluateHandle((e) => e.closest(".bloco"));
  await (await bloco).$eval(".bt-min", (b) => b.click());
  const vis = async () => p.evaluate(() => ({ chips: document.querySelector("#arcadas").offsetParent !== null,
    resumo: document.querySelector("#arcadas").closest(".bloco").querySelector(".resumo-bloco").textContent }));
  out.minimizado = await vis();
  await p.reload();
  await p.waitForFunction(() => document.querySelector(".resumo-bloco"), null, { timeout: 30000 });
  await p.waitForTimeout(500);
  out.depoisRecarregar = await vis();
  console.log(JSON.stringify(out));
  await b.close();
})();
