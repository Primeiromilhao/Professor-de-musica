/* HERMES · minimizar as áreas de opções que não se estão a usar (pedido do Bruno, 11/12).
 * Cada bloco com título (.controlos .bloco > .rotulo) ganha um botão ▾/▸. Minimizado, só fica o título e a
 * escolha actual (ex.: «Oitavas · 3 oitavas»). O estado fica guardado por página. */
(function () {
  "use strict";
  const CHAVE = "hermes_blocos_" + (location.pathname.split("/").pop() || "index");
  let fechados = {};
  try { fechados = JSON.parse(localStorage.getItem(CHAVE) || "{}"); } catch (e) {}
  const guardar = () => { try { localStorage.setItem(CHAVE, JSON.stringify(fechados)); } catch (e) {} };

  const css = document.createElement("style");
  css.textContent = `
    .controlos .bloco.fechado > :not(.rotulo) { display: none !important; }
    .controlos .bloco > .rotulo { display: flex; align-items: center; gap: 6px; }
    .bt-min { margin-left: auto; border: 1px solid #c9c2b4; background: #fff; border-radius: 6px; cursor: pointer;
              font-size: 12px; line-height: 1; padding: 3px 7px; color: #555; }
    .bt-min:hover { background: #f3efe6; }
    .resumo-bloco { font-weight: 400; color: #8a6d1f; font-size: 13px; }
    .controlos .bloco.fechado { padding-top: 4px; padding-bottom: 4px; }
    .barra-blocos { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 6px; }
    @media print { .bt-min, .barra-blocos { display: none; } }`;
  document.head.appendChild(css);

  function resumo(b) {
    const ativos = Array.from(b.querySelectorAll(".chip.ativo")).map((c) => c.textContent.trim()).filter(Boolean);
    if (ativos.length) return ativos.join(", ");
    const r = b.querySelector('input[type="range"]');
    if (r) return r.value + (/andamento/i.test(b.textContent) ? " BPM" : "");
    return "";
  }
  function atualizar(b) {
    const s = b.querySelector(":scope > .rotulo .resumo-bloco");
    if (s) s.textContent = b.classList.contains("fechado") && resumo(b) ? "· " + resumo(b) : "";
  }

  function ligar() {
    const blocos = Array.from(document.querySelectorAll(".controlos .bloco")).filter((b) => b.querySelector(":scope > .rotulo"));
    if (!blocos.length) return;
    blocos.forEach((b) => {
      const rot = b.querySelector(":scope > .rotulo"), nome = rot.textContent.trim();
      const res = document.createElement("span"); res.className = "resumo-bloco";
      const bt = document.createElement("button");
      bt.type = "button"; bt.className = "bt-min";
      const pintar = () => {
        const f = b.classList.contains("fechado");
        bt.textContent = f ? "▸ abrir" : "▾"; bt.title = f ? "Mostrar esta área" : "Minimizar esta área";
        atualizar(b);
      };
      bt.onclick = () => { b.classList.toggle("fechado"); fechados[nome] = b.classList.contains("fechado"); if (!fechados[nome]) delete fechados[nome]; guardar(); pintar(); };
      rot.append(res, bt);
      if (fechados[nome]) b.classList.add("fechado");
      b._pintar = pintar;
      pintar();
    });
    // «minimizar tudo / abrir tudo»
    const barra = document.createElement("div");
    barra.className = "barra-blocos";
    const todos = (f) => { blocos.forEach((b) => { b.classList.toggle("fechado", f); const n = b.querySelector(":scope > .rotulo").firstChild.textContent.trim();
      if (f) fechados[n] = true; else delete fechados[n]; b._pintar(); }); guardar(); };
    [["▸ Minimizar tudo", true], ["▾ Abrir tudo", false]].forEach(([t, f]) => {
      const x = document.createElement("button"); x.type = "button"; x.className = "bt-min"; x.style.marginLeft = "0";
      x.textContent = t; x.onclick = () => todos(f); barra.appendChild(x);
    });
    const nota = document.createElement("span");
    nota.className = "resumo-bloco"; nota.style.alignSelf = "center";
    nota.textContent = "💾 a página guarda-se sozinha (fica assim ao actualizar)";
    barra.appendChild(nota);
    blocos[0].parentNode.insertBefore(barra, blocos[0]);
    // a escolha mostrada no título acompanha os cliques e as mudanças
    const refrescar = () => setTimeout(() => blocos.forEach(atualizar), 0);
    document.addEventListener("click", refrescar);
    document.addEventListener("input", refrescar);
    setTimeout(refrescar, 300);
  }
  // 12/12 (Bruno): a página fica como ficou — caixas «details» abertas/fechadas e o sítio onde estava (scroll)
  const CHAVE_EXTRA = CHAVE + "_extra";
  let extra = {};
  try { extra = JSON.parse(localStorage.getItem(CHAVE_EXTRA) || "{}"); } catch (e) {}
  const guardarExtra = () => { try { localStorage.setItem(CHAVE_EXTRA, JSON.stringify(extra)); } catch (e) {} };
  function lembrarDetalhes() {
    extra.det = extra.det || {};
    document.querySelectorAll("details").forEach((d, i) => {
      const s = d.querySelector("summary"), k = i + "|" + (s ? s.textContent.trim().slice(0, 40) : "");
      if (k in extra.det) d.open = extra.det[k];
      if (d._lembrado) return;
      d._lembrado = true;
      d.addEventListener("toggle", () => { extra.det[k] = d.open; guardarExtra(); });
    });
  }
  function lembrarScroll() {
    if (typeof extra.y === "number" && extra.y > 0) setTimeout(() => window.scrollTo(0, extra.y), 600);
    let t = null;
    window.addEventListener("scroll", () => { clearTimeout(t); t = setTimeout(() => { extra.y = Math.round(window.scrollY); guardarExtra(); }, 250); }, { passive: true });
  }
  const ligarTudo = () => { ligar(); lembrarDetalhes(); lembrarScroll(); setTimeout(lembrarDetalhes, 800); };
  // depois de as páginas criarem os seus botões
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => setTimeout(ligarTudo, 0));
  else setTimeout(ligarTudo, 0);
})();
