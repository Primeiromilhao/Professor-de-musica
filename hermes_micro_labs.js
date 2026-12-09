/* HERMES MICRO LABS v3 */
(function(){
"use strict";
let data=null;
const esc=s=>String(s??"").replace(/[&<>"]/g,m=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[m]));
async function load(){if(data)return data;try{data=await fetch("08_DADOS/hermes_micro_labs_v1.json",{cache:"no-store"}).then(r=>r.json())}catch(e){data={categories:[]}}return data}
function openExact(m){if(!m)return;let url=new URL(m.pdf,location.href).href;if(m.pdfPage)url+="#page="+m.pdfPage;location.href=url}
async function open(categoryId,techId){
const d=await load();const cat=(d.categories||[]).find(x=>x.id===categoryId);const tech=cat?.techniques?.find(x=>x.id===techId);if(!tech)return;
let p=document.getElementById("hermes-micro-lab");if(!p){p=document.createElement("section");p.id="hermes-micro-lab";p.className="hm-panel";document.body.appendChild(p)}
const methods=(tech.methods||[]).map((m,i)=>'<article class="hm-method-card"><div><b>'+esc(m.label)+'</b><br><span class="hm-note">'+esc(m.why)+'</span><br><span class="hm-note">PDF página '+esc(m.pdfPage)+(m.pageEnd?"–"+esc(m.pageEnd):"")+'</span></div><button class="hm-method" data-i="'+i+'">Abrir lição exata</button></article>').join("");
p.innerHTML='<div class="hm-head"><div><span class="hm-kicker">'+esc(cat.title)+'</span><h3>'+esc(tech.title)+'</h3></div><button id="hml-close">×</button></div><div class="hm-steps"><b>1. Preparar</b><span>Entender o gesto e o objetivo.</span><b>2. Estudar a lição</b><span>Usar somente as páginas selecionadas.</span><b>3. Aplicar</b><span>Voltar ao trecho musical.</span><b>4. Verificar</b><span>Se a técnica falhar na obra, regressar uma etapa.</span></div><h4>Método e lição exata</h4><div class="hm-lab-methods">'+methods+'</div><div class="hm-study"><h4>Como estudar</h4><p>'+esc(tech.methods?.[0]?.study||"Estudo dirigido: lento → controlado → musical → transferência.")+'</p></div><button class="hm-back" id="hm-back-lab">← Voltar ao laboratório</button>';
p.classList.add("open");p.querySelector("#hml-close").onclick=()=>p.classList.remove("open");p.querySelector("#hm-back-lab").onclick=()=>renderCatalog(p,d);
p.querySelectorAll("[data-i]").forEach(b=>b.onclick=()=>openExact(tech.methods[Number(b.dataset.i)]));
}
function renderCatalog(p,d){
p.innerHTML='<div class="hm-head"><div><span class="hm-kicker">LABORATÓRIO TÉCNICO</span><h3>Escolha a técnica</h3></div><button id="hml-close">×</button></div><p class="hm-intro">Mão direita → mão esquerda → integração. Cada técnica abre preparação, lição exata, páginas e modo de estudo.</p><div class="hm-categories">'+(d.categories||[]).map(c=>'<section><h4>'+esc(c.title)+'</h4><div class="hm-tech-grid">'+(c.techniques||[]).map(t=>'<button class="hm-tech" data-cat="'+esc(c.id)+'" data-tech="'+esc(t.id)+'"><b>'+esc(t.title)+'</b><span>'+esc(t.level)+'</span></button>').join("")+'</div></section>').join("")+'</div>';
p.querySelector("#hml-close").onclick=()=>p.classList.remove("open");
p.querySelectorAll("[data-tech]").forEach(b=>b.onclick=()=>open(b.dataset.cat,b.dataset.tech));
}
async function openCatalog(){const d=await load();let p=document.getElementById("hermes-micro-lab");if(!p){p=document.createElement("section");p.id="hermes-micro-lab";p.className="hm-panel";document.body.appendChild(p)}p.classList.add("open");renderCatalog(p,d)}
window.HERMES_MICRO_LABS={load,open,openCatalog};
})();