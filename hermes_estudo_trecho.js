/* HERMES · Estudo do trecho (dentro do visualizador, na mesma aba)
   Selecionou o trecho → «🎯 Analisar e preparar estudo» → este painel:
     1) recorta o trecho do PDF a 300 DPI;  2) o Hermes lê as notas (Audiveris, no PC);
     3) análise (tonalidade, extensão/posição, cordas duplas, saltos, ritmo) + COMO ESTUDAR;
     4) áudio do trecho: violino lá=440, metrónomo, andamento, volume, repetir, contagem,
        vozes separadas (cima/baixo), nota pedal na tónica, nota de referência;
     5) atalhos: dedilhado e arcadas deste trecho · plano com exercícios (motor). */
(function () {
  "use strict";
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var painel = null;

  function chaveDe(o) { var s = o.sel; return "he:" + (o.chave || o.titulo || "") + ":" + s.pagina + ":" + [s.x0, s.x1, s.y0, s.y1].map(function (v) { return v.toFixed(3); }).join(","); }
  function lerGuardado(k) { try { return JSON.parse(localStorage.getItem(k) || "null"); } catch (e) { return null; } }
  // versão dos dados publicados (08_DADOS/livros_lidos): ao mudar, as notas guardadas dos livros são lidas de novo
  var VER_DADOS = "2026-12-11";
  function guardar(k, t) { try { localStorage.setItem(k, JSON.stringify({ notas: t.notas, tom: t.tom, audio: t.audio, ver: VER_DADOS })); } catch (e) {} }

  // 11/12 (Bruno): o trecho seleccionado vai para os Excertos particulares pelo bot do Telegram, que o transcreve
  // nota a nota e o publica com o mesmo som das Escalas. O site não guarda chaves: a imagem segue pela partilha do aparelho.
  function pedirExcerto(nome) {
    return confirm("Adicionar este trecho aos Excertos (modelo escala)?\n\n" + nome + "\n\nDepois toque em «📤 Enviar pelo Telegram» e escolha a conversa com o " +
                   "Executor (modo 🎻 Excertos Hermes). A Escola lê as notas e o excerto aparece na página «Excertos particulares» (por conferir).");
  }
  // mostra o trecho recortado e um botão para o partilhar (a partilha precisa de um toque fresco do Bruno)
  function mostrarEnvio(img, nome) {
    var velho = document.querySelector(".he-envio"); if (velho) velho.remove();
    var d = document.createElement("div");
    d.className = "he-envio";
    d.style.cssText = "position:fixed;inset:0;z-index:2147483002;background:rgba(0,0,0,.55);display:flex;align-items:center;justify-content:center;padding:16px";
    d.innerHTML = '<div style="background:#fff;border-radius:12px;max-width:760px;width:100%;padding:14px;font:15px/1.4 system-ui,sans-serif;color:#222">' +
      "<b>Enviar para os Excertos</b><div style=\"margin:4px 0 8px;color:#555\">" + esc(nome) + "</div>" +
      '<img alt="Trecho" src="' + img + '" style="max-width:100%;max-height:45vh;display:block;margin:0 auto 10px;border:1px solid #ddd">' +
      '<button type="button" class="he-envio-ok" style="background:#1f6f5c;color:#fff;border:0;border-radius:8px;padding:10px 16px;font-weight:700">📤 Enviar pelo Telegram</button> ' +
      '<button type="button" class="he-envio-nao" style="padding:10px 16px;border-radius:8px;border:1px solid #ccc;background:#fff">Cancelar</button>' +
      '<p style="font-size:13px;color:#666;margin:8px 0 0">Na partilha, escolha o Telegram → Executor (modo 🎻 Excertos Hermes). O nome vai na legenda.</p></div>';
    document.body.appendChild(d);
    d.querySelector(".he-envio-nao").onclick = function () { d.remove(); };
    d.querySelector(".he-envio-ok").onclick = function () {
      fetch(img).then(function (r) { return r.blob(); }).then(function (b) {
        var ficheiro = new File([b], nome.replace(/[^\w\-]+/g, "_").slice(0, 60) + ".jpg", { type: "image/jpeg" });
        if (navigator.canShare && navigator.canShare({ files: [ficheiro] })) {
          return navigator.share({ files: [ficheiro], title: nome, text: nome }).then(function () { d.remove(); }, function () {});
        }
        var a = document.createElement("a");          // PC sem partilha: guarda a imagem (só no clique do Bruno)
        a.href = URL.createObjectURL(b); a.download = ficheiro.name; document.body.appendChild(a); a.click(); a.remove();
        d.remove();
        alert("Este aparelho não partilha ficheiros. A imagem do trecho foi guardada: envie-a ao Executor no Telegram (modo 🎻 Excertos Hermes), " +
              "com o nome na legenda: «" + nome + "».");
      });
    };
  }
  function enviarExcerto(t, o) {
    if (!t.img) { alert("Espere o trecho aparecer e tente outra vez."); return; }
    var nome = (o.titulo || "Trecho") + " — p. " + o.sel.pagina;
    if (pedirExcerto(nome)) mostrarEnvio(t.img, nome);
  }
  function enviarDaPartitura(doc, sel, titulo) {
    var nome = (titulo || "Trecho") + " — p. " + sel.pagina;
    if (!pedirExcerto(nome)) return;
    recortar(doc, sel).then(function (img) { mostrarEnvio(img, nome); },
                            function (e) { alert("Não consegui recortar o trecho: " + (e && e.message || e)); });
  }
  function recortar(doc, s) {
    return doc.getPage(s.pagina).then(function (pg) {
      var vp = pg.getViewport({ scale: 300 / 72 });
      var c = document.createElement("canvas");
      c.width = Math.floor(vp.width); c.height = Math.floor(vp.height);
      var g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height);
      return pg.render({ canvasContext: g, viewport: vp, intent: "print" }).promise.then(function () {
        var x = Math.floor(s.x0 * c.width), y = Math.floor(s.y0 * c.height);
        var w = Math.max(10, Math.floor((s.x1 - s.x0) * c.width)), h = Math.max(10, Math.floor((s.y1 - s.y0) * c.height));
        var r = document.createElement("canvas"); r.width = w; r.height = h;
        r.getContext("2d").drawImage(c, x, y, w, h, 0, 0, w, h);
        return r.toDataURL("image/jpeg", 0.92);
      });
    });
  }

  function fechar() {
    if (window.HermesTrechoAudio) window.HermesTrechoAudio.parar();
    if (painel) { painel.remove(); painel = null; }
  }

  function abrir(o) {
    fechar();
    var k = chaveDe(o), guardado = lerGuardado(k) || {};
    var t = { img: null, notas: guardado.notas || null, tom: guardado.tom || null, audio: guardado.audio || null };
    // 10/12: PDF que está no servidor (livros da Escola): usa a página lida de antemão
    if (o.url && !/^(blob|data):/.test(o.url)) t.livro = { url: o.url, pagina: o.sel.pagina, sel: { x0: o.sel.x0, x1: o.sel.x1, y0: o.sel.y0, y1: o.sel.y1 } };
    if (t.livro && guardado.ver !== VER_DADOS) { t.notas = null; t.tom = null; }   // notas corrigidas desde a última vez
    painel = document.createElement("div");
    painel.className = "he-painel";
    painel.setAttribute("role", "dialog");
    painel.innerHTML =
      '<header class="he-cab"><button type="button" class="he-voltar">← Voltar à partitura</button>' +
      '<div><h3>Estudo do trecho</h3><small>' + esc(o.titulo || "") + " · página " + o.sel.pagina + "</small></div></header>" +
      '<div class="he-corpo"><figure class="he-img"><div class="he-carregar">A preparar o trecho…</div></figure>' +
      '<div class="he-acoes">' +
      (o.onDedilhado ? '<button type="button" class="he-ded">🎻 Dedilhado e arcadas deste trecho</button>' : "") +
      (o.onPlano ? '<button type="button" class="he-plano">📋 Plano com exercícios (Ševčík e métodos)</button>' : "") +
      '<button type="button" class="he-exc">🎻 Enviar para os Excertos (áudio como nas Escalas)</button>' +
      "</div>" +
      '<div class="he-audio" data-analise="1"></div>' + blocoProva(o) + '</div>';
    (o.dentro || document.body).appendChild(painel);
    painel.querySelector(".he-voltar").onclick = fechar;
    var bd = painel.querySelector(".he-ded"); if (bd) bd.onclick = function () { fechar(); o.onDedilhado(); };
    var bp = painel.querySelector(".he-plano"); if (bp) bp.onclick = function () { fechar(); o.onPlano(); };
    painel.querySelector(".he-exc").onclick = function () { enviarExcerto(t, o); };
    var box = painel.querySelector(".he-audio"), meu = painel;
    ligarProva(painel, t, o);
    recortar(o.doc, o.sel).then(function (img) {
      if (painel !== meu) return;
      t.img = img;
      painel.querySelector(".he-img").innerHTML = '<img alt="Trecho seleccionado" src="' + img + '">';
      var A = window.HermesTrechoAudio;
      if (!A) { box.textContent = "O motor de áudio não carregou."; return; }
      A.montar(box, t, function () { guardar(k, t); });
      if (!t.notas || !t.notas.length) A.lerNotas(box);      // carregou em «Analisar»: começa logo
    }).catch(function (e) {
      if (painel === meu) painel.querySelector(".he-img").innerHTML = '<div class="selo erro">Não consegui recortar o trecho: ' + esc(e.message || e) + "</div>";
    });
  }

  // ---------- gravar e o HERMES ouvir (estudo normal ou PROVA da Escola Paganini) ----------
  var NOMES = ["dó", "dó♯", "ré", "mi♭", "mi", "fá", "fá♯", "sol", "lá♭", "lá", "si♭", "si"];
  function nomeMidi(m) { return NOMES[m % 12] + (Math.floor(m / 12) - 1); }
  function eProva(o) { return /^Prova · /.test(o.titulo || "") && window.HERMES_ESCOLA_PROVA; }
  function blocoProva(o) {
    var p = eProva(o);
    return '<section class="he-prova"><h4>' + (p ? "🎓 Prova: " + esc(p.titulo) : "🎙 Gravar e o HERMES ouvir") + '</h4>' +
      '<p class="hes-nota">' + (p ? "Toque o trecho seleccionado. O HERMES compara com as notas lidas da partitura e diz se passa de nível." :
        "Toque o trecho; o HERMES diz que notas saíram erradas, desafinadas ou baixas e o que fazer.") +
      ' Primeiro espere que as notas sejam lidas (em cima).</p>' +
      '<button type="button" class="hes-btn he-gravar">● Gravar</button>' +
      '<label class="hes-btn sec">⬆ Enviar gravação<input type="file" accept="audio/*" class="he-ficheiro" hidden></label>' +
      '<div class="res"></div></section>';
  }
  function esperado(t) {
    var bpm = (t.audio && +t.audio.bpm) || 60, spb = 60 / bpm;
    var A = window.HermesTrechoAudio, lista = A && A.tocaveis && t.audio ? A.tocaveis(t) : (t.notas || []);   // a versão que está a estudar
    return lista.filter(function (e) { return e.midi && e.midi.length; }).map(function (e) {
      var m = e.midi[e.midi.length - 1];   // voz de cima
      return { midi: m, name: nomeMidi(m), seconds: Math.round(e.d * spb * 1000) / 1000, measure: e.m + 1 };
    });
  }
  function paraWav(buf) {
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
  function lista(a) { return a && a.length ? "<ul>" + a.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul>" : "<p>—</p>"; }
  function ligarProva(painel, t, o) {
    var sec = painel.querySelector(".he-prova"), res = sec.querySelector(".res"), bg = sec.querySelector(".he-gravar"), rec = null;
    function avaliar(blob) {
      var esp = esperado(t);
      if (!esp.length) { res.innerHTML = '<div class="selo aviso">Ainda não há notas lidas deste trecho: espere pela leitura (em cima) e grave outra vez.</div>'; return; }
      res.innerHTML = "⏳ O HERMES está a ouvir e a comparar com a partitura…";
      blob.arrayBuffer().then(function (ab) { return new (window.AudioContext || window.webkitAudioContext)().decodeAudioData(ab); })
        .then(paraWav).then(function (wav) {
          var fd = new FormData(); fd.append("ficheiro", wav, "gravacao.wav"); fd.append("esperado", JSON.stringify(esp));
          return fetch("/api/avaliar", { method: "POST", body: fd }).then(function (r) { return r.json(); });
        }).then(function (r) {
          if (!r.ok) { res.innerHTML = '<div class="selo erro">Não consegui avaliar: ' + esc(r.mensagem || "") + "</div>"; return; }
          var s = r.summary, pct = Math.round(100 * s.in_tune / Math.max(1, s.expected));
          var html = '<p><b>' + s.in_tune + "/" + s.expected + "</b> notas afinadas (" + pct + "%) · " + s.wrong + " erradas · " + s.out_of_tune +
            " desafinadas · " + s.slightly_off + " baixas/altas · " + s.missing + " em falta</p>" +
            "<b>O que melhorar</b>" + lista(r.melhorar) + "<b>O que evoluir</b>" + lista(r.evoluir) + "<b>O que fazer</b>" + lista(r.fazer) +
            '<p class="hes-nota">' + esc(r.aviso || "") + "</p>";
          res.innerHTML = html;
          if (eProva(o) && window.HERMES_ESCOLA) {
            Promise.resolve(window.HERMES_ESCOLA.registarProva(r)).then(function (v) {
              if (!v) return;
              var txt = v.resultado === "aprovado" ? "✅ APROVADO — " + v.pct + "%" : v.resultado === "quase" ? "🟡 QUASE — " + v.pct + "% (precisa de " + window.HERMES_ESCOLA.criterio.aprovado + "%)" : "🔴 AINDA NÃO — " + v.pct + "%";
              res.insertAdjacentHTML("afterbegin", '<div class="grande">' + txt + '</div><p>O seu nível agora: <b>' + esc(v.nivelAgora.id + " · " + v.nivelAgora.nome) + "</b>. Resultado guardado na Escola.</p>");
            });
          }
          if (window.HERMES_STORE) window.HERMES_STORE.addEvidence({ kind: "avaliacao_automatica", step: "retorno", source: "hermes",
            note: (o.titulo || "") + ": " + s.in_tune + "/" + s.expected + " afinadas, " + s.wrong + " erradas" });
        }).catch(function (e) { res.innerHTML = '<div class="selo erro">Falhou: ' + esc(e.message || e) + "</div>"; });
    }
    bg.onclick = function () {
      if (rec) { rec.stop(); return; }
      if (!navigator.mediaDevices || !window.MediaRecorder) { res.textContent = "Este aparelho não grava aqui: use «Enviar gravação»."; return; }
      navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } }).then(function (stream) {
        var partes = []; rec = new MediaRecorder(stream);
        rec.ondataavailable = function (e) { if (e.data.size) partes.push(e.data); };
        rec.onstop = function () { stream.getTracks().forEach(function (x) { x.stop(); }); rec = null; bg.textContent = "● Gravar";
          avaliar(new Blob(partes, { type: partes[0] ? partes[0].type : "audio/webm" })); };
        rec.start(); bg.textContent = "■ Parar e avaliar"; res.textContent = "🔴 A gravar… toque o trecho.";
      }).catch(function () { res.textContent = "Sem acesso ao microfone (permissão?). Pode enviar um ficheiro de áudio."; });
    };
    sec.querySelector(".he-ficheiro").onchange = function (e) { if (e.target.files[0]) avaliar(e.target.files[0]); };
  }

  window.HermesEstudo = { abrir: abrir, fechar: fechar, enviarExcerto: enviarDaPartitura, aberto: function () { return !!painel; } };
})();
