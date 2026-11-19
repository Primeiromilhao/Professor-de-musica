/* HERMES — Visualizador de partituras (dentro do HERMES, compatível com GitHub Pages).
 *
 * VER PARTITURA  -> abre aqui, sem descarregar nem sair da página.
 * BAIXAR PDF     -> acção separada e explícita.
 * ORIGINAL / ANOTADO -> duas versões guardadas lado a lado; o original nunca é alterado.
 *
 * HERMES_VIEWER.open({
 *   title, subtitle,
 *   original:  { url | blob, name, kind: "pdf" | "image" } | null,
 *   annotated: { blob, name, info } | null,
 *   page, pageEnd,             // foco (ex.: páginas da lição)
 *   rangeLabel,                // ex.: "Lição: pp. 7–14"
 *   storeKey,                  // ex.: "obra:RIEDING_OP35" -> guarda original/anotado neste navegador
 *   context: { concertId, sessionId, label },   // para o motor e para as evidências
 *   external: { url, label },  // página externa (ex.: IMSLP) quando não há cópia local
 *   allowUpload, allowFingering, show: "original" | "anotado", returnLabel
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
      '<div class="hsv-tabs" role="tablist"><button type="button" data-v="original" class="active">Original</button>' +
      '<button type="button" data-v="anotado" disabled>Com dedilhado</button></div></header>' +
      '<div class="hsv-bar">' +
      '<div class="hsv-nav"><button type="button" id="hsv-prev" aria-label="Página anterior">‹</button>' +
      '<label>p. <input id="hsv-page" type="number" min="1" value="1" inputmode="numeric"> / <span id="hsv-count">–</span></label>' +
      '<button type="button" id="hsv-next" aria-label="Página seguinte">›</button>' +
      '<button type="button" id="hsv-range" class="hsv-chip" hidden></button></div>' +
      '<div class="hsv-zoom"><button type="button" id="hsv-zout" aria-label="Reduzir">−</button>' +
      '<button type="button" id="hsv-zfit">Ajustar</button><button type="button" id="hsv-zin" aria-label="Ampliar">+</button></div>' +
      '<div class="hsv-actions"><button type="button" id="hsv-fing" class="hsv-primary">🎻 Fazer dedilhado</button>' +
      '<button type="button" id="hsv-dl">⬇ Baixar PDF</button></div></div>' +
      '<div id="hsv-fpanel" class="hsv-fpanel" hidden>' +
      '<label>Páginas a anotar <select id="hsv-pages"><option value="">Todas</option><option value="cur">Só esta página</option>' +
      '<option value="range" hidden>Páginas do trecho/lição</option></select></label>' +
      '<label>Estilo <select id="hsv-perfil"><option value="pedagogico">Pedagógico</option><option value="tecnico">Técnico</option>' +
      '<option value="cantabile">Cantabile</option><option value="concerto">Concerto</option></select></label>' +
      '<button type="button" id="hsv-go" class="hsv-primary">Gerar proposta</button>' +
      '<span id="hsv-fstatus" class="hsv-fstatus" aria-live="polite"></span></div>' +
      '<div id="hsv-valid" class="hsv-valid" hidden></div>' +
      '<main id="hsv-body" class="hsv-body" tabindex="0"></main>';
    document.body.appendChild(el);
    $("#hsv-back").onclick = close;
    el.querySelectorAll(".hsv-tabs button").forEach(function (b) { b.onclick = function () { show(b.dataset.v); }; });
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
    document.addEventListener("keydown", function (e) {
      if (el.hidden) return;
      if (e.key === "Escape") close();
      if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;
      if (e.key === "ArrowRight" || e.key === "PageDown") goto(st.cur + 1);
      if (e.key === "ArrowLeft" || e.key === "PageUp") goto(st.cur - 1);
    });
    return el;
  }

  function open(opts) {
    var el = build();
    st = { opts: opts || {}, versions: { original: null, anotado: null }, view: "original", doc: null, pages: [],
      cur: 1, scale: null, page: opts.page || null, pageEnd: opts.pageEnd || null, token: 0 };
    if (opts.original) st.versions.original = opts.original;
    if (opts.annotated) st.versions.anotado = opts.annotated;
    $("#hsv-title").textContent = opts.title || "Partitura";
    $("#hsv-sub").textContent = opts.subtitle || "";
    $("#hsv-back span").textContent = opts.returnLabel || "Voltar ao HERMES";
    var rb = $("#hsv-range");
    if (st.page) {
      rb.hidden = false;
      rb.textContent = opts.rangeLabel || ("pp. " + st.page + (st.pageEnd ? "–" + st.pageEnd : ""));
      $("#hsv-pages option[value=range]").hidden = false;
    } else { rb.hidden = true; $("#hsv-pages option[value=range]").hidden = true; }
    $("#hsv-fing").hidden = opts.allowFingering === false;
    $("#hsv-fpanel").hidden = true;
    $("#hsv-valid").hidden = true;
    $("#hsv-fstatus").textContent = "";
    el.hidden = false;
    document.body.classList.add("hsv-lock");
    var pre = opts.storeKey && window.HERMES_STORE ? Promise.all([
      st.versions.original ? null : window.HERMES_STORE.getScore(opts.storeKey, "original"),
      st.versions.anotado ? null : window.HERMES_STORE.getScore(opts.storeKey, "anotado")
    ]) : Promise.resolve([null, null]);
    return pre.then(function (r) {
      if (r[0]) st.versions.original = { blob: r[0].blob, name: r[0].meta.name, kind: r[0].meta.kind || "pdf", stored: true };
      if (r[1]) st.versions.anotado = { blob: r[1].blob, name: r[1].meta.name, info: r[1].meta.info, stored: true };
      return show(opts.show && st.versions[opts.show] ? opts.show : (st.versions.original ? "original" : (st.versions.anotado ? "anotado" : "original")));
    });
  }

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

  function setTabs() {
    var tabs = document.querySelectorAll("#hv-viewer .hsv-tabs button");
    tabs.forEach(function (b) {
      b.classList.toggle("active", b.dataset.v === st.view);
      b.disabled = !st.versions[b.dataset.v];
      b.setAttribute("aria-selected", b.dataset.v === st.view ? "true" : "false");
    });
    $("#hsv-dl").disabled = !st.versions[st.view];
    $("#hsv-fing").disabled = !st.versions.original;
    var v = st.versions.anotado && st.versions.anotado.info;
    var box = $("#hsv-valid");
    if (st.view === "anotado" && v && window.HermesDedilhado) {
      box.innerHTML = window.HermesDedilhado.validationHtml(v);
      box.hidden = !box.innerHTML;
    } else box.hidden = true;
  }

  function show(view) {
    st.view = view;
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
      return layoutPages(doc.numPages).then(function () { goto(st.page || 1, true); });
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
        wrap.innerHTML = '<span class="hsv-pnum">' + i + "</span>";
        body.appendChild(wrap);
        st.pages.push(wrap);
      }
      if (obs) obs.disconnect();
      obs = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) {
          if (en.isIntersecting) renderPage(parseInt(en.target.dataset.page, 10));
        });
        var vis = entries.filter(function (e) { return e.isIntersecting; });
        if (vis.length) updateCur();
      }, { root: body, rootMargin: "600px 0px" });
      st.pages.forEach(function (p) { obs.observe(p); });
      body.onscroll = updateCur;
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
      return pg.render({ canvasContext: c.getContext("2d"), viewport: vp }).promise.then(function () {
        if (tok !== st.token) return;
        var old = wrap.querySelector("canvas");
        if (old) old.remove();
        wrap.insertBefore(c, wrap.firstChild);
      });
    }).catch(function () { wrap.dataset.rendered = ""; });
  }

  function renderImages(ver, tok) {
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
    for (var i = 0; i < st.pages.length; i++) { if (st.pages[i].offsetTop <= top) cur = i + 1; }
    st.cur = cur;
    $("#hsv-page").value = cur;
  }

  function goto(n, instant) {
    if (!st || !st.pages.length) return;
    n = Math.max(1, Math.min(st.pages.length, n));
    st.cur = n;
    $("#hsv-page").value = n;
    var body = $("#hsv-body");
    body.scrollTo({ top: st.pages[n - 1].offsetTop - 8, behavior: instant ? "auto" : "smooth" });
    renderPage(n);
  }

  function zoom(f) {
    st.scale = Math.max(0.3, Math.min(4, (st.scale || 1) * f));
    rerender();
  }
  function rerender() {
    if (!st.doc) return;
    var cur = st.cur;
    layoutPages(st.doc.numPages).then(function () { goto(cur, true); });
  }

  function emptyState() {
    var o = st.opts;
    $("#hsv-count").textContent = "–";
    var body = $("#hsv-body");
    body.innerHTML = '<div class="hsv-empty"><h3>Partitura ainda não está no acervo do HERMES</h3>' +
      "<p>Para estudar esta obra aqui dentro, carregue a sua edição. Fica guardada só neste navegador, " +
      "separada da versão com dedilhado.</p>" +
      (o.allowUpload !== false ? '<label class="hsv-upload"><input type="file" id="hsv-file" accept="application/pdf,.pdf,image/*">' +
        "<b>Carregar a minha partitura</b><span>PDF ou fotografia</span></label>" : "") +
      (o.external ? '<p class="hsv-ext">Fonte externa: <a href="' + esc(o.external.url) + '" target="_blank" rel="noopener">' +
        esc(o.external.label || o.external.url) + " ↗</a><br><small>Abre noutro separador. O HERMES não descarrega " +
        "partituras de sites que exigem aceitar avisos legais.</small></p>" : "") + "</div>";
    var f = $("#hsv-file");
    if (f) f.onchange = function (e) { var file = e.target.files[0]; if (file) setOriginal(file); };
  }

  function setOriginal(file) {
    var kind = /^image\//.test(file.type) ? "image" : "pdf";
    st.versions.original = { blob: file, name: file.name, kind: kind };
    if (st.opts.storeKey && window.HERMES_STORE) {
      window.HERMES_STORE.putScore(st.opts.storeKey, "original", file, { name: file.name, kind: kind }).catch(function () {});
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
    var name = ver.name || (st.view === "anotado" ? "partitura_dedilhado.pdf" : "partitura.pdf");
    currentBlob(ver).then(function (b) {
      var a = document.createElement("a");
      a.href = URL.createObjectURL(b);
      a.download = name;
      document.body.appendChild(a);
      a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 4000);
    }).catch(function (e) { $("#hsv-fstatus").textContent = e.message; });
  }

  function pagesSpec() {
    var v = $("#hsv-pages").value;
    if (v === "cur") return String(st.cur);
    if (v === "range" && st.page) return st.page + (st.pageEnd ? "-" + st.pageEnd : "");
    return "";
  }

  function runFingering() {
    var ver = st.versions.original;
    var fs = $("#hsv-fstatus");
    if (!ver) { fs.textContent = "Carregue primeiro a partitura."; return; }
    if (!window.HermesDedilhado) { fs.textContent = "Motor de dedilhado indisponível nesta página."; return; }
    var go = $("#hsv-go");
    go.disabled = true;
    fs.innerHTML = '<span class="hd-spin"></span> A calcular a proposta… (10–60 s)';
    var ctx = st.opts.context || {};
    var mySt = st;
    currentBlob(ver).then(function (b) {
      var f = b.name ? b : new File([b], ver.name || "partitura.pdf", { type: b.type || "application/pdf" });
      return window.HermesDedilhado.request({ files: [f], perfil: $("#hsv-perfil").value,
        paginas: ver.kind === "image" ? "" : pagesSpec(),
        contexto: [ctx.concertId, ctx.sessionId].filter(Boolean).join("/") });
    }).then(function (res) {
      if (st !== mySt) return;
      st.versions.anotado = { blob: res.blob, name: res.name, info: res.info };
      if (st.opts.storeKey && window.HERMES_STORE) {
        window.HERMES_STORE.putScore(st.opts.storeKey, "anotado", res.blob, { name: res.name, info: res.info }).catch(function () {});
      }
      if (ctx.sessionId && window.HERMES_STORE) {
        window.HERMES_STORE.addEvidence({ concertId: ctx.concertId, sessionId: ctx.sessionId, step: "dedilhado",
          kind: "dedilhado_gerado", source: "hermes",
          note: (res.info.validacao && res.info.validacao.label) || (res.info.ok === false ? "falhou: " + res.info.mensagem : "") });
      }
      fs.textContent = res.info.ok === false ? "Não foi possível anotar: " + (res.info.mensagem || "") : "Proposta gerada.";
      $("#hsv-fpanel").hidden = res.info.ok !== false;
      show("anotado");
      if (typeof st.opts.onFingering === "function") st.opts.onFingering(res);
    }).catch(function (e) {
      fs.textContent = String(e && e.message) === "sem servidor"
        ? "O servidor de dedilhados não está ligado (veja «🎻 Fazer dedilhado» no topo → Servidor de dedilhados)."
        : "Falhou: " + (e && e.message ? e.message : e);
    }).then(function () { go.disabled = false; });
  }

  window.HERMES_VIEWER = { open: open, close: close, isOpen: function () { return !!st; } };
})();
