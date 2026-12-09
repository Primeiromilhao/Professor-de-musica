/* Ensaio do loop das Escalas: regista cada nota agendada no violino e verifica as repetições.
 *   node tests/e2e/escalas_loop.js <URL_BASE> <Tone.js> <vexflow.js> <beep.wav> <cfg-json> <espera-ms>
 * Imprime JSON: {notes:[{m,t,d}], errors:[...]} */
const { chromium } = require("playwright");
const fs = require("fs");
const [, , BASE, TONE, VEXFLOW, BEEP, CFG, WAIT] = process.argv;
(async () => {
  const b = await chromium.launch({ args: ["--autoplay-policy=no-user-gesture-required"] });
  const ctx = await b.newContext();
  const tone = fs.readFileSync(TONE, "utf8") + `
;(function(){const P=Tone.Sampler.prototype,o=P.triggerAttackRelease;window.__notes=[];
P.triggerAttackRelease=function(n,d,t,v){window.__notes.push({m:Math.round(Tone.Frequency(n).toMidi()),t:(t===undefined?Tone.now():Tone.Time(t).toSeconds()),d:Tone.Time(d).toSeconds()});return o.apply(this,arguments)};})();`;
  await ctx.route(/cdnjs\.cloudflare\.com\/.*Tone\.js/, (r) => r.fulfill({ body: tone, contentType: "application/javascript" }));
  await ctx.route(/cdn\.jsdelivr\.net\/npm\/vexflow/, (r) => r.fulfill({ path: VEXFLOW, contentType: "application/javascript" }));
  await ctx.route(/tonejs-instruments\/samples/, (r) => r.fulfill({ path: BEEP, contentType: "audio/wav" }));
  await ctx.addInitScript((c) => localStorage.setItem("hermes_escalas_cfg", c), CFG);
  const p = await ctx.newPage();
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  await p.goto(BASE + "/escalas.html");
  await p.waitForFunction(() => !document.querySelector("#tocar").disabled, null, { timeout: 30000 });
  await p.click("#tocar");
  await p.waitForTimeout(Number(WAIT || 9000));
  const notes = await p.evaluate(() => window.__notes);
  await p.click("#tocar");                       // Parar
  await p.waitForTimeout(600);
  const after = await p.evaluate(() => window.__notes.length);
  await p.waitForTimeout(1500);
  const after2 = await p.evaluate(() => window.__notes.length);
  console.log(JSON.stringify({ notes, errors, stopped: after2 === after }));
  await b.close();
})();
