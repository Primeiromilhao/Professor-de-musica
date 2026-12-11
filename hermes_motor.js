/* HERMES · botão «Motor de som» (pedido do Bruno, 11/12): verde = ligado, vermelho = desligado.
 * Os navegadores só deixam ligar o som depois de um toque na página; por isso o motor liga-se no 1.º toque em
 * qualquer sítio (ou no botão) e volta a ligar-se sozinho se o navegador o suspender (ex.: ao mudar de separador). */
(function () {
  "use strict";
  const css = document.createElement("style");
  css.textContent = `
    .motor-bt { border: 0; border-radius: 999px; padding: 6px 12px; font: 600 13px system-ui, sans-serif; color: #fff;
                cursor: pointer; display: inline-flex; align-items: center; gap: 6px; box-shadow: 0 1px 3px rgba(0,0,0,.25); }
    .motor-bt::before { content: ""; width: 9px; height: 9px; border-radius: 50%; background: #fff; opacity: .9; }
    .motor-bt.ligado { background: #1f8a3b; }
    .motor-bt.desligado { background: #c0392b; animation: motor-pisca 1.4s ease-in-out infinite; }
    .motor-bt.fixo { position: fixed; top: 8px; right: 10px; z-index: 9999; }
    @keyframes motor-pisca { 50% { opacity: .65; } }
    @media print { .motor-bt { display: none; } }`;
  document.head.appendChild(css);

  const bt = document.createElement("button");
  bt.type = "button"; bt.id = "motor-som"; bt.className = "motor-bt desligado";
  const ligado = () => !!(window.Tone && Tone.context && Tone.context.state === "running");
  function pintar() {
    const on = ligado();
    bt.classList.toggle("ligado", on); bt.classList.toggle("desligado", !on);
    bt.textContent = !window.Tone ? "Motor indisponível (sem internet?)" : on ? "Motor ligado" : "Ligar motor";
    bt.title = on ? "O som está pronto: pode tocar." : "Toque aqui (ou em qualquer sítio da página) para ligar o som.";
  }
  function ligar() {
    if (!window.Tone || ligado()) return pintar();
    try { Tone.start().then(pintar, pintar); } catch (e) { pintar(); }
  }
  bt.onclick = ligar;
  // sempre ligado: qualquer toque/tecla liga; se o navegador suspender, volta a ligar no próximo toque
  ["pointerdown", "keydown", "touchend"].forEach((ev) => document.addEventListener(ev, ligar, true));
  document.addEventListener("visibilitychange", () => { if (!document.hidden) ligar(); });
  setInterval(pintar, 700);

  function montar() {
    const h = document.querySelector("header");
    if (h) h.appendChild(bt); else { bt.classList.add("fixo"); document.body.appendChild(bt); }
    pintar();
    try { if (window.Tone && Tone.context && Tone.context.rawContext) Tone.context.rawContext.onstatechange = pintar; } catch (e) {}
    ligar();      // alguns navegadores já deixam (ex.: depois de um toque na página anterior)
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", montar); else montar();
  window.HermesMotor = { ligado, ligar };
})();
