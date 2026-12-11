/* HERMES — Plano de estudo + professor que ouve (V1).
 * Partitura → «música inteira» ou «trecho» → relatório (mão esquerda, arco, postura) → exercícios exactos
 * (página verificada) → gravar/enviar o trecho → avaliação (nota errada, desafinada, baixa/alta, ritmo).
 */
(function () {
  "use strict";
  var KEY = "hermes.plano.ultimo";
  var cur = null, rec = null;

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function $(s, r) { return (r || document).querySelector(s); }
  function ul(items) { return items && items.length ? "<ul>" + items.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul>" : "<p class=\"hpl-muted\">—</p>"; }

  function open() {
    if (!window.HERMES_VIEWER) return;
    window.HERMES_VIEWER.open({ title: "Plano de estudo — a sua partitura", storeKey: "plano:atual", allowUpload: true,
      planMode: true, returnLabel: "Voltar ao HERMES" });
  }

  function run(o) {
    var fd = new FormData();
    fd.append("ficheiro", o.file, o.file.name || "partitura.pdf");
    if (o.trecho && o.trecho.length) fd.append("trecho", JSON.stringify(o.trecho));
    return window.HermesDedilhado.api("/api/plano", fd).then(function (res) {
      if (!res.ok) throw new Error(res.mensagem || "não foi possível analisar");
      res.title = o.title || "";
      cur = res;
      try { localStorage.setItem(KEY, JSON.stringify(res)); } catch (e) {}
      if (window.HERMES_VIEWER && window.HERMES_VIEWER.isOpen()) window.HERMES_VIEWER.close();
      render(res);
      return true;
    });
  }

  function stepHtml(p) {
    if (p.kind === "escala") {
      return '<li class="hpl-step"><b>' + esc(p.title) + '</b><span>' + esc(p.why) + '</span>' +
        '<a class="hpl-btn" href="' + esc(p.link) + '" target="_blank" rel="noopener">🎼 Abrir a escala</a></li>';
    }
    if (p.kind === "retorno") return '<li class="hpl-step"><b>' + esc(p.title) + "</b><span>" + esc(p.why) + "</span>" +
      '<button type="button" class="hpl-btn" data-act="partitura">👁 Ver a partitura</button></li>';
    if (p.status !== "OK") return '<li class="hpl-step hpl-pend"><b>Pendente — ' + esc(p.why) + "</b><span>" + esc(p.note) +
      (p.where ? " (" + esc(p.where) + ")" : "") + "</span></li>";
    return '<li class="hpl-step"><b>' + esc(p.methodLabel) + " · " + esc(p.exercise) + "</b><span>Porquê: " + esc(p.why) +
      (p.where ? " — " + esc(p.where) : "") + " · PDF p. " + esc(p.page) + (p.pageEnd ? "–" + esc(p.pageEnd) : "") +
      (p.verification === "VERIFIED_PDF_PAGE" ? " · página verificada" : "") + "</span>" +
      (p.zone ? "<span><b>Comece pelo n.º " + esc(p.zone.n) + "</b> (o primeiro desta secção, p. " + esc(p.zone.page) +
        "): o HERMES mostra só esse exercício.</span>" : "") +
      (p.how ? "<span>Como estudar: " + esc(p.how) + " <small>(nota do acervo HERMES)</small></span>" : "") +
      '<button type="button" class="hpl-btn" data-lesson="' + esc(p.lessonId) + '" data-method="' + esc(p.method) +
      '" data-zone="' + esc(p.zone ? JSON.stringify(p.zone) : "") + '" data-how="' + esc(p.how || "") +
      '">📖 ' + (p.zone ? "Ver só o n.º " + esc(p.zone.n) : "Ver este exercício") + "</button></li>";
  }

  function render(r) {
    var o = $("#hpl");
    if (!o) {
      o = document.createElement("div");
      o.id = "hpl";
      o.className = "hpl";
      o.setAttribute("role", "dialog");
      o.setAttribute("aria-modal", "true");
      document.body.appendChild(o);
    }
    var rep = r.report || {};
    o.innerHTML = '<div class="hpl-box"><header class="hpl-head"><div><small>HERMES · PLANO DE ESTUDO</small>' +
      "<h2>" + esc(r.title || r.name || "Partitura") + "</h2><p>" + (r.mode === "trecho" ? "Trecho seleccionado" : "Música inteira") +
      " · " + esc(r.measures) + " · " + esc(r.key) + " · " + r.notes_analysed + " notas · " + r.tempo_bpm + " bpm</p></div>" +
      '<button type="button" class="hpl-close" aria-label="Fechar">×</button></header>' +
      '<section class="hpl-grid"><div><h3>Mão esquerda</h3>' + ul(rep.mao_esquerda) + "</div>" +
      "<div><h3>Mão direita / arco</h3>" + ul(rep.mao_direita_arco) + "</div>" +
      "<div><h3>Postura / ombro</h3>" + ul(rep.postura_ombro) + '<p class="hpl-muted">' + esc(rep.nota_postura) + "</p></div></section>" +
      "<h3>Plano — por esta ordem</h3><ol class=\"hpl-steps\">" + (r.plan || []).map(stepHtml).join("") + "</ol>" +
      '<section class="hpl-eval"><h3>🎙 Professor que ouve</h3>' +
      "<p>Depois de estudar, toque o " + (r.mode === "trecho" ? "trecho" : "excerto") + " e envie a gravação. O HERMES compara com a partitura: " +
      "nota errada, desafinada, baixa/alta e ritmo — com tolerância humana.</p>" +
      '<div class="hpl-row"><button type="button" class="hpl-btn hpl-rec" id="hpl-rec">● Gravar</button>' +
      '<label class="hpl-btn">⬆ Enviar gravação<input type="file" accept="audio/*" id="hpl-file" hidden></label>' +
      '<span id="hpl-estado" aria-live="polite"></span></div><div id="hpl-res"></div></section></div>';
    o.hidden = false;
    o.querySelector(".hpl-close").onclick = function () { o.hidden = true; stopRec(true); };
    o.querySelectorAll("[data-lesson]").forEach(function (b) {
      b.onclick = function () {
        var T = window.HERMES_TRAINING_UI;
        if (!T) return;
        if (b.dataset.method === "HERMES_SEVCIK") T.openCustomBook(b.dataset.lesson);
        else T.openLesson(b.dataset.method, b.dataset.lesson, { sessionTitle: "Plano de estudo",
          zone: b.dataset.zone ? JSON.parse(b.dataset.zone) : null, how: b.dataset.how || null });
      };
    });
    var bp = o.querySelector('[data-act="partitura"]');
    if (bp) bp.onclick = function () { open(); };
    $("#hpl-rec").onclick = toggleRec;
    $("#hpl-file").onchange = function (e) { if (e.target.files[0]) evaluateBlob(e.target.files[0]); };
  }

  // ------------------------------------------------------------------ gravação → WAV mono 22 050 Hz → avaliação
  function toggleRec() {
    if (rec) return stopRec(false);
    var st = $("#hpl-estado");
    navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } })
      .then(function (stream) {
        var chunks = [];
        rec = new MediaRecorder(stream);
        rec.ondataavailable = function (e) { if (e.data.size) chunks.push(e.data); };
        rec.onstop = function () {
          stream.getTracks().forEach(function (t) { t.stop(); });
          var cancel = rec && rec._cancel;
          rec = null;
          $("#hpl-rec").textContent = "● Gravar";
          if (!cancel) evaluateBlob(new Blob(chunks, { type: chunks[0] ? chunks[0].type : "audio/webm" }));
        };
        rec.start();
        $("#hpl-rec").textContent = "■ Parar e avaliar";
        st.textContent = "A gravar… toque o trecho.";
      }).catch(function () { st.textContent = "Não foi possível usar o microfone (permissão?). Pode enviar um ficheiro."; });
  }
  function stopRec(cancel) { if (rec) { rec._cancel = !!cancel; rec.stop(); } }

  function toWav(buf) {
    var sr = 22050, len = Math.ceil(buf.duration * sr);
    var off = new OfflineAudioContext(1, len, sr), src = off.createBufferSource();
    src.buffer = buf; src.connect(off.destination); src.start();
    return off.startRendering().then(function (b) {
      var d = b.getChannelData(0), out = new DataView(new ArrayBuffer(44 + d.length * 2));
      var w = function (o, s) { for (var i = 0; i < s.length; i++) out.setUint8(o + i, s.charCodeAt(i)); };
      w(0, "RIFF"); out.setUint32(4, 36 + d.length * 2, true); w(8, "WAVE"); w(12, "fmt ");
      out.setUint32(16, 16, true); out.setUint16(20, 1, true); out.setUint16(22, 1, true); out.setUint32(24, sr, true);
      out.setUint32(28, sr * 2, true); out.setUint16(32, 2, true); out.setUint16(34, 16, true); w(36, "data");
      out.setUint32(40, d.length * 2, true);
      for (var i = 0; i < d.length; i++) out.setInt16(44 + i * 2, Math.max(-1, Math.min(1, d[i])) * 32767, true);
      return new Blob([out], { type: "audio/wav" });
    });
  }

  function evaluateBlob(blob) {
    var st = $("#hpl-estado"), plan = cur || JSON.parse(localStorage.getItem(KEY) || "null");
    if (!plan) { st.textContent = "Gere primeiro o plano."; return; }
    st.innerHTML = '<span class="hd-spin"></span> A ouvir e a analisar…';
    blob.arrayBuffer().then(function (ab) { return new (window.AudioContext || window.webkitAudioContext)().decodeAudioData(ab); })
      .then(toWav).then(function (wav) {
        var fd = new FormData();
        fd.append("ficheiro", wav, "gravacao.wav");
        fd.append("esperado", JSON.stringify(plan.expected));
        return window.HermesDedilhado.api("/api/avaliar", fd);
      }).then(function (r) {
        if (!r.ok) { st.textContent = "Não foi possível avaliar: " + (r.mensagem || ""); return; }
        st.textContent = "";
        showEval(r);
        if (window.HERMES_STORE) {
          var s = r.summary;
          window.HERMES_STORE.addEvidence({ kind: "avaliacao_automatica", step: "retorno", source: "hermes",
            note: (plan.title || plan.name || "") + " " + (plan.measures || "") + ": " + s.in_tune + "/" + s.expected +
              " afinadas, " + s.wrong + " erradas, " + s.out_of_tune + " desafinadas, " + s.slightly_off + " baixas/altas" });
        }
      }).catch(function (e) {
        st.textContent = String(e && e.message) === "sem servidor" ? "O motor do HERMES no PC está desligado (veja o botão vermelho «Motor desligado»)." : "Falhou: " + (e && e.message || e);
      });
  }

  function showEval(r) {
    var s = r.summary;
    $("#hpl-res").innerHTML = '<div class="hpl-chips">' +
      '<span class="ok">' + s.in_tune + "/" + s.expected + " afinadas</span>" +
      '<span class="bad">' + s.wrong + " erradas</span><span class=\"warn\">" + s.out_of_tune + " desafinadas</span>" +
      '<span class="soft">' + s.slightly_off + " baixas/altas</span><span class=\"soft\">" + s.missing + " em falta</span></div>" +
      "<h4>O que melhorar</h4>" + ul(r.melhorar) + "<h4>O que evoluir</h4>" + ul(r.evoluir) + "<h4>O que fazer</h4>" + ul(r.fazer) +
      '<p class="hpl-muted">' + esc(r.aviso) + " Ainda não avaliado: " + esc((r.nao_avaliado || []).join(", ")) + ".</p>";
  }

  window.HERMES_PLANO = { open: open, run: run, evaluateBlob: evaluateBlob };
})();
