/* HERMES · áudio dos trechos
   imagem do trecho → Audiveris (servidor local) → MusicXML → notas → violino real (Tone.Sampler)
   Afinação de referência: lá4 = 440 Hz. Andamento muda sem perder qualidade (cada nota é tocada
   a partir das gravações; não se estica áudio). */
(function(){
"use strict";
const esc=s=>String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const NOMES=["Dó","Dó♯","Ré","Mi♭","Mi","Fá","Fá♯","Sol","Sol♯","Lá","Si♭","Si"];
const nomeMidi=m=>NOMES[m%12]+(Math.floor(m/12)-1);
const STEP={C:0,D:2,E:4,F:5,G:7,A:9,B:11};
let servidor=null;
async function temServidor(){if(servidor!==null)return servidor;
  try{const r=await fetch("/api/estado",{cache:"no-store"});servidor=r.ok&&(await r.json()).omr;}catch(e){servidor=false;}return servidor;}

/* ---------- MusicXML → eventos {m,t,d,midi[]} (t e d em tempos de semínima) ---------- */
function lerMusicXML(xml){
  const doc=new DOMParser().parseFromString(xml,"application/xml");
  const parte=doc.querySelector("part");if(!parte)return [];
  let div=1,t0=0;const ev=[];const ligadas={};
  parte.querySelectorAll(":scope > measure").forEach((med,mi)=>{
    let t=0,ultimoInicio=0,maxT=0;
    for(const el of med.children){
      if(el.tagName==="attributes"){const d=el.querySelector("divisions");if(d)div=+d.textContent||div;}
      else if(el.tagName==="backup"){t-=+(el.querySelector("duration")||{}).textContent||0;}
      else if(el.tagName==="forward"){t+=+(el.querySelector("duration")||{}).textContent||0;}
      else if(el.tagName==="note"){
        const dur=+((el.querySelector("duration")||{}).textContent||0);
        const acorde=!!el.querySelector("chord"),graca=!!el.querySelector("grace");
        const ini=acorde?ultimoInicio:t;
        const p=el.querySelector("pitch");
        if(p&&!graca){
          const midi=12*(+p.querySelector("octave").textContent+1)+STEP[p.querySelector("step").textContent]+(+((p.querySelector("alter")||{}).textContent||0));
          const start=t0+ini/div,len=Math.max(dur/div,0.125);
          const fimLig=[...el.querySelectorAll("tie")].some(x=>x.getAttribute("type")==="stop");
          if(fimLig&&ligadas[midi]){ligadas[midi].d+=len;}
          else{let e=ev.find(x=>Math.abs(x.t-start)<1e-6&&x.m===mi);if(!e){e={m:mi,t:start,d:len,midi:[]};ev.push(e);}if(!e.midi.includes(midi))e.midi.push(midi);e.d=Math.max(e.d,len);ligadas[midi]=e;}
          if(![...el.querySelectorAll("tie")].some(x=>x.getAttribute("type")==="start"))delete ligadas[midi];
        }
        if(!acorde&&!graca){ultimoInicio=t;t+=dur;}
        maxT=Math.max(maxT,t);
      }
    }
    t0+=maxT/div;
  });
  return ev.sort((a,b)=>a.t-b.t);
}

/* ---------- som (partilhado) ---------- */
const URL_AMOSTRAS="https://nbrosowsky.github.io/tonejs-instruments/samples/violin/";
const AMOSTRAS=["G3","A3","C4","E4","G4","A4","C5","E5","G5","A5","C6","E6","G6","A6","C7"];
let violino=null,clique=null,somPronto=null;
function prepararSom(){
  if(somPronto)return somPronto;
  somPronto=new Promise((res,rej)=>{
    const reverb=new Tone.Reverb({decay:2.2,preDelay:0.02,wet:0.2}).toDestination();
    const eq=new Tone.EQ3({low:-2,mid:0,high:-3}).connect(reverb);
    violino=new Tone.Sampler({urls:Object.fromEntries(AMOSTRAS.map(n=>[n,n+".mp3"])),baseUrl:URL_AMOSTRAS,attack:0.015,release:0.3,onload:res,onerror:rej}).connect(eq);
    clique=new Tone.MembraneSynth({pitchDecay:0.008,octaves:2,envelope:{attack:0.001,decay:0.08,sustain:0},volume:-10}).toDestination();
  });
  return somPronto;
}

/* ---------- leitor de um trecho ---------- */
let ativo=null; /* só um trecho toca de cada vez */
function parar(){Tone.Transport.stop();Tone.Transport.cancel();if(violino)violino.releaseAll();
  if(ativo){ativo.box.querySelectorAll(".na.toca").forEach(x=>x.classList.remove("toca"));ativo.box.querySelector(".au-tocar").textContent="▶ Tocar";}ativo=null;}

function montar(box,t,salvar){
  const ev=t.notas||[];
  if(!ev.length){box.innerHTML='<button class="au-ler pt-primario">🎵 Ler as notas e criar o áudio</button> <small>O Audiveris lê o trecho (≈40 s) e o Hermes toca-o em violino, lá = 440 Hz.</small>';return;}
  const porComp={};ev.forEach((e,i)=>{(porComp[e.m]=porComp[e.m]||[]).push(i);});
  const cfg=t.audio||(t.audio={bpm:+t.bpm||60,metro:true,loop:true,contagem:true});
  box.innerHTML='<div class="au-barra"><button class="au-tocar pt-primario">▶ Tocar</button>'+
    '<label>♩ = <input class="au-bpm" type="number" min="20" max="240" value="'+cfg.bpm+'"></label><input class="au-bpm-r" type="range" min="20" max="240" value="'+cfg.bpm+'">'+
    '<label><input class="au-metro" type="checkbox"'+(cfg.metro?" checked":"")+'> metrónomo</label>'+
    '<label><input class="au-loop" type="checkbox"'+(cfg.loop?" checked":"")+'> repetir</label>'+
    '<label><input class="au-cont" type="checkbox"'+(cfg.contagem?" checked":"")+'> contagem</label>'+
    '<span class="au-info">lá = 440 Hz · '+ev.length+' notas</span><button class="au-reler" title="Ler outra vez com o Audiveris">↻ reler</button></div>'+
    '<div class="au-notas">'+Object.keys(porComp).map((m,k)=>'<span class="comp"><b>'+(k+1)+'</b>'+porComp[m].map(i=>'<span class="na" data-i="'+i+'">'+ev[i].midi.map(nomeMidi).join("+")+"</span>").join("")+"</span>").join("")+'</div>'+
    '<div class="au-edit"><small>Confira as notas com a partitura. Para corrigir: clique numa nota e use</small> <button data-a="up">▲ meio-tom</button><button data-a="down">▼ meio-tom</button><button data-a="oct+">▲ 8.ª</button><button data-a="oct-">▼ 8.ª</button><button data-a="del">✕ apagar</button></div>';
}

async function lerNotas(box,t,salvar){
  if(!await temServidor()){box.innerHTML='<div class="selo aviso">O áudio dos trechos precisa do Hermes aberto neste computador: use <b>ABRIR_PARTITURAS.bat</b> (o site online não tem acesso ao Audiveris).</div>';return;}
  box.innerHTML='<span class="au-espera">⏳ O Audiveris está a ler o trecho… (≈40 s; a primeira vez pode demorar mais)</span>';
  try{
    const r=await fetch("/api/omr",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({img:await paraPNG(t.img)})});
    const j=await r.json();
    if(!j.ok){box.innerHTML='<div class="selo erro">'+esc(j.erro||"Falhou a leitura.")+'</div> <button class="au-ler">Tentar outra vez</button>';return;}
    t.notas=lerMusicXML(j.xml);t.omr=j.id;salvar();
    if(!t.notas.length){box.innerHTML='<div class="selo aviso">O Audiveris não encontrou notas neste trecho. Experimente recortar só as pautas (sem títulos) e um pouco maior.</div> <button class="au-ler">Tentar outra vez</button>';return;}
    montar(box,t,salvar);
  }catch(e){box.innerHTML='<div class="selo erro">Erro: '+esc(e.message)+'</div> <button class="au-ler">Tentar outra vez</button>';}
}
function paraPNG(dataUrl){return new Promise(res=>{const im=new Image();im.onload=()=>{const c=document.createElement("canvas");c.width=im.width;c.height=im.height;const g=c.getContext("2d");g.fillStyle="#fff";g.fillRect(0,0,c.width,c.height);g.drawImage(im,0,0);res(c.toDataURL("image/png"));};im.src=dataUrl;});}

async function tocar(box,t){
  if(ativo&&ativo.box===box){parar();return;}
  parar();
  const b=box.querySelector(".au-tocar");b.textContent="⏳ a carregar o violino…";
  await Tone.start();
  try{await prepararSom();}catch(e){b.textContent="▶ Tocar";alert("Não consegui carregar as gravações de violino (sem internet?).");return;}
  const cfg=t.audio,ev=t.notas;
  Tone.Transport.bpm.value=cfg.bpm;
  const spb=60/cfg.bpm;               /* segundos por semínima */
  const pre=cfg.contagem?4:0;          /* 4 tempos de contagem */
  const fim=Math.ceil(Math.max(...ev.map(e=>e.t+e.d)));
  ev.forEach((e,i)=>{Tone.Transport.schedule(time=>{
      e.midi.forEach(m=>violino.triggerAttackRelease(Tone.Frequency(m,"midi").toFrequency(),Math.max(0.08,e.d*spb*0.97),time,e.midi.length>1?0.6:0.75));
      Tone.Draw.schedule(()=>{box.querySelectorAll(".na.toca").forEach(x=>x.classList.remove("toca"));const el=box.querySelector('.na[data-i="'+i+'"]');if(el){el.classList.add("toca");}},time);
    },(pre+e.t)*spb);});
  if(cfg.metro||pre){for(let k=0;k<pre+fim;k++){if(k>=pre&&!cfg.metro)break;Tone.Transport.schedule(time=>clique.triggerAttackRelease(k%4===0?"C6":"G5","32n",time,k<pre?0.9:0.5),k*spb);}}
  if(cfg.loop){Tone.Transport.loop=true;Tone.Transport.loopStart=pre*spb;Tone.Transport.loopEnd=(pre+fim)*spb;}
  else{Tone.Transport.loop=false;Tone.Transport.schedule(()=>Tone.Draw.schedule(parar,Tone.now()),(pre+fim)*spb+0.3);}
  ativo={box};b.textContent="■ Parar";
  Tone.Transport.start("+0.1");
}

/* ---------- ligação com a página de partituras ---------- */
let sel=null;
document.addEventListener("click",async e=>{
  const box=e.target.closest(".pt-audio");if(!box)return;
  const P=window.HermesPartituras;const plano=P.getPlano();if(!plano)return;
  const t=plano.trechos[+box.dataset.i];const salvar=()=>P.guardar(plano);
  if(e.target.closest(".au-ler")){lerNotas(box,t,salvar);return;}
  if(e.target.closest(".au-reler")){parar();t.notas=null;lerNotas(box,t,salvar);return;}
  if(e.target.closest(".au-tocar")){tocar(box,t);return;}
  const na=e.target.closest(".na");if(na){if(sel)sel.classList.remove("sel");sel=na;na.classList.add("sel");
    const ev=t.notas[+na.dataset.i];if(violino&&!ativo){await Tone.start();ev.midi.forEach(m=>violino.triggerAttackRelease(Tone.Frequency(m,"midi").toFrequency(),0.5));}return;}
  const a=e.target.closest(".au-edit button");if(a&&sel&&box.contains(sel)){
    const i=+sel.dataset.i;const ev=t.notas[i];const k=a.dataset.a;
    if(k==="del")t.notas.splice(i,1);else{const dlt={up:1,down:-1,"oct+":12,"oct-":-12}[k];ev.midi=ev.midi.map(m=>m+dlt);}
    parar();salvar();montar(box,t,salvar);sel=null;
    const novo=box.querySelector('.na[data-i="'+Math.min(i,t.notas.length-1)+'"]');if(novo&&k!=="del"){sel=novo;novo.classList.add("sel");}}
});
document.addEventListener("change",e=>{
  const box=e.target.closest(".pt-audio");if(!box)return;const P=window.HermesPartituras;const plano=P.getPlano();if(!plano)return;
  const t=plano.trechos[+box.dataset.i];const c=t.audio;if(!c)return;
  if(e.target.matches(".au-bpm,.au-bpm-r")){c.bpm=Math.max(20,Math.min(240,+e.target.value||60));box.querySelector(".au-bpm").value=c.bpm;box.querySelector(".au-bpm-r").value=c.bpm;}
  if(e.target.matches(".au-metro"))c.metro=e.target.checked;
  if(e.target.matches(".au-loop"))c.loop=e.target.checked;
  if(e.target.matches(".au-cont"))c.contagem=e.target.checked;
  P.guardar(plano);
  if(ativo&&ativo.box===box){parar();tocar(box,t);}
});
document.addEventListener("input",e=>{if(e.target.matches(".au-bpm-r")){const box=e.target.closest(".pt-audio");box.querySelector(".au-bpm").value=e.target.value;}});

window.HermesTrechoAudio={montar,lerMusicXML,parar};
})();
