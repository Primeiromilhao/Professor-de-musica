/* Capricho 16 (Bruno, 11/12): cada pauta seleccionada na partitura dá exactamente os seus compassos, com as
 * notas da transcrição conferida (nomes como na partitura: Fá♯, não Sol♭).
 *   node tests/e2e/capricho16_trechos.js <URL_BASE>
 * Imprime JSON: {errors, sistemas:[{pagina, compassos:[n...], nomes:[...] }]} */
const { chromium } = require("playwright");
const [, , BASE] = process.argv;
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext();
  await ctx.route(/cdnjs\.cloudflare\.com|cdn\.jsdelivr\.net|unpkg\.com/, (r) => r.fulfill({ body: "", contentType: "application/javascript" }));
  const p = await ctx.newPage();
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  await p.goto(BASE + "/partituras.html");
  await p.waitForFunction(() => window.HermesTrechoAudio && window.HermesTrechoAudio.cortarPagina, null, { timeout: 30000 });
  const sistemas = await p.evaluate(async () => {
    const A = window.HermesTrechoAudio, out = [];
    for (const pg of [1, 2]) {
      const j = await (await fetch("08_DADOS/livros_lidos/repertorio/paganini/Capricho_16/p" + pg + ".json")).json();
      // uma selecção por pauta, como o Bruno faz: a pauta inteira, de lado a lado, com folga em cima e em baixo
      const ys = [...new Set(j.compassos.map((c) => c[1].toFixed(3)))].map(Number);
      for (const y0 of ys) {
        const cx = j.compassos.find((c) => c[1].toFixed(3) === y0.toFixed(3)), h = cx[3] - cx[1];
        const sel = { x0: 0.02, x1: 0.99, y0: cx[1] - 0.3 * h, y1: cx[3] + 0.3 * h };
        const c = A.cortarPagina(j.xml, j.compassos, sel);
        const ev = A.lerMusicXML(c.xml);
        const nums = [...new Set(ev.map((e) => e.n))];
        const nomes = ev.map((e) => e.midi.map((m) => (e.nm && e.nm[m]) || "?").join("+"));
        out.push({ pagina: pg, compassos: nums, nomes, fonte: j.fonte || "" });
      }
    }
    return out;
  });
  console.log(JSON.stringify({ errors, sistemas }));
  await b.close();
})().catch((e) => { console.log(JSON.stringify({ errors: [String(e)], sistemas: [] })); process.exit(0); });
