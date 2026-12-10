/* HERMES · Buscar partitura → escolher trechos → plano de estudo
   Fontes: IMSLP (API MediaWiki via JSONP; o IMSLP não permite leitura direta por CORS)
           e Wikimedia Commons (API com CORS; os PDF abrem diretamente).
   Regra: só se mostra um ficheiro depois de confirmar na API que ele existe (imageinfo). */
(function(){
"use strict";

/* ---------- compositores confirmados no IMSLP (Category:… existe) ---------- */
const COMPOSITORES=["Accolay, Jean-Baptiste","Albinoni, Tomaso","Bach, Johann Sebastian","Barber, Samuel","Bartók, Béla","Bazzini, Antonio","Beethoven, Ludwig van","Biber, Heinrich Ignaz Franz von","Bloch, Ernest","Boccherini, Luigi","Bohm, Carl","Brahms, Johannes","Bruch, Max","Bériot, Charles-Auguste de","Campagnoli, Bartolomeo","Chausson, Ernest","Chopin, Frédéric","Corelli, Arcangelo","Dancla, Charles","David, Ferdinand","Debussy, Claude","Dont, Jakob","Dvořák, Antonín","Elgar, Edward","Ernst, Heinrich Wilhelm","Fauré, Gabriel","Fibich, Zdeněk","Fiorillo, Federigo","Flesch, Carl","Franck, César","Gade, Niels","Gaviniès, Pierre","Geminiani, Francesco","Glazunov, Aleksandr","Gluck, Christoph Willibald","Goldmark, Carl","Grieg, Edvard","Handel, George Frideric","Haydn, Joseph","Hohmann, Christian Heinrich","Hubay, Jenő","Huber, Adolf","Hřímalý, Jan","Joachim, Joseph","Kabalevsky, Dmitry","Kayser, Heinrich Ernst","Khachaturian, Aram","Konyus, Yuly","Korngold, Erich Wolfgang","Kreisler, Fritz","Kreutzer, Rodolphe","Küchler, Ferdinand","Lalo, Édouard","Laoureux, Nicolas","Leclair, Jean-Marie","Lipiński, Karol Józef","Locatelli, Pietro Antonio","Massenet, Jules","Mazas, Jacques Féréol","Mendelssohn, Felix","Molique, Bernhard","Monti, Vittorio","Mozart, Leopold","Mozart, Wolfgang Amadeus","Nardini, Pietro","Paganini, Niccolò","Polo, Enrico","Portnoff, Leo","Prokofiev, Sergey","Pugnani, Gaetano","Rachmaninoff, Sergei","Ravel, Maurice","Respighi, Ottorino","Rieding, Oskar","Ries, Hubert","Rimsky-Korsakov, Nikolay","Rode, Pierre","Rovelli, Pietro","Saint-Saëns, Camille","Sarasate, Pablo de","Schradieck, Henry","Schubert, Franz","Schumann, Robert","Seitz, Friedrich","Shostakovich, Dmitry","Sibelius, Jean","Sitt, Hans","Spohr, Louis","Stamitz, Carl Philipp","Stravinsky, Igor","Svendsen, Johan","Szymanowski, Karol","Tartini, Giuseppe","Tchaikovsky, Pyotr","Telemann, Georg Philipp","Veracini, Francesco Maria","Vieuxtemps, Henri","Viotti, Giovanni Battista","Vitali, Tomaso Antonio","Vivaldi, Antonio","Wieniawski, Henri","Wieniawski, Józef","Wilhelmj, August","Wohlfahrt, Franz","Ysaÿe, Eugène","Ševčík, Otakar"];

const $=s=>document.querySelector(s);
const esc=s=>String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

/* ---------- normalização e semelhança (para o «quis dizer») ---------- */
function semAcento(s){return s.normalize("NFD").replace(/[̀-ͯ]/g,"").replace(/ł/g,"l").replace(/ø/g,"o");}
function fonetico(s){
  s=semAcento(s.toLowerCase()).replace(/[^a-z ]/g," ");
  return s.replace(/tsch|tch|ch|cz|sz|sch|sh/g,"c").replace(/ph/g,"f").replace(/w/g,"v").replace(/ck|q/g,"k")
          .replace(/y/g,"i").replace(/nh/g,"n").replace(/([^cs])h/g,"$1").replace(/^h/,"")
          .replace(/ie/g,"i").replace(/(.)\1+/g,"$1").replace(/\s+/g," ").trim();
}
function lev(a,b){const m=a.length,n=b.length;if(!m)return n;if(!n)return m;let p=Array.from({length:n+1},(_,i)=>i);
  for(let i=1;i<=m;i++){const c=[i];for(let j=1;j<=n;j++)c[j]=Math.min(p[j]+1,c[j-1]+1,p[j-1]+(a[i-1]===b[j-1]?0:1));p=c;}return p[n];}
function sem(a,b){return 1-lev(a,b)/Math.max(a.length,b.length);}
const COMP=COMPOSITORES.map(c=>{const ap=c.split(",")[0].trim();return {nome:c,apelido:ap,f:fonetico(ap),s:semAcento(ap.toLowerCase()),nomeProprio:(c.split(",")[1]||"").trim()};});

/* palavras que nunca são compositores */
const COMUNS=new Set("concerto concertos violino violin sonata sonatas partita partitas capricho caprichos caprice caprices estudo estudos etude etudes studies sinfonia romance maior menor major minor sol re mi fa la si do para com sem numero opus op the and for de da do dos das em no na solo parte part".split(" "));

function acharCompositor(q){
  const toks=semAcento(q.toLowerCase()).replace(/[^a-z0-9 \-]/g," ").split(/\s+/).filter(Boolean);
  const cands=[];
  toks.forEach((t,i)=>{if(t.length>=4&&!COMUNS.has(t))cands.push({txt:t,pos:[i]});
    if(i+1<toks.length&&!COMUNS.has(t)&&!COMUNS.has(toks[i+1]))cands.push({txt:t+toks[i+1],pos:[i,i+1]});});
  let melhor=null;
  for(const c of cands){const f=fonetico(c.txt);
    for(const k of COMP){
      const exato=c.txt===k.s.replace(/[^a-z]/g,"");
      const v=exato?1:Math.max(sem(f,k.f),sem(c.txt,k.s));
      if(!melhor||v>melhor.v||(v===melhor.v&&k.nome.length<melhor.k.nome.length))melhor={v,k,c,exato};
    }}
  if(!melhor||melhor.v<0.62)return null;
  /* alternativas próximas (ex.: os dois Wieniawski, os dois Mozart) */
  const alts=COMP.filter(k=>k!==melhor.k&&fonetico(k.apelido)===melhor.k.f);
  return {comp:melhor.k,exato:melhor.exato||melhor.v>=0.99,usados:melhor.c.pos,alts,toks};
}

/* ---------- português → termos dos títulos do IMSLP (em inglês) ---------- */
const NOTAS={do:"C",dó:"C",re:"D",ré:"D",mi:"E",fa:"F",fá:"F",sol:"G",la:"A",lá:"A",si:"B"};
function traduzir(toks){
  const out=[];
  for(let i=0;i<toks.length;i++){
    const t=toks[i],n=toks[i+1]||"";
    if(NOTAS[t]!==undefined&&/^(maior|menor|major|minor|sustenido|bemol)$/.test(n)){
      let L=NOTAS[t],j=i+1;
      if(toks[j]==="sustenido"){L+="-sharp";j++;} else if(toks[j]==="bemol"){L+="-flat";j++;}
      const modo=toks[j]==="menor"||toks[j]==="minor"?"minor":"major";
      out.push(L,modo);i=j;continue;}
    if(/^(concerto|concertos)$/.test(t)){out.push("Concerto");continue;}
    if(/^(violino|violin|violinos)$/.test(t)){out.push("Violin");continue;}
    if(/^(capricho|caprichos|caprice|caprices|capriccio)$/.test(t)){out.push("Caprices");continue;}
    if(/^(estudo|estudos|etude|etudes|studies)$/.test(t)){out.push("Etudes");continue;}
    if(/^(sonata|sonatas)$/.test(t)){out.push("Sonata");continue;}
    if(/^(partita|partitas)$/.test(t)){out.push("Partita");continue;}
    if(/^(romance|romanza)$/.test(t)){out.push("Romance");continue;}
    if(/^(sinfonia|symphony)$/.test(t)){out.push("Symphony");continue;}
    if(/^(n|no|nº|numero|número|n\.)$/.test(t)&&/^\d+$/.test(n)){out.push("No."+n);i++;continue;}
    if(/^\d+$/.test(t)){out.push(t);continue;}
    if(/^op\.?\d*$/.test(t)){out.push(t.replace(/^op\.?/,"Op.")+(/\d/.test(t)?"":(n.match(/^\d+$/)?(i++,n):"")));continue;}
    if(/^(k|kv|bwv|rv|hob)\.?\d+$/.test(t)){out.push(t.toUpperCase().replace(/^KV/,"K"));continue;}
    if(/^(para|com|em|de|da|do|dos|das|o|a|e|the|for|and|in|maior|menor)$/.test(t))continue;
    out.push(t);
  }
  return out;
}

/* ---------- acesso ao IMSLP (JSONP) e ao Commons (CORS) ---------- */
let jn=0;
function jsonp(url,ms=20000){return new Promise((res,rej)=>{const cb="__hermes_jp"+(++jn);const s=document.createElement("script");
  const t=setTimeout(()=>{limpa();rej(new Error("O IMSLP não respondeu a tempo"));},ms);
  function limpa(){clearTimeout(t);delete window[cb];s.remove();}
  window[cb]=d=>{limpa();res(d);};s.onerror=()=>{limpa();rej(new Error("Sem ligação ao IMSLP"));};
  s.src=url+(url.includes("?")?"&":"?")+"format=json&callback="+cb;document.head.appendChild(s);});}
const IMSLP="https://imslp.org/api.php?";
const imslp=p=>jsonp(IMSLP+new URLSearchParams(p).toString());
async function commons(p){const u="https://commons.wikimedia.org/w/api.php?"+new URLSearchParams(Object.assign({format:"json",origin:"*"},p));const r=await fetch(u);if(!r.ok)throw new Error("Commons "+r.status);return r.json();}

async function resolverRedirects(titulos){
  const mapa={};
  for(let i=0;i<titulos.length;i+=40){
    const r=await imslp({action:"query",titles:titulos.slice(i,i+40).join("|"),redirects:1});
    const norm={},red={};(r.query.normalized||[]).forEach(x=>norm[x.from]=x.to);(r.query.redirects||[]).forEach(x=>red[x.from]=x.to);
    const exist={};Object.values(r.query.pages||{}).forEach(p=>{if(!("missing" in p))exist[p.title]=1;});
    titulos.slice(i,i+40).forEach(t=>{let f=norm[t]||t;f=red[f]||f;if(exist[f])mapa[t]=f;});
  }
  return mapa;
}

/* ---------- 1. PESQUISA ---------- */
const est=$("#pt-estado");
function estado(t,cls){est.className="pt-estado "+(cls||"");est.innerHTML=t;}

async function pesquisar(q,forcarComp){
  q=q.trim();if(!q)return;
  $("#pt-sugestao").hidden=true;$("#pt-obras").innerHTML="";$("#pt-commons").innerHTML="";$("#pt-ficheiros").innerHTML="";
  estado("A procurar no IMSLP…");
  const toksPT=semAcento(q.toLowerCase()).replace(/[^a-z0-9 .\-]/g," ").split(/\s+/).filter(Boolean);
  let achado=forcarComp?{comp:COMP.find(k=>k.nome===forcarComp),exato:true,usados:[],alts:[]}:acharCompositor(q);
  let resto=toksPT.filter((t,i)=>!(achado&&achado.usados.includes(i)));
  let termos=traduzir(resto);
  if(achado&&!achado.exato){
    const outras=[achado.comp,...achado.alts];
    $("#pt-sugestao").innerHTML="Quis dizer: "+outras.map(k=>'<a data-comp="'+esc(k.nome)+'">'+esc(k.nomeProprio+" "+k.apelido)+"</a>").join(" ")+
      ' <small>(escreveu «'+esc(toksPT.filter((t,i)=>achado.usados.includes(i)).join(" "))+'»; a pesquisa abaixo já usa a 1.ª sugestão)</small>';
    $("#pt-sugestao").hidden=false;
  }
  const apelido=achado?achado.comp.apelido:"";
  if(achado&&!termos.length)termos=["Violin"];
  const srs=[apelido,...termos].join(" ").trim();
  let titulos=[];
  try{
    const r=await imslp({action:"query",list:"search",srsearch:srs,srwhat:"title",srlimit:50,srnamespace:0});
    titulos=(r.query&&r.query.search||[]).map(x=>x.title);
    if(!titulos.length&&termos.length>1){ /* tenta com menos palavras */
      const r2=await imslp({action:"query",list:"search",srsearch:[apelido,termos[0]].join(" ").trim(),srwhat:"title",srlimit:50,srnamespace:0});
      titulos=(r2.query&&r2.query.search||[]).map(x=>x.title);}
  }catch(e){estado("Erro a contactar o IMSLP: "+esc(e.message),"erro");return;}
  /* redirects → título final (e só obras que existem) */
  let mapa={};try{mapa=await resolverRedirects(titulos);}catch(e){}
  const vistos=new Set();let obras=[];
  titulos.forEach(t=>{const f=mapa[t];if(f&&!vistos.has(f)){vistos.add(f);obras.push(f);}});
  if(achado)obras=obras.filter(t=>semAcento(t).toLowerCase().includes("("+semAcento(apelido).toLowerCase()));
  const tn=termos.map(x=>semAcento(x.toLowerCase()));
  obras.sort((a,b)=>pont(b)-pont(a));
  function pont(t){const s=semAcento(t.toLowerCase());let p=0;tn.forEach(x=>{if(s.includes(x.toLowerCase()))p+=2;});if(/violin|violon|violine/.test(s))p+=1;if(/arrang|transcri|cadenz|studies on|elaborate/.test(s))p-=1;return p;}
  obras=obras.slice(0,30);
  if(!obras.length){
    let msg="Não encontrei obras no IMSLP para «"+esc(q)+"».";
    if(!achado)msg+=" Experimente escrever também o nome do compositor (ex.: «Mozart concerto 3»).";
    estado(msg,"aviso");
  }else estado(obras.length+" obra(s) no IMSLP"+(achado?" de <b>"+esc(achado.comp.nome)+"</b>":"")+". Escolha uma para ver os ficheiros de violino verificados.");
  $("#pt-obras").innerHTML=obras.map(t=>{const m=t.match(/^(.*) \(([^)]*)\)$/);return '<button class="pt-obra" data-obra="'+esc(t)+'"><b>'+esc(m?m[1]:t)+"</b><small>"+esc(m?m[2]:"")+"</small></button>";}).join("");
  /* Commons em paralelo (PDF que abrem diretamente) */
  pesquisarCommons(apelido,termos);
}

$("#pt-form").addEventListener("submit",e=>{e.preventDefault();pesquisar($("#pt-q").value);});
$("#pt-sugestao").addEventListener("click",e=>{const a=e.target.closest("a[data-comp]");if(!a)return;
  const k=COMP.find(x=>x.nome===a.dataset.comp);const ach=acharCompositor($("#pt-q").value);
  let toks=$("#pt-q").value.split(/\s+/);if(ach)toks=toks.filter((t,i)=>!ach.usados.includes(i));
  $("#pt-q").value=(k.apelido+" "+toks.join(" ")).trim();pesquisar($("#pt-q").value,k.nome);});
$("#pt-obras").addEventListener("click",e=>{const b=e.target.closest(".pt-obra");if(!b)return;
  document.querySelectorAll(".pt-obra").forEach(x=>x.classList.toggle("ativo",x===b));abrirObra(b.dataset.obra);});

/* ---------- ficheiros de uma obra (IMSLP) ---------- */
function limparWiki(s){
  if(!s)return "";
  s=s.replace(/\[\[[^\]|]*\|([^\]]*)\]\]/g,"$1").replace(/\[\[([^\]]*)\]\]/g,"$1");
  for(let k=0;k<4;k++)s=s.replace(/\{\{([^{}]*)\}\}/g,(m,inn)=>{const p=inn.split("|");const nome=p[0].trim().toLowerCase();
    if(nome==="k")return p[1]||"";if(nome==="flat")return "♭";if(nome==="sharp")return "♯";
    if(/^link(ed|arr|work)?$/.test(nome))return (p[1]||"")+" "+(p[2]||"");
    if(nome==="p")return [p[1],p[3],p[4],p[5]].filter(Boolean).join(", ");
    return p.slice(1).filter(x=>x&&!/^\d+$/.test(x)).join(", ");});
  return s.replace(/<br\s*\/?>/gi," · ").replace(/''+/g,"").replace(/\s+/g," ").trim();
}
function lerFicheiros(w){
  const i=w.indexOf("*****FILES*****");if(i<0)return [];
  let txt=w.slice(i);const f=txt.indexOf("*****WORK INFO*****");if(f>0)txt=txt.slice(0,f);
  const linhas=txt.split("\n");const lista=[];let sec=[],bloco=null;
  const fecha=()=>{if(bloco){bloco.nomes.forEach(x=>lista.push(Object.assign({},x,{editor:bloco.editor,editora:bloco.editora,direitos:bloco.direitos,secao:bloco.secao.slice()})));bloco=null;}};
  for(const l of linhas){
    const h=l.match(/^(={2,6})\s*\*?(.*?)\s*\1\s*$/);
    if(h){fecha();const n=h[1].length;sec=sec.slice(0,n-2);sec[n-2]=limparWiki(h[2]);continue;}
    if(/^\{\{#fte:imslpfile/.test(l)){fecha();bloco={nomes:[],secao:sec.filter(Boolean),editor:"",editora:"",direitos:""};continue;}
    if(!bloco)continue;
    let m=l.match(/^\|File Name (\d+)=(.*)$/);if(m){bloco.nomes[+m[1]-1]=Object.assign(bloco.nomes[+m[1]-1]||{},{nome:m[2].trim()});continue;}
    m=l.match(/^\|File Description (\d+)=(.*)$/);if(m){bloco.nomes[+m[1]-1]=Object.assign(bloco.nomes[+m[1]-1]||{},{desc:limparWiki(m[2])});continue;}
    m=l.match(/^\|Editor=(.*)$/);if(m){bloco.editor=limparWiki(m[1]);continue;}
    m=l.match(/^\|Publisher Information=(.*)$/);if(m){bloco.editora=limparWiki(m[1]);continue;}
    m=l.match(/^\|Copyright=(.*)$/);if(m){bloco.direitos=m[1].trim();continue;}
  }
  fecha();
  return lista.filter(x=>x&&x.nome&&/\.pdf$/i.test(x.nome));
}
function classificar(x){
  const s=(x.secao.join(" / ")+" | "+(x.desc||"")).toLowerCase();
  const d=(x.desc||"").toLowerCase();
  const arranjo=/arrangements|transcriptions/.test(s);
  const outroInstr=/\b(cello|viola|flute|oboe|clarinet|bassoon|horn|trumpet|trombone|tuba|guitar|mandolin|piano solo|euphonium|saxophone)\b/.test(d)||/for (cello|viola|flute|oboe|clarinet|guitar|mandolin|piano|horn|trumpet|trombone|tuba|bassoon|euphonium)\b/.test(s);
  const orquestraViolinos=/violins?\s+(i|ii|1|2)\b|^violins\b/.test(d);
  const violino=/(violin|violino|violine|violon)/.test(d)||/=?violin solo|solo violin/.test(s)&&/part/.test(d)||/solo part/.test(d);
  if(outroInstr||orquestraViolinos)return null;
  if(/cadenz/.test(s)&&!/violin/.test(d))return "cadencias";
  if(!arranjo&&(violino||(/violin solo/.test(x.secao.join(" ").toLowerCase())&&/part/.test(d))))return "parte";
  if(arranjo&&/violin and piano|violin & piano/.test(s)&&/violin/.test(d))return "parte";
  if(!arranjo&&/score|complete|caprice|no\.|nos\.|book|part \d|heft|volume/.test(d))return "partitura";
  if(arranjo&&/violin and piano/.test(s)&&/score/.test(d))return "violino_piano";
  return null;
}
const GRUPOS={parte:"Parte de violino",partitura:"Partitura (original)",violino_piano:"Versão violino e piano",cadencias:"Cadências"};

async function abrirObra(titulo){
  const box=$("#pt-ficheiros");box.innerHTML='<div class="pt-estado">A ler a página da obra e a verificar cada ficheiro…</div>';
  let w;
  try{const r=await imslp({action:"query",prop:"revisions",rvprop:"content",titles:titulo,redirects:1});
    const p=Object.values(r.query.pages)[0];w=p.revisions[0]["*"];}catch(e){box.innerHTML='<div class="pt-estado erro">Não consegui ler a obra: '+esc(e.message)+"</div>";return;}
  const fich=lerFicheiros(w).map(x=>Object.assign(x,{grupo:classificar(x)})).filter(x=>x.grupo);
  if(!fich.length){box.innerHTML='<div class="pt-estado aviso">Esta página do IMSLP não tem PDF de violino que eu consiga identificar. <a target="_blank" rel="noopener" href="https://imslp.org/wiki/'+encodeURIComponent(titulo.replace(/ /g,"_"))+'">Ver a página no IMSLP</a></div>';return;}
  /* VERIFICAÇÃO: o ficheiro existe? tamanho? */
  const info={};
  for(let i=0;i<fich.length;i+=40){
    try{const r=await imslp({action:"query",prop:"imageinfo",iiprop:"size|mime",titles:fich.slice(i,i+40).map(x=>"File:"+x.nome).join("|")});
      const norm={};(r.query.normalized||[]).forEach(n=>norm[n.to]=n.from);
      Object.values(r.query.pages).forEach(p=>{const orig=(norm[p.title]||p.title).replace(/^File:/,"");if(p.imageinfo&&p.imageinfo[0])info[orig]=p.imageinfo[0];});}catch(e){}
  }
  const ok=fich.filter(x=>info[x.nome]&&/pdf/.test(info[x.nome].mime||"pdf"));
  const falhados=fich.length-ok.length;
  const ordem=["parte","partitura","violino_piano","cadencias"];
  const urlObra="https://imslp.org/wiki/"+encodeURIComponent(titulo.replace(/ /g,"_"));
  let h='<div class="pt-estado"><b>'+esc(titulo)+'</b><br>'+ok.length+" ficheiro(s) confirmados no IMSLP"+(falhados?" · "+falhados+" descartado(s) por não existirem":"")+
    '. Clique «Abrir no IMSLP», descarregue o PDF e depois arraste-o para a caixa no fim desta página. <small>(Na 1.ª vez o IMSLP pode pedir «Start Verification» para confirmar que é uma pessoa — é normal.)</small> <a target="_blank" rel="noopener" href="'+urlObra+'">Página da obra</a></div>';
  for(const g of ordem){const xs=ok.filter(x=>x.grupo===g);if(!xs.length)continue;
    h+='<div class="pt-grupo"><h3>'+GRUPOS[g]+" ("+xs.length+")</h3>"+xs.slice(0,12).map(x=>fichHTML(x,info[x.nome],titulo)).join("")+"</div>";}
  box.innerHTML=h;
}
function seloDireitos(d){
  if(!d)return '<span class="selo aviso">direitos não indicados</span>';
  if(/non-pd/i.test(d))return '<span class="selo erro">'+esc(d)+" (pode estar bloqueado no seu país)</span>";
  if(/public domain/i.test(d))return '<span class="selo ok">domínio público</span>';
  return '<span class="selo ok">'+esc(d.replace("Creative Commons","CC"))+"</span>";
}
function fichHTML(x,ii,titulo){
  const mb=ii&&ii.size?(ii.size/1048576).toFixed(1)+" MB":"";
  const url="https://imslp.org/wiki/File:"+encodeURIComponent(x.nome.replace(/ /g,"_"));
  return '<div class="pt-fich"><div class="info"><b>'+esc(x.desc||x.nome)+'</b><small>'+esc([x.editor,x.editora].filter(Boolean).join(" · ")||x.secao.join(" / "))+'</small>'+
    '<small><span class="selo ok">✓ verificado</span>'+seloDireitos(x.direitos)+esc(mb)+"</small></div>"+
    '<div class="acoes"><a class="pt-primario" target="_blank" rel="noopener" href="'+url+'">Abrir no IMSLP</a>'+
    '<button data-memo="'+esc(titulo)+'|'+esc(x.desc||"")+'|'+esc(x.editor||"")+'">Já descarreguei</button></div></div>';
}
let fonteMemo=null;
document.addEventListener("click",e=>{
  const b=e.target.closest("button[data-memo]");if(b){const p=b.dataset.memo.split("|");fonteMemo={obra:p[0],desc:p[1],editor:p[2],fonte:"IMSLP"};$("#pt-file").click();return;}
  const c=e.target.closest("button[data-commons]");if(c){abrirCommons(c.dataset.commons,c.dataset.titulo);}
});

/* ---------- Wikimedia Commons ---------- */
async function pesquisarCommons(apelido,termos){
  const srs=[apelido,...termos.filter(t=>!/^(major|minor|Violin)$/.test(t))].join(" ").trim();
  if(!srs)return;
  try{
    const r=await commons({action:"query",list:"search",srsearch:srs+" filemime:application/pdf",srnamespace:6,srlimit:12});
    const tit=(r.query.search||[]).map(x=>x.title);if(!tit.length)return;
    const ii=await commons({action:"query",prop:"imageinfo",iiprop:"url|size|extmetadata",titles:tit.join("|")});
    const lista=Object.values(ii.query.pages).filter(p=>p.imageinfo&&p.imageinfo[0]&&/\.pdf$/i.test(p.title)&&!(p.imageinfo[0].pagecount&&p.imageinfo[0].pagecount<3)).filter(p=>!apelido||semAcento(p.title.toLowerCase()).includes(semAcento(apelido.toLowerCase())))
      .filter(p=>/violin|violon|violine|violino|etude|caprice|studi|exerci|op\.|concert|sonat|partit|variation/i.test(p.title)&&!/\bplay\b|\bacts?\b|piano pour|for piano|novel|\(IA cu\d/i.test(p.title));
    if(!lista.length)return;
    const h='<div class="pt-grupo"><h3>Wikimedia Commons · abre diretamente no Hermes ('+lista.length+')</h3>'+lista.map(p=>{const i=p.imageinfo[0],m=i.extmetadata||{};const lic=(m.LicenseShortName&&m.LicenseShortName.value)||"";
      return '<div class="pt-fich"><div class="info"><b>'+esc(p.title.replace(/^File:/,"").replace(/\.pdf$/i,""))+'</b><small><span class="selo ok">✓ verificado</span><span class="selo ok">'+esc(lic)+"</span>"+(i.size/1048576).toFixed(1)+' MB'+(i.pagecount?' · '+i.pagecount+' pág.':'')+'</small></div><div class="acoes"><button class="pt-primario" data-commons="'+esc(i.url)+'" data-titulo="'+esc(p.title.replace(/^File:/,""))+'">Abrir aqui</button><a target="_blank" rel="noopener" href="'+esc(i.descriptionurl)+'">Ver no Commons</a></div></div>';}).join("")+"</div>";
    $("#pt-commons").innerHTML=h;
  }catch(e){}
}
async function abrirCommons(url,titulo){
  estado("A descarregar do Wikimedia Commons…");
  try{const r=await fetch(url);if(!r.ok)throw new Error("HTTP "+r.status);const buf=await r.arrayBuffer();
    await abrirPDF(buf,{obra:titulo,fonte:"Wikimedia Commons",url});}catch(e){estado("Não consegui abrir: "+esc(e.message),"erro");}
}

/* ---------- carregar PDF do computador ---------- */
$("#pt-file").addEventListener("change",async e=>{const f=e.target.files[0];if(!f)return;const buf=await f.arrayBuffer();
  const meta=fonteMemo?Object.assign({},fonteMemo,{ficheiro:f.name}):{obra:f.name.replace(/\.pdf$/i,""),fonte:"PDF do computador",ficheiro:f.name};fonteMemo=null;e.target.value="";abrirPDF(buf,meta);});
const zona=$(".pt-carregar");
["dragover","dragenter"].forEach(t=>document.addEventListener(t,e=>{e.preventDefault();zona.classList.add("sobre");}));
["dragleave","drop"].forEach(t=>document.addEventListener(t,e=>{e.preventDefault();if(t==="drop"||e.target===zona)zona.classList.remove("sobre");}));
document.addEventListener("drop",async e=>{const f=[...(e.dataTransfer.files||[])].find(x=>/pdf$/i.test(x.type)||/\.pdf$/i.test(x.name));if(!f)return;
  const buf=await f.arrayBuffer();const meta=fonteMemo?Object.assign({},fonteMemo,{ficheiro:f.name}):{obra:f.name.replace(/\.pdf$/i,""),fonte:"PDF do computador",ficheiro:f.name};fonteMemo=null;abrirPDF(buf,meta);});

/* ---------- 2. LEITOR E SELEÇÃO DE TRECHOS ---------- */
if(window.pdfjsLib)pdfjsLib.GlobalWorkerOptions.workerSrc="https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js";
let doc=null,meta=null,zoom=1.3,rets=[],nRet=0;
async function abrirPDF(buf,m){
  if(!window.pdfjsLib){alert("O leitor de PDF não carregou (sem internet?).");return;}
  const copia=buf&&buf.slice?buf.slice(0):buf;   // o pdf.js fica com o original (transfere-o para o worker)
  try{doc=await pdfjsLib.getDocument({data:buf}).promise;}catch(e){estado("Este ficheiro não é um PDF válido: "+esc(e.message),"erro");return;}
  meta=m;rets=[];nRet=0;
  $("#pt-obra-titulo").textContent=m.obra||"Partitura";
  $("#pt-obra-fonte").textContent=[m.desc,m.editor,m.fonte,doc.numPages+" página(s)"].filter(Boolean).join(" · ");
  irPara("leitor");desenharPaginas();
  ligarCentral(copia,m);
}
// 10/12 (Bruno: «uma área única para todos os PDF»): guarda o PDF no Hermes e abre-o na área central de estudo
async function ligarCentral(buf,m){
  const fonte=$("#pt-obra-fonte");if(!fonte)return;
  const antigo=document.getElementById("pt-central");if(antigo)antigo.remove();
  const b=document.createElement("button");b.id="pt-central";b.className="pt-primario";b.type="button";
  b.textContent="🎻 Estudar na área central do Hermes (áudio, metrónomo, trechos, dedilhado, gravar)";
  fonte.after(b);
  b.onclick=async()=>{
    b.disabled=true;b.textContent="⏳ a guardar no Hermes…";
    try{
      const nome=(m.obra||"partitura").normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/[^A-Za-z0-9_-]+/g,"_").slice(0,50)||"partitura";
      const r=await fetch("/api/biblioteca?id="+encodeURIComponent(nome),{method:"POST",headers:{"Content-Type":"application/pdf"},body:buf});
      const j=await r.json();if(!j.ok)throw new Error(j.erro||"falhou");
      location.href="hermes.html?abrir="+encodeURIComponent(j.url)+"&titulo="+encodeURIComponent(m.obra||nome);
    }catch(e){b.disabled=false;b.textContent="🎻 Estudar na área central do Hermes";alert("Não consegui guardar no Hermes: "+e.message+" (no tablet use https://192.168.1.248:8443).");}
  };
}
let obsPag=null,geracao=0;
async function desenharPaginas(){
  const box=$("#pt-paginas");box.innerHTML="";const g=++geracao;
  if(obsPag)obsPag.disconnect();
  obsPag=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting&&!e.target.dataset.feito){e.target.dataset.feito=1;renderPag(e.target);}}),{rootMargin:"800px 0px"});
  for(let n=1;n<=doc.numPages;n++){
    if(g!==geracao)return;
    const pg=await doc.getPage(n);const vp=pg.getViewport({scale:zoom});
    const div=document.createElement("div");div.className="pt-pag";div.dataset.p=n;div.style.width=vp.width+"px";div.style.height=vp.height+"px";
    div.insertAdjacentHTML("beforeend",'<span class="num">'+n+"</span>");box.appendChild(div);
    ligarSelecao(div);obsPag.observe(div);
  }
  desenharRets();
}
// 10/12: no tablet, se o ecrã for para segundo plano a meio do desenho, a página ficava em branco para sempre
// (já marcada como «feita»). Agora: limite de tempo; se falhar, desmarca e volta a tentar quando o ecrã regressar.
async function renderPag(div){
  const limite=(p,ms)=>Promise.race([p,new Promise((_,j)=>setTimeout(()=>j(new Error("lento")),ms))]);
  try{
    const pg=await limite(doc.getPage(+div.dataset.p),15000);const vp=pg.getViewport({scale:zoom});
    const cv=document.createElement("canvas");cv.width=vp.width*devicePixelRatio;cv.height=vp.height*devicePixelRatio;cv.style.width=vp.width+"px";cv.style.height=vp.height+"px";
    div.querySelectorAll("canvas").forEach(c=>c.remove());div.prepend(cv);
    await limite(pg.render({canvasContext:cv.getContext("2d"),viewport:pg.getViewport({scale:zoom*devicePixelRatio}),intent:"print"}).promise,30000);
    div.dataset.ok=1;
  }catch(e){delete div.dataset.feito;console.warn("Hermes: página "+div.dataset.p+" por desenhar —",e&&e.message);}
}
function redesenharEmFalta(){
  document.querySelectorAll(".pt-pag").forEach(d=>{if(d.dataset.feito&&!d.dataset.ok){delete d.dataset.feito;}
    if(!d.dataset.feito&&obsPag){obsPag.unobserve(d);obsPag.observe(d);}});
}
document.addEventListener("visibilitychange",()=>{if(document.visibilityState==="visible")setTimeout(redesenharEmFalta,300);});
function ligarSelecao(div){
  let ini=null,el=null;
  div.addEventListener("pointerdown",e=>{if(e.target.closest(".pt-ret"))return;if(e.pointerType!=="mouse"&&!document.body.classList.contains("pt-marcar"))return;e.preventDefault();const r=div.getBoundingClientRect();ini={x:e.clientX-r.left,y:e.clientY-r.top};
    el=document.createElement("div");el.className="pt-ret";div.appendChild(el);try{div.setPointerCapture(e.pointerId);}catch(_){} });
  div.addEventListener("pointermove",e=>{if(!ini)return;const r=div.getBoundingClientRect();const x=Math.max(0,Math.min(r.width,e.clientX-r.left)),y=Math.max(0,Math.min(r.height,e.clientY-r.top));
    Object.assign(el.style,{left:Math.min(x,ini.x)+"px",top:Math.min(y,ini.y)+"px",width:Math.abs(x-ini.x)+"px",height:Math.abs(y-ini.y)+"px"});});
  div.addEventListener("pointerup",()=>{if(!ini)return;const r=div.getBoundingClientRect();const w=parseFloat(el.style.width||0),h=parseFloat(el.style.height||0);
    if(w>12&&h>12)rets.push({id:++nRet,p:+div.dataset.p,x:parseFloat(el.style.left)/r.width,y:parseFloat(el.style.top)/r.height,w:w/r.width,h:h/r.height});
    el.remove();ini=null;el=null;desenharRets();});
}
function desenharRets(){
  document.querySelectorAll(".pt-pag .pt-ret").forEach(x=>x.remove());
  rets.forEach((t,i)=>{const div=document.querySelector('.pt-pag[data-p="'+t.p+'"]');if(!div)return;
    const el=document.createElement("div");el.className="pt-ret";Object.assign(el.style,{left:t.x*100+"%",top:t.y*100+"%",width:t.w*100+"%",height:t.h*100+"%"});
    el.innerHTML="<span>Trecho "+(i+1)+'</span><button title="Apagar">✕</button>';el.querySelector("button").onclick=()=>{rets=rets.filter(r=>r!==t);desenharRets();};div.appendChild(el);});
  $("#pt-n-trechos").textContent=rets.length+(rets.length===1?" trecho":" trechos");$("#pt-usar").disabled=!rets.length;
}
$("#pt-zoom-mais").onclick=()=>{if(!doc)return;zoom=Math.min(3,zoom+0.2);desenharPaginas();};
$("#pt-zoom-menos").onclick=()=>{if(!doc)return;zoom=Math.max(0.6,zoom-0.2);desenharPaginas();};
$("#pt-limpar").onclick=()=>{rets=[];desenharRets();};
$("#pt-usar").onclick=async()=>{
  const btn=$("#pt-usar");btn.disabled=true;btn.textContent="A recortar…";
  const ord=rets.slice().sort((a,b)=>a.p-b.p||a.y-b.y);const trechos=[];
  for(const t of ord){const pg=await doc.getPage(t.p);const vp=pg.getViewport({scale:300/72});const cv=document.createElement("canvas");cv.width=vp.width;cv.height=vp.height;
    await pg.render({canvasContext:cv.getContext("2d"),viewport:vp,intent:"print"}).promise;
    const c2=document.createElement("canvas");c2.width=Math.round(t.w*vp.width);c2.height=Math.round(t.h*vp.height);
    c2.getContext("2d").drawImage(cv,t.x*vp.width,t.y*vp.height,c2.width,c2.height,0,0,c2.width,c2.height);
    trechos.push({img:c2.toDataURL("image/jpeg",0.9),pagina:t.p,tecnicas:[],tom:"",bpm:"",nota:""});}
  plano={id:Date.now(),criado:new Date().toISOString(),obra:meta.obra,fonte:[meta.desc,meta.editor,meta.fonte].filter(Boolean).join(" · "),url:meta.url||"",nivel:"intermedio",trechos};
  await guardar(plano);btn.textContent="Carregar só os trechos →";btn.disabled=false;
  irPara("plano");mostrarTrechos();
};

/* ---------- 3. PLANO DE ESTUDO ---------- */
/* Títulos das obras do Ševčík confirmados no IMSLP (Category:Ševčík,_Otakar) e
   conteúdo das 4 partes do Op.1 confirmado nos metadados do Internet Archive (violinstudiesopu00sevc). */
const SEV={
  op1_1:{t:"Ševčík Op.1, Parte 1 — exercícios na 1.ª posição (e 2.ª–3.ª)",u:"https://imslp.org/wiki/School_of_Violin_Technique,_Op.1_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"},
  op1_2:{t:"Ševčík Op.1, Parte 2 — exercícios da 2.ª à 7.ª posição",u:"https://imslp.org/wiki/School_of_Violin_Technique,_Op.1_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"},
  op1_3:{t:"Ševčík Op.1, Parte 3 — mudanças de posição e escalas",u:"https://imslp.org/wiki/School_of_Violin_Technique,_Op.1_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"},
  op1_4:{t:"Ševčík Op.1, Parte 4 — cordas dobradas, acordes de 3 e 4 sons, pizzicato, harmónicos",u:"https://imslp.org/wiki/School_of_Violin_Technique,_Op.1_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"},
  op2:{t:"Ševčík Op.2 — Escola da técnica do arco",u:"https://imslp.org/wiki/School_of_Bowing_Technique,_Op.2_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"},
  op3:{t:"Ševčík Op.3 — 40 Variações (arco)",u:"https://imslp.org/wiki/40_Variations,_Op.3_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"},
  op6:{t:"Ševčík Op.6 — Escola de violino para principiantes",u:"https://imslp.org/wiki/Violin_School_for_Beginners,_Op.6_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"},
  op7:{t:"Ševčík Op.7 — estudos preparatórios do trilo e desenvolvimento das cordas dobradas",u:"https://imslp.org/wiki/Violin_Studies,_Op.7_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"},
  op8:{t:"Ševčík Op.8 — mudanças de posição e estudos preparatórios de escalas",u:"https://imslp.org/wiki/Changes_of_Position_and_Preparatory_Scale_Studies,_Op.8_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"},
  op9:{t:"Ševčík Op.9 — exercícios preparatórios de cordas dobradas",u:"https://imslp.org/wiki/Preparatory_Exercises_in_Double-Stopping,_Op.9_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"},
  op11:{t:"Ševčík Op.11 — Escola da afinação sobre base harmónica",u:"https://imslp.org/wiki/School_of_Intonation_on_an_Harmonic_Basis_for_Violin,_Op.11_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"},
  op16:{t:"Ševčík Op.16 — Escola da interpretação",u:"https://imslp.org/wiki/School_of_Interpretation_for_the_Violin,_Op.16_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"},
  op17:{t:"Ševčík Op.17 — estudos sobre o 2.º Concerto de Wieniawski",u:"https://imslp.org/wiki/Elaborate_Studies_on_Wieniawski's_2nd_Violin_Concerto,_Op.17_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"},
  op18:{t:"Ševčík Op.18 — estudos analíticos sobre o Concerto de Brahms",u:"https://imslp.org/wiki/Analytical_Studies_for_Brahms'_Violin_Concerto,_Op.18_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"},
  op19:{t:"Ševčík Op.19 — estudos analíticos sobre o Concerto de Tchaikovsky",u:"https://imslp.org/wiki/Analytical_studies_for_Tchaikovsky's_Violin_Concerto,_Op.19_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"},
  op20:{t:"Ševčík Op.20 — estudos sobre o 1.º Concerto de Paganini (Allegro)",u:"https://imslp.org/wiki/Elaborate_Studies_and_Analysis_of_Paganini_Allegro_Concerto_No.1,_Op.20_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"},
  op21:{t:"Ševčík Op.21 — estudos analíticos sobre o Concerto de Mendelssohn",u:"https://imslp.org/wiki/Analytical_studies_for_Mendelssohn's_Violin_Concerto,_Op.21_(%C5%A0ev%C4%8D%C3%ADk,_Otakar)"}
};
const COMPL={
  wohlfahrt:{t:"Wohlfahrt Op.45",n:"base"},kayser:{t:"Kayser Op.20",n:"base"},mazas:{t:"Mazas Op.36",n:"intermedio"},
  kreutzer:{t:"Kreutzer — 42 Estudos",n:"intermedio"},fiorillo:{t:"Fiorillo — 36 Estudos",n:"avancado"},rode:{t:"Rode — 24 Caprichos",n:"avancado"},
  dont:{t:"Dont Op.35 — 24 Estudos",n:"avancado"},gavinies:{t:"Gaviniès — 24 Matinées",n:"avancado"},paganini:{t:"Paganini Op.1 — 24 Caprichos",n:"solista"},
  flesch:{t:"Flesch — Sistema de escalas",n:"intermedio"},hrimaly:{t:"Hřímalý — Estudos de escalas",n:"base"}
};
const TECNICAS=[
  {k:"pos1",n:"Afinação na 1.ª posição",sev:["op1_1","op6"],c:["wohlfahrt","kayser"]},
  {k:"posicoes",n:"Posições altas (2.ª–7.ª)",sev:["op1_2"],c:["mazas","kreutzer"]},
  {k:"mudancas",n:"Mudanças de posição",sev:["op8","op1_3"],c:["kreutzer","mazas","rode"]},
  {k:"escalas",n:"Escalas e arpejos rápidos",sev:["op1_3","op8"],c:["hrimaly","flesch","kreutzer"]},
  {k:"duplas",n:"Cordas dobradas (terças, sextas, oitavas, décimas)",sev:["op9","op1_4","op7"],c:["kreutzer","dont","paganini"]},
  {k:"acordes",n:"Acordes de 3 e 4 sons",sev:["op1_4"],c:["kreutzer","rode","dont"]},
  {k:"trilo",n:"Trilos e ornamentos",sev:["op7"],c:["kreutzer"]},
  {k:"harm",n:"Harmónicos / pizzicato de mão esquerda",sev:["op1_4"],c:["paganini"]},
  {k:"detache",n:"Détaché e distribuição do arco",sev:["op2"],c:["kayser","kreutzer"]},
  {k:"cruz",n:"Cruzamento de cordas / bariolage",sev:["op2","op3"],c:["kayser","kreutzer","fiorillo"]},
  {k:"saltado",n:"Spiccato / sautillé / ricochet",sev:["op2","op3"],c:["kreutzer","fiorillo","paganini"]},
  {k:"staccato",n:"Staccato / martelé",sev:["op2","op3"],c:["kreutzer","rode"]},
  {k:"legato",n:"Legato e ligaduras longas",sev:["op2"],c:["mazas","kreutzer"]},
  {k:"afin",n:"Afinação e ouvido harmónico",sev:["op11"],c:["flesch"]},
  {k:"interp",n:"Fraseado e interpretação",sev:["op16"],c:["mazas","rode"]}
];
const NIVEIS={base:0,intermedio:1,avancado:2,solista:3};
let plano=null;

function sevDaObra(obra){
  const s=semAcento((obra||"").toLowerCase());
  if(/brahms/.test(s)&&/concerto/.test(s))return "op18";
  if(/tchaikovsk|tschaikow/.test(s)&&/concerto/.test(s))return "op19";
  if(/mendelssohn/.test(s)&&/concerto/.test(s))return "op21";
  if(/wieniawsk/.test(s)&&/concerto/.test(s)&&/(no\.?\s*2|op\.?\s*22)/.test(s))return "op17";
  if(/paganini/.test(s)&&/concerto/.test(s)&&/(no\.?\s*1|op\.?\s*6)/.test(s))return "op20";
  return null;
}
function mostrarTrechos(){
  if(!plano){$("#pt-trechos").innerHTML='<div class="pt-estado">Ainda não há trechos. Abra uma partitura e marque os trechos.</div>';listarGuardados();return;}
  $("#pt-plano-titulo").textContent="Plano de estudo · "+plano.obra;
  const tons=["","C","G","D","A","E","B","F#","Db","Ab","Eb","Bb","F","Am","Em","Bm","F#m","C#m","Gm","Dm","Cm","Fm","Bbm","Ebm"];
  $("#pt-trechos").innerHTML='<div class="linha">Nível do aluno: <select id="pt-nivel">'+Object.keys(NIVEIS).map(n=>'<option value="'+n+'"'+(plano.nivel===n?" selected":"")+">"+({base:"Base",intermedio:"Intermédio",avancado:"Avançado",solista:"Solista"}[n])+"</option>").join("")+"</select></div>"+
    plano.trechos.map((t,i)=>'<div class="pt-trecho" data-i="'+i+'"><div><h4>Trecho '+(i+1)+' <small>· página '+t.pagina+'</small></h4><img src="'+t.img+'" alt="Trecho '+(i+1)+'"><div class="pt-audio" data-analise="1" data-i="'+i+'"></div></div><div>'+
      '<b>O que este trecho pede?</b><div class="pt-tec">'+TECNICAS.map(x=>'<label><input type="checkbox" value="'+x.k+'"'+(t.tecnicas.includes(x.k)?" checked":"")+"> "+x.n+"</label>").join("")+"</div>"+
      '<div class="linha">Tonalidade <select data-campo="tom">'+tons.map(x=>'<option'+(t.tom===x?" selected":"")+">"+x+"</option>").join("")+'</select> Andamento final (BPM) <input type="number" data-campo="bpm" min="30" max="240" value="'+esc(t.bpm)+'" style="width:70px"></div>'+
      '<div class="linha"><input type="text" data-campo="nota" placeholder="Nota (ex.: compassos 12–20, mudança 1.ª→5.ª)" value="'+esc(t.nota)+'" style="flex:1"></div></div></div>').join("");
  if(window.HermesTrechoAudio){HermesTrechoAudio.parar();const caixas=[...document.querySelectorAll(".pt-audio")];
    caixas.forEach(box=>HermesTrechoAudio.montar(box,plano.trechos[+box.dataset.i],()=>guardar(plano)));
    // 10/12 (Bruno: «seleciono o trecho e já me dá a análise»): lê as notas sozinho, um trecho de cada vez
    caixas.filter(box=>{const t=plano.trechos[+box.dataset.i];return t&&!(t.notas&&t.notas.length);})
      .reduce((fila,box)=>fila.then(()=>document.body.contains(box)?HermesTrechoAudio.lerNotas(box):null).catch(()=>null),Promise.resolve());}
  listarGuardados();
}
$("#pt-trechos").addEventListener("change",e=>{if(!plano||e.target.closest(".pt-audio"))return;
  if(e.target.id==="pt-nivel"){plano.nivel=e.target.value;guardar(plano);return;}
  const box=e.target.closest(".pt-trecho");if(!box)return;const t=plano.trechos[+box.dataset.i];
  if(e.target.type==="checkbox")t.tecnicas=[...box.querySelectorAll(".pt-tec input:checked")].map(x=>x.value);
  else if(e.target.dataset.campo)t[e.target.dataset.campo]=e.target.value;
  guardar(plano);});
$("#pt-trechos").addEventListener("input",e=>{if(!plano||!e.target.dataset.campo||e.target.closest(".pt-audio"))return;const box=e.target.closest(".pt-trecho");plano.trechos[+box.dataset.i][e.target.dataset.campo]=e.target.value;});

$("#pt-gerar").onclick=()=>{
  if(!plano)return;guardar(plano);
  const dias=Math.max(3,Math.min(42,+$("#pt-dias").value||14)),min=Math.max(15,+$("#pt-min").value||60);
  const nv=NIVEIS[plano.nivel||"intermedio"];
  const sevObra=sevDaObra(plano.obra);
  const semTec=plano.trechos.filter(t=>!t.tecnicas.length).length;
  /* métodos por trecho: Ševčík sempre primeiro */
  const porTrecho=plano.trechos.map((t,i)=>{const sev=[],comp=[];
    t.tecnicas.forEach(k=>{const tc=TECNICAS.find(x=>x.k===k);tc.sev.forEach(s=>{if(!sev.includes(s))sev.push(s);});tc.c.forEach(c=>{if(!comp.includes(c)&&NIVEIS[COMPL[c].n]<=nv+1)comp.push(c);});});
    if(sevObra&&!sev.includes(sevObra))sev.unshift(sevObra);
    return {i,t,sev,comp};});
  const m=x=>Math.max(5,Math.round(min*x/5)*5);
  const fatias={esc:m(.12),sev:m(.33),est:m(.15),tre:Math.max(5,min-m(.12)-m(.33)-m(.15))};
  let h='<div class="bloco"><h2>'+esc(plano.obra)+'</h2><div class="fonte">'+esc(plano.fonte||"")+'</div>'+
    (semTec?'<p class="selo aviso">'+semTec+' trecho(s) sem técnica marcada — marque o que cada trecho pede para o plano escolher o Ševčík certo.</p>':"")+
    "<p><b>Sessão diária de "+min+" min</b> (proposta do Hermes): escalas "+fatias.esc+" min → Ševčík "+fatias.sev+" min → estudo complementar "+fatias.est+" min → trechos "+fatias.tre+" min.</p></div>";
  h+='<div class="bloco"><h2>O que estudar para cada trecho</h2>'+porTrecho.map(p=>'<div style="margin-bottom:12px"><b>Trecho '+(p.i+1)+"</b> "+(p.t.nota?"— "+esc(p.t.nota):"")+(p.t.tom?" · tonalidade "+esc(p.t.tom):"")+
    (p.sev.length?p.sev.map((s,j)=>'<div class="metodo sevcik">'+(j===0?"<b>Ševčík primeiro:</b> ":"")+'<b>'+esc(SEV[s].t)+'</b> <a target="_blank" rel="noopener" href="'+SEV[s].u+'">IMSLP</a></div>').join(""):'<div class="metodo sevcik">Marque as técnicas do trecho para escolher o Ševčík.</div>')+
    (p.comp.length?'<div class="metodo">Depois: '+p.comp.map(c=>esc(COMPL[c].t)).join(" · ")+"</div>":"")+"</div>").join("")+
    '<p class="fonte">O Ševčík vem sempre em primeiro lugar. Os títulos das obras do Ševčík foram confirmados no IMSLP. O conteúdo das 4 partes do Op.1 foi confirmado no Internet Archive. Os números exatos dos exercícios ainda não aparecem: chegam com a base Ševčík detalhada, que está a ser montada a partir dos livros originais.</p></div>';
  /* calendário */
  const linhas=[];
  for(let d=1;d<=dias;d++){
    const fr=d/dias;const pct=fr<=0.8?Math.round(60+40*(fr/0.8)):100;
    const foco=porTrecho.length?porTrecho[(d-1)%porTrecho.length]:null;
    const sevDia=foco&&foco.sev.length?foco.sev[(Math.floor((d-1)/porTrecho.length))%foco.sev.length]:null;
    const compDia=foco&&foco.comp.length?foco.comp[(d-1)%foco.comp.length]:null;
    const bpm=foco&&+foco.t.bpm?Math.round(+foco.t.bpm*pct/100)+" BPM":pct+"% do andamento";
    linhas.push("<tr><td>"+d+"</td><td>"+(foco&&foco.t.tom?"Escala e arpejos em "+esc(foco.t.tom):"Escala da tonalidade do trecho")+"</td><td>"+(sevDia?esc(SEV[sevDia].t):"—")+"</td><td>"+(compDia?esc(COMPL[compDia].t):"—")+"</td><td>"+(foco?"Trecho "+(foco.i+1)+(porTrecho.length>1?" (+ revisão dos outros)":""):"—")+"</td><td>"+bpm+(pct<100?" · lento e limpo":" · a tempo")+"</td></tr>");
  }
  h+='<div class="bloco"><h2>Calendário de '+dias+' dias</h2><table><thead><tr><th>Dia</th><th>Escalas</th><th>Ševčík</th><th>Complementar</th><th>Trechos</th><th>Andamento</th></tr></thead><tbody>'+linhas.join("")+"</tbody></table>"+
    '<p class="fonte">O andamento sobe de 60% até 100% do alvo ao longo de 80% dos dias; os últimos dias são a tempo. Esta progressão é uma proposta do Hermes, não vem de um método publicado.</p></div>';
  $("#pt-plano").innerHTML=h;$("#pt-plano").scrollIntoView({behavior:"smooth"});
};
$("#pt-imprimir").onclick=()=>window.print();

/* ---------- guardar planos (IndexedDB) ---------- */
function db(){return new Promise((res,rej)=>{const r=indexedDB.open("hermes_partituras",1);r.onupgradeneeded=()=>r.result.createObjectStore("planos",{keyPath:"id"});r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error);});}
async function guardar(p){try{const d=await db();await new Promise((res,rej)=>{const tx=d.transaction("planos","readwrite");tx.objectStore("planos").put(p);tx.oncomplete=res;tx.onerror=()=>rej(tx.error);});}catch(e){console.warn(e);}}
async function todos(){try{const d=await db();return await new Promise(res=>{const q=d.transaction("planos").objectStore("planos").getAll();q.onsuccess=()=>res(q.result||[]);q.onerror=()=>res([]);});}catch(e){return [];}}
async function apagar(id){const d=await db();await new Promise(res=>{const tx=d.transaction("planos","readwrite");tx.objectStore("planos").delete(id);tx.oncomplete=res;});}
async function listarGuardados(){
  const xs=(await todos()).sort((a,b)=>b.id-a.id);
  $("#pt-guardados").innerHTML=xs.length?"<h3>Planos guardados neste computador</h3>"+xs.map(p=>'<span><button data-abrir="'+p.id+'">'+esc(p.obra)+" · "+p.trechos.length+" trecho(s) · "+new Date(p.id).toLocaleDateString("pt-PT")+'</button><button data-apagar="'+p.id+'" title="Apagar">✕</button></span>').join(""):"";
}
$("#pt-guardados").addEventListener("click",async e=>{
  const a=e.target.closest("[data-abrir]"),x=e.target.closest("[data-apagar]");
  if(a){plano=(await todos()).find(p=>p.id===+a.dataset.abrir);$("#pt-plano").innerHTML="";mostrarTrechos();}
  if(x&&confirm("Apagar este plano guardado?")){await apagar(+x.dataset.apagar);if(plano&&plano.id===+x.dataset.apagar){plano=null;$("#pt-plano").innerHTML="";}mostrarTrechos();}
});

/* ---------- navegação entre passos ---------- */
function irPara(p){document.querySelectorAll(".pt-passo").forEach(s=>s.classList.toggle("ativo",s.id==="passo-"+p));
  document.querySelectorAll(".pt-passos button").forEach(b=>b.classList.toggle("ativo",b.dataset.passo===p));
  if(p==="plano")mostrarTrechos();window.scrollTo(0,0);}
document.querySelectorAll(".pt-passos button").forEach(b=>b.onclick=()=>irPara(b.dataset.passo));

/* pesquisa vinda do URL: partituras.html?q=... */
const q0=new URLSearchParams(location.search).get("q");if(q0){$("#pt-q").value=q0;pesquisar(q0);}
window.HermesPartituras={getPlano:()=>plano,guardar,abrirPDF,acharCompositor,traduzir,fonetico,lerFicheiros,classificar};
})();

/* 09/12 (tablet): «✂ Marcar trecho» liga o modo de marcar — o dedo desenha o trecho em vez de deslizar a página */
(function(){const b=document.getElementById("pt-marcar");if(!b)return;
  b.addEventListener("click",()=>{const on=!document.body.classList.contains("pt-marcar");document.body.classList.toggle("pt-marcar",on);
    b.setAttribute("aria-pressed",on);b.textContent=on?"✓ A marcar — arraste sobre a pauta (toque aqui para parar)":"✂ Marcar trecho";});})();
