/* HERMES — Formação, Estudos e Concertos (v3, legível)
 *
 * Preserva a API pública (HERMES_TRAINING_UI.open / openConcerts / openStudies) e as regras
 * da base: Ševčík primeiro, só se abre a lição exacta, lição não verificada não tem link.
 *
 * Novo na v3:
 *  - VER PARTITURA abre o visualizador interno (HERMES_VIEWER); BAIXAR PDF é uma acção separada.
 *  - Lições e cadernos abrem DENTRO do HERMES, na página verificada (já não substituem a página).
 *  - Cada sessão mostra o ciclo: TRECHO → PROBLEMA → COMPETÊNCIA → DEDILHADO → MÉTODO →
 *    EXERCÍCIO → RETORNO AO TRECHO, com evidências registadas pelo aluno (não são notas).
 *  - Estados honestos: trechos sem edição confirmada aparecem como PENDING_SCORE_MAPPING.
 */
(function () {
  "use strict";

  var DATA = "08_DADOS/hermes_training_database_v2.json";
  var REPO_RAW = /^https:\/\/raw\.githubusercontent\.com\/Primeiromilhao\/Professor-de-musica\/[^/]+\//;
  var db = null;
  var state = { concertLevel: null, concertId: null };
  var levelNames = { L1: "Iniciante — Fundação", L2: "Iniciante — Primeiros Concertos", L3: "Intermédio inicial — Vivaldi",
    L4: "Intermédio — Transição", L5: "Avançado", L6: "Pré-solista / Solista" };

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (m) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[m]; }); }
  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }

  function load() {
    return fetch(DATA, { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { if (j) { db = j; window.HERMES_TRAINING = db; } return db; })
      .catch(function (e) { console.warn("HERMES training DB", e); return null; });
  }

  // Caminho local (mesma origem) para PDFs do próprio repositório: evita download forçado e CORS.
  // Aceita "https://raw.githubusercontent.com/…/main/x.pdf", "/x.pdf" ou "x.pdf" e devolve "x.pdf":
  // no GitHub Pages o site vive em /Professor-de-musica/, por isso um caminho começado por "/" daria 404.
  function localPath(url) { return String(url || "").replace(REPO_RAW, "").replace(/^\/+/, ""); }

  function methodInfo(id) {
    var lv = (db && db.levels) || [];
    for (var i = 0; i < lv.length; i++) {
      var m = (lv[i].methods || []).filter(function (x) { return x.id === id; })[0];
      if (m) return Object.assign({}, m, { level: lv[i].id, levelName: lv[i].name });
    }
    return { id: id, label: id, role: "apoio" };
  }
  function lessonInfo(methodId, lessonId) {
    var ml = db && db.methodLessons && db.methodLessons[methodId];
    return ml ? (ml.lessons || []).filter(function (l) { return l.id === lessonId; })[0] || null : null;
  }
  function competencyLabel(id) {
    var c = ((db && db.competencyMap) || []).filter(function (x) { return x.id === id; })[0];
    return c ? c.label : id;
  }
  function pageRange(l) { return "p. " + (l.pdfPage || l.page) + (l.pageEnd ? "–" + l.pageEnd : ""); }

  function notice(text, where) {
    var host = where || $("#ht2-body");
    if (!host) return;
    var n = document.createElement("div");
    n.className = "ht2-notice";
    n.setAttribute("role", "status");
    n.textContent = text;
    host.insertBefore(n, host.firstChild);
    setTimeout(function () { n.remove(); }, 7000);
  }

  // ---------------------------------------------------------------- abrir materiais (no visualizador)

  function openLesson(methodId, lessonId, ctx) {
    var info = db && db.methodLessons && db.methodLessons[methodId], lesson = lessonInfo(methodId, lessonId);
    if (!info || !lesson || !lesson.verified) return;
    if (info.fileAvailable === false) {
      notice("Este PDF (" + (info.label || methodId) + ") ainda não está no acervo publicado. " +
        "A lição está registada, mas só pode ser aberta quando o ficheiro for adicionado ao repositório.");
      return;
    }
    var ver = lesson.verification || {};
    var start = lesson.pdfPage || lesson.page;
    if (!window.HERMES_VIEWER) { location.href = new URL(info.source, location.href).href + "#page=" + start; return; }
    window.HERMES_VIEWER.open({
      title: (info.label || methodId) + " · " + lesson.exercise,
      subtitle: pageRange(lesson) + (ver.status === "VERIFIED_PDF_PAGE" ? " · página verificada no PDF" : "") +
        (ctx && ctx.sessionTitle ? " · para: " + ctx.sessionTitle : ""),
      original: { url: localPath(info.source), name: info.source.split("/").pop(), kind: "pdf" },
      page: ctx && ctx.zone ? ctx.zone.page : start, pageEnd: ctx && ctx.zone ? (ctx.zone.pageEnd || ctx.zone.page) : (lesson.pageEnd || null),
      rangeLabel: ctx && ctx.zone ? "Só o exercício n.º " + ctx.zone.n : "Lição: " + pageRange(lesson),
      zone: ctx && ctx.zone || null, how: ctx && ctx.how || null,
      returnLabel: ctx ? "Voltar à sessão" : "Voltar ao HERMES",
      context: ctx || {}, allowUpload: false,
      onClose: ctx && ctx.onReturn
    });
  }

  function openCustomBook(id) {
    var b = ((db && db.sevcikPersonalizedBooks && db.sevcikPersonalizedBooks.books) || []).filter(function (x) { return x.id === id; })[0];
    if (!b || !b.pdf) return;
    var path = localPath(b.pdf);
    if (!window.HERMES_VIEWER) { location.href = new URL(path, location.href).href; return; }
    window.HERMES_VIEWER.open({
      title: b.title, subtitle: b.sourceMethod + " · exercícios " + (b.sequence || []).join(" → ") + " · caderno HERMES",
      original: { url: path, name: path.split("/").pop(), kind: "pdf" }, allowUpload: false
    });
  }

  function openMethod(m) {
    var id = (m && (m.method || m.id)) || "";
    if (String(id).indexOf("SEVCIK") === 0) return showSevcikBooks();
    var lessons = (db && db.methodLessons && db.methodLessons[id] && db.methodLessons[id].lessons) || [];
    var first = lessons.filter(function (x) { return x.verified; })[0];
    if (first) return openLesson(id, first.id);
    notice("A lição exacta deste método ainda não foi verificada no acervo local. O HERMES não abre uma página genérica.");
  }

  function openWorkScore(c, s) {
    if (!window.HERMES_VIEWER) return;
    var sc = c.score || {};
    var ctx = s ? { concertId: c.id, sessionId: s.id, sessionTitle: s.title } : { concertId: c.id };
    window.HERMES_VIEWER.open({
      title: c.title, subtitle: s ? s.title + " · " + (s.critical || "") : "Partitura da obra",
      original: sc.localPdf ? { url: sc.localPdf, name: sc.localPdf.split("/").pop(), kind: "pdf" } : null,
      storeKey: "obra:" + c.id, context: ctx, allowUpload: true,
      page: s && s.excerpt && s.excerpt.page || null, pageEnd: null,
      rangeLabel: s && s.excerpt && s.excerpt.page ? "Trecho: p. " + s.excerpt.page : null,
      external: sc.sourcePage ? { url: sc.sourcePage, label: "Página da obra no IMSLP" } : null,
      returnLabel: s ? "Voltar à sessão" : "Voltar ao concerto",
      onClose: s ? function () { renderSession(c, s.id); } : null
    });
  }

  function downloadWorkScore(c) {
    var sc = c.score || {};
    var done = function (blob, name) {
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob); a.download = name;
      document.body.appendChild(a); a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 4000);
    };
    if (sc.localPdf) return fetch(sc.localPdf).then(function (r) { return r.blob(); }).then(function (b) { done(b, sc.localPdf.split("/").pop()); });
    if (!window.HERMES_STORE) return;
    return window.HERMES_STORE.getScore("obra:" + c.id, "original").then(function (r) {
      if (r) done(r.blob, r.meta.name || (c.id + ".pdf"));
      else notice("Ainda não há partitura desta obra neste navegador. Use «Ver partitura» para carregar a sua edição.", $("#ht2-concerts"));
    });
  }

  // ---------------------------------------------------------------- painel

  function open() {
    if (!db) return;
    var old = $("#ht2");
    if (old) old.remove();
    var o = document.createElement("div");
    o.id = "ht2";
    o.className = "ht2-overlay";
    o.innerHTML = '<div class="ht2-panel"><div class="ht2-head"><div><div class="ht2-role">HERMES · Formação e Repertório</div>' +
      '<h2 id="ht2-title">Formação</h2></div><button class="ht2-close">Fechar</button></div><div id="ht2-body"></div></div>';
    document.body.appendChild(o);
    o.querySelector(".ht2-close").onclick = function () { o.remove(); };
    showFormation();
  }

  function showStudies() {
    var b = $("#ht2-body");
    if (!b) return;
    var books = (db && db.sevcikPersonalizedBooks && db.sevcikPersonalizedBooks.books) || [];
    var find = function (id) { return books.filter(function (x) { return x.id === id; })[0]; };
    var left = [["HSEV_TERCAS", "Terças"], ["HSEV_QUARTAS", "Quartas"], ["HSEV_SEXTAS", "Sextas"], ["HSEV_DECIMAS", "Décimas"], ["HSEV_OITAVAS", "Oitavas"]];
    var right = [["HSEV_ARCO_BASE", "Arco — Base e golpes fundamentais"]];
    var render = function (title, items) {
      return '<div class="ht2-card"><h3>' + title + '</h3><div class="ht2-methods">' + items.map(function (it) {
        var x = find(it[0]);
        return x ? '<div class="ht2-method"><button data-study-book="' + it[0] + '"><strong>' + it[1] + '</strong><br>' +
          '<span class="ht2-muted">Sequência: ' + esc(x.sequence.join(" → ")) + '</span><br><span class="ht2-tag">Ver no HERMES</span></button>' +
          '<a class="ht2-dl" href="' + esc(localPath(x.pdf)) + '" download>⬇ Baixar PDF</a></div>' : "";
      }).join("") + "</div></div>";
    };
    b.innerHTML = "<p>Estudos técnicos. O método não aparece como álbum completo: cada botão abre, aqui dentro, um PDF HERMES " +
      "com só a sequência seleccionada. O download é uma acção separada.</p>" + render("MÃO ESQUERDA — CORDAS DUPLAS", left) +
      render("MÃO DIREITA — ARCO", right) + '<div class="ht2-card"><h3>Outras famílias</h3><p class="ht2-note">Escalas, ' +
      "mudanças de posição, quintas e outras famílias entram aqui depois da indexação das respectivas edições Ševčík. " +
      "O HERMES não cria sequências por suposição.</p></div>";
    $$("[data-study-book]", b).forEach(function (x) { x.onclick = function () { openCustomBook(x.dataset.studyBook); }; });
  }

  function showFormation() {
    var b = $("#ht2-body");
    b.innerHTML = "<p>Os níveis mostram o que deve ser construído. O aluno não precisa de estudar tudo de uma vez: o HERMES " +
      'liberta gradualmente conforme as competências.</p><div class="ht2-levels">' + db.levels.map(function (l, i) {
        return '<div class="ht2-card"><button data-level="' + l.id + '" class="' + (i === 0 ? "active" : "") + '"><strong>' +
          esc(levelNames[l.id] || l.name) + '</strong><br><span class="ht2-muted">' + l.methods.length + " rotas de método</span></button></div>";
      }).join("") + '</div><div id="ht2-level-detail"></div>';
    $$("#ht2 [data-level]").forEach(function (x) {
      x.onclick = function () {
        $$("#ht2 [data-level]").forEach(function (y) { y.classList.remove("active"); });
        x.classList.add("active");
        renderLevel(x.dataset.level);
      };
    });
    renderLevel(db.levels[0].id);
  }

  function methodStatusTag(m) {
    var ml = db.methodLessons && db.methodLessons[m.id];
    if (ml && ml.fileAvailable === false) return '<span class="ht2-tag ht2-warn">PDF fora do acervo publicado</span>';
    if (m.status === "local_pdf" || (db.methodFiles && db.methodFiles[m.id])) return '<span class="ht2-tag">PDF local</span>';
    if (m.status === "missing_pdf") return '<span class="ht2-tag">PDF a adquirir</span>';
    return '<span class="ht2-tag ht2-muted-tag">sem PDF no acervo</span>';
  }

  function renderLevel(id) {
    var l = db.levels.filter(function (x) { return x.id === id; })[0], box = $("#ht2-level-detail");
    if (!l || !box) return;
    box.innerHTML = '<div class="ht2-card"><h3>' + esc(levelNames[id] || l.name) + '</h3><p class="ht2-muted">Ordem pedagógica: ' +
      '<b>Ševčík primeiro</b> → complemento → repertório → avaliação.</p><div class="ht2-methods">' + l.methods.map(function (m) {
        return '<div class="ht2-method"><button data-method="' + esc(m.id) + '"><strong>' + esc(m.label) + '</strong><br>' +
          '<span class="ht2-role">' + esc(m.role || "método") + "</span>" + methodStatusTag(m) + "</button></div>";
      }).join("") + "</div></div>";
    $$("[data-method]", box).forEach(function (x) {
      x.onclick = function () {
        var isSev = String(x.dataset.method).indexOf("SEVCIK") === 0;
        if (!isSev || (db.methodLessons || {})[x.dataset.method]) showMethodDetail(x.dataset.method);
        if (isSev) showSevcikBooks();
      };
    });
  }

  function showSevcikBooks() {
    var box = $("#ht2-level-detail");
    if (!box) return;
    var bs = (db.sevcikPersonalizedBooks && db.sevcikPersonalizedBooks.books) || [];
    box.insertAdjacentHTML("beforeend", '<div class="ht2-card ht2-method-detail"><h3>Ševčík — Cadernos personalizados HERMES</h3>' +
      '<p class="ht2-note"><b>Regra:</b> não estudar o álbum inteiro. O HERMES separa apenas as lições necessárias e coloca-as ' +
      'numa sequência progressiva/intercalada.</p><div class="ht2-methods">' + bs.map(function (b) {
        return '<div class="ht2-method"><button data-custom-book="' + esc(b.id) + '"><strong>' + esc(b.title) + '</strong><br>' +
          '<span class="ht2-role">' + esc(b.sourceMethod) + '</span><br><span class="ht2-muted">Exercícios: ' +
          esc((b.sequence || []).join(" → ")) + "</span></button></div>";
      }).join("") + '</div><p class="ht2-note">Categorias ainda não montadas ficam bloqueadas até a edição correspondente ser ' +
      "indexada; o HERMES não cria sequência por suposição.</p></div>");
    $$("[data-custom-book]", box).forEach(function (x) { x.onclick = function () { openCustomBook(x.dataset.customBook); }; });
  }

  function showMethodDetail(id) {
    var m = methodInfo(id), box = $("#ht2-level-detail");
    if (!box) return;
    var ml = (db.methodLessons || {})[id];
    var lessons = (ml && ml.lessons) || [];
    var rows = lessons.filter(function (x) { return x.verified; }).map(function (x) {
      var ver = x.verification || {};
      var canOpen = !ml || ml.fileAvailable !== false;
      return '<div class="ht2-support-row"><div><b>' + esc(x.exercise) + '</b><br><span class="ht2-muted">PDF ' + esc(pageRange(x)) +
        " · " + esc(x.description) + "</span>" + (ver.status === "VERIFIED_PDF_PAGE" ? '<br><span class="ht2-tag">página verificada</span>' :
        (ver.status === "FILE_NOT_IN_REPOSITORY" ? '<br><span class="ht2-tag ht2-warn">PDF fora do acervo publicado</span>' : "")) +
        (x.study ? '<br><span class="ht2-note"><b>Como estudar:</b> ' + esc(x.study) + "</span>" : "") + "</div>" +
        (canOpen ? '<button class="ht2-open" data-lesson="' + esc(x.id) + '">Ver lição</button>' : "") + "</div>";
    }).join("");
    box.insertAdjacentHTML("beforeend", '<div class="ht2-card ht2-method-detail"><h3>' + esc(m.label) + "</h3><p>" + esc(m.role || "") +
      '</p><p class="ht2-note"><b>Regra:</b> o HERMES abre a lição, não uma página genérica do método.</p>' +
      (ml && ml.fileAvailable === false ? '<p class="ht2-note ht2-warn">' + esc(ml.fileNote || "") + "</p>" : "") +
      '<div class="ht2-support">' + (rows || '<p class="ht2-note">Ainda não há lição verificada para este método.</p>') + "</div></div>");
    $$("[data-lesson]", box).forEach(function (x) { x.onclick = function () { openLesson(id, x.dataset.lesson); }; });
  }

  // ---------------------------------------------------------------- concertos

  function showConcerts() {
    var b = $("#ht2-body"), levels = [];
    db.concerts.forEach(function (c) { if (levels.indexOf(c.level) < 0) levels.push(c.level); });
    b.innerHTML = "<p>Escolha o nível. Depois o concerto. Dentro: movimento → trecho crítico → competência → dedilhado → " +
      'lição exacta → retorno à música.</p><div class="ht2-levels">' + levels.map(function (l, i) {
        return '<div class="ht2-card"><button data-clevel="' + l + '" class="' + (i === 0 ? "active" : "") + '"><strong>' +
          esc(levelNames[l] || l) + '</strong><br><span class="ht2-muted">' + db.concerts.filter(function (c) { return c.level === l; }).length +
          " concertos</span></button></div>";
      }).join("") + '</div><div id="ht2-concerts"></div>';
    $$("[data-clevel]").forEach(function (x) {
      x.onclick = function () {
        state.concertLevel = x.dataset.clevel;
        $$("[data-clevel]").forEach(function (y) { y.classList.remove("active"); });
        x.classList.add("active");
        renderConcertLevel(x.dataset.clevel);
      };
    });
    state.concertLevel = levels[0];
    renderConcertLevel(levels[0]);
  }

  function renderConcertLevel(level) {
    state.concertLevel = level;
    var cs = db.concerts.filter(function (c) { return c.level === level; }), box = $("#ht2-concerts");
    box.innerHTML = '<div class="ht2-sessions">' + cs.map(function (c) {
      return '<div class="ht2-card"><button data-concert="' + c.id + '"><strong>' + esc(c.title) + '</strong><br><span class="ht2-muted">' +
        esc(c.tonality || "") + " · " + c.sessions.length + " sessões</span></button></div>";
    }).join("") + "</div>";
    $$("[data-concert]", box).forEach(function (x) { x.onclick = function () { state.concertId = x.dataset.concert; renderConcert(x.dataset.concert); }; });
  }

  function statusPill(st) {
    return st === "PENDING_SCORE_MAPPING" ? '<span class="ht2-tag ht2-warn" title="Compassos ainda não confirmados numa edição">' +
      "PENDING_SCORE_MAPPING · compassos por confirmar</span>" : '<span class="ht2-tag">' + esc(st || "") + "</span>";
  }

  function renderConcert(id) {
    var c = db.concerts.filter(function (x) { return x.id === id; })[0], box = $("#ht2-concerts");
    if (!c) return;
    state.concertId = id;
    var sc = c.score || {};
    box.innerHTML = '<div class="ht2-card"><button class="ht2-open" id="ht2-back">← Voltar para ' + esc(levelNames[c.level] || c.level) +
      "</button><h2>" + esc(c.title) + "</h2><p><b>Tonalidade:</b> " + esc(c.tonality || "") + "</p>" +
      '<div class="ht2-score"><div><b>Partitura</b><br><span class="ht2-muted" id="ht2-score-state">' +
      (sc.localPdf ? "Edição no acervo do HERMES." : "Ainda não está no acervo. Pode carregar a sua edição para a ver aqui.") +
      '</span></div><div class="ht2-score-actions"><button class="ht2-primary" id="ht2-view-score">👁 Ver partitura</button>' +
      '<button class="ht2-open" id="ht2-dl-score">⬇ Baixar PDF</button></div></div>' +
      '<p class="ht2-note">Mapeamento musical: ' + statusPill(c.mappingStatus) + "</p>" +
      "<h3>Movimentos / sessões</h3><div class=\"ht2-sessions\">" + c.sessions.map(function (s) {
        return '<div class="ht2-card"><button data-session="' + s.id + '"><strong>' + esc(s.title) + '</strong><br><span class="ht2-muted">' +
          esc(s.focus) + "</span></button></div>";
      }).join("") + '</div><div id="ht2-session"></div></div>';
    $("#ht2-back").onclick = function () { renderConcertLevel(state.concertLevel || c.level); };
    $("#ht2-view-score").onclick = function () { openWorkScore(c, null); };
    $("#ht2-dl-score").onclick = function () { downloadWorkScore(c); };
    if (!sc.localPdf && window.HERMES_STORE) {
      window.HERMES_STORE.getScore("obra:" + c.id, "original").then(function (r) {
        var el = $("#ht2-score-state");
        if (r && el) el.textContent = "A sua edição está guardada neste navegador (" + (r.meta.name || "PDF") + ").";
      });
    }
    $$("[data-session]", box).forEach(function (x) { x.onclick = function () { renderSession(c, x.dataset.session); }; });
  }

  function evidenceList(c, s) {
    if (!window.HERMES_STORE) return "";
    var ev = window.HERMES_STORE.listEvidence({ concertId: c.id, sessionId: s.id }).slice(-6).reverse();
    if (!ev.length) return '<p class="ht2-muted">Ainda sem registos para esta sessão.</p>';
    var names = { exercicio_praticado: "Exercício praticado", trecho_retomado: "Voltei ao trecho", dedilhado_gerado: "Dedilhado gerado", nota_do_aluno: "Nota" };
    return "<ul class=\"ht2-evidence\">" + ev.map(function (e) {
      return "<li><b>" + esc(names[e.kind] || e.kind) + "</b> · " + esc(new Date(e.date).toLocaleString("pt-PT")) +
        (e.note ? " — " + esc(e.note) : "") + "</li>";
    }).join("") + "</ul>";
  }

  function renderSession(c, sid) {
    var s = c.sessions.filter(function (x) { return x.id === sid; })[0], box = $("#ht2-session");
    if (!s || !box) return;
    var ex = s.excerpt || {};
    var ctx = { concertId: c.id, sessionId: s.id, sessionTitle: s.title, onReturn: function () { renderSession(c, s.id); } };
    var support = (s.support || []).map(function (x, i) {
      var li = x.lessonId ? lessonInfo(x.method, x.lessonId) : null;
      var ml = (db.methodLessons || {})[x.method];
      var missing = ml && ml.fileAvailable === false;
      var vst = li && li.verification && li.verification.status;
      return '<div class="ht2-support-row ' + (i === 0 ? "ht2-primary-row" : "") + '"><strong>' + esc(x.priority) + "</strong><div><b>" +
        esc(methodInfo(x.method).label) + '</b><br><span class="ht2-muted">' + esc(x.lesson || "") + (li ? " · PDF " + esc(pageRange(li)) : "") +
        "</span>" + (x.verified ? (vst === "VERIFIED_PDF_PAGE" ? '<br><span class="ht2-tag">lição e página verificadas</span>' :
          '<br><span class="ht2-tag">lição verificada</span>') : '<br><span class="ht2-tag ht2-muted-tag">rota a verificar</span>') +
        (missing ? '<br><span class="ht2-tag ht2-warn">PDF fora do acervo publicado</span>' : "") +
        (x.study ? '<br><span class="ht2-note"><b>Como estudar:</b> ' + esc(x.study) + "</span>" : "") + "</div>" +
        (x.verified && x.lessonId && !missing ? '<button class="ht2-open" data-open-lesson="' + esc(x.lessonId) + '" data-method="' +
          esc(x.method) + '">Ver lição exacta</button>' : '<span class="ht2-tag ht2-muted-tag">sem link genérico</span>') + "</div>";
    }).join("");
    var comps = (s.competencies || []).map(function (id) { return '<span class="ht2-chip">' + esc(competencyLabel(id)) + "</span>"; }).join("");
    box.innerHTML = '<div class="ht2-critical" id="ht2-cycle"><div class="ht2-role">CICLO DE ESTUDO · ' + esc(s.title) + "</div>" +
      '<ol class="ht2-steps">' +
      '<li><b>1 · Trecho</b><p>' + esc(ex.description || s.critical) + " — " + esc(ex.movement || s.title) + "</p>" +
      "<p>" + (ex.measures ? "Compassos " + esc(ex.measures) + " · edição: " + esc(ex.edition) : statusPill(ex.status || "PENDING_SCORE_MAPPING") +
        '<br><span class="ht2-muted">' + esc(ex.rule || "Compassos só com edição confirmada.") + "</span>") + "</p>" +
      '<button class="ht2-open" data-act="score">👁 Ver partitura</button></li>' +
      "<li><b>2 · Problema → competência</b><p>" + (s.problems || []).map(esc).join(" · ") + "</p><p>" + comps + "</p></li>" +
      "<li><b>3 · Dedilhado</b><p>Proposta do motor sobre a sua partitura (dedo, corda, posição, mudanças e arco quando suportado). " +
      "Fica marcada como <b>não validada</b> até o professor a rever.</p>" +
      '<button class="ht2-open" data-act="fingering">🎻 Fazer dedilhado do trecho</button></li>' +
      "<li><b>4 · Método → exercício</b><div class=\"ht2-support\">" + support + "</div></li>" +
      "<li><b>5 · Prática</b><p>Pratique o exercício e registe quando o fizer (é um registo, não uma nota).</p>" +
      '<button class="ht2-open" data-act="ev-ex">✓ Pratiquei o exercício</button></li>' +
      "<li><b>6 · Retorno ao trecho</b><p>Volte à música e verifique a transferência.</p>" +
      '<button class="ht2-open" data-act="return">↩ Voltar ao trecho</button> <button class="ht2-open" data-act="ev-ret">✓ Toquei o trecho de novo</button></li>' +
      '</ol><div class="ht2-ev"><b>Registos desta sessão</b>' + evidenceList(c, s) + "</div></div>";
    $$("[data-open-lesson]", box).forEach(function (x) { x.onclick = function () { openLesson(x.dataset.method, x.dataset.openLesson, ctx); }; });
    box.querySelector('[data-act="score"]').onclick = function () { openWorkScore(c, s); };
    box.querySelector('[data-act="return"]').onclick = function () { openWorkScore(c, s); };
    box.querySelector('[data-act="fingering"]').onclick = function () {
      openWorkScore(c, s);
      setTimeout(function () { var p = document.getElementById("hsv-fpanel"); if (p) p.hidden = false; }, 300);
    };
    var addEv = function (kind, step) {
      if (!window.HERMES_STORE) return;
      window.HERMES_STORE.addEvidence({ concertId: c.id, sessionId: s.id, kind: kind, step: step, source: "aluno" });
      renderSession(c, s.id);
    };
    box.querySelector('[data-act="ev-ex"]').onclick = function () { addEv("exercicio_praticado", "exercicio"); };
    box.querySelector('[data-act="ev-ret"]').onclick = function () { addEv("trecho_retomado", "retorno"); };
  }

  function openFormation() { open(); }
  function openConcerts() { if (!db) return; open(); $("#ht2-title").textContent = "Concertos"; showConcerts(); }
  function openStudies() { if (!db) return; open(); $("#ht2-title").textContent = "Estudos"; showStudies(); }
  function openConcert(id, sessionId) {
    if (!db) return;
    openConcerts();
    var c = db.concerts.filter(function (x) { return x.id === id; })[0];
    if (!c) return;
    $$("[data-clevel]").forEach(function (y) { y.classList.toggle("active", y.dataset.clevel === c.level); });
    renderConcertLevel(c.level);
    renderConcert(id);
    if (sessionId) renderSession(c, sessionId);
  }

  window.HERMES_TRAINING_UI = { open: openFormation, openConcerts: openConcerts, openStudies: openStudies,
    openConcert: openConcert, openLesson: openLesson, openCustomBook: openCustomBook, ready: function () { return !!db; } };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", load);
  else load();
})();
