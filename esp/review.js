"use strict";
const $=id=>document.getElementById(id), pct=x=>(100*x).toFixed(1)+"%", text=(id,v)=>$(id).textContent=v;
const roles=["Value","Light","Density","Heavy","Balance","Input"];
const labels={human:"Hand design",random:"Random",guided:"Guided",evolution:"Evolution",diverse:"Diverse",greedy:"Greedy",solo:"Solo"};
let summary,record,tree="11111",serial=0;
const opt=(id,label,value)=>$(id).add(new Option(label,value));
const tabs=[...document.querySelectorAll("nav button")];
function show(i){
 tabs.forEach((b,j)=>b.setAttribute("aria-pressed",i===j));document.querySelectorAll("section").forEach((b,j)=>b.hidden=i!==j);
}
tabs.forEach((b,i)=>b.onclick=()=>show(i));
async function api(path,data){
 text("status","");
 const res=await fetch(path,data?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)}:{});
 const body=await res.json();
 if(!res.ok)throw Error(body.error);
 return body;
}
window.addEventListener("unhandledrejection",e=>text("status",e.reason.message));
function row(parent,values,active){
 const tr=$(parent).insertRow();
 if(active)tr.className="sel";
 values.forEach(v=>{const cell=tr.insertCell();if(v instanceof Node)cell.append(v);else cell.textContent=v});
}
function meter(v){
 const el=document.createElement("div");el.className="meter";
 const i=document.createElement("i");i.style.width=pct(v);el.append(i);return el;
}
function save(data,name){
 const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([JSON.stringify(data)],{type:"application/json"}));
 a.download=name+".json";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
function diagnostics(){
 const s=summary.summary,g=s[$("diagnostic-arm").value],cost=$("cost").value;
 const results=Object.keys(labels).map(k=>{
  const v=s.final[k];
  const calls=v.calls+(cost==="final"?0:v.search_calls)+(cost==="all"?(s[k]?.audit_calls||0):0);
  return {name:labels[k],calls,correct:v.correct};
 });
 $("frontier").replaceChildren();
 for(const a of results.sort((a,b)=>a.calls-b.calls)){
  const best=!results.some(b=>b.calls<=a.calls&&b.correct>=a.correct&&(b.calls<a.calls||b.correct>a.correct));
  row("frontier",[a.name,a.correct,a.calls.toLocaleString("en-US"),best?"Yes":"—"],best);
 }
 text("risk",g.miss+" of "+g.n+" panels had a better proposal. The predictor abstained "+(g.n-g.accepted)+" times.");
 $("metrics").replaceChildren();
 const points=x=>x==null?"Unavailable":(x*100).toFixed(2)+" pp";
 const rank=x=>x==null?"Undefined":x.toFixed(3);
 for(const values of [
  ["Coverage",pct(g.accepted/g.n)],["Selective risk",g.selective_risk==null?"Undefined":pct(g.selective_risk)],
  ["Mean absolute error",points(g.mae)],["Training mean error",points(g.mean_mae)],
  ["Root mean square error",points(g.rmse)],["Mean choice regret",points(g.gap)],
  ["Spearman correlation",rank(g.spearman)],["Kendall correlation",rank(g.kendall)]
 ])row("metrics",values);
}
$("cost").onchange=$("diagnostic-arm").onchange=diagnostics;
function addLocal(seed){
 const path="/interactive/"+seed;
 if(![...$("seed").options].some(x=>x.value===path))opt("seed","Local "+seed,path);
 return path;
}
async function historyList(){
 const h=await api("/history");
 h.seeds.forEach(addLocal);
 text("history",h.seeds.length+" saved local runs available in Decisions. Showing up to 64 recent checkpoints. "+(h.invalid?h.invalid+" incompatible records skipped.":""));
}
async function init(){
 summary=await api("/summary");
 const s=summary.summary,g=s.guided,n=48*summary.seeds.length;
 text("meta",summary.seeds.length+" paired seeds   /   "+n+" final cases   /   Run "+summary.digest.slice(0,12));
 for(const k of Object.keys(labels)){
   const v=s.final[k].correct;
   row("final",[labels[k],v+" / "+n,pct(v/n),meter(v/n)],k==="guided");
 }
 text("budget",(8+summary.steps)+" networks per search · 24 cases per network · 48 final cases per seed");
 text("miss","In "+g.miss+" of "+g.n+" guided rounds, a rejected network beat the selected one on separate audit cases.");
 text("beats",g.upgrade+" of "+g.n+" rounds had an alternative that also beat the best network so far.");
 text("spread","The highest prediction was tied in "+g.ties+" rounds. Mean network distance was "+g.diversity.toFixed(2)+" for guided panels and "+s.diverse.diversity.toFixed(2)+" for diverse panels.");
 text("command","python -m esp.review benchmark --out runs/check --seed "+summary.seeds[0]+" --count "+summary.seeds.length+" --steps "+summary.steps);
 text("id","Expected result digest • "+summary.digest);
 summary.seeds.forEach(v=>opt("seed",v,"/seed/"+v));
 diagnostics();
 await loadSeed();
 draw("11111");
 await historyList();
}
async function loadSeed(){
 $("download").disabled=true;
 $("pool").replaceChildren();
 const ticket=++serial,r=await api($("seed").value);
 if(ticket!==serial)return;
 record=r;
 $("download").disabled=false;
 $("step").replaceChildren();
 for(let i=0;i<r.data.steps;i++)opt("step",i+1,i);
 decisions();
}
function decisions(){
 const d=record.data,a=$("arm").value,r=d.rounds.filter(r=>r.arm===a)[+$("step").value],p=$("pool");
 p.replaceChildren();
 r.pool.forEach(k=>{
  const b=document.createElement("button");b.textContent=k;b.title="Execute tree "+k;
  b.onclick=()=>{draw(k);text("trace","Execute to inspect the first audit case.");$("job").value=d.seed*1000+100;show(2)};
  row("pool",[b,pct(r.pred[k].score),pct(r.pred[k].spread),pct(r.audit[k]),k===r.choice?"Chosen":"Rejected"],k===r.choice);
 });
 text("finding","Incumbent "+r.incumbent+" scored "+pct(r.audit[r.incumbent])+". "+(r.upgrade?"A rejected proposal beat both networks.":r.miss?"A rejection beat the choice but not the incumbent.":"No rejection beat the choice."));
 text("detail","Parent "+r.parents[r.choice]+" → "+r.choice+". "+(r.abstain?"Fallback used.":r.tie?"Tied top prediction.":"Unique top prediction.")+" "+r.calls+" audit agent calls.");
 $("curve").replaceChildren();
 const table=document.createElement("table");
 d.arms[a].trajectory.forEach((v,i)=>{
   const tr=table.insertRow();if(i===r.step)tr.className="sel";
   tr.insertCell().textContent=i+1;tr.insertCell().append(meter(v.best));tr.insertCell().textContent=pct(v.best);
 });
 $("curve").append(table);
}
function draw(key){
 tree=key;text("tree",key);$("edit").replaceChildren();$("fail").replaceChildren();opt("fail","None","");
 const nodes=[0],x=[64],y=[115],depth=[0];let lines="",dots="";
 for(let i=1;i<=5;i++){
   const sel=document.createElement("select"),label=document.createElement("label");
   label.textContent=roles[i];label.append(sel);$("edit").append(label);
   sel.add(new Option("Off",0));nodes.forEach(j=>sel.add(new Option(roles[j],j+1)));sel.value=key[i-1];
   sel.onchange=()=>{
     const v=[...tree];v[i-1]=sel.value;
     for(let k=i;k<5;k++)if(+v[k]>1&&v[+v[k]-2]==="0")v[k]="0";
     draw(v.join(""));text("trace","Tree changed. Execute to refresh.");
   };
   if(+key[i-1]){nodes.push(i);depth[i]=depth[+key[i-1]-1]+1}
 }
 const max=Math.max(...nodes.map(i=>depth[i]),1);
 for(const i of nodes){
  const group=nodes.filter(j=>depth[j]===depth[i]);
  x[i]=55+depth[i]*460/max;y[i]=(group.indexOf(i)+.5)*240/group.length;
  opt("fail",roles[i],i);
  if(i){const p=+key[i-1]-1;lines+='<path stroke="#839d9a" stroke-width="2" d="M'+x[p]+' '+y[p]+' L'+x[i]+' '+y[i]+'"/>'}
  dots+='<g transform="translate('+x[i]+' '+y[i]+')"><rect x="-43" y="-17" width="86" height="34" rx="8" fill="'+(i?"#e1f4ed":"#11474a")+'"/><text text-anchor="middle" y="5" fill="'+(i?"#12473d":"white")+'">'+roles[i]+'</text></g>';
 }
 $("graph").innerHTML='<svg role="img" aria-label="Delegation tree" viewBox="0 0 570 240">'+lines+dots+'</svg>';
}
$("run").onclick=async()=>{
 const result=await api("/inspect",{key:tree,job:+$("job").value,fail:$("fail").value===""?null:+$("fail").value,retries:+$("retry").value});
 const node=$("trace");node.replaceChildren();
 const p=document.createElement("div");p.className="accent";
 p.textContent=(result.correct?"Optimal":result.status==="failed"?"Failed":"Below optimum")+" · "+result.value+" / "+result.target+" value · "+result.calls+" calls · "+(result.elapsed_ns/1e6).toFixed(2)+" ms";node.append(p);
 for(const t of result.trace){
  const line=document.createElement("p");line.textContent=(t.parent?t.parent+" → ":"")+t.agent+" · "+(t.retry?"timeout, recovered":t.status)+(t.output?" · value "+t.value:"");node.append(line);
 }
 const items=document.createElement("small");items.textContent="Capacity "+result.capacity+". Orders (weight / value): "+result.items.map(x=>x.join("/")).join(", ");node.append(items);
};
$("seed").onchange=loadSeed;
$("step").onchange=$("arm").onchange=decisions;
$("next").onclick=()=>{$("step").value=(+$("step").value+1)%record.data.steps;decisions()};
$("explore").onclick=()=>show(1);
$("download").onclick=()=>save(record,"ESP09-"+record.data.seed);
$("export").onclick=()=>save(summary,"ESP09-summary");
$("stop").onclick=()=>api("/cancel",{});
$("start").onclick=async()=>{
 $("start").disabled=true;$("stop").disabled=false;
 try{
  let s=await api("/start",{seed:+$("newseed").value});
  text("progress","Running five searches and auditing rejected proposals…");
  while(s.status==="running"){await new Promise(resolve=>setTimeout(resolve,160));s=await api("/status")}
  text("progress",s.message||s.status);
  if(s.status==="done"){
   const path=addLocal(s.seed);
   $("seed").value=path;$("step").value=0;await loadSeed();show(1);
   await historyList();
  }
 }finally{$("start").disabled=false;$("stop").disabled=true}
};
init();
