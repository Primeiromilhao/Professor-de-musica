/* Teste de ponta a ponta do HERMES no navegador (Playwright + Chromium).
 *
 *   node tests/e2e/hermes_e2e.js <URL_COM_MOTOR> <URL_SO_ESTATICO> <PASTA_SAIDA>
 *
 * Imprime uma linha JSON por verificação: {"name": ..., "ok": true|false, "detail": ...}
 * e termina com código 1 se alguma falhar.
 */
const { chromium } = require("playwright");
const path = require("path");
const fs = require("fs");

const [, , BASE, STATIC_BASE, OUT] = process.argv;
const ROOT = path.resolve(__dirname, "..", "..");
const FIX = path.join(ROOT, "tests", "fixtures");
const results = [];
function check(name, ok, detail) { results.push({ name, ok: !!ok, detail: detail || "" }); }

async function fresh(ctx, url) {
  const p = await ctx.newPage();
  p._errors = [];
  p._downloads = [];
  p.on("pageerror", (e) => p._errors.push("pageerror: " + e.message));
  p.on("response", (r) => { if (r.status() >= 400) p._errors.push("HTTP " + r.status() + " " + r.url()); });
  p.on("download", (d) => p._downloads.push(d));
  p.on("dialog", (d) => { p._errors.push("dialog: " + d.message()); d.dismiss(); });
  await p.goto(url);
  await p.waitForFunction(() => window.HERMES_TRAINING_UI && window.HERMES_TRAINING_UI.ready && window.HERMES_TRAINING_UI.ready(), null, { timeout: 15000 });
  return p;
}

const canvasCount = (p) => p.$$eval("#hsv-body canvas", (c) => c.length);
// fracção de píxeis escuros na 1.ª página desenhada (detecta páginas "renderizadas" mas vazias)
const inkRatio = (p) => p.$eval("#hsv-body .hsv-page canvas", (c) => {
  const d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data;
  let dark = 0;
  for (let i = 0; i < d.length; i += 4) if (d[i] < 128) dark++;
  return dark / (d.length / 4);
});

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, acceptDownloads: true });
  try {
    // 1. Carregamento e navegação principal
    let p = await fresh(ctx, BASE + "/");
    check("pagina_carrega_sem_erros", p._errors.length === 0, p._errors.join(" | "));
    await p.click('.hv-nav button[data-view="plan"]');
    await p.waitForSelector("#hes", { timeout: 10000 }).catch(() => {});
    check("nav_plano_abre_escola", await p.isVisible("#hes"), "");
    // Escola Paganini · Iniciante: Capricho 16 já dentro do HERMES, por trechos
    await p.evaluate(() => window.HERMES_ESCOLA.open("N0"));
    await p.waitForSelector('#hes [data-a="trechos"][data-c="16"]', { timeout: 10000 }).catch(() => {});
    check("iniciante_capricho16_tem_trechos", !!(await p.$('#hes [data-a="trechos"][data-c="16"]')), "");
    await p.click('#hes [data-a="trechos"][data-c="16"]').catch(() => {});
    const nTre = await p.$$eval(".hes-trecho", (x) => x.length).catch(() => 0);
    const nEx = await p.$$eval(".hes-trecho", (x) => x[0].querySelectorAll('[data-a="t-ex"]').length).catch(() => 0);
    check("trechos_prontos_com_exercicios", nTre >= 3 && nEx >= 1 && nEx <= 2, `trechos=${nTre} exercicios=${nEx}`);
    await p.click('.hes-trecho [data-a="t-ded"]').catch(() => {});
    await p.waitForFunction(() => document.querySelectorAll("#hsv-body canvas").length > 0, null, { timeout: 20000 }).catch(() => {});
    check("trecho_abre_com_dedilhado_sugerido", (await p.$$eval("#hsv-tabs button", (x) => x.map((e) => e.textContent))).includes("Dedilhado sugerido"), "");
    await p.click("#hsv-back").catch(() => {});
    await p.evaluate(() => window.HERMES_ESCOLA && window.HERMES_ESCOLA.close());
    await p.click('.hv-nav button[data-view="labs"]');
    await p.waitForTimeout(400);
    check("nav_laboratorio_abre", await p.$eval("#hermes-micro-lab", (e) => e.classList.contains("open")).catch(() => false), p._errors.join(" | "));

    // 1b. Escalas (trabalho do main): o menu leva à página de estudo de escalas
    await p.goto(BASE + "/"); await p.waitForTimeout(400);
    await p.click('.hv-nav button[data-view="escalas"]');
    await p.waitForURL(/escalas\.html$/, { timeout: 10000 });
    check("menu_escalas_abre_pagina", (await p.title()).includes("Escalas"), await p.title());

    // 2. Estudos: caderno Ševčík abre DENTRO do HERMES (sem download, sem sair da página)
    await p.goto(BASE + "/"); await p.waitForTimeout(500);
    const before = p.url();
    await p.click('.hv-nav button[data-view="studies"]');
    await p.click('[data-study-book="HSEV_TERCAS"]');
    await p.waitForFunction(() => document.querySelectorAll("#hsv-body canvas").length > 0, null, { timeout: 20000 });
    await p.waitForTimeout(800);
    check("pagina_de_musica_tem_tinta", (await inkRatio(p)) > 0.002, "");
    check("ver_caderno_no_visualizador", (await canvasCount(p)) > 0 && p.url() === before && p._downloads.length === 0,
      `url=${p.url()} downloads=${p._downloads.length}`);
    const [dl1] = await Promise.all([p.waitForEvent("download"), p.click("#hsv-dl")]);
    check("baixar_pdf_e_accao_separada", dl1.suggestedFilename() === "HERMES_Sevcik_Duplas_Tercas.pdf", dl1.suggestedFilename());
    await p.screenshot({ path: path.join(OUT, "e2e_caderno.png") });
    await p.click("#hsv-back");
    check("voltar_regressa_aos_estudos", await p.isVisible("#ht2") && !(await p.isVisible("#hv-viewer")), "");
    await p.click("#ht2 .ht2-close");

    // 3. Lição exacta a partir de uma sessão de concerto, na página verificada, e regresso à sessão
    await p.click('.hv-nav button[data-view="concerts"]');
    await p.click('[data-concert="RIEDING_OP35"]');
    await p.click('[data-session="R35-B"]');
    await p.click('[data-open-lesson="OP2P1_04"]');
    await p.waitForFunction(() => document.querySelectorAll("#hsv-body canvas").length > 0, null, { timeout: 20000 });
    await p.waitForTimeout(600);
    const pg = await p.$eval("#hsv-page", (e) => e.value);
    const total = await p.$eval("#hsv-count", (e) => e.textContent);
    check("licao_abre_na_pagina_verificada", pg === "5" && total === "26", `página=${pg} total=${total}`);
    check("licao_mostra_intervalo", (await p.textContent("#hsv-range")).includes("5–6"), await p.textContent("#hsv-range"));
    await p.click("#hsv-back");
    check("voltar_regressa_a_sessao", await p.isVisible("#ht2-cycle") && !(await p.isVisible("#hv-viewer")), "");

    // 4. Lição cujo PDF não está publicado: sem link quebrado
    await p.click('[data-session="R35-A"]');
    // O Ševčík Op. 1, Livro 1 já está no acervo: a lição tem de abrir o PDF (antes era o exemplo de PDF em falta).
    const links = await p.$$eval('[data-open-lesson="OP1B1_01"]', (x) => x.length);
    const warn = await p.textContent("#ht2-session");
    check("licao_op1_livro1_abre_pdf", links >= 1 && !warn.includes("PDF fora do acervo publicado"), `links=${links}`);
    check("trecho_pendente_mostrado_honestamente", warn.includes("PENDING_SCORE_MAPPING"), "");

    // 5. Partitura da obra: carregar a edição do aluno, ver, fazer dedilhado, original vs anotado
    await p.click('#ht2-cycle [data-act="score"]');
    await p.waitForSelector("#hsv-file", { state: "attached" });
    check("obra_sem_pdf_mostra_estado_vazio", (await p.textContent("#hsv-body")).includes("Primeiro, a partitura"), "");
    await p.setInputFiles("#hsv-file", path.join(FIX, "wohlfahrt_no1_other_edition.pdf"));
    await p.waitForFunction(() => document.querySelectorAll("#hsv-body canvas").length > 0, null, { timeout: 20000 });
    check("partitura_do_aluno_visualizada", (await canvasCount(p)) > 0, "");
    await p.click("#hsv-fing");
    await p.click("#hsv-go");
    await p.waitForFunction(() => { const t = document.querySelector('.hsv-tabs [data-v="confortavel"]'); return t && t.classList.contains("active"); }, null, { timeout: 300000 });
    const tabs = await p.$$eval(".hsv-tabs button", (b) => b.map((x) => x.textContent));
    check("duas_propostas_em_separadores", tabs[0] === "Original" && tabs.includes("Mais confortável") && tabs.some((t) => t.startsWith("Escola / época")), tabs.join(" | "));
    await p.waitForFunction(() => document.querySelectorAll("#hsv-body canvas").length > 0, null, { timeout: 20000 });
    const vtxt = await p.textContent("#hsv-valid");
    check("anotado_mostra_estado_de_validacao", /NÃO VALIDADO|não validado por professor/.test(vtxt) && vtxt.includes("Fonte"), vtxt.slice(0, 160));
    check("nunca_diz_100_por_cento_correcto", !/100% correct/i.test(vtxt), "");
    const [dl2] = await Promise.all([p.waitForEvent("download"), p.click("#hsv-dl")]);
    const annPath = path.join(OUT, "e2e_anotado.pdf");
    await dl2.saveAs(annPath);
    check("baixar_pdf_anotado", dl2.suggestedFilename().endsWith("_dedilhado_confortavel.pdf") && fs.statSync(annPath).size > 10000, dl2.suggestedFilename());
    await p.click('.hsv-tabs [data-v="escola"]');
    await p.waitForFunction(() => document.querySelectorAll("#hsv-body canvas").length > 0, null, { timeout: 20000 });
    const [dl2b] = await Promise.all([p.waitForEvent("download"), p.click("#hsv-dl")]);
    check("baixar_pdf_escola", dl2b.suggestedFilename().endsWith("_dedilhado_escola.pdf"), dl2b.suggestedFilename());
    await p.click('.hsv-tabs [data-v="original"]');
    await p.waitForFunction(() => document.querySelectorAll("#hsv-body canvas").length > 0, null, { timeout: 20000 });
    const [dl3] = await Promise.all([p.waitForEvent("download"), p.click("#hsv-dl")]);
    const origPath = path.join(OUT, "e2e_original.pdf");
    await dl3.saveAs(origPath);
    const same = fs.readFileSync(origPath).equals(fs.readFileSync(path.join(FIX, "wohlfahrt_no1_other_edition.pdf")));
    check("original_preservado_byte_a_byte", same, dl3.suggestedFilename());
    await p.screenshot({ path: path.join(OUT, "e2e_obra_original.png") });
    await p.click("#hsv-back");

    // 5b. Seleccionar um trecho com o rato e dedilhar só esse trecho
    await p.click('#ht2-cycle [data-act="score"]');
    await p.waitForFunction(() => document.querySelectorAll("#hsv-body canvas").length > 0, null, { timeout: 20000 });
    await p.click('.hsv-tabs [data-v="original"]');
    await p.waitForFunction(() => document.querySelectorAll("#hsv-body canvas").length > 0, null, { timeout: 20000 });
    await p.click("#hsv-sel");
    const pg1 = await p.$('.hsv-page[data-page="1"]');
    const bb = await pg1.boundingBox();
    await p.mouse.move(bb.x + bb.width * 0.05, bb.y + bb.height * 0.08);
    await p.mouse.down();
    await p.mouse.move(bb.x + bb.width * 0.55, bb.y + bb.height * 0.2, { steps: 8 });
    await p.mouse.up();
    const nsel = await p.$$eval(".hsv-selbox", (x) => x.length);
    check("trecho_marcado_com_o_rato", nsel === 1 && (await p.$eval("#hsv-pages", (s) => s.value)) === "sel", "caixas=" + nsel);
    await p.screenshot({ path: path.join(OUT, "e2e_trecho_seleccionado.png") });
    await p.click("#hsv-fing");
    await p.uncheck("#hsv-v-esc");
    await p.click("#hsv-go");
    await p.waitForFunction(() => /proposta\(s\) gerada|Não foi possível|Falhou/.test(document.querySelector("#hsv-fstatus").textContent), null, { timeout: 300000 });
    const vtx2 = await p.textContent("#hsv-valid");
    const st2 = await p.textContent("#hsv-fstatus");
    const mN = /(?:Todas as|de) (\d+) notas/.exec(vtx2);
    const nTrecho = mN ? parseInt(mN[1], 10) : -1;
    check("dedilhado_so_do_trecho", st2.includes("1 proposta(s) gerada(s)") && nTrecho > 0 && nTrecho < 217,
      "notas no trecho=" + nTrecho + " | " + vtx2.slice(0, 160));
    await p.waitForFunction(() => document.querySelectorAll("#hsv-body canvas").length > 0, null, { timeout: 20000 });
    await p.screenshot({ path: path.join(OUT, "e2e_trecho_anotado.png") });
    await p.click("#hsv-back");

    // 6. Evidências do aluno (registo, não nota)
    await p.click('#ht2-cycle [data-act="ev-ex"]');
    const evtxt = await p.textContent(".ht2-ev");
    check("evidencia_registada", evtxt.includes("Exercício praticado") && evtxt.includes("Dedilhado gerado"), evtxt.slice(0, 200));

    // 7. Persistência: depois de recarregar, original e anotado continuam separados
    await p.reload();
    await p.waitForFunction(() => window.HERMES_TRAINING_UI && window.HERMES_TRAINING_UI.ready(), null, { timeout: 15000 });
    await p.evaluate(() => window.HERMES_TRAINING_UI.openConcert("RIEDING_OP35"));
    await p.click("#ht2-view-score");
    await p.waitForFunction(() => document.querySelectorAll("#hsv-body canvas").length > 0, null, { timeout: 20000 });
    const annEnabled = await p.$eval('.hsv-tabs [data-v="confortavel"]', (b) => !b.disabled)
      && await p.$eval('.hsv-tabs [data-v="escola"]', (b) => !b.disabled);
    check("original_e_anotado_persistem", annEnabled, "");
    await p.screenshot({ path: path.join(OUT, "e2e_persistencia.png") });
    await p.close();

    // 8. Janela «Fazer dedilhado» por foto -> Ver no HERMES
    p = await fresh(ctx, BASE + "/");
    await p.click("#hd-open");
    await p.click('.hd-tabs button[data-tab="foto"]');
    await p.setInputFiles("#hd-file-foto", path.join(FIX, "foto_perspectiva.jpg"));
    await p.click("#hd-go");
    await p.waitForSelector("#hd-result:not([hidden])", { timeout: 240000 });
    const rtxt = await p.textContent("#hd-result");
    check("foto_resultado_com_validacao", rtxt.includes("Fonte") && rtxt.includes("Mais confortável") && rtxt.includes("Escola / época"), rtxt.slice(0, 120));
    await p.click(".hd-view");
    await p.waitForFunction(() => document.querySelectorAll("#hsv-body canvas").length > 0, null, { timeout: 20000 });
    check("resultado_aberto_no_hermes", await p.isVisible("#hv-viewer"), "");
    await p.close();

    // 8b. Plano de estudo: partitura → música inteira → exercício exacto → regresso → gravação → avaliação
    p = await fresh(ctx, BASE + "/");
    await p.click("#hd-plan");
    await p.waitForSelector("#hsv-file", { state: "attached" });
    check("plano_pede_partitura_e_modo", await p.isVisible("#hsv-ppanel"), "");
    await p.setInputFiles("#hsv-file", path.join(FIX, "shifting_passage.pdf"));
    await p.waitForFunction(() => document.querySelectorAll("#hsv-body canvas").length > 0, null, { timeout: 20000 });
    await p.click('[data-pm="inteira"]');
    await p.waitForSelector("#hpl:not([hidden])", { timeout: 300000 });
    const ptxt = await p.textContent("#hpl");
    check("plano_relatorio_maos_e_postura", ptxt.includes("Mão esquerda") && ptxt.includes("Mão direita / arco") && ptxt.includes("Postura / ombro"), "");
    check("plano_exercicios_exactos", ptxt.includes("5.ª posição") && /Ver (só o n\.º \d+|este exercício)/.test(ptxt), ptxt.slice(0, 200));
    await p.screenshot({ path: path.join(OUT, "e2e_plano.png"), fullPage: true });
    await p.click('[data-lesson="OP1B2_POS5"]');
    await p.waitForFunction(() => document.querySelectorAll("#hsv-body canvas").length > 0, null, { timeout: 20000 });
    await p.waitForTimeout(500);
    check("plano_abre_so_o_exercicio_na_pagina", (await p.$eval("#hsv-page", (e) => e.value)) === "36", await p.$eval("#hsv-page", (e) => e.value));
    await p.click("#hsv-back");
    check("plano_regressa_do_exercicio", await p.isVisible("#hpl"), "");
    await p.setInputFiles("#hpl-file", path.join(FIX, "gravacao_passagem_com_erros.wav"));
    await p.waitForFunction(() => /afinadas/.test(document.querySelector("#hpl-res").textContent), null, { timeout: 120000 });
    const etxt = await p.textContent("#hpl-res");
    check("professor_ouve_e_corrige", etxt.includes("1 erradas") && etxt.includes("1 desafinadas") && etxt.includes("Hipótese"), etxt.slice(0, 220));
    await p.screenshot({ path: path.join(OUT, "e2e_avaliacao.png"), fullPage: true });
    await p.close();

    // 9. Sem servidor (como no GitHub Pages): o visualizador funciona e o dedilhado explica o que falta
    p = await fresh(ctx, STATIC_BASE + "/hermes.html");
    await p.click('.hv-nav button[data-view="studies"]');
    await p.click('[data-study-book="HSEV_ARCO_BASE"]');
    await p.waitForFunction(() => document.querySelectorAll("#hsv-body canvas").length > 0, null, { timeout: 20000 });
    check("visualizador_funciona_sem_servidor", (await canvasCount(p)) > 0, "");
    await p.click("#hsv-fing");
    await p.click("#hsv-go");
    await p.waitForFunction(() => /motor de dedilhado não está ligado/.test(document.querySelector("#hsv-fstatus").textContent), null, { timeout: 30000 });
    check("sem_servidor_mensagem_clara", true, await p.textContent("#hsv-fstatus"));
    await p.close();

    // 10. Telemóvel
    const m = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
    p = await fresh(m, BASE + "/");
    await p.click('.hv-nav button[data-view="studies"]');
    await p.click('[data-study-book="HSEV_SEXTAS"]');
    await p.waitForFunction(() => document.querySelectorAll("#hsv-body canvas").length > 0, null, { timeout: 20000 });
    await p.waitForTimeout(1500);
    const ink = await inkRatio(p);
    check("capa_com_fontes_padrao_renderizada", ink > 0.002, "tinta=" + ink.toFixed(4));
    const sw = await p.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);
    check("telemovel_sem_scroll_horizontal", sw, "");
    await p.screenshot({ path: path.join(OUT, "e2e_telemovel.png") });
    await m.close();
  } catch (e) {
    check("excepcao", false, String(e && e.stack || e).slice(0, 600));
  }
  await browser.close();
  for (const r of results) console.log(JSON.stringify(r));
  process.exit(results.every((r) => r.ok) ? 0 : 1);
})();
