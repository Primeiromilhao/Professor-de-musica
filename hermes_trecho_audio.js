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
const SOLF={C:"Dó",D:"Ré",E:"Mi",F:"Fá",G:"Sol",A:"Lá",B:"Si"},ALT={"-2":"𝄫","-1":"♭","0":"","1":"♯","2":"𝄪"};
/* nome escrito na partitura (Fá♯5, Dó♭5), não deduzido do número MIDI */
const nomeEv=(e,m)=>(e.nm&&e.nm[m])||nomeMidi(m);
let servidor=null;
async function temServidor(){if(servidor===true)return true;
  try{const r=await fetch("/api/estado",{cache:"no-store"});servidor=r.ok&&!!(await r.json()).omr;}catch(e){servidor=false;}return servidor;}

/* ---------- MusicXML → eventos {m,t,d,midi[]} (t e d em semínimas) + tonalidade + ligaduras ---------- */
function lerMusicXML(xml){
  const doc=new DOMParser().parseFromString(xml,"application/xml");
  const parte=doc.querySelector("part");const ev=[];
  if(!parte){ev.tom=null;return ev;}
  let div=1,t0=0;const ligadas={};let fifths=null,modo="",ligaduras=0;
  let esp=0;const VAL=[4,3,2,1.5,1,0.75,2/3,0.5,1/3,0.25,1/6,0.125];
  parte.querySelectorAll(":scope > measure").forEach((med,mi)=>{
    /* 1.ª passagem: o compasso lido soma o que a fórmula de compasso pede? (a leitura automática de
       digitalizações antigas perde barras/notas; sem isto o tempo "anda e pára") */
    let tA=0,s1=null,mx=0,nOn=0;
    for(const el of med.children){
      if(el.tagName==="attributes"){const d=el.querySelector("divisions");if(d)div=+d.textContent||div;
        const b=el.querySelector("time beats"),bt=el.querySelector("time beat-type");if(b&&bt)esp=(+b.textContent)*4/(+bt.textContent);}
      else if(el.tagName==="backup"){if(s1===null)s1=tA;tA-=+((el.querySelector("duration")||{}).textContent||0);}
      else if(el.tagName==="forward"){tA+=+((el.querySelector("duration")||{}).textContent||0);}
      else if(el.tagName==="note"&&!el.querySelector("chord")&&!el.querySelector("grace")){if(s1===null)nOn++;tA+=+((el.querySelector("duration")||{}).textContent||0);mx=Math.max(mx,tA);}
    }
    const soma=(s1===null?mx:s1)/div;let aj=null,u=0,f=1;
    if(esp&&soma>0&&Math.abs(soma-esp)>1e-6&&med.getAttribute("implicit")!=="yes"){
      u=esp/nOn;
      if(s1===null&&VAL.some(v=>Math.abs(v-u)<1e-6))aj="u";else{aj="e";f=esp/soma;}
    }
    const num=med.getAttribute("number")||String(mi+1);
    let t=0,ultimoInicio=0,maxT=0,k=-1,kUlt=0;
    for(const el of med.children){
      if(el.tagName==="attributes"){const d=el.querySelector("divisions");if(d)div=+d.textContent||div;
        const k=el.querySelector("key fifths");if(k&&fifths===null)fifths=+k.textContent;const md=el.querySelector("key mode");if(md&&!modo)modo=md.textContent.trim();}
      else if(el.tagName==="backup"){t-=+((el.querySelector("duration")||{}).textContent||0);}
      else if(el.tagName==="forward"){t+=+((el.querySelector("duration")||{}).textContent||0);}
      else if(el.tagName==="note"){
        const dur=+((el.querySelector("duration")||{}).textContent||0);
        const acorde=!!el.querySelector("chord"),graca=!!el.querySelector("grace");
        if(!acorde&&!graca){k++;kUlt=k;}
        const ini=acorde?ultimoInicio:t;const p=el.querySelector("pitch");
        ligaduras+=[...el.querySelectorAll("slur")].filter(s=>s.getAttribute("type")==="start").length;
        if(p&&!graca){
          const midi=12*(+p.querySelector("octave").textContent+1)+STEP[p.querySelector("step").textContent]+(+((p.querySelector("alter")||{}).textContent||0));
          const lq=aj==="u"?kUlt*u:ini/div*f,start=t0+lq,len=Math.max(aj==="u"?u:dur/div*f,0.125);
          const ties=[...el.querySelectorAll("tie")];
          if(ties.some(x=>x.getAttribute("type")==="stop")&&ligadas[midi]){ligadas[midi].d+=len;}
          else{let e=ev.find(x=>Math.abs(x.t-start)<1e-6&&x.m===mi);if(!e){e={m:mi,t:start,d:len,midi:[],n:num,lt:Math.round(lq*1000)/1000};if(aj)e.aj=aj;ev.push(e);}if(!e.midi.includes(midi))e.midi.push(midi);e.d=Math.max(e.d,len);ligadas[midi]=e;
            const st=p.querySelector("step").textContent,al=Math.round(+((p.querySelector("alter")||{}).textContent||0));
            (e.nm=e.nm||{})[midi]=SOLF[st]+(ALT[al]||"")+p.querySelector("octave").textContent;}
          if(!ties.some(x=>x.getAttribute("type")==="start"))delete ligadas[midi];
        }
        if(!acorde&&!graca){ultimoInicio=t;t+=dur;}
        maxT=Math.max(maxT,t);
      }
    }
    t0+=aj||(esp&&s1!==null)?esp:maxT/div;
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
  passos.push("<b>Isolar e variar.</b> Em «Variar o estudo»: isole os compassos difíceis; depois estude-os com ritmo pontuado (longa–curta e curta–longa) e com arcadas diferentes (separado, 2, 4 e 8 notas por arco, martelé). Cada variação limpa torna o trecho mais seguro.");
  passos.push("<b>Gravar e ser avaliado.</b> No fim, em «🎙 Gravar e o HERMES ouvir», grave a versão que está a estudar: o Hermes diz que notas saíram erradas ou desafinadas e o que fazer a seguir.");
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

/* ---------- 10/12: variações de estudo (isolar compassos, ritmos, arcadas) ---------- */
const RITMOS={escrito:"como está escrito",lc:"pontuado: longa–curta",cl:"pontuado: curta–longa",tres:"grupos de 3 (acento a cada 3)",lento:"notas longas (tudo em semínimas)"};
const ARCOS={escrito:"como está escrito",separado:"tudo separado (détaché)",l2:"2 notas por arco",l4:"4 notas por arco",l8:"8 notas por arco",stacc:"martelé / staccato"};
/* correcções do professor: guardadas por página e compasso (n.º do compasso + tempo dentro dele),
   para que a mesma nota saia certa em qualquer trecho que a inclua. As publicadas vêm de p<N>.cor.json. */
const COR_KEY="hermes:correcoes";
function corLer(){try{return JSON.parse(localStorage.getItem(COR_KEY)||"{}")||{};}catch(e){return {};}}
function corAplicar(ev,id,pub){const tab=Object.assign({},pub||{},corLer()[id]||{});let n=0;
  for(let i=ev.length-1;i>=0;i--){const c=tab[ev[i].n+"|"+ev[i].lt];if(c===undefined)continue;n++;
    if(c==="x")ev.splice(i,1);else{ev[i].midi=c.slice();ev[i].cor=1;}}
  return n;}
function corGuardar(id,e,val){if(!id||!/^pub:/.test(id)||!e||e.n==null)return;const all=corLer();
  (all[id]=all[id]||{})[e.n+"|"+e.lt]=val;try{localStorage.setItem(COR_KEY,JSON.stringify(all));}catch(x){}}
function corConta(){return Object.values(corLer()).reduce((a,o)=>a+Object.keys(o).length,0);}
function compassosDe(ev){return [...new Set(ev.map(e=>e.m))];}
function tocaveis(t){
  const cfg=t.audio||{},todos=t.notas||[];const ms=compassosDe(todos);
  const de=Math.max(1,Math.min(ms.length,+cfg.de||1)),ate=Math.max(de,Math.min(ms.length,+cfg.ate||ms.length));
  const quero=new Set(ms.slice(de-1,ate));
  let ev=todos.filter(e=>quero.has(e.m)).map(e=>({m:e.m,t:e.t,d:e.d,midi:e.midi.slice(),i:todos.indexOf(e)}));
  if(!ev.length)return ev;
  const t0=Math.floor(Math.min(...ev.map(e=>e.t)));ev.forEach(e=>e.t-=t0);
  const r=cfg.ritmo||"escrito";
  if(r==="lento"){let x=0;ev.forEach(e=>{e.t=x;e.d=1;x+=1;});}
  else if(r==="lc"||r==="cl"){
    for(let k=0;k+1<ev.length;k+=2){const a=ev[k],b=ev[k+1];
      if(Math.abs(a.d-b.d)<1e-6&&Math.abs(b.t-(a.t+a.d))<1e-6&&a.d<=1){const f=r==="lc"?1.5:0.5;b.t=a.t+a.d*f;b.d=a.d*(2-f);a.d=a.d*f;}else k--;}
  }
  const arco=cfg.arco||"escrito",n={l2:2,l4:4,l8:8}[arco]||1;
  ev.forEach((e,k)=>{
    e.grupo=Math.floor(k/n);e.inicio=k%n===0;
    e.dur=arco==="stacc"?0.42:arco==="separado"?0.86:n>1?1.0:0.97;
    e.vel=(r==="tres"&&k%3===0)?0.95:arco==="stacc"?0.85:(n>1?(e.inicio?0.8:0.62):0.75);
  });
  ev.de=de;ev.ate=ate;ev.total=ms.length;
  return ev;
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
  const nAj=new Set(ev.filter(e=>e.aj).map(e=>e.m)).size,nSusp=ev.filter(e=>e.midi.some(x=>x<55)).length;
  const nComp=compassosDe(ev).length,play=tocaveis(t),marca={};
  if(cfg.arco&&cfg.arco!=="escrito")play.forEach(p=>{if(p.inicio||cfg.arco==="separado"||cfg.arco==="stacc")marca[p.i]=(p.grupo%2===0)?"⊓":"∨";});
  const dentro=new Set(play.map(p=>p.i));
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
    '</div><div class="au-barra au-var"><b>Variar o estudo:</b>'+
    '<label>ritmo <select class="au-ritmo">'+Object.entries(RITMOS).map(([k,v])=>'<option value="'+k+'"'+(cfg.ritmo===k?" selected":"")+'>'+v+'</option>').join("")+'</select></label>'+
    '<label>arcada <select class="au-arco">'+Object.entries(ARCOS).map(([k,v])=>'<option value="'+k+'"'+(cfg.arco===k?" selected":"")+'>'+v+'</option>').join("")+'</select></label>'+
    '<label>isolar compassos <input class="au-de" type="number" min="1" max="'+nComp+'" value="'+(cfg.de||1)+'"> a <input class="au-ate" type="number" min="1" max="'+nComp+'" value="'+(cfg.ate||nComp)+'"></label>'+
    '</div><div class="au-barra">'+
    '<button class="au-ref" title="Tocar a tónica para afinar">🎯 nota de referência</button>'+
    '<span class="au-info">lá = 440 Hz · '+esc(a.tom.nome)+' · '+ev.length+' notas</span><button class="au-reler" title="Ler outra vez">↻ reler</button></div>'+
    (t.fonte?'<div class="selo ok au-fonte">'+(/^transcrição HERMES/i.test(t.fonte)?'✔ Notas e ritmo conferidos na partitura, compasso a compasso ('+esc(t.fonte)+').':'✔ Notas e ritmo exactos de uma edição digital ('+esc(t.fonte)+') nos compassos que o Hermes encaixou com segurança; os outros vêm da leitura automática.')+'</div>':"")+'<div class="au-notas">'+Object.keys(porComp).map((m,k)=>{const aj=ev[porComp[m][0]].aj;return '<span class="comp'+(aj?" aj":"")+'"'+(aj?' title="'+(aj==="u"?"Ritmo ajustado: o compasso lido não somava a fórmula de compasso; as notas foram tocadas iguais.":"Compasso duvidoso: a leitura não soma a fórmula de compasso (faltam ou sobram notas); foi esticado para manter o pulso.")+'"':"")+'><b>'+(k+1)+(aj?"⚠":"")+'</b>'+porComp[m].map(i=>'<span class="na'+(dentro.has(i)?"":" fora")+(ev[i].midi.some(x=>x<55)?" susp":"")+(ev[i].cor?" corr":"")+'" data-i="'+i+'">'+(marca[i]?'<i class="arco">'+marca[i]+'</i>':"")+ev[i].midi.map(m=>nomeEv(ev[i],m)).join("+")+"</span>").join("")+"</span>";}).join("")+'</div>'+
    (nAj||nSusp?'<div class="selo aviso au-aviso">Leitura automática de uma digitalização antiga: '+(nAj?nAj+' compasso(s) com ⚠ não somavam o compasso e foram acertados para o pulso não variar. ':"")+(nSusp?'Notas a vermelho estão abaixo do Sol grave do violino (erro de leitura). ':"")+'Compare com a partitura e corrija: o Hermes guarda a correcção para essa página.</div>':"")+
    '<div class="au-edit"><small>Confira as notas com a partitura. Para corrigir: toque numa nota e use</small> <button data-a="up">▲ meio-tom</button><button data-a="down">▼ meio-tom</button><button data-a="oct+">▲ 8.ª</button><button data-a="oct-">▼ 8.ª</button><button data-a="del">✕ apagar</button>'+
    (/^pub:/.test(t.omr||"")?' <button class="au-cor" title="Copia as correcções deste aparelho para enviar ao Claude, que as publica para todos">📤 Enviar correcções ('+corConta()+')</button>':"")+'</div>';
  const sv=box.querySelector(".au-vozes");if(sv)sv.value=cfg.vozes;
}

/* 10/12: livros da Escola lidos de antemão pelo servidor (página inteira + caixa de cada compasso).
   O trecho seleccionado = os compassos que caem dentro da selecção -> áudio imediato. */
function cortarPagina(xml,caixas,s){
  const escolhe=lim=>{const r=[];(caixas||[]).forEach((b,i)=>{if(!b)return;
    const ox=Math.max(0,Math.min(b[2],s.x1)-Math.max(b[0],s.x0))/Math.max(1e-6,b[2]-b[0]);
    const oy=Math.max(0,Math.min(b[3],s.y1)-Math.max(b[1],s.y0))/Math.max(1e-6,b[3]-b[1]);
    if(ox>=lim[0]&&oy>=lim[1])r.push(i);});return r;};
  let sel=escolhe([0.5,0.35]);if(!sel.length)sel=escolhe([0.15,0.15]);
  if(!sel.length)return null;
  const doc=new DOMParser().parseFromString(xml,"application/xml");
  const partes=[...doc.querySelectorAll("part")];if(!partes.length)return null;
  partes.slice(1).forEach(p=>p.remove());
  const meds=[...partes[0].querySelectorAll(":scope > measure")];
  const ult={};
  for(let i=0;i<sel[0];i++){const a=meds[i].querySelector(":scope > attributes");if(a)for(const c of a.children)ult[c.tagName]=c.cloneNode(true);}
  meds.forEach((m,i)=>{if(!sel.includes(i))m.remove();});
  const prim=meds[sel[0]];let at=prim.querySelector(":scope > attributes");
  if(!at){at=doc.createElementNS(null,"attributes");prim.insertBefore(at,prim.firstChild);}
  ["divisions","key","time","staves","clef"].forEach(tag=>{if(!at.querySelector(":scope > "+tag)&&ult[tag])at.appendChild(ult[tag]);});
  const ordem=["footnote","level","divisions","key","time","staves","part-symbol","instruments","clef","staff-details","transpose","directive","measure-style"];
  [...at.children].sort((a,b)=>ordem.indexOf(a.tagName)-ordem.indexOf(b.tagName)).forEach(c=>at.appendChild(c));
  return {xml:new XMLSerializer().serializeToString(doc),compassos:sel.length};
}
const dormir=ms=>new Promise(r=>setTimeout(r,ms));
async function lerDoLivro(box){
  const L=box._t.livro,u="/api/livro?pdf="+encodeURIComponent(L.url)+"&p="+L.pagina;let n=0,falhas=0;
  for(;;){
    if(!document.body.contains(box))return "fechado";
    let j;try{j=await (await fetch(u,{cache:"no-store"})).json();}catch(e){if(++falhas>30)return null;await dormir(5000);continue;}
    if(j.pronto){const c=cortarPagina(j.xml,j.compassos,L.sel);return c?{xml:c.xml,id:"livro:"+L.url+":"+L.pagina}:"vazio";}
    if(!j.ok)return null;
    box.innerHTML='<span class="au-espera">⏳ '+(j.a_ler?"O Hermes está a ler esta página do livro":"Esta página está na fila de leitura ("+j.fila+".ª)")+
      '… (2 a 4 min, só desta vez: depois todos os trechos desta página ficam com áudio imediato) · '+(++n*5)+' s</span>';
    await dormir(5000);
  }
}

/* 11/12: páginas lidas de antemão na nuvem (Audiveris) e publicadas com o site: áudio sem o PC.
   08_DADOS/livros_lidos/<pdf sem .pdf>/p<N>.json = {xml, compassos:[[x0,y0,x1,y1]…]} (fracções da página). */
async function lerPublicado(L){
  try{const raiz=location.pathname.replace(/[^/]*$/,""),cam=decodeURIComponent(new URL(L.url,location.href).pathname);
    if(cam.indexOf(raiz)!==0)return null;const base=cam.slice(raiz.length).replace(/\.pdf$/i,"");
    const r=await fetch("08_DADOS/livros_lidos/"+base+"/p"+L.pagina+".json");if(!r.ok)return null;
    const j=await r.json();const c=cortarPagina(j.xml,j.compassos,L.sel);
    let cor=null;try{const rc=await fetch("08_DADOS/livros_lidos/"+base+"/p"+L.pagina+".cor.json");if(rc.ok)cor=await rc.json();}catch(e){}
    return c?{xml:c.xml,id:"pub:"+base+":"+L.pagina,cor,fonte:j.fonte||""}:"vazio";}catch(e){return null;}
}
async function lerNotas(box){
  const t=box._t;
  if(t.livro){
    const r=await lerPublicado(t.livro);
    if(r==="vazio"){box.innerHTML='<div class="selo aviso">Não encontrei compassos dentro da selecção. Marque a pauta inteira, de lado a lado.</div> <button class="au-ler">Tentar outra vez</button>';return false;}
    if(r){const ev=lerMusicXML(r.xml);corAplicar(ev,r.id,r.cor);t.fonte=r.fonte;t.tom=ev.tom;t.notas=ev.slice();t.omr=r.id;box._salvar();
      if(ev.length){montar(box,t,box._salvar);return true;}}
  }
  if(t.livro&&await temServidor()){
    const r=await lerDoLivro(box);
    if(r==="fechado")return false;
    if(r==="vazio"){box.innerHTML='<div class="selo aviso">Não encontrei compassos dentro da selecção. Marque a pauta inteira, de lado a lado.</div> <button class="au-ler">Tentar outra vez</button>';return false;}
    if(r){const ev=lerMusicXML(r.xml);t.tom=ev.tom;t.notas=ev.slice();t.omr=r.id;box._salvar();
      if(ev.length){montar(box,t,box._salvar);return true;}}
    // se o livro falhar, lê o recorte como antes
  }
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
  // 11/12: o navegador pode deixar o som suspenso/interrompido (ex.: iPad depois de mudar de app): tentar acordá-lo
  if(Tone.context.state!=="running"){try{await Tone.context.rawContext.resume();}catch(e){}}
  if(Tone.context.state!=="running")throw new Error("motor");
  if(b)b.textContent="⏳ a carregar o violino…";
  await prepararSom();
}
async function tocar(box){
  if(ativo&&ativo.box===box){parar();return;}
  parar();
  const t=box._t,cfg=t.audio,a=analisar(t);const b=box.querySelector(".au-tocar");
  try{await garantirSom(b);}catch(e){b.textContent="▶ Tocar";alert(e&&e.message==="motor"?"O som do navegador está desligado. Toque no botão vermelho «Ligar motor» (no topo) e depois em ▶ Tocar. No iPhone/iPad, confirme também que o botão do silêncio não está activo.":"Não consegui carregar as gravações de violino (sem internet?).");return;}
  violino.volume.value=cfg.vol;
  Tone.Transport.bpm.value=cfg.bpm;
  const spb=60/cfg.bpm,pre=cfg.contagem?4:0,ev=tocaveis(t);
  if(!ev.length){b.textContent="▶ Tocar";return;}
  const fim=Math.ceil(Math.max(...ev.map(e=>e.t+e.d)));
  const voz=e=>cfg.vozes==="cima"?[e.midi[e.midi.length-1]]:cfg.vozes==="baixo"?[e.midi[0]]:e.midi;
  ev.forEach(e=>{const i=e.i;Tone.Transport.schedule(time=>{
      const ns=voz(e);ns.forEach(m=>violino.triggerAttackRelease(Tone.Frequency(m,"midi").toFrequency(),Math.max(0.06,e.d*spb*e.dur),time,ns.length>1?e.vel*0.8:e.vel));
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
  if(e.target.closest(".au-cor")){const txt=JSON.stringify(corLer());
    const ok=()=>alert("Correcções copiadas ("+corConta()+"). Cole-as na conversa com o Claude para ficarem publicadas para todos.");
    if(navigator.clipboard)navigator.clipboard.writeText(txt).then(ok,()=>prompt("Copie este texto:",txt));else prompt("Copie este texto:",txt);return;}
  const a=e.target.closest(".au-edit button");if(a&&sel&&box.contains(sel)){
    const i=+sel.dataset.i,ev=t.notas[i],k=a.dataset.a;
    if(k==="del"){t.notas.splice(i,1);corGuardar(t.omr,ev,"x");}else{const dlt={up:1,down:-1,"oct+":12,"oct-":-12}[k];ev.midi=ev.midi.map(m=>m+dlt).sort((x,y)=>x-y);ev.cor=1;corGuardar(t.omr,ev,ev.midi);}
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
  if(e.target.matches(".au-ritmo,.au-arco,.au-de,.au-ate")){
    if(e.target.matches(".au-ritmo"))c.ritmo=e.target.value;
    if(e.target.matches(".au-arco"))c.arco=e.target.value;
    if(e.target.matches(".au-de"))c.de=+e.target.value||1;
    if(e.target.matches(".au-ate"))c.ate=+e.target.value||1;
    if(c.ate&&c.de&&c.ate<c.de)c.ate=c.de;
    const tocava=ativo&&ativo.box===box;parar();box._salvar();montar(box,t,box._salvar);if(tocava)tocar(box);return;}
  if(e.target.matches(".au-vol")){c.vol=+e.target.value;if(violino)violino.volume.value=c.vol;box._salvar();return;}
  box._salvar();
  if(ativo&&ativo.box===box){parar();tocar(box);}
});
document.addEventListener("input",e=>{
  if(e.target.matches(".au-bpm-r")){const box=e.target.closest(".pt-audio");box.querySelector(".au-bpm").value=e.target.value;}
  if(e.target.matches(".au-vol")&&violino){violino.volume.value=+e.target.value;}
});

window.HermesTrechoAudio={montar,lerMusicXML,lerNotas,cortarPagina,tocaveis,analisar,tonalidade,parar,temServidor};
})();
