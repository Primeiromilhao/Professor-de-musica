/* HERMES — armazenamento local do estudo (só neste navegador; nada é enviado).
 *
 * Partituras: IndexedDB, uma entrada por (obra, variante) — "original" e "anotado"
 *             são guardados separadamente: o original nunca é substituído.
 * Evidências: o que o aluno fez (exercício praticado, trecho retomado…) — não são notas.
 * Perfil:     estados de competência definidos APENAS pelo professor.
 */
(function () {
  "use strict";
  var DB_NAME = "hermes-estudo", DB_VER = 1, STORE = "partituras";
  var EV_KEY = "hermes.evidencias.v1", PROF_KEY = "hermes.perfil.v1";
  var STATUSES = ["nao_avaliado", "em_desenvolvimento", "necessita_trabalho", "consolidado"];
  var dbp = null;

  function idb() {
    if (dbp) return dbp;
    dbp = new Promise(function (res, rej) {
      try {
        var r = indexedDB.open(DB_NAME, DB_VER);
        r.onupgradeneeded = function () { r.result.createObjectStore(STORE); };
        r.onsuccess = function () { res(r.result); };
        r.onerror = function () { rej(r.error); };
      } catch (e) { rej(e); }
    });
    return dbp;
  }

  function tx(mode, fn) {
    return idb().then(function (db) {
      return new Promise(function (res, rej) {
        var t = db.transaction(STORE, mode), st = t.objectStore(STORE), out;
        var r = fn(st);
        if (r) r.onsuccess = function () { out = r.result; };
        t.oncomplete = function () { res(out); };
        t.onerror = function () { rej(t.error); };
      });
    });
  }

  function putScore(key, variant, blob, meta) {
    if (variant !== "original" && variant !== "anotado" && !/^anotado:[a-z_]+$/.test(variant)) {
      return Promise.reject(new Error("variante inválida"));
    }
    var rec = { blob: blob, meta: Object.assign({ savedAt: new Date().toISOString() }, meta || {}) };
    return tx("readwrite", function (st) { return st.put(rec, key + "::" + variant); });
  }
  function getScore(key, variant) {
    return tx("readonly", function (st) { return st.get(key + "::" + variant); })
      .then(function (r) { return r || null; }).catch(function () { return null; });
  }
  // Propostas guardadas de uma obra: [{id, blob, meta}] ("anotado" antigo = id "anotado")
  function listVariants(key) {
    return idb().then(function (db) {
      return new Promise(function (res) {
        var out = [], t = db.transaction(STORE, "readonly"), st = t.objectStore(STORE);
        var req = st.openCursor();
        req.onsuccess = function () {
          var c = req.result;
          if (!c) return;
          var k = String(c.key);
          if (k.indexOf(key + "::anotado") === 0) {
            var id = k.slice((key + "::").length).replace(/^anotado:/, "");
            out.push({ id: id, blob: c.value.blob, meta: c.value.meta || {} });
          }
          c.continue();
        };
        t.oncomplete = function () { res(out); };
        t.onerror = function () { res(out); };
      });
    }).catch(function () { return []; });
  }
  function deleteScore(key, variant) {
    return tx("readwrite", function (st) { return st.delete(key + "::" + variant); });
  }

  function lsRead(k, d) { try { return JSON.parse(localStorage.getItem(k)) || d; } catch (e) { return d; } }
  function lsWrite(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { return false; } }
  function uid() { return Date.now().toString(36) + Math.random().toString(36).slice(2, 8); }

  function addEvidence(rec) {
    var all = lsRead(EV_KEY, []);
    var e = { id: uid(), date: new Date().toISOString(), concertId: rec.concertId || "", sessionId: rec.sessionId || "",
      step: rec.step || "", kind: rec.kind || "nota_do_aluno", source: rec.source || "aluno", note: rec.note || "" };
    all.push(e);
    lsWrite(EV_KEY, all.slice(-2000));
    return e;
  }
  function listEvidence(f) {
    f = f || {};
    return lsRead(EV_KEY, []).filter(function (e) {
      return (!f.concertId || e.concertId === f.concertId) && (!f.sessionId || e.sessionId === f.sessionId) &&
        (!f.kind || e.kind === f.kind);
    });
  }
  function removeEvidence(id) { lsWrite(EV_KEY, lsRead(EV_KEY, []).filter(function (e) { return e.id !== id; })); }

  function getProfile() { return lsRead(PROF_KEY, { competencies: {} }); }
  function setCompetencyStatus(competency, status, setBy, note, evidenceIds) {
    if (setBy !== "professor") throw new Error("Só o professor define o estado de uma competência.");
    if (STATUSES.indexOf(status) < 0) throw new Error("Estado inválido: " + status);
    var p = getProfile();
    p.competencies[competency] = { status: status, setBy: "professor", date: new Date().toISOString().slice(0, 10),
      note: note || "", basedOnEvidence: evidenceIds || [] };
    lsWrite(PROF_KEY, p);
    return p.competencies[competency];
  }

  window.HERMES_STORE = { putScore: putScore, getScore: getScore, deleteScore: deleteScore, listVariants: listVariants,
    addEvidence: addEvidence, listEvidence: listEvidence, removeEvidence: removeEvidence,
    getProfile: getProfile, setCompetencyStatus: setCompetencyStatus, STATUSES: STATUSES };
})();
