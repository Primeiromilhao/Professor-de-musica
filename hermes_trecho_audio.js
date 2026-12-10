/* HERMES · áudio e análise dos trechos (v2)
   imagem do trecho → Audiveris (servidor do PC) → MusicXML → notas → violino real (Tone.Sampler)
   Lá4 = 440 Hz. Andamento muda sem perder qualidade (cada nota sai das gravações; nada é esticado).
   Estudo: metrónomo, contagem, repetir, volume, VOZES em separado (cordas duplas: só a de cima / só a de baixo),
   NOTA PEDAL na tónica da tonalidade, análise do trecho e «como estudar». */
(function(){
"use strict";
const esc=s=>String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const SUST=["Dó","Dó♯","Ré","Ré♯","Mi","Fá","Fá♯","Sol","Sol♯","Lá","Lá♯","Si"];
const BEMOL=["Dó","Ré♭","Ré","Mi♭","Mi","Fá","Sol♭","Sol","Lá♭","Lá","Si♭","Si"];
let NOMES=SUST;
const nomePc=pc=>NOMES[((pc%12)+12)%12];
const nomeMidi=m=>nomePc(m)+(Math.floor(m/12)-1);
const STEP={C:0,D:2,E:4,F:5,G:7,A:9,B:11};
let servidor=null;
async function temServidor(){if(servidor===true)return true;
  try{const r=await fetch("/api/estado",{cache:"no-store"});servidor=r.ok&&!!(await r.json()).omr;}catch(e){servidor=false;}return servidor;}

/* ---------- MusicXML → eventos {m,t,d,midi[]} (t e d em semínimas) + tonalidade + ligaduras ---------- */
function lerMusicXML(xml){
  const doc=new DOMParser().parseFromString(xml,"application/xml");
  const parte=doc.querySelector("part");const ev=[];
  if(!parte){ev.tom=null;return ev;}
  let div=1,t0=0;const ligadas={};let fifths=null,modo="",ligaduras=0;
  parte.querySelectorAll(":scope > measure").forEach((med,mi)=>{
    let t=0,ultimoInicio=0,maxT=0;
    for(const el of med.children){
      if(el.tagName==="attributes"){const d=el.querySelector("divisions");if(d)div=+d.textContent||div;
        const k=el.querySelector("key fifths");if(k&&fifths===null)fifths=+k.textContent;const md=el.querySelector("key mode");if(md&&!modo)modo=md.textContent.trim();}
      else if(el.tagName==="backup"){t-=+((el.querySelector("duration")||{}).textContent||0);}
      else if(el.tagName==="forward"){t+=+((el.querySelector("duration")||{}).textContent||0);}
      else if(el.tagName==="note"){
        const dur=+((el.querySelector("duration")||{}).textContent||0);
        const acorde=!!el.querySelector("chord"),graca=!!el.querySelector("grace");
        const ini=acorde?ultimoInicio:t;const p=el.querySelector("pitch");
        ligaduras+=[...el.querySelectorAll("slur")].filter(s=>s.getAttribute("type")==="start").length;
        if(p&&!graca){
          const midi=12*(+p.querySelector("octave").textContent+1)+STEP[p.querySelector("step").textContent]+(+((p.querySelector("alter")||{}).textContent||0));
          const start=t0+ini/div,len=Math.max(dur/div,0.125);
          const ties=[...el.querySelectorAll("tie")];
          if(ties.some(x=>x.getAttribute("type")==="stop")&&ligadas[midi]){ligadas[midi].d+=len;}
          else{let e=ev.find(x=>Math.abs(x.t-start)<1e-6&&x.m===mi);if(!e){e={m:mi,t:start,d:len,midi:[]};ev.push(e);}if(!e.midi.includes(midi))e.midi.push(midi);e.d=Math.max(e.d,len);ligadas[midi]=e;}
          if(!ties.some(x=>x.getAttribute("type")==="start"))delete ligadas[midi];
        }
        if(!acorde&&!graca){ultimoInicio=t;t+=dur;}
        maxT=Math.max(maxT,t);
      }
    }
    t0+=maxT/div;
  });
  ev.sort((a,b)=>a.t-b.t);ev.forEach(e=>e.midi.sort((a,b)=>a-b));
  ev.tom={fifths:fifths===null?0:fifths,modo,ligaduras};
  return ev;
}

/* ---------- tonalidade: armação + (se faltar o modo) heurística maior/menor ---------- */
function tonalidade(ev,tom){
  const f=(tom&&tom.fifths)||0;NOMES=f<0?BEMOL:SUST;
  const maj=((f*7)%12+12)%12,min=(maj+9)%12;
  let modo=(tom&&tom.modo)||"";
  if(modo!=="major"&&modo!=="minor"){
    const c=new Array(12).fill(0);ev.forEach(e=>e.midi.forEach(m=>c[m%12]+=e.d));
    const ultima=ev.length?ev[ev.length-1].midi[0]%12:-1;
    const sMaj=2*c[maj]+c[(maj+7)%12]+(ultima===maj?3:0);
    const sMin=2*c[min]+c[(min+7)%12]+2*c[(min+11)%12]+(ultima===min?3:0);
    modo=sMin>sMaj?"minor":"major";
  }
  const pc=modo==="minor"?min:maj;
  return {pc,modo,nome:nomePc(pc)+(modo==="minor"?" menor":" maior"),pedal:55+((pc-7+12)%12)};
}

/* ---------- análise e «como estudar» ---------- */
const INTERV={0:"uníssono/8.ª",1:"2.ª menor",2:"2.ª maior",3:"3.ª menor",4:"3.ª maior",5:"4.ª",6:"trítono",7:"5.ª",8:"6.ª menor",9:"6.ª maior",10:"7.ª menor",11:"7.ª maior"};
function analisar(t){
  const ev=t.notas||[];if(!ev.length)return null;
  const tom=tonalidade(ev,t.tom);
  const todas=ev.flatMap(e=>e.midi),mn=Math.min(...todas),mx=Math.max(...todas);
  const comps=new Set(ev.map(e=>e.m)).size;
  const duplas=ev.filter(e=>e.midi.length>1);
  const tiposDup={};duplas.forEach(e=>{const s=e.midi[e.midi.length-1]-e.midi[0];const n=s===12?"8.ª":(s>12?"> 8.ª":INTERV[s%12]);tiposDup[n]=(tiposDup[n]||0)+1;});
  const cima=ev.map(e=>e.midi[e.midi.length-1]);let saltos=0,maior=0;
  for(let i=1;i<cima.length;i++){const s=Math.abs(cima[i]-cima[i-1]);if(s>=8)saltos++;maior=Math.max(maior,s);}
  const minD=Math.min(...ev.map(e=>e.d));
  const escala=new Set((tom.modo==="minor"?[0,2,3,5,7,8,10,11,9]:[0,2,4,5,7,9,11]).map(x=>(x+tom.pc)%12));
  const crom=todas.filter(m=>!escala.has(m%12)).length;
  const posicao=mx<=83?1:Math.min(10,1+Math.round((mx-83)/1.75));
  const valor=minD<=0.13?"fusas":minD<=0.26?"semicolcheias":minD<=0.51?"colcheias":"semínimas ou mais longas";
  const bpmIni=minD<=0.26?40:minD<=0.51?50:60;
  return {tom,mn,mx,comps,notas:ev.length,duplas:duplas.length,tiposDup,saltos,maior,valor,bpmIni,crom,posicao,ligaduras:(t.tom&&t.tom.ligaduras)||0,suspeito:mn<55};
}
function htmlAnalise(a){
  if(!a)return"";
  const dup=a.duplas?Object.entries(a.tiposDup).sort((x,y)=>y[1]-x[1]).map(([k,v])=>k+" ("+v+")").join(", "):"";
  const f=[
    ["Tonalidade",a.tom.nome+" — nota pedal: <b>"+nomePc(a.tom.pc)+"</b>"],
    ["Extensão",nomeMidi(a.mn)+" até "+nomeMidi(a.mx)+(a.posicao>1?" — precisa de posições (até ≈ "+a.posicao+".ª posição)":" — cabe na 1.ª posição")],
    ["Tamanho",a.comps+" compassos · "+a.notas+" notas"],
    ["Valores mais rápidos",a.valor],
    a.duplas?["Cordas duplas",a.duplas+" — "+dup]:null,
    a.saltos?["Saltos grandes",a.saltos+" (maior: "+a.maior+" meios-tons)"]:null,
    a.crom?["Notas fora da tonalidade",a.crom+" (cromatismos/acidentes)"]:null,
    a.ligaduras?["Ligaduras",a.ligaduras]:null
  ].filter(Boolean);
  const passos=[];
  passos.push("<b>Dedilhado e posição.</b> Antes de tocar, decida que dedo e que posição usa"+(a.posicao>1?" (o trecho sobe até ≈ "+a.posicao+".ª posição)":"")+". Use «🎻 Dedilhado e arcadas» para ver a proposta do Hermes.");
  passos.push("<b>Golpe de arco.</b> "+(a.ligaduras?"Há "+a.ligaduras+" ligadura(s): distribua o arco para que cada ligadura caiba numa arcada, sem apertar no fim.":"Sem ligaduras marcadas: decida o golpe (detaché, martelé…) e marque-o na partitura.")+" A proposta de dedilhado também traz as arcadas.");
  passos.push("<b>Afinação com nota pedal.</b> Ligue a nota pedal (<b>"+nomePc(a.tom.pc)+"</b>, a tónica) e toque o trecho muito lento, a ouvir cada nota contra o pedal."+(a.crom?" Atenção às "+a.crom+" notas fora da tonalidade — são as que mais desafinam.":""));
  if(a.duplas)passos.push("<b>Cordas duplas, uma voz de cada vez.</b> Ouça e toque só a <b>voz de cima</b>; depois só a <b>voz de baixo</b>; só então as duas juntas, devagar, a procurar o intervalo limpo ("+dup+").");
  if(a.saltos)passos.push("<b>Saltos.</b> Isole cada salto grande: ouça a nota de chegada, faça a mudança lenta com o dedo a deslizar, e só depois em tempo.");
  passos.push("<b>Metrónomo.</b> Comece a ♩ = "+a.bpmIni+" (valores mais rápidos: "+a.valor+"). Quando sair 3 vezes seguidas limpo, suba 4 bpm.");
  passos.push("<b>Tocar junto.</b> Com «repetir» ligado, toque junto com o áudio do Hermes até a sua afinação e ritmo coincidirem com a referência.");
  return '<div class="au-analise"><h4>Análise do trecho</h4><dl>'+f.map(([k,v])=>"<dt>"+k+"</dt><dd>"+v+"</dd>").join("")+"</dl>"+
    (a.suspeito?'<p class="au-aviso">⚠ Algumas notas ficaram abaixo do Sol3 (impossível no violino): a leitura errou nessas notas — corrija-as em baixo.</p>':"")+
    '<h4>Como estudar</h4><ol>'+passos.map(p=>"<li>"+p+"</li>").join("")+"</ol></div>";
}

/* ---------- som (partilhado) ---------- */
const URL_AMOSTRAS="https://nbrosowsky.github.io/tonejs-instruments/samples/violin/";
const AMOSTRAS=["G3","A3","C4","E4","G4","A4","C5","E5","G5","A5","C6","E6","G6","A6","C7"];
let violino=null,clique=null,pedal=null,somPronto=null;
function prepararSom(){
  if(somPronto)return somPronto;
  somPronto=new Promise((res,rej)=>{
    const reverb=new Tone.Reverb({decay:2.2,preDelay:0.02,wet:0.2}).toDestination();
    const eq=new Tone.EQ3({low:-2,mid:0,high:-3}).connect(reverb);
    violino=new Tone.Sampler({urls:Object.fromEntries(AMOSTRAS.map(n=>[n,n+".mp3"])),baseUrl:URL_AMOSTRAS,attack:0.015,release:0.3,onload:res,onerror:rej}).connect(eq);
    clique=new Tone.MembraneSynth({pitchDecay:0.008,octaves:2,envelope:{attack:0.001,decay:0.08,sustain:0},volume:-10}).toDestination();
    pedal=new Tone.Synth({oscillator:{type:"fatsawtooth",count:2,spread:8},envelope:{attack:0.8,decay:0,sustain:1,release:1.2},volume:-26});
    pedal.connect(new Tone.Filter(900,"lowpass").toDestination());
  });
  somPronto.catch(()=>{somPronto=null;});
  return somPronto;
}

/* ---------- leitor de um trecho ---------- */
let ativo=null;
function parar(){Tone.Transport.stop();Tone.Transport.cancel();Tone.Transport.loop=false;if(violino)violino.releaseAll();if(pedal)pedal.triggerRelease();
  if(ativo){ativo.box.querySelectorAll(".na.toca").forEach(x=>x.classList.remove("toca"));const b=ativo.box.querySelector(".au-tocar");if(b)b.textContent="▶ Tocar";}ativo=null;}

function montar(box,t,salvar){
  box._t=t;box._salvar=salvar||(()=>{});box.classList.add("pt-audio");
  const ev=t.notas||[];
  if(!ev.length){box.innerHTML='<button class="au-ler pt-primario">🎵 Ler as notas e criar o áudio</button> <small>O Hermes lê o trecho (1 a 3 min) e toca-o em violino, lá = 440 Hz.</small>';return;}
  const a=analisar(t);
  const porComp={};ev.forEach((e,i)=>{(porComp[e.m]=porComp[e.m]||[]).push(i);});
  const cfg=t.audio=Object.assign({bpm:+t.bpm||a.bpmIni,metro:true,loop:true,contagem:true,vol:-6,vozes:"ambas",pedal:false},t.audio||{});
  const temDuplas=ev.some(e=>e.midi.length>1);
  box.innerHTML=(box.dataset.analise==="1"?htmlAnalise(a):"")+
    '<div class="au-barra"><button class="au-tocar pt-primario">▶ Tocar</button>'+
    '<label>♩ = <input class="au-bpm" type="number" min="20" max="240" value="'+cfg.bpm+'"></label><input class="au-bpm-r" type="range" min="20" max="240" value="'+cfg.bpm+'" aria-label="Andamento">'+
    '<label>🔊 <input class="au-vol" type="range" min="-30" max="0" value="'+cfg.vol+'" aria-label="Volume do violino"></label></div>'+
    '<div class="au-barra">'+
    '<label><input class="au-metro" type="checkbox"'+(cfg.metro?" checked":"")+'> metrónomo</label>'+
    '<label><input class="au-loop" type="checkbox"'+(cfg.loop?" checked":"")+'> repetir</label>'+
    '<label><input class="au-cont" type="checkbox"'+(cfg.contagem?" checked":"")+'> contagem</label>'+
    '<label><input class="au-pedal" type="checkbox"'+(cfg.pedal?" checked":"")+'> nota pedal ('+esc(nomePc(a.tom.pc))+')</label>'+
    (temDuplas?'<label>vozes <select class="au-vozes"><option value="ambas">as duas juntas</option><option value="cima">só a voz de cima</option><option value="baixo">só a voz de baixo</option></select></label>':"")+
    '<button class="au-ref" title="Tocar a tónica para afinar">🎯 nota de referência</button>'+
    '<span class="au-info">lá = 440 Hz · '+esc(a.tom.nome)+' · '+ev.length+' notas</span><button class="au-reler" title="Ler outra vez">↻ reler</button></div>'+
    '<div class="au-notas">'+Object.keys(porComp).map((m,k)=>'<span class="comp"><b>'+(k+1)+'</b>'+porComp[m].map(i=>'<span class="na" data-i="'+i+'">'+ev[i].midi.map(nomeMidi).join("+")+"</span>").join("")+"</span>").join("")+'</div>'+
    '<div class="au-edit"><small>Confira as notas com a partitura. Para corrigir: toque numa nota e use</small> <button data-a="up">▲ meio-tom</button><button data-a="down">▼ meio-tom</button><button data-a="oct+">▲ 8.ª</button><button data-a="oct-">▼ 8.ª</button><button data-a="del">✕ apagar</button></div>';
  const sv=box.querySelector(".au-vozes");if(sv)sv.value=cfg.vozes;
}

async function lerNotas(box){
  const t=box._t;
  if(!await temServidor()){box.innerHTML='<div class="selo aviso">O áudio e a análise do trecho precisam do Hermes do PC: no tablet/telemóvel use <b>https://192.168.1.248:8443</b> (Wi-Fi de casa); no PC, <b>ABRIR_PARTITURAS.bat</b>.</div>';return false;}
  box.innerHTML='<span class="au-espera">⏳ O Hermes está a ler as notas do trecho… (1 a 3 minutos; pode continuar a ver a partitura)</span>';
  try{
    const r=await fetch("/api/omr",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({img:await paraPNG(t.img)})});
    const j=await r.json();
    if(!j.ok){box.innerHTML='<div class="selo erro">'+esc(j.erro||"Falhou a leitura.")+'</div> <button class="au-ler">Tentar outra vez</button>';return false;}
    const ev=lerMusicXML(j.xml);t.tom=ev.tom;t.notas=ev.slice();t.omr=j.id;box._salvar();
    if(!t.notas.length){box.innerHTML='<div class="selo aviso">Não encontrei notas neste trecho. Marque só as pautas (sem títulos), com a pauta inteira de lado a lado.</div> <button class="au-ler">Tentar outra vez</button>';return false;}
    montar(box,t,box._salvar);return true;
  }catch(e){box.innerHTML='<div class="selo erro">Erro: '+esc(e.message)+'</div> <button class="au-ler">Tentar outra vez</button>';return false;}
}
function paraPNG(dataUrl){return new Promise(res=>{const im=new Image();im.onload=()=>{const c=document.createElement("canvas");c.width=im.width;c.height=im.height;const g=c.getContext("2d");g.fillStyle="#fff";g.fillRect(0,0,c.width,c.height);g.drawImage(im,0,0);res(c.toDataURL("image/png"));};im.src=dataUrl;});}

async function garantirSom(b){
  await Tone.start();
  if(b)b.textContent="⏳ a carregar o violino…";
  await prepararSom();
}
async function tocar(box){
  if(ativo&&ativo.box===box){parar();return;}
  parar();
  const t=box._t,cfg=t.audio,a=analisar(t);const b=box.querySelector(".au-tocar");
  try{await garantirSom(b);}catch(e){b.textContent="▶ Tocar";alert("Não consegui carregar as gravações de violino (sem internet?).");return;}
  violino.volume.value=cfg.vol;
  Tone.Transport.bpm.value=cfg.bpm;
  const spb=60/cfg.bpm,pre=cfg.contagem?4:0,ev=t.notas;
  const fim=Math.ceil(Math.max(...ev.map(e=>e.t+e.d)));
  const voz=e=>cfg.vozes==="cima"?[e.midi[e.midi.length-1]]:cfg.vozes==="baixo"?[e.midi[0]]:e.midi;
  ev.forEach((e,i)=>{Tone.Transport.schedule(time=>{
      const ns=voz(e);ns.forEach(m=>violino.triggerAttackRelease(Tone.Frequency(m,"midi").toFrequency(),Math.max(0.08,e.d*spb*0.97),time,ns.length>1?0.6:0.75));
      Tone.Draw.schedule(()=>{box.querySelectorAll(".na.toca").forEach(x=>x.classList.remove("toca"));const el=box.querySelector('.na[data-i="'+i+'"]');if(el)el.classList.add("toca");},time);
    },(pre+e.t)*spb);});
  if(cfg.metro||pre){for(let k=0;k<pre+fim;k++){if(k>=pre&&!cfg.metro)break;Tone.Transport.schedule(time=>clique.triggerAttackRelease(k%4===0?"C6":"G5","32n",time,k<pre?0.9:0.5),k*spb);}}
  if(cfg.pedal)pedal.triggerAttack(Tone.Frequency(a.tom.pedal,"midi").toFrequency(),Tone.now()+0.05);
  if(cfg.loop){Tone.Transport.loop=true;Tone.Transport.loopStart=pre*spb;Tone.Transport.loopEnd=(pre+fim)*spb;}
  else{Tone.Transport.loop=false;Tone.Transport.schedule(()=>Tone.Draw.schedule(parar,Tone.now()),(pre+fim)*spb+0.3);}
  ativo={box};b.textContent="■ Parar";
  Tone.Transport.start("+0.1");
}

/* ---------- eventos (funcionam em qualquer página: partituras.html e o visualizador do Hermes) ---------- */
let sel=null;
document.addEventListener("click",async e=>{
  const box=e.target.closest(".pt-audio");if(!box||!box._t)return;
  const t=box._t;
  if(e.target.closest(".au-ler")){lerNotas(box);return;}
  if(e.target.closest(".au-reler")){parar();t.notas=null;lerNotas(box);return;}
  if(e.target.closest(".au-tocar")){tocar(box);return;}
  if(e.target.closest(".au-ref")){try{await garantirSom();}catch(x){return;}const a=analisar(t);violino.volume.value=t.audio.vol;violino.triggerAttackRelease(Tone.Frequency(a.tom.pedal,"midi").toFrequency(),2.5);return;}
  const na=e.target.closest(".na");if(na){if(sel)sel.classList.remove("sel");sel=na;na.classList.add("sel");
    if(!ativo){try{await garantirSom();}catch(x){return;}t.notas[+na.dataset.i].midi.forEach(m=>violino.triggerAttackRelease(Tone.Frequency(m,"midi").toFrequency(),0.6));}return;}
  const a=e.target.closest(".au-edit button");if(a&&sel&&box.contains(sel)){
    const i=+sel.dataset.i,ev=t.notas[i],k=a.dataset.a;
    if(k==="del")t.notas.splice(i,1);else{const dlt={up:1,down:-1,"oct+":12,"oct-":-12}[k];ev.midi=ev.midi.map(m=>m+dlt).sort((x,y)=>x-y);}
    parar();box._salvar();montar(box,t,box._salvar);sel=null;
    const novo=box.querySelector('.na[data-i="'+Math.min(i,t.notas.length-1)+'"]');if(novo&&k!=="del"){sel=novo;novo.classList.add("sel");}}
});
document.addEventListener("change",e=>{
  const box=e.target.closest(".pt-audio");if(!box||!box._t||!box._t.audio)return;const t=box._t,c=t.audio;
  if(e.target.matches(".au-bpm,.au-bpm-r")){c.bpm=Math.max(20,Math.min(240,+e.target.value||60));box.querySelector(".au-bpm").value=c.bpm;box.querySelector(".au-bpm-r").value=c.bpm;}
  if(e.target.matches(".au-metro"))c.metro=e.target.checked;
  if(e.target.matches(".au-loop"))c.loop=e.target.checked;
  if(e.target.matches(".au-cont"))c.contagem=e.target.checked;
  if(e.target.matches(".au-pedal"))c.pedal=e.target.checked;
  if(e.target.matches(".au-vozes"))c.vozes=e.target.value;
  if(e.target.matches(".au-vol")){c.vol=+e.target.value;if(violino)violino.volume.value=c.vol;box._salvar();return;}
  box._salvar();
  if(ativo&&ativo.box===box){parar();tocar(box);}
});
document.addEventListener("input",e=>{
  if(e.target.matches(".au-bpm-r")){const box=e.target.closest(".pt-audio");box.querySelector(".au-bpm").value=e.target.value;}
  if(e.target.matches(".au-vol")&&violino){violino.volume.value=+e.target.value;}
});

window.HermesTrechoAudio={montar,lerMusicXML,lerNotas,analisar,tonalidade,parar,temServidor};
})();
