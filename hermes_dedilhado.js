/* HERMES — Fazer dedilhado (PDF / foto / link -> PDF anotado) */
(function () {
  "use strict";
  var KEY = "hermesDedilhadoServidor";
  var state = { tab: "pdf", files: [], base: null, blobUrl: null };

  function lsGet() { try { return localStorage.getItem(KEY) || ""; } catch (e) { return ""; } }
  function lsSet(v) { try { localStorage.setItem(KEY, v); } catch (e) {} }
  function el(html) { var d = document.createElement("div"); d.innerHTML = html.trim(); return d.firstChild; }
  function $(s) { return document.querySelector(s); }

  function candidates() {
    var list = [];
    if (window.HERMES_DEDILHADO_API) list.push(window.HERMES_DEDILHADO_API);
    var saved = lsGet();
    if (saved) list.push(saved);
    if (location.protocol.indexOf("http") === 0) list.push(location.origin);
    list.push("http://localhost:8000");
    return list.filter(function (v, i, a) { return v && a.indexOf(v) === i; })
      .map(function (v) { return v.replace(/\/+$/, ""); });
  }

  function ping(base) {
    var ctl = new AbortController();
    var t = setTimeout(function () { ctl.abort(); }, 3500);
    return fetch(base + "/api/saude", { signal: ctl.signal })
      .then(function (r) { clearTimeout(t); if (!r.ok) throw 0; return r.json(); })
      .then(function (j) { if (!j.ok) throw 0; return base; });
  }

  function findServer() {
    var list = candidates();
    var i = 0;
    function next() {
      if (i >= list.length) return Promise.reject();
      var b = list[i++];
      return ping(b).catch(next);
    }
    return next();
  }

  function buildBar() {
    if ($("#hd-bar")) return;
    var bar = el('<div id="hd-bar" class="hd-bar"><div class="hd-bar-text"><b>Dedilhado automático</b>' +
      '<span>Envie a partitura (PDF, foto ou link) e receba o PDF com dedilhados, cordas, posições e arcadas.</span></div>' +
      '<button id="hd-open" class="hd-big" type="button">🎻 Fazer dedilhado</button></div>');
    document.body.insertBefore(bar, document.body.firstChild);
    $("#hd-open").addEventListener("click", openModal);
  }

  function buildModal() {
    if ($("#hd-modal")) return;
    var m = el(
      '<div id="hd-modal" class="hd-modal" role="dialog" aria-modal="true" aria-labelledby="hd-title" hidden>' +
      '<div class="hd-box">' +
      '<button class="hd-close" type="button" aria-label="Fechar">×</button>' +
      '<h2 id="hd-title">Fazer dedilhado</h2>' +
      '<p class="hd-sub">Escolha como entrega a partitura. A resposta é sempre um PDF para baixar.</p>' +
      '<div class="hd-tabs" role="tablist">' +
      '<button type="button" data-tab="pdf" class="active">📄 PDF</button>' +
      '<button type="button" data-tab="foto">📷 Foto</button>' +
      '<button type="button" data-tab="link">🔗 Link</button></div>' +
      '<div class="hd-pane" data-pane="pdf"><label class="hd-drop" id="hd-drop-pdf">' +
      '<input type="file" accept="application/pdf,.pdf" id="hd-file-pdf">' +
      '<b>Escolher PDF</b><span>ou arrastar o ficheiro para aqui</span></label></div>' +
      '<div class="hd-pane" data-pane="foto" hidden><label class="hd-drop" id="hd-drop-foto">' +
      '<input type="file" accept="image/*" multiple id="hd-file-foto">' +
      '<b>Tirar foto ou escolher imagens</b><span>Uma foto por página, de frente, com boa luz</span></label></div>' +
      '<div class="hd-pane" data-pane="link" hidden><label class="hd-field">Endereço do PDF ou da página que o contém' +
      '<input type="url" id="hd-url" placeholder="https://.../partitura.pdf" autocomplete="off"></label>' +
      '<small>Se for uma página web, o sistema procura o PDF dentro dela e descarrega-o.</small></div>' +
      '<div id="hd-chosen" class="hd-chosen"></div>' +
      '<label class="hd-field">Estilo do dedilhado<select id="hd-perfil">' +
      '<option value="pedagogico">Pedagógico — seguro e estável</option>' +
      '<option value="tecnico">Técnico — económico e rápido</option>' +
      '<option value="cantabile">Cantabile — homogéneo e expressivo</option>' +
      '<option value="concerto">Concerto — projecção e performance</option></select></label>' +
      '<button id="hd-go" class="hd-big hd-go" type="button">Fazer dedilhado</button>' +
      '<div id="hd-status" class="hd-status" aria-live="polite"></div>' +
      '<div id="hd-result" class="hd-result" hidden></div>' +
      '<details class="hd-server"><summary>Servidor de dedilhados</summary>' +
      '<p id="hd-server-state">A verificar…</p>' +
      '<label class="hd-field">Endereço do servidor<input id="hd-server-url" type="url" placeholder="http://localhost:8000"></label>' +
      '<button type="button" id="hd-server-save" class="hd-small">Guardar e testar</button>' +
      '<p class="hd-help">O motor corre em Python. No computador, dentro da pasta do projecto: ' +
      '<code>pip install -r requirements.txt</code> e <code>python -m violin_annotator.server</code>, ' +
      'e abra <code>http://localhost:8000</code>.</p></details>' +
      '</div></div>');
    document.body.appendChild(m);
    m.addEventListener("click", function (e) { if (e.target === m) closeModal(); });
    m.querySelector(".hd-close").addEventListener("click", closeModal);
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !m.hidden) closeModal(); });
    m.querySelectorAll(".hd-tabs button").forEach(function (b) {
      b.addEventListener("click", function () { setTab(b.getAttribute("data-tab")); });
    });
    $("#hd-file-pdf").addEventListener("change", function (e) { setFiles(e.target.files); });
    $("#hd-file-foto").addEventListener("change", function (e) { setFiles(e.target.files); });
    ["pdf", "foto"].forEach(function (k) {
      var d = $("#hd-drop-" + k);
      d.addEventListener("dragover", function (e) { e.preventDefault(); d.classList.add("over"); });
      d.addEventListener("dragleave", function () { d.classList.remove("over"); });
      d.addEventListener("drop", function (e) { e.preventDefault(); d.classList.remove("over"); setFiles(e.dataTransfer.files); });
    });
    $("#hd-go").addEventListener("click", submit);
    $("#hd-server-save").addEventListener("click", function () {
      var v = $("#hd-server-url").value.trim();
      lsSet(v);
      checkServer();
    });
  }

  function setTab(t) {
    state.tab = t;
    state.files = [];
    $("#hd-chosen").textContent = "";
    document.querySelectorAll("#hd-modal .hd-tabs button").forEach(function (b) {
      b.classList.toggle("active", b.getAttribute("data-tab") === t);
    });
    document.querySelectorAll("#hd-modal .hd-pane").forEach(function (p) {
      p.hidden = p.getAttribute("data-pane") !== t;
    });
  }

  function setFiles(list) {
    state.files = Array.prototype.slice.call(list || []);
    $("#hd-chosen").textContent = state.files.length
      ? "Seleccionado: " + state.files.map(function (f) { return f.name; }).join(", ") : "";
  }

  function status(msg, kind) {
    var s = $("#hd-status");
    s.className = "hd-status" + (kind ? " " + kind : "");
    s.innerHTML = msg;
  }

  function checkServer() {
    var st = $("#hd-server-state");
    st.textContent = "A verificar…";
    return findServer().then(function (b) {
      state.base = b;
      st.innerHTML = "Ligado a <code>" + b + "</code>.";
      $("#hd-server-url").value = b;
      return b;
    }).catch(function () {
      state.base = null;
      st.innerHTML = "<b>Servidor de dedilhados não encontrado.</b>";
      $(".hd-server").open = true;
      throw new Error("sem servidor");
    });
  }

  function openModal() {
    buildModal();
    var m = $("#hd-modal");
    m.hidden = false;
    document.body.classList.add("hd-lock");
    $("#hd-result").hidden = true;
    status("");
    checkServer().catch(function () {});
  }

  function closeModal() {
    $("#hd-modal").hidden = true;
    document.body.classList.remove("hd-lock");
  }

  function decodeResumo(h) {
    if (!h) return null;
    try {
      var bin = atob(h);
      var bytes = new Uint8Array(bin.length);
      for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      return JSON.parse(new TextDecoder().decode(bytes));
    } catch (e) { return null; }
  }

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  /* Pedido programático ao motor (usado pela janela, pelo visualizador e pelas sessões).
   * opts: { files: [File|Blob], url: "", perfil, paginas: "7-14", contexto: "RIEDING_OP35/R35-A" }
   * Devolve { blob, name, info } — info.validacao traz o estado do dedilhado. */
  function request(opts) {
    var fd = new FormData();
    fd.append("perfil", opts.perfil || "pedagogico");
    if (opts.paginas) fd.append("paginas", opts.paginas);
    if (opts.contexto) fd.append("contexto", opts.contexto);
    if (opts.url) fd.append("url", opts.url);
    (opts.files || []).forEach(function (f, i) {
      fd.append("ficheiro", f, f.name || ("partitura" + (i ? "_" + i : "") + ".pdf"));
    });
    var ready = state.base ? Promise.resolve(state.base) : findServer().then(function (b) { state.base = b; return b; })
      .catch(function () { throw new Error("sem servidor"); });
    return ready.then(function (base) {
      return fetch(base + "/api/dedilhado", { method: "POST", body: fd });
    }).then(function (r) {
      if (!r.ok) return r.json().then(function (j) { throw new Error(j.erro || ("erro " + r.status)); });
      var info = decodeResumo(r.headers.get("X-Resumo")) || {};
      var cd = r.headers.get("Content-Disposition") || "";
      var m = /filename="([^"]+)"/.exec(cd);
      var name = m ? m[1] : "partitura_dedilhado.pdf";
      return r.blob().then(function (b) { return { blob: b, info: info, name: name }; });
    });
  }

  function validationHtml(info) {
    var v = info && info.validacao;
    if (!v || !v.label) return "";
    var src = v.source ? esc(v.source.work || "") + (v.source.edition ? " — " + esc(v.source.edition) : "") +
      " [" + esc(v.source.license || "") + "]" : "nenhuma referência encontrada";
    var lim = (v.limitations || []).map(function (l) { return "<li>" + esc(l) + "</li>"; }).join("");
    return '<div class="hd-valid ' + (v.status === "NAO_VALIDADO" ? "nv" : "pc") + '"><b>' + esc(v.label) + "</b>" +
      "<span>Fonte: " + src + "</span>" +
      (v.referenced_notes ? "<span>Referência em " + v.referenced_notes + " de " + v.total_notes +
        " notas; coincide em " + v.agreeing_notes + ".</span>" : "<span>Todas as " + v.total_notes + " notas foram calculadas pelo motor.</span>") +
      (v.alternative ? "<span>Alternativa calculada: " + v.alternative.notes_different + " notas diferentes (custo +" +
        v.alternative.cost_delta + ").</span>" : "") +
      (lim ? "<details><summary>Limitações</summary><ul>" + lim + "</ul></details>" : "") + "</div>";
  }

  function submit() {
    var opts = { perfil: $("#hd-perfil").value, files: [] };
    if (state.tab === "link") {
      var u = $("#hd-url").value.trim();
      if (!/^https?:\/\//i.test(u)) { status("Cole um endereço que comece por http:// ou https://", "err"); return; }
      opts.url = u;
    } else {
      if (!state.files.length) { status(state.tab === "pdf" ? "Escolha o PDF da partitura." : "Escolha ou tire pelo menos uma foto.", "err"); return; }
      opts.files = state.files;
    }
    var go = $("#hd-go");
    go.disabled = true;
    $("#hd-result").hidden = true;
    status('<span class="hd-spin"></span> A ler a partitura e a calcular o dedilhado… (normalmente 10–60 segundos)');
    request(opts).then(function (res) {
      if (state.blobUrl) URL.revokeObjectURL(state.blobUrl);
      state.blobUrl = URL.createObjectURL(res.blob);
      state.last = res;
      var ok = res.info.ok !== false;
      var lines = (res.info.resumo || []).slice(0, 10).map(function (l) { return "<li>" + esc(l) + "</li>"; }).join("");
      var box = $("#hd-result");
      box.innerHTML = (ok ? '<p class="hd-ok">✓ Pronto! O PDF com a proposta de dedilhado está pronto.</p>'
        : '<p class="hd-warn">Não foi possível anotar: ' + esc(res.info.mensagem || "") + '<br>O PDF explica o motivo.</p>') +
        (ok ? validationHtml(res.info) : "") +
        '<button type="button" class="hd-big hd-view">👁 Ver no HERMES</button>' +
        '<a class="hd-big hd-download" href="' + state.blobUrl + '" download="' + esc(res.name) + '">⬇ Baixar PDF</a>' +
        (lines ? '<details><summary>Resumo da análise</summary><ul>' + lines + "</ul></details>" : "");
      box.hidden = false;
      box.querySelector(".hd-view").addEventListener("click", function () {
        if (!window.HERMES_VIEWER) return;
        var orig = (opts.files && opts.files[0] && /pdf$/i.test(opts.files[0].type || opts.files[0].name)) ? opts.files[0] : null;
        closeModal();
        window.HERMES_VIEWER.open({ title: "Partitura com dedilhado", subtitle: res.name,
          original: orig ? { blob: orig, name: orig.name, kind: "pdf" } : null,
          annotated: { blob: res.blob, name: res.name, info: res.info }, show: "anotado" });
      });
      status("");
    }).catch(function (e) {
      if (String(e && e.message) === "sem servidor") {
        status("O servidor de dedilhados não está ligado. Veja as instruções em «Servidor de dedilhados» abaixo.", "err");
        checkServer().catch(function () {});
      } else {
        status("Falhou: " + esc(e && e.message ? e.message : e), "err");
      }
    }).then(function () { go.disabled = false; });
  }

  function init() {
    buildBar();
    if (/[?&#]dedilhado\b/.test(location.href)) openModal();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
  window.HermesDedilhado = { open: openModal, request: request, findServer: findServer,
    validationHtml: validationHtml, esc: esc };
})();
