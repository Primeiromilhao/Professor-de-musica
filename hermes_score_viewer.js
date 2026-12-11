/* HERMES — Visualizador de partituras (dentro do HERMES, compatível com GitHub Pages).
 *
 * VER PARTITURA  -> abre aqui, sem descarregar nem sair da página.
 * BAIXAR PDF     -> acção separada e explícita (descarrega a versão do separador activo).
 * ORIGINAL + PROPOSTAS -> «Original», «Mais confortável», «Escola / época»; o original nunca é alterado.
 * SELECCIONAR TRECHO -> arrastar um rectângulo sobre a partitura; o motor analisa a música inteira
 *                       e anota só o trecho seleccionado.
 *
 * HERMES_VIEWER.open({
 *   title, subtitle,
 *   original:  { url | blob, name, kind: "pdf" | "image" } | null,
 *   annotated: { blob, name, info } | null,          // compatibilidade (uma proposta)
 *   variants:  [{ id, label, blob, name, info }],      // várias propostas
 *   page, pageEnd, rangeLabel,                         // foco (ex.: páginas da lição)
 *   storeKey,                                          // ex.: "obra:RIEDING_OP35" (guarda neste navegador)
 *   context: { concertId, sessionId },                 // para o motor e para as evidências
 *   external: { url, label }, allowUpload, allowFingering, show, returnLabel, onClose, onFingering
 * })
 */
(function () {
  "use strict";
  var PDFJS = "vendor/pdfjs-3.11.174/pdf.min.js";
  var WORKER = "vendor/pdfjs-3.11.174/pdf.worker.min.js";
  var FONTS = "vendor/pdfjs-3.11.174/standard_fonts/";   // fontes-padrão não embebidas (ex.: Helvetica)
  var pdfjsP = null;
  var st = null;      // estado da sessão de visualização
  var obs = null;

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function $(s, r) { return (r || document).querySelector(s); }

  function loadPdfjs() {
    if (window.pdfjsLib) return Promise.resolve(window.pdfjsLib);
    if (pdfjsP) return pdfjsP;
    pdfjsP = new Promise(function (res, rej) {
      var sc = document.createElement("script");
      sc.src = PDFJS;
      sc.onload = function () {
        if (!window.pdfjsLib) return rej(new Error("PDF.js não carregou"));
        window.pdfjsLib.GlobalWorkerOptions.workerSrc = WORKER;
        res(window.pdfjsLib);
      };
      sc.onerror = function () { rej(new Error("PDF.js não carregou")); };
      document.head.appendChild(sc);
    });
    return pdfjsP;
  }

  function build() {
    if ($("#hv-viewer")) return $("#hv-viewer");
    var el = document.createElement("div");
    el.id = "hv-viewer";
    el.className = "hsv";
    el.setAttribute("role", "dialog");
    el.setAttribute("aria-modal", "true");
    el.setAttribute("aria-labelledby", "hsv-title");
    el.hidden = true;
    el.innerHTML =
      '<header class="hsv-head">' +
      '<button type="button" class="hsv-back" id="hsv-back">← <span>Voltar ao HERMES</span></button>' +
      '<div class="hsv-titles"><h2 id="hsv-title"></h2><small id="hsv-sub"></small></div>' +
      '<div class="hsv-tabs" role="tablist" id="hsv-tabs"></div></header>' +
      '<div class="hsv-bar">' +
      '<div class="hsv-nav"><button type="button" id="hsv-prev" aria-label="Página anterior">‹</button>' +
      '<label>p. <input id="hsv-page" type="number" min="1" value="1" inputmode="numeric"> / <span id="hsv-count">–</span></label>' +
      '<button type="button" id="hsv-next" aria-label="Página seguinte">›</button>' +
      '<button type="button" id="hsv-range" class="hsv-chip" hidden></button>' +
      '<button type="button" id="hsv-full" class="hsv-chip" hidden aria-pressed="false">Mostrar página inteira</button></div>' +
      '<div class="hsv-zoom"><button type="button" id="hsv-zout" aria-label="Reduzir">−</button>' +
      '<button type="button" id="hsv-zfit">Ajustar</button><button type="button" id="hsv-zin" aria-label="Ampliar">+</button></div>' +
      '<div class="hsv-actions"><button type="button" id="hsv-sel" aria-pressed="false">✂ Seleccionar trecho</button>' +
      '<button type="button" id="hsv-notas" aria-pressed="false">☝ Seleccionar notas</button>' +
      '<button type="button" id="hsv-plan">📋 Plano de estudo</button>' +
      '<button type="button" id="hsv-fing" class="hsv-primary">🎻 Fazer dedilhado</button>' +
      '<button type="button" id="hsv-dl">⬇ Baixar PDF</button></div></div>' +
      '<div id="hsv-selbar" class="hsv-selbar" hidden><span id="hsv-seltxt"></span>' +
      '<div id="hsv-selacts" class="hsv-selacts"></div>' +
      '<button type="button" id="hsv-selclear">Limpar selecção</button></div>' +
      '<div id="hsv-fpanel" class="hsv-fpanel" hidden>' +
      '<label>O que anotar <select id="hsv-pages"><option value="">Página inteira (todas as páginas)</option>' +
      '<option value="cur">Só esta página</option><option value="range" hidden>Páginas da lição/trecho</option>' +
      '<option value="sel" hidden>Só o trecho seleccionado</option></select></label>' +
      '<fieldset class="hsv-props"><legend>Propostas</legend>' +
      '<label><input type="checkbox" id="hsv-v-conf" checked> Mais confortável</label>' +
      '<label><input type="checkbox" id="hsv-v-esc" checked> Escola / época</label>' +
      '<select id="hsv-epoca" aria-label="Época"><option value="auto">época automática</option>' +
      '<option value="barroco">Barroco</option><option value="classico">Clássico</option>' +
      '<option value="romantico">Romântico</option></select></fieldset>' +
      '<label>Corda <select id="hsv-cordas"><option value="todas">em todas as notas (dedo + nº romano)</option>' +
      '<option value="mudancas">só quando muda</option></select></label>' +
      '<button type="button" id="hsv-go" class="hsv-primary">Gerar propostas</button>' +
      '<span id="hsv-fstatus" class="hsv-fstatus" aria-live="polite"></span></div>' +
      '<div id="hsv-ppanel" class="hsv-fpanel" hidden><b>Plano de estudo — analisar:</b>' +
      '<button type="button" class="hsv-primary" data-pm="inteira">A música inteira</button>' +
      '<button type="button" data-pm="trecho">Só um trecho</button>' +
      '<span id="hsv-pstatus" class="hsv-fstatus" aria-live="polite"></span></div>' +
      '<div id="hsv-valid" class="hsv-valid" hidden></div>' +
      '<main id="hsv-body" class="hsv-body" tabindex="0"></main>';
    document.body.appendChild(el);
    $("#hsv-back").onclick = close;
    $("#hsv-prev").onclick = function () { goto(st.cur - 1); };
    $("#hsv-next").onclick = function () { goto(st.cur + 1); };
    $("#hsv-page").onchange = function (e) { goto(parseInt(e.target.value, 10) || 1); };
    $("#hsv-zin").onclick = function () { zoom(1.2); };
    $("#hsv-zout").onclick = function () { zoom(1 / 1.2); };
    $("#hsv-zfit").onclick = function () { st.scale = null; rerender(); };
    $("#hsv-dl").onclick = download;
    $("#hsv-fing").onclick = function () { var p = $("#hsv-fpanel"); p.hidden = !p.hidden; };
    $("#hsv-go").onclick = runFingering;
    $("#hsv-range").onclick = function () { goto(st.page || 1); };
    $("#hsv-sel").onclick = function () { setSelecting(st.selecting === "trecho" ? false : "trecho"); };
    $("#hsv-notas").onclick = function () { setSelecting(st.selecting === "notas" ? false : "notas"); };
    $("#hsv-plan").onclick = function () { var p = $("#hsv-ppanel"); p.hidden = !p.hidden; };
    el.querySelectorAll("[data-pm]").forEach(function (b) { b.onclick = function () { runPlan(b.dataset.pm); }; });
    $("#hsv-selclear").onclick = function () { st.selection = []; drawSelections(); updateSelBar(); };
    document.addEventListener("keydown", function (e) {
      if (el.hidden || !st) return;
      if (e.key === "Escape") { if (st.selecting) setSelecting(false); else close(); }
      if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;
      if (e.key === "ArrowRight" || e.key === "PageDown") goto(st.cur + 1);
      if (e.key === "ArrowLeft" || e.key === "PageUp") goto(st.cur - 1);
    });
    return el;
  }

  // ------------------------------------------------------------------ versões (original + propostas)

  function addVersion(id, v) {
    st.versions[id] = v;
    if (st.order.indexOf(id) < 0) st.order.push(id);
  }

  function open(opts) {
    var el = build();
    opts = opts || {};
    st = { opts: opts, versions: {}, order: ["original"], view: "original", doc: null, pages: [],
      cur: 1, scale: null, page: opts.page || null, pageEnd: opts.pageEnd || null, token: 0,
      selecting: false, selection: [], zone: opts.zone || null, full: false };
    if (opts.original) st.versions.original = opts.original;
    st.urlPdf = opts.original && opts.original.url ? opts.original.url : null;   // 10/12: livros lidos de antemão
    if (st.urlPdf) fetch("/api/livro?pdf=" + encodeURIComponent(st.urlPdf) + "&p=" + (opts.page || 1)).catch(function () {});
    if (opts.annotated) addVersion("anotado", Object.assign({ label: "Com dedilhado" }, opts.annotated));
    (opts.variants || []).forEach(function (v) { addVersion(v.id, v); });
    $("#hsv-title").textContent = opts.title || "Partitura";
    $("#hsv-sub").textContent = opts.subtitle || "";
    $("#hsv-back span").textContent = opts.returnLabel || "Voltar ao HERMES";
    var fb = $("#hsv-full");
    fb.hidden = !st.zone;
    fb.textContent = "Mostrar página inteira"; fb.setAttribute("aria-pressed", "false");
    fb.onclick = function () {
      st.full = !st.full;
      fb.textContent = st.full ? "Só o exercício n.º " + st.zone.n : "Mostrar página inteira";
      fb.setAttribute("aria-pressed", String(st.full));
      if (st.doc) layoutPages(st.doc.numPages).then(function () { goto(st.page || 1, true); });
    };
    var hw = $("#hsv-how");
    if (hw) hw.remove();
    if (opts.how) {
      hw = document.createElement("p");
      hw.id = "hsv-how"; hw.className = "hsv-how";
      hw.innerHTML = "<b>Como estudar" + (st.zone ? " o n.º " + esc(st.zone.n) : "") + ":</b> " + esc(opts.how);
      $(".hsv-bar").insertAdjacentElement("afterend", hw);
    }
    var ib = $("#hsv-irmas");                 // 11/12: lições combinadas (Kreutzer + Fiorillo + Ševčík…)
    if (ib) ib.remove();
    if ((opts.irmas && opts.irmas.length) || st.zone) {
      var ativa = opts.irmaAtiva || 0;
      ib = document.createElement("div");
      ib.id = "hsv-irmas"; ib.className = "hsv-irmas";
      ib.innerHTML = (opts.irmas && opts.irmas.length ? "<b>Estudar junto:</b> " + opts.irmas.map(function (x, k) {
        return '<button type="button" data-k="' + k + '"' + (k === ativa ? ' class="on" aria-pressed="true"' : "") + ">" + esc(x.label) + "</button>";
      }).join("") : "") + ' <button type="button" class="hsv-ouvir" title="Ouvir a lição na página que está a ver (com metrónomo, andamento e recorte)">🔊 Ouvir esta página</button>';
      ib.onclick = function (ev) {
        var b = ev.target.closest("button"); if (!b) return;
        if (b.classList.contains("hsv-ouvir")) return ouvirPagina();
        var k = +b.dataset.k; if (k === ativa) return;
        open(Object.assign({}, opts.irmas[k].opts, { irmas: opts.irmas, irmaAtiva: k }));
      };
      $(".hsv-bar").insertAdjacentElement("afterend", ib);
    }
    var rb = $("#hsv-range");
    if (st.page) {
      rb.hidden = false;
      rb.textContent = opts.rangeLabel || ("pp. " + st.page + (st.pageEnd ? "–" + st.pageEnd : ""));
      $("#hsv-pages option[value=range]").hidden = false;
    } else { rb.hidden = true; $("#hsv-pages option[value=range]").hidden = true; }
    $("#hsv-fing").hidden = opts.allowFingering === false;
    $("#hsv-sel").hidden = opts.allowFingering === false;
    $("#hsv-notas").hidden = opts.allowFingering === false;
    $("#hsv-fpanel").hidden = true;
    $("#hsv-ppanel").hidden = !opts.planMode;
    $("#hsv-pstatus").textContent = opts.planMode ? "Carregue a partitura e escolha: a música inteira ou só um trecho." : "";
    $("#hsv-valid").hidden = true;
    $("#hsv-fstatus").textContent = "";
    $("#hsv-pages").value = "";
    updateSelBar();
    el.hidden = false;
    document.body.classList.add("hsv-lock");
    var S = window.HERMES_STORE;
    var pre = opts.storeKey && S ? Promise.all([
      st.versions.original ? null : S.getScore(opts.storeKey, "original"),
      S.listVariants ? S.listVariants(opts.storeKey) : Promise.resolve([])
    ]) : Promise.resolve([null, []]);
    // 10/12: partituras juntadas no tablet/telemóvel ficam no SERVIDOR (03_REPERTORIO/ESCOLA) e aparecem em todos
    var mine = st;
    pre = pre.then(function (r) {
      if (st !== mine || st.versions.original || (r && r[0]) || !opts.storeKey) return r;
      var id = idServidor(opts.storeKey);
      return fetch("/api/biblioteca", { cache: "no-store" }).then(function (x) { return x.ok ? x.json() : {}; }).then(function (b) {
        if ((b.ids || []).indexOf(id) >= 0) { st.versions.original = { url: "03_REPERTORIO/ESCOLA/" + id + ".pdf", name: id + ".pdf", kind: "pdf" }; st.urlPdf = st.versions.original.url; }
        return r;
      }).catch(function () { return r; });
    });
    return pre.then(function (r) {
      if (st !== mine) return;              // fechado (ou outra partitura aberta) enquanto carregava
      r = r || [null, []];
      if (r[0]) st.versions.original = { blob: r[0].blob, name: r[0].meta.name, kind: r[0].meta.kind || "pdf", stored: true };
      (r[1] || []).forEach(function (rec) {
        if (!st.versions[rec.id]) addVersion(rec.id, { blob: rec.blob, name: rec.meta.name, info: rec.meta.info,
          label: rec.meta.label || "Com dedilhado", stored: true });
      });
      var first = st.order.filter(function (k) { return k !== "original" && st.versions[k]; })[0];
      var want = opts.show === "anotado" ? first : opts.show;
      return show(want && st.versions[want] ? want : (st.versions.original ? "original" : (first || "original")));
    });
  }

  function idServidor(k) { return String(k).replace(/[^A-Za-z0-9_-]/g, "_").slice(0, 60); }

  function close() {
    var el = $("#hv-viewer");
    if (!el) return;
    el.hidden = true;
    document.body.classList.remove("hsv-lock");
    if (obs) obs.disconnect();
    $("#hsv-body").innerHTML = "";
    if (st && st.doc) { try { st.doc.destroy(); } catch (e) {} }
    var cb = st && st.opts.onClose;
    st = null;
    if (typeof cb === "function") cb();
  }

  function renderTabs() {
    var box = $("#hsv-tabs");
    box.innerHTML = st.order.map(function (id) {
      var label = id === "original" ? "Original" : (st.versions[id] && st.versions[id].label) || "Com dedilhado";
      return '<button type="button" role="tab" data-v="' + esc(id) + '">' + esc(label) + "</button>";
    }).join("") + (st.order.length === 1 ? '<button type="button" role="tab" data-v="anotado" disabled>Com dedilhado</button>' : "");
    box.querySelectorAll("button").forEach(function (b) {
      b.classList.toggle("active", b.dataset.v === st.view);
      b.disabled = !st.versions[b.dataset.v];
      b.setAttribute("aria-selected", b.dataset.v === st.view ? "true" : "false");
      b.onclick = function () { show(b.dataset.v); };
    });
  }

  function setTabs() {
    renderTabs();
    $("#hsv-dl").disabled = !st.versions[st.view];
    $("#hsv-fing").disabled = !st.versions.original;
    $("#hsv-sel").disabled = !st.versions.original || st.view !== "original" || st.versions.original.kind === "image";
    $("#hsv-notas").disabled = $("#hsv-sel").disabled;
    var v = st.view !== "original" && st.versions[st.view] && st.versions[st.view].info;
    var box = $("#hsv-valid");
    if (v && window.HermesDedilhado) {
      var d = st.versions[st.view].description || (v.descricao || "");
      box.innerHTML = (d ? '<p class="hsv-desc"><b>' + esc(st.versions[st.view].label) + ":</b> " + esc(d) + "</p>" : "") +
        window.HermesDedilhado.validationHtml(v);
      box.hidden = !box.innerHTML;
    } else box.hidden = true;
  }

  function show(view) {
    st.view = view;
    if (view !== "original" && st.selecting) setSelecting(false);
    setTabs();
    var ver = st.versions[view];
    var body = $("#hsv-body");
    if (!ver) return emptyState();
    body.innerHTML = '<div class="hsv-loading">A abrir a partitura…</div>';
    var tok = ++st.token;
    if (ver.kind === "image") return renderImages(ver, tok);
    var dataP = ver.blob ? ver.blob.arrayBuffer() : fetch(ver.url).then(function (r) {
      if (!r.ok) throw new Error(r.status === 404 ? "Este PDF não está no acervo publicado (404)." : "Erro " + r.status + " ao abrir o PDF.");
      return r.arrayBuffer();
    });
    return Promise.all([loadPdfjs(), dataP]).then(function (x) {
      var data = new Uint8Array(x[1]);
      return x[0].getDocument({ data: data, isEvalSupported: false,
        standardFontDataUrl: new URL(FONTS, location.href).href }).promise;
    }).then(function (doc) {
      if (tok !== st.token) return;
      if (st.doc) { try { st.doc.destroy(); } catch (e) {} }
      st.doc = doc;
      $("#hsv-count").textContent = doc.numPages;
      $("#hsv-page").max = doc.numPages;
      return layoutPages(doc.numPages).then(function () {
        goto(st.page || 1, true);
        if (st.pendEstudo) { var pe = st.pendEstudo; st.pendEstudo = null; estudar(pe); }   // 11/12: «Ouvir trecho» da Escola
      });
    }).catch(function (e) {
      if (tok !== st.token) return;
      body.innerHTML = '<div class="hsv-error"><b>Não foi possível mostrar a partitura.</b><p>' + esc(e.message || e) + "</p>" +
        (st.opts.external ? '<p><a href="' + esc(st.opts.external.url) + '" target="_blank" rel="noopener">' +
          esc(st.opts.external.label || "Abrir a fonte externa") + " ↗</a></p>" : "") + "</div>";
    });
  }

  function layoutPages(n) {
    var body = $("#hsv-body");
    body.innerHTML = "";
    st.pages = [];
    return st.doc.getPage(1).then(function (p1) {
      var vp = p1.getViewport({ scale: 1 });
      var avail = Math.max(280, body.clientWidth - 32);
      if (!st.scale) st.scale = Math.min(2.2, avail / vp.width);
      for (var i = 1; i <= n; i++) {
        var wrap = document.createElement("div");
        wrap.className = "hsv-page" + (st.page && i >= st.page && i <= (st.pageEnd || st.page) ? " hsv-focus" : "");
        wrap.dataset.page = i;
        wrap.style.width = Math.floor(vp.width * st.scale) + "px";
        wrap.style.height = Math.floor(vp.height * st.scale) + "px";
        var z = st.zone && !st.full ? st.zone : null, zl = z ? (z.pageEnd || z.page) : 0;
        if (z) {                                   // só o exercício pedido: recorta a(s) página(s) da zona
          if (i < z.page || i > zl) wrap.style.display = "none";
          else {
            var t = i === z.page ? z.y0 : 0, b = i === zl ? z.y1 : 1;
            wrap.dataset.clipTop = t;
            wrap.style.height = Math.floor(vp.height * st.scale * (b - t)) + "px";
            wrap.style.overflow = "hidden";
          }
        }
        wrap.innerHTML = '<span class="hsv-pnum">' + i + "</span>";
        body.appendChild(wrap);
        st.pages.push(wrap);
        bindSelection(wrap);
      }
      if (obs) obs.disconnect();
      obs = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) { if (en.isIntersecting) renderPage(parseInt(en.target.dataset.page, 10)); });
        if (entries.some(function (e) { return e.isIntersecting; })) updateCur();
      }, { root: body, rootMargin: "600px 0px" });
      st.pages.forEach(function (p) { obs.observe(p); });
      body.onscroll = updateCur;
      drawSelections();
    });
  }

  function renderPage(i) {
    var wrap = st.pages[i - 1];
    if (!wrap || wrap.dataset.rendered === String(st.scale)) return;
    wrap.dataset.rendered = String(st.scale);
    var tok = st.token;
    st.doc.getPage(i).then(function (pg) {
      if (tok !== st.token) return;
      var dpr = Math.min(window.devicePixelRatio || 1, 2);
      var vp = pg.getViewport({ scale: st.scale * dpr });
      var c = document.createElement("canvas");
      c.width = vp.width; c.height = vp.height;
      c.style.width = Math.floor(vp.width / dpr) + "px";
      c.style.height = Math.floor(vp.height / dpr) + "px";
      c.setAttribute("aria-label", "Página " + i);
      return pg.render({ canvasContext: c.getContext("2d"), viewport: vp, intent: "print" }).promise.then(function () {
        if (tok !== st.token) return;
        var old = wrap.querySelector("canvas");
        if (old) old.remove();
        if (wrap.dataset.clipTop) c.style.marginTop = -Math.round(parseFloat(wrap.dataset.clipTop) * vp.height / dpr) + "px";
        wrap.insertBefore(c, wrap.firstChild);
      });
    }).catch(function () { wrap.dataset.rendered = ""; });
  }

  function renderImages(ver) {
    var body = $("#hsv-body");
    var url = URL.createObjectURL(ver.blob);
    body.innerHTML = '<div class="hsv-page hsv-img"><img alt="Fotografia da partitura" src="' + url + '"></div>';
    st.pages = [body.firstChild];
    $("#hsv-count").textContent = "1";
    st.cur = 1;
    $("#hsv-page").value = 1;
  }

  function updateCur() {
    var body = $("#hsv-body");
    if (!st || !st.pages.length) return;
    var top = body.scrollTop + body.clientHeight * 0.3;
    var cur = 1;
    for (var i = 0; i < st.pages.length; i++) { if (st.pages[i].offsetParent && pageTop(st.pages[i]) <= top) cur = i + 1; }
    st.cur = cur;
    $("#hsv-page").value = cur;
  }

  function pageTop(el) {                  // posição da página dentro da área que rola (independente do offsetParent)
    var body = $("#hsv-body");
    return el.getBoundingClientRect().top - body.getBoundingClientRect().top + body.scrollTop;
  }

  function goto(n, instant) {
    if (!st || !st.pages.length) return;
    n = Math.max(1, Math.min(st.pages.length, n));
    st.cur = n;
    $("#hsv-page").value = n;
    $("#hsv-body").scrollTo({ top: pageTop(st.pages[n - 1]) - 8, behavior: instant ? "auto" : "smooth" });
    renderPage(n);
  }

  function zoom(f) { st.scale = Math.max(0.3, Math.min(4, (st.scale || 1) * f)); rerender(); }
  function rerender() {
    if (!st.doc) return;
    var cur = st.cur;
    layoutPages(st.doc.numPages).then(function () { goto(cur, true); });
  }

  // ------------------------------------------------------------------ selecção de trecho

  function setSelecting(on) {
    // «trecho» = arrastar um rectângulo; «notas» = tocar em notas isoladas (o dedilhado sai só nessas notas)
    st.selecting = on && st.view === "original" ? (on === "notas" ? "notas" : "trecho") : false;
    $("#hv-viewer").classList.toggle("hsv-selecting", !!st.selecting);
    $("#hsv-sel").setAttribute("aria-pressed", st.selecting === "trecho" ? "true" : "false");
    $("#hsv-sel").classList.toggle("hsv-on", st.selecting === "trecho");
    $("#hsv-notas").setAttribute("aria-pressed", st.selecting === "notas" ? "true" : "false");
    $("#hsv-notas").classList.toggle("hsv-on", st.selecting === "notas");
    updateSelBar();
  }

  function updateSelBar() {
    if (!st) return;
    var n = st.selection.length;
    var nNotas = st.selection.filter(function (q) { return q.x != null; }).length, nRect = n - nNotas;
    var bar = $("#hsv-selbar");
    bar.hidden = !st.selecting && !n;
    $("#hsv-seltxt").textContent = st.selecting === "notas"
      ? "Toque em cada nota que quer dedilhar" + (nNotas ? " — " + nNotas + " nota(s) marcada(s)." : ".") + " Toque outra vez para desmarcar."
      : st.selecting
      ? "Arraste sobre a partitura para marcar o trecho" + (nRect ? " — " + nRect + " marcado(s)." : ".") + " Pode marcar mais do que um."
      : (nRect ? nRect + " trecho(s)" : "") + (nRect && nNotas ? " e " : "") + (nNotas ? nNotas + " nota(s)" : "") +
        " seleccionado(s). O motor analisa a música inteira e anota só o que marcou.";
    // 09/12 (Bruno: «seleciono o trecho e não acontece nada»): logo a seguir a marcar, as ACÇÕES do trecho.
    var acts = $("#hsv-selacts");
    if (acts) {
      var h = "";
      st.selection.forEach(function (s, i) {
        if (s.x != null) return;            // notas isoladas: só dedilhado
        h += '<button type="button" data-estudar="' + i + '">🎯 ' + (nRect > 1 ? "Estudar trecho " + (i + 1) : "Analisar e preparar estudo") + "</button>";
      });
      st.selection.forEach(function (s, i) {   // 11/12 (Bruno): o trecho vai para os Excertos (som como nas Escalas)
        if (s.x != null || !window.HermesEstudo || !window.HermesEstudo.enviarExcerto) return;
        h += '<button type="button" class="hsv-exc" data-excerto="' + i + '">📤 ' + (nRect > 1 ? "Trecho " + (i + 1) + " → Excertos" : "Enviar para os Excertos") + "</button>";
      });
      if (nNotas) h += '<button type="button" data-acao="ded">🎻 Fazer dedilhado destas ' + nNotas + ' nota(s)</button>';
      else if (n) h += '<button type="button" class="hsv-sec" data-acao="ded">🎻 Dedilhado e arcadas</button>';
      if (st.doc && st.view === "original") h += '<button type="button" class="hsv-sec" data-acao="pagina">🎵 Estudar a página ' + (st.cur || 1) + " inteira</button>";
      acts.innerHTML = h;
      acts.querySelectorAll("[data-estudar]").forEach(function (b) { b.onclick = function () { estudar(st.selection[+b.dataset.estudar]); }; });
      acts.querySelectorAll("[data-acao=ded]").forEach(function (b) { b.onclick = dedilharSel; });
      acts.querySelectorAll("[data-excerto]").forEach(function (b) { b.onclick = function () {
        window.HermesEstudo.enviarExcerto(st.doc, st.selection[+b.dataset.excerto], st.opts.title); }; });
      acts.querySelectorAll("[data-acao=pagina]").forEach(function (b) { b.onclick = function () { estudar({ pagina: st.cur || 1, x0: 0, x1: 1, y0: 0, y1: 1 }); }; });
    }
    var opt = $("#hsv-pages option[value=sel]");
    opt.hidden = !n;
    opt.textContent = nNotas && !nRect ? "Só as notas marcadas (" + nNotas + ")" : "Só o que está seleccionado (" + n + ")";
    if (n) $("#hsv-pages").value = "sel";
    else if ($("#hsv-pages").value === "sel") $("#hsv-pages").value = "";
  }

  function bindSelection(wrap) {
    var start = null, box = null;
    wrap.addEventListener("pointerdown", function (e) {
      if (!st || !st.selecting) return;
      e.preventDefault();
      var r = wrap.getBoundingClientRect();
      if (st.selecting === "notas") {        // tocar numa nota marca-a; tocar outra vez no marcador desmarca
        var pg = parseInt(wrap.dataset.page, 10), fx = (e.clientX - r.left) / r.width, fy = (e.clientY - r.top) / r.height;
        var near = st.selection.findIndex(function (q) {
          return q.x != null && q.pagina === pg && Math.abs((q.x - fx) * r.width) < 14 && Math.abs((q.y - fy) * r.height) < 14;
        });
        if (near >= 0) st.selection.splice(near, 1); else st.selection.push({ pagina: pg, x: fx, y: fy });
        drawSelections(); updateSelBar();
        return;
      }
      start = { x: e.clientX - r.left, y: e.clientY - r.top };
      box = document.createElement("div");
      box.className = "hsv-selbox hsv-drawing";
      wrap.appendChild(box);
      wrap.setPointerCapture(e.pointerId);
    });
    wrap.addEventListener("pointermove", function (e) {
      if (!start || !box) return;
      var r = wrap.getBoundingClientRect();
      var x = Math.max(0, Math.min(r.width, e.clientX - r.left)), y = Math.max(0, Math.min(r.height, e.clientY - r.top));
      box.style.left = Math.min(x, start.x) + "px"; box.style.top = Math.min(y, start.y) + "px";
      box.style.width = Math.abs(x - start.x) + "px"; box.style.height = Math.abs(y - start.y) + "px";
    });
    var end = function (e) {
      if (!start || !box) return;
      var r = wrap.getBoundingClientRect();
      var x = Math.max(0, Math.min(r.width, e.clientX - r.left)), y = Math.max(0, Math.min(r.height, e.clientY - r.top));
      var sel = { pagina: parseInt(wrap.dataset.page, 10),
        x0: Math.min(x, start.x) / r.width, x1: Math.max(x, start.x) / r.width,
        y0: Math.min(y, start.y) / r.height, y1: Math.max(y, start.y) / r.height };
      box.remove();
      start = box = null;
      if (sel.x1 - sel.x0 > 0.02 && sel.y1 - sel.y0 > 0.01) st.selection.push(sel);
      drawSelections();
      updateSelBar();
    };
    wrap.addEventListener("pointerup", end);
    wrap.addEventListener("pointercancel", function () { if (box) box.remove(); start = box = null; });
  }

  function drawSelections() {
    if (!st) return;
    st.pages.forEach(function (w) { w.querySelectorAll(".hsv-selbox:not(.hsv-drawing)").forEach(function (b) { b.remove(); }); });
    if (st.view !== "original") return;
    st.selection.forEach(function (s, i) {
      var w = st.pages[s.pagina - 1];
      if (!w) return;
      var b = document.createElement("div");
      if (s.x != null) {                     // nota isolada
        b.className = "hsv-selbox hsv-selnota";
        b.style.left = (s.x * 100) + "%"; b.style.top = (s.y * 100) + "%";
        b.innerHTML = "<span>" + (i + 1) + "</span>";
        w.appendChild(b);
        return;
      }
      b.className = "hsv-selbox";
      b.style.left = (s.x0 * 100) + "%"; b.style.top = (s.y0 * 100) + "%";
      b.style.width = ((s.x1 - s.x0) * 100) + "%"; b.style.height = ((s.y1 - s.y0) * 100) + "%";
      b.innerHTML = '<span>Trecho ' + (i + 1) + "</span>";
      w.appendChild(b);
    });
  }

  // ------------------------------------------------------------------ estado vazio / carregar partitura

  function emptyState() {
    var o = st.opts;
    $("#hsv-count").textContent = "–";
    var body = $("#hsv-body");
    body.innerHTML = '<div class="hsv-empty"><h3>Primeiro, a partitura</h3>' +
      "<p>Carregue a partitura da música (PDF ou fotografia). Depois pode ver, seleccionar o trecho e pedir o dedilhado. " +
      "Fica guardada no HERMES (aparece no tablet, no telemóvel e no PC); o original nunca é alterado.</p>" +
      (o.allowUpload !== false ? '<label class="hsv-upload"><input type="file" id="hsv-file" accept="application/pdf,.pdf,image/*">' +
        "<b>Carregar a partitura</b><span>PDF ou fotografia</span></label>" : "") +
      (o.external ? '<p class="hsv-ext">Fonte externa: <a href="' + esc(o.external.url) + '" target="_blank" rel="noopener">' +
        esc(o.external.label || o.external.url) + " ↗</a><br><small>Abre noutro separador. O HERMES não descarrega " +
        "partituras de sites que exigem aceitar avisos legais.</small></p>" : "") + "</div>";
    var f = $("#hsv-file");
    if (f) f.onchange = function (e) { var file = e.target.files[0]; if (file) setOriginal(file); };
  }

  function setOriginal(file) {
    var kind = /^image\//.test(file.type) ? "image" : "pdf";
    st.versions.original = { blob: file, name: file.name, kind: kind };
    st.selection = [];
    if (st.opts.storeKey && window.HERMES_STORE) {
      window.HERMES_STORE.putScore(st.opts.storeKey, "original", file, { name: file.name, kind: kind }).catch(function () {});
    }
    if (st.opts.storeKey && kind === "pdf") {   // também no servidor: fica no tablet E no telemóvel
      fetch("/api/biblioteca?id=" + encodeURIComponent(idServidor(st.opts.storeKey)), { method: "POST",
        headers: { "Content-Type": "application/pdf" }, body: file }).catch(function () {});
    }
    show("original");
  }

  function currentBlob(ver) {
    if (ver.blob) return Promise.resolve(ver.blob);
    return fetch(ver.url).then(function (r) { if (!r.ok) throw new Error("PDF indisponível (" + r.status + ")"); return r.blob(); });
  }

  function download() {
    var ver = st && st.versions[st.view];
    if (!ver) return;
    var name = ver.name || (st.view === "original" ? "partitura.pdf" : "partitura_dedilhado.pdf");
    currentBlob(ver).then(function (b) {
      var a = document.createElement("a");
      a.href = URL.createObjectURL(b);
      a.download = name;
      document.body.appendChild(a);
      a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 4000);
    }).catch(function (e) { $("#hsv-fstatus").textContent = e.message; });
  }

  // ------------------------------------------------------------------ pedir o dedilhado

  function runFingering() {
    var ver = st.versions.original;
    var fs = $("#hsv-fstatus");
    if (!ver) { fs.textContent = "Carregue primeiro a partitura."; return; }
    if (!window.HermesDedilhado) { fs.textContent = "Motor de dedilhado indisponível nesta página."; return; }
    var what = $("#hsv-pages").value, paginas = "", trecho = "";
    if (what === "cur") paginas = String(st.cur);
    else if (what === "range" && st.page) paginas = st.page + (st.pageEnd ? "-" + st.pageEnd : "");
    else if (what === "sel") {
      if (!st.selection.length) { fs.textContent = "Marque primeiro o trecho com «✂ Seleccionar trecho»."; return; }
      trecho = JSON.stringify(st.selection);
    }
    var variantes = [];
    if ($("#hsv-v-conf").checked) variantes.push("confortavel");
    if ($("#hsv-v-esc").checked) variantes.push("escola");
    if (!variantes.length) { fs.textContent = "Escolha pelo menos uma proposta."; return; }
    var go = $("#hsv-go");
    go.disabled = true;
    setSelecting(false);
    fs.innerHTML = '<span class="hd-spin"></span> A analisar a música e a calcular as propostas… (20–90 s)';
    var ctx = st.opts.context || {};
    var mySt = st;
    currentBlob(ver).then(function (b) {
      var f = b.name ? b : new File([b], ver.name || "partitura.pdf", { type: b.type || "application/pdf" });
      return window.HermesDedilhado.request({ files: [f], paginas: ver.kind === "image" ? "" : paginas, trecho: trecho,
        variantes: variantes.join(","), epoca: $("#hsv-epoca").value, cordas: $("#hsv-cordas").value,
        contexto: [ctx.concertId, ctx.sessionId].filter(Boolean).join("/") });
    }).then(function (res) {
      if (st !== mySt) return;
      if (res.info.ok === false) {
        fs.textContent = "Não foi possível anotar: " + (res.info.mensagem || "");
        (res.variants || []).forEach(function (v) { addVersion("erro", { blob: v.blob, name: v.name, info: v.info, label: "Explicação" }); });
        return show("erro");
      }
      (res.variants || []).forEach(function (v) {
        addVersion(v.id, { blob: v.blob, name: v.name, info: v.info, label: v.label, description: v.description });
        if (st.opts.storeKey && window.HERMES_STORE) {
          window.HERMES_STORE.putScore(st.opts.storeKey, "anotado:" + v.id, v.blob,
            { name: v.name, info: v.info, label: v.label }).catch(function () {});
        }
      });
      if (ctx.sessionId && window.HERMES_STORE) {
        window.HERMES_STORE.addEvidence({ concertId: ctx.concertId, sessionId: ctx.sessionId, step: "dedilhado",
          kind: "dedilhado_gerado", source: "hermes",
          note: (res.variants || []).map(function (v) { return v.label + ": " + ((v.info.validacao && v.info.validacao.label) || ""); }).join(" | ") });
      }
      fs.textContent = (res.variants || []).length + " proposta(s) gerada(s).";
      $("#hsv-fpanel").hidden = true;
      show(res.variants[0].id);
      if (typeof st.opts.onFingering === "function") st.opts.onFingering(res);
    }).catch(function (e) {
      fs.textContent = String(e && e.message) === "sem servidor"
        ? "O motor de dedilhado não está ligado. Veja «🎻 Fazer dedilhado» no topo → «Como ligar o motor»."
        : "Falhou: " + (e && e.message ? e.message : e);
    }).then(function () { go.disabled = false; });
  }

  // Plano de estudo: «música inteira» ou «só o trecho» (com trecho, SÓ o trecho é analisado)
  function runPlan(mode) {
    var ps = $("#hsv-pstatus"), ver = st && st.versions.original;
    if (!ver) { ps.textContent = "Carregue primeiro a partitura."; return; }
    if (mode === "trecho" && !st.selection.length) {
      if (st.view !== "original") show("original");
      setSelecting(true);
      ps.textContent = "Marque o trecho arrastando sobre a partitura e carregue outra vez em «Só um trecho».";
      return;
    }
    if (!window.HERMES_PLANO) { ps.textContent = "Módulo do plano indisponível."; return; }
    ps.innerHTML = '<span class="hd-spin"></span> A analisar ' + (mode === "trecho" ? "o trecho" : "a música") + "…";
    setSelecting(false);
    var sel = mode === "trecho" ? st.selection.slice() : null, mySt = st;
    currentBlob(ver).then(function (b) {
      var f = b.name ? b : new File([b], ver.name || "partitura.pdf", { type: b.type || "application/pdf" });
      return window.HERMES_PLANO.run({ file: f, trecho: sel, title: st.opts.title });
    }).then(function (ok) { if (st === mySt) ps.textContent = ok ? "Plano gerado." : ""; })
      .catch(function (e) {
        ps.textContent = String(e && e.message) === "sem servidor"
          ? "O Plano de estudo precisa do motor do HERMES no PC, que está desligado (veja o botão vermelho «Motor desligado»). O áudio do trecho funciona sem ele: «✂ Seleccionar trecho»." : "Falhou: " + (e && e.message || e);
      });
  }

  // 09/12: estudo do trecho na mesma aba (análise, como estudar, áudio, vozes, nota pedal)
  function ouvirPagina() {                      // a página visível da lição, só a faixa da lição
    if (!st) return;
    var z = st.zone && !st.full ? st.zone : null, p = st.cur || st.page || 1;
    if (z && (p < z.page || p > (z.pageEnd || z.page))) p = z.page;
    estudar({ pagina: p, x0: 0, x1: 1, y0: z && p === z.page ? z.y0 : 0, y1: z && p === (z.pageEnd || z.page) ? z.y1 : 1 });
  }

  function estudar(sel) {
    if (!st || !sel) return;
    if (!st.doc) { st.pendEstudo = sel; return; }
    if (!window.HermesEstudo) { alert("O módulo de estudo não carregou."); return; }
    setSelecting(false);
    window.HermesEstudo.abrir({
      doc: st.doc, sel: sel, titulo: st.opts.title, url: st.urlPdf, chave: st.opts.storeKey || st.opts.title,
      dentro: $("#hv-viewer") || document.body,
      onDedilhado: st.opts.allowFingering === false ? null : function () {
        if (!st.selection.some(function (s) { return s === sel; }) && (sel.x1 - sel.x0) < 1) st.selection.push(sel);
        dedilharSel();
      },
      onPlano: window.HERMES_PLANO ? function () {
        if (!st.selection.length) st.selection.push(sel);
        $("#hsv-ppanel").hidden = false; runPlan("trecho");
      } : null
    });
  }

  function dedilharSel() {
    if (!st) return;
    $("#hsv-fpanel").hidden = false;
    if (st.selection.length) $("#hsv-pages").value = "sel";
    runFingering();
  }

  window.HERMES_VIEWER = { open: open, close: close, isOpen: function () { return !!st; }, estudar: function (s) { estudar(s); } };
})();
