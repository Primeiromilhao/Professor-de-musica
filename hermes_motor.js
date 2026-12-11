/* HERMES · estado do som e do motor (pedido do Bruno, 11/12): verde = ligado, vermelho = desligado.
 *  - «Som»: os navegadores só deixam ligar o som depois de um toque; liga-se no 1.º toque em qualquer sítio e
 *    volta a ligar-se sozinho se o navegador o suspender (ex.: ao mudar de app).
 *  - «Motor» (só nas páginas com data-pc="1"): o HERMES do PC (dedilhado, plano de estudo, leitura de partituras
 *    novas). No site do GitHub não há motor: ele só existe quando a página é aberta a partir do PC. */
(function () {
  "use strict";
  const comPC = !!(document.currentScript && document.currentScript.dataset.pc);
  const css = document.createElement("style");
  css.textContent = `
    .motor-barra { display: inline-flex; gap: 6px; align-items: center; flex-wrap: wrap; }
    .motor-barra.fixo { position: fixed; bottom: 12px; right: 12px; z-index: 2147483000; }
    .motor-bt { border: 0; border-radius: 999px; padding: 6px 12px; font: 600 13px system-ui, sans-serif; color: #fff;
                cursor: pointer; display: inline-flex; align-items: center; gap: 6px; box-shadow: 0 1px 3px rgba(0,0,0,.25); }
    .motor-bt::before { content: ""; width: 9px; height: 9px; border-radius: 50%; background: #fff; opacity: .9; }
    .motor-bt.ligado { background: #1f8a3b; }
    .motor-bt.desligado { background: #c0392b; }
    .motor-bt.desligado.pisca { animation: motor-pisca 1.4s ease-in-out infinite; }
    .motor-ajuda { position: fixed; top: 54px; right: 10px; z-index: 2147483001; max-width: 360px; background: #fff; color: #222;
                   border-radius: 10px; padding: 12px 14px; box-shadow: 0 6px 24px rgba(0,0,0,.3); font: 14px/1.45 system-ui, sans-serif; }
    .motor-ajuda b { color: #c0392b; } .motor-ajuda button { margin-top: 8px; }
    @keyframes motor-pisca { 50% { opacity: .65; } }
    @media print { .motor-barra, .motor-ajuda { display: none; } }`;
  document.head.appendChild(css);

  const barra = document.createElement("span");
  barra.className = "motor-barra";
  const som = document.createElement("button");
  som.type = "button"; som.id = "motor-som"; som.className = "motor-bt desligado pisca";
  barra.appendChild(som);
  let pc = null, pcOk = null;
  if (comPC) {
    pc = document.createElement("button");
    pc.type = "button"; pc.id = "motor-pc"; pc.className = "motor-bt desligado";
    barra.appendChild(pc);
  }

  // ---- som
  const somLigado = () => !!(window.Tone && Tone.context && Tone.context.state === "running");
  function pintarSom() {
    const on = somLigado();
    som.classList.toggle("ligado", on); som.classList.toggle("desligado", !on); som.classList.toggle("pisca", !on);
    som.textContent = !window.Tone ? "Som indisponível (sem internet?)" : on ? "Som ligado" : "Ligar som";
    som.title = on ? "O som está pronto: pode tocar." : "Toque aqui (ou em qualquer sítio da página) para ligar o som.";
  }
  function ligarSom() {
    if (!window.Tone || somLigado()) return pintarSom();
    try {
      Tone.start().then(() => { if (!somLigado()) return Tone.context.rawContext.resume(); }).then(pintarSom, pintarSom);
    } catch (e) { pintarSom(); }
  }
  som.onclick = ligarSom;
  ["pointerdown", "keydown", "touchend"].forEach((ev) => document.addEventListener(ev, ligarSom, true));
  document.addEventListener("visibilitychange", () => { if (!document.hidden) ligarSom(); });

  // ---- motor do PC
  async function verPC() {
    try { const r = await fetch("api/estado", { cache: "no-store" }); pcOk = r.ok && !!(await r.json()); }
    catch (e) { pcOk = false; }
    pintarPC();
    return pcOk;
  }
  function pintarPC() {
    if (!pc) return;
    pc.classList.toggle("ligado", !!pcOk); pc.classList.toggle("desligado", !pcOk);
    pc.textContent = pcOk === null ? "Motor: a verificar…" : pcOk ? "Motor ligado" : "Motor desligado";
    pc.title = pcOk ? "O HERMES do PC está a responder: dedilhado e plano de estudo disponíveis." : "Toque para ver como ligar.";
  }
  function ajuda() {
    const velho = document.querySelector(".motor-ajuda");
    if (velho) { velho.remove(); return; }
    const d = document.createElement("div");
    d.className = "motor-ajuda";
    const noGitHub = /github\.io$/.test(location.hostname);
    d.innerHTML = "<div><b>O motor do HERMES está desligado.</b></div>" +
      "<p>O <b>áudio</b> dos trechos e das escalas <u>não precisa</u> do motor: funciona sempre. O motor só é preciso para " +
      "«Fazer dedilhado», «Plano de estudo» e para ler partituras novas.</p>" +
      (noGitHub
        ? "<p>Está no site do GitHub, que <u>nunca</u> chega ao PC (o PC, a editora ou o peso do PC não mudam nada aqui). " +
          "Para usar o motor: no PC abra <b>INICIAR_HERMES.bat</b>; no tablet, com o Wi-Fi de casa, abra " +
          "<b>https://192.168.1.248:8443</b>.</p>"
        : "<p>No PC abra <b>INICIAR_HERMES.bat</b> (ou <b>./iniciar_hermes.sh</b>) e espere a janela dizer que está pronto.</p>") +
      '<button type="button" class="motor-bt ligado">Verificar outra vez</button> <button type="button">Fechar</button>';
    document.body.appendChild(d);
    const [b1, b2] = d.querySelectorAll("button");
    b1.onclick = async () => { b1.textContent = "A verificar…"; if (await verPC()) d.remove(); else b1.textContent = "Ainda desligado — verificar outra vez"; };
    b2.onclick = () => d.remove();
  }
  if (pc) pc.onclick = () => { if (!pcOk) ajuda(); else verPC(); };

  function montar() {
    const h = document.querySelector("header");
    if (h) h.appendChild(barra); else { barra.classList.add("fixo"); document.body.appendChild(barra); }
    pintarSom(); pintarPC();
    setInterval(pintarSom, 700);
    if (pc) { verPC(); setInterval(verPC, 20000); }
    ligarSom();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", montar); else montar();
  window.HermesMotor = { somLigado, ligarSom, verPC, pcLigado: () => pcOk };
})();
