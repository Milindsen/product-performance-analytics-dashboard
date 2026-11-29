"use strict";
const $ = id => document.getElementById(id);

const views = {
  overview:["Overview","Product overview","Acquisition, engagement and conversion across the commerce journey."],
  login:["Login conversion","Login conversion","Compare completed, failed and abandoned attempts by authentication method."],
  funnel:["Product funnel","Product funnel","Follow unique visitors through the seven ordered steps to purchase."],
  cart:["Cart abandonment","Cart abandonment","Track cart sessions through checkout, payment and purchase."],
  retention:["Retention","Retention cohorts","Measure repeat activity among accounts with a complete observation window."],
  sessions:["Sessions & exits","Sessions and exits","Explore visit duration, screen transitions and where sessions end."],
  touchpoints:["Touchpoints","Touchpoint explorer","Inspect simulated click locations and the elements visitors used."],
  assistant:["Analytics assistant","Analytics assistant","Ask a question about the evidence in your selected cohort."]
};
const paths = {
 overview:"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
 login:"M13 4h7v16h-7 M3 12h12 M10 7l5 5-5 5",funnel:"M3 4h18l-7 9v6l-4 2v-8z",
 cart:"M2 3h3l3 12h10l3-8H6 M9 20h1 M17 20h1",retention:"M3 12a9 9 0 1 1 3 7 M3 5v7h7",
 sessions:"M3 15h4l3-10 4 15 3-8h4",touchpoints:"M10 3v3 M10 14v3 M3 10h3 M14 10h3 M13 13l7 3-3 1-1 3z",
 assistant:"M3 4h18v12H9l-5 4v-4H3z M7 8h10 M7 12h6",filter:"M3 7h10m4 0h4 M3 17h4m4 0h10 M13 4v6 M7 14v6",
 calendar:"M3 6h18v15H3z M3 10h18 M7 3v5 M17 3v5",focus:"M2 17l6-6 5 4 8-10 M15 5h6v6"
};
const svgIcon = k => '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[k]+'"/></svg>';
const esc = v => String(v ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const finite = v => typeof v==="number" && Number.isFinite(v);
const number = (v,max=0) => finite(v) ? v.toLocaleString("en-US",{maximumFractionDigits:Number.isInteger(max)?max:0}) : "—";
const pct = v => finite(v) ? v.toLocaleString("en-US",{maximumFractionDigits:1,minimumFractionDigits:1})+"%" : "—";
const secs = v => finite(v) ? number(v,1)+" s" : "—";
const dateText = (date,monthOnly=false) => new Date(date.slice(0,10)+"T00:00:00Z").toLocaleDateString("en-GB",monthOnly?{month:"short",year:"2-digit",timeZone:"UTC"}:{day:"numeric",month:"short",year:"numeric",timeZone:"UTC"});
const stageNames={visit:"App visit",signup:"Signup",login_success:"Login",product_view:"Product view",add_to_cart:"Add to cart",checkout:"Checkout",payment:"Payment",purchase:"Purchase"};
const stageName = s => stageNames[s] || s;
const S={filters:{},meta:null,selection:{},request:null,generation:0,section:"overview",screen:"",chat:null};
function panel(title,caption,body,side=""){
 return '<section class="panel"><div class="panel-head"><div><h2>'+esc(title)+'</h2>'+(caption?'<p>'+esc(caption)+'</p>':"")+'</div>'+side+'</div>'+body+'</section>';
}
function stats(items){
 return '<section class="stats" aria-label="Key metrics" style="--n:'+items.length+'">'+items.map(([label,value,note])=>'<div class="stat"><span class="stat-label">'+esc(label)+'</span><strong>'+esc(value)+'</strong><small>'+esc(note)+'</small></div>').join("")+'</section>';
}
function table(rows,columns){
 if(!rows?.length)return '<p class="hint">No observations in this selection.</p>';
 return '<div class="scroll"><table><thead><tr>'+columns.map(c=>'<th scope="col">'+esc(c[0])+'</th>').join("")+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+columns.map(([,key,format])=>'<td>'+esc(format?format(r[key],r):r[key])+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>';
}
function bars(rows,label,value,format=number){
 const max=Math.max(0,...rows.map(r=>r[value]||0));
 return '<div class="bars">'+rows.map(r=>'<div class="bar"><span>'+esc(r[label])+'</span><span class="track"><i style="width:'+ (max?100*r[value]/max:0)+'%"></i></span><b>'+esc(format(r[value]))+'</b></div>').join("")+'</div>';
}
function list(items){
 return '<div class="list">'+items.map(([label,v])=>'<div class="list-row"><span>'+esc(label)+'</span><b>'+esc(v)+'</b></div>').join("")+'</div>';
}
function bottleneck(stages){
 const rows=stages||[];const valid=rows.map((r,i)=>({r,i})).filter(({r})=>finite(r.lost)&&r.lost>0).sort((a,b)=>b.r.lost-a.r.lost);
 if(!valid.length)return null;
 const {r,i}=valid[0];return {from:stageName(rows[i-1].stage),to:stageName(r.stage),lost:r.lost,rate:r.dropoff};
}
function focusPanel(stages){
 const b=bottleneck(stages);
 return '<section class="callout"><span class="marker">'+svgIcon("focus")+' Funnel bottleneck</span><div><h2>'+esc(b?b.from+" → "+b.to:"No stage loss observed")+'</h2><p>'+esc(b?number(b.lost)+" visitors did not progress to the next step ("+pct(b.rate)+" of the preceding stage).":"Explore the ordered funnel for this selection.")+'</p></div><a class="link" href="#funnel">Explore funnel &nbsp;→</a></section>';
}
function timeChart(rows,label){
 if(!rows.length)return '<p class="hint">No daily observations.</p>';
 const W=620,H=200,L=42,R=12,T=12,B=32;const max=Math.max(1,...rows.map(r=>r.users));
 const step=Math.max(1,Math.ceil(max/4));const top=step*4;
 const x=i=>L+(W-L-R)*(rows.length===1?.5:i/(rows.length-1)), y=v=>T+(H-T-B)*(1-v/top);
 const points=rows.map((r,i)=>x(i).toFixed(1)+","+y(r.users).toFixed(1)).join(" ");
 let marks="";for(let i=0;i<=4;i++){const y1=y(step*i);marks+='<line x1="'+L+'" x2="'+(W-R)+'" y1="'+y1+'" y2="'+y1+'"/><text x="'+(L-6)+'" y="'+(y1+4)+'" text-anchor="end">'+number(step*i)+'</text>';}
 const labels=[...new Set([0,Math.floor((rows.length-1)/2),rows.length-1])];labels.forEach((i,j)=>{marks+='<text x="'+x(i)+'" y="'+(H-6)+'" text-anchor="'+(j===0?"start":j===labels.length-1?"end":"middle")+'">'+esc(dateText(rows[i].date).replace(/ \d{4}$/,""))+'</text>';});
 return '<div class="plot"><svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+esc(label)+'" tabindex="0" data-trend><title>'+esc(label)+'</title>'+marks+'<polygon points="'+x(0)+','+y(0)+' '+points+' '+x(rows.length-1)+','+y(0)+'" fill="#edf1fd"/><polyline points="'+points+'" fill="none" stroke="#3656b9" stroke-width="2.1" stroke-linejoin="round"/><circle class="cursor" r="4" fill="#3656b9" visibility="hidden"/></svg><div class="chart-tip">Daily unique visitors · hover a date or use the arrow keys</div></div>';
}
function bindTrend(rows){
 const svg=document.querySelector("[data-trend]");if(!svg||!rows.length)return;
 const top=Math.max(1,Math.ceil(Math.max(1,...rows.map(r=>r.users))/4))*4;let idx=0;
 function update(i){idx=Math.max(0,Math.min(rows.length-1,i));const row=rows[idx],dot=svg.querySelector(".cursor");
 dot.setAttribute("cx",42+566*(rows.length===1?.5:idx/(rows.length-1)));dot.setAttribute("cy",12+156*(1-row.users/top));dot.setAttribute("visibility","visible");svg.nextElementSibling.textContent=dateText(row.date)+" · "+number(row.users)+" unique visitors";}
 svg.onpointermove=e=>{const pt=new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse());update(Math.round((pt.x-42)/566*(rows.length-1)));};
 svg.onfocus=()=>update(idx);svg.onkeydown=e=>{if(e.key==="ArrowLeft"||e.key==="ArrowRight"){e.preventDefault();update(idx+(e.key==="ArrowLeft"?-1:1));}};
}
function overview(d){
 const k=d.kpis, stages=d.stages||[];
 return stats([["Observed users",number(k.users),"Distinct visitor identities"],["Sessions",number(k.sessions),"Visit sessions in scope"],["Product conversion",pct(k.conversion),"Ordered visit to purchase"],["Purchases",number(k.purchases),"Completed purchase events"]])+
 '<div class="grid">'+panel("Visitor activity","Unique visitors observed each day",timeChart(d.daily,"Daily unique visitors")+'<details class="chart-table"><summary>View daily counts</summary>'+table(d.daily,[["Date","date"],["Visitors","users",number]])+'</details>','<span class="legend">Daily users</span>')+focusPanel(stages)+'</div>'+
 '<div class="grid">'+panel("Journey progression","Unique users at each ordered stage",bars(stages.map(r=>({...r,label:stageName(r.stage)})),"label","reached"),'<a class="link" href="#funnel">Full funnel →</a>')+
 panel("Engagement metrics","Current observation window",list([["Active accounts",number(k.active)],["Mean session duration",secs(k.mean_seconds)],["Login success",pct(k.login_success)],["Cart abandonment",pct(k.cart_abandonment)],["Day 7 retention",pct(k.retention)]]))+'</div>';
}
function stageTable(stages){return table(stages,[["Stage","stage",stageName],["Reached","reached",number],["Lost","lost",number],["Step conversion","conversion",pct],["Drop-off","dropoff",pct],["Overall conversion","overall",pct]]);}
function funnel(d,isCart){
 const stages=d.stages||[],b=bottleneck(stages),first=stages[0],last=stages.at(-1);const unit=isCart?"sessions":"visitors";
 return stats([[isCart?"Cart sessions":"App visitors",number(first?.reached),"Initial stage"],["Reached purchase",number(last?.reached),"Ordered "+unit],["Overall conversion",pct(last?.overall),"Through the full sequence"],["Largest stage loss",number(b?.lost),b?b.from+" → "+b.to:"No observed loss"]])+
 panel(isCart?"Cart-to-purchase journey":"Ordered journey","Each step requires the preceding event first.",bars(stages.map(r=>({...r,label:stageName(r.stage)})),"label","reached"))+
 panel("Stage detail","Step conversion uses the preceding stage as its denominator.",stageTable(stages))+
 (isCart?panel("Abandonment by starting stage","Share of sessions at each stage that did not reach purchase.",list([["Cart",pct(d.abandonment.cart)],["Checkout",pct(d.abandonment.checkout)],["Payment",pct(d.abandonment.payment)]]))+
 panel("Device and category breakdown","Cart abandonment within each segment",table(d.segments,[["Device","device"],["Category","category"],["Cart sessions","carts",number],["Abandonment","abandonment",pct]])):"");
}
function login(d){
 const rows=d.rows||[],sorted=[...rows].sort((a,b)=>b.conversion-a.conversion);
 const attempts=rows.reduce((s,r)=>s+r.attempts,0),success=rows.reduce((s,r)=>s+r.successes,0);
 return stats([["Login attempts",number(attempts),"Started in the window"],["Successful logins",number(success),"Completed attempts"],["Login conversion",pct(attempts?100*success/attempts:null),"Successes / attempts"]])+
 '<div class="grid">'+panel("Method conversion","Share of attempts that completed login",bars(sorted,"method","conversion",pct))+
 panel("Time to authenticate","Mean completion time for successful attempts",list(rows.map(r=>[r.method,secs(r.mean_seconds)])))+'</div>'+
 panel("Authentication outcomes","Method populations can differ by device and acquisition channel.",table(rows,[["Method","method"],["Attempts","attempts",number],["Successes","successes",number],["Conversion","conversion",pct],["Failure","failure",pct],["Abandonment","abandonment",pct],["Open","open",number],["Time to success","mean_seconds",secs]]));
}
function accountTrends(days){
 if(!days.length)return '<p class="hint">No account activity for this cohort.</p>';
 const left=38,right=610,top=14,bottom=150,max=Math.max(1,...days.map(d=>Math.max(d.New,d.Returning)));
 const ceiling=4*Math.max(1,Math.ceil(max/4)),x=i=>left+(right-left)*(days.length===1?.5:i/(days.length-1)),y=v=>bottom-(bottom-top)*v/ceiling;
 const series=(key,color)=>'<polyline fill="none" stroke="'+color+'" stroke-width="2" points="'+days.map((d,i)=>x(i).toFixed(1)+','+y(d[key]).toFixed(1)).join(" ")+'"/>';
 let axes="";for(let i=0;i<=4;i++){const at=y(ceiling*i/4);axes+='<line x1="'+left+'" x2="'+right+'" y1="'+at+'" y2="'+at+'"/><text x="'+(left-6)+'" y="'+(at+3)+'" text-anchor="end">'+number(ceiling*i/4)+'</text>';}
 return '<div class="plot"><svg viewBox="0 0 620 180" role="img" aria-label="New and returning account counts by date">'+axes+series("New","#3457b5")+series("Returning","#c2763a")+'<text x="'+left+'" y="172">'+esc(dateText(days[0].date))+'</text><text x="'+right+'" y="172" text-anchor="end">'+esc(dateText(days.at(-1).date))+'</text></svg></div>';
}
function retention(d){
 const intervals=["D1","D7","D30","Week 1","Week 2","Month 1","Month 2"];
 const cells=new Map(d.cohorts.map(r=>[r.month+"|"+r.interval,r]));
 const headline=["D1","D7","D30"].map(key=>{const part=d.cohorts.filter(r=>r.interval===key);const eligible=part.reduce((a,r)=>a+r.eligible,0),returned=part.reduce((a,r)=>a+r.returned,0);return [key+" retention",pct(eligible?100*returned/eligible:null),number(eligible)+" eligible accounts"];});
 const months=[...new Set(d.cohorts.map(r=>r.month))].sort();
 const matrix=months.length?'<div class="scroll"><table class="cohort"><thead><tr><th>Signup month</th>'+intervals.map(v=>'<th>'+esc(v)+'</th>').join("")+'</tr></thead><tbody>'+months.map(m=>'<tr><th scope="row">'+esc(m)+'</th>'+intervals.map(w=>{const r=cells.get(m+"|"+w);return r?'<td style="background:rgba(52,84,188,'+(.05+.55*Math.min(100,r.rate)/100)+')" title="'+number(r.returned)+' returned of '+number(r.eligible)+' eligible">'+pct(r.rate)+'</td>':'<td title="No eligible cohort">—</td>';}).join("")+'</tr>').join("")+'</tbody></table></div>':'<p class="hint">No mature signup cohorts in this window.</p>';
 const byDate=new Map();for(const r of d.daily){const day=byDate.get(r.date)||{date:r.date,New:0,Returning:0};day[r.status]=r.users;byDate.set(day.date,day);}
 return stats(headline)+panel("Cohort retention","Share returning within each age window; a dash indicates no eligible cohort.",matrix)+
 panel("Daily account activity","Accounts active on their signup date and on subsequent dates.",accountTrends([...byDate.values()])+'<details class="chart-table"><summary>View daily counts</summary>'+table([...byDate.values()].reverse(),[["Date","date"],["New","New",number],["Returning","Returning",number]])+'</details>','<span class="legends"><span class="legend">New</span><span class="legend moss">Returning</span></span>');
}
function sessions(d){
 const k=d.kpis;const bins=d.histogram.map(r=>({...r,label:finite(r.max)?number(r.min)+"–"+number(r.max)+" s":number(r.min)+"+ s"}));
 return stats([["Mean duration",secs(k.mean_seconds),"First to last observed event"],["Median duration",secs(k.median_seconds),"Across selected sessions"],["Sessions per user",number(k.per_user,2),"Distinct observed users"],["Screens per session",number(k.views_per_session,2),"Screen transitions"]])+
 '<div class="grid">'+panel("Duration distribution","Session spans grouped in seconds",bars(bins,"label","count"))+
 panel("Last observed screen","Sessions grouped by their final screen",bars([...d.screens].sort((a,b)=>b.exits-a.exits).slice(0,8),"screen","exits"))+'</div>'+
 panel("Screen exits",number(k.single_event)+" single-event sessions have an observed duration of zero.",table(d.screens,[["Screen","screen"],["Screen views","views",number],["Visiting sessions","sessions",number],["Exits","exits",number],["Exit rate","exit_rate",pct]]));
}
function touchpoints(d){
 const screen=d.screen,selected=d.screens.find(r=>r.screen===screen),cells=d.grid.flat(),max=Math.max(...cells,1),min=Math.min(...cells);
 const map='<div class="heat-wrap"><div class="heat-label"><span>Top left · (0, 0)</span><span>Normalized coordinates</span></div><div class="heat" role="img" aria-label="'+esc(screen)+' click density by normalized screen position">'+cells.map((n,i)=>'<span title="Column '+(i%10+1)+', row '+(Math.floor(i/10)+1)+': '+number(n)+' clicks" style="background:rgba(48,78,182,'+(n===0?.035:.14+.82*n/max)+')"></span>').join("")+'</div><div class="heat-label"><span>0 clicks</span><span>Peak '+number(Math.max(...cells))+'</span></div></div>';
 const screenSelect='<label class="filters-line"><span class="small">Screen</span><select id="screen">'+(S.meta?.screen||d.screens.map(r=>r.screen)).map(v=>'<option '+(v===screen?"selected":"")+'>'+esc(v)+'</option>').join("")+'</select></label>';
 return '<div class="grid">'+panel("Screen heatmap","Simulated interactions in a 10 × 10 grid.",d.tracked?map:'<p class="notice">Click tracking is unavailable for '+esc(screen)+'. Screen views are recorded.</p>',screenSelect)+
 panel(screen+" activity","Selected screen and cohort",list([["Screen views",number(selected?.views||0)],["Tracked clicks",d.tracked?number(selected?.clicks||0):"Not tracked"],["Clicks per view",d.tracked?number(selected?.clicks_per_view,2):"Not tracked"],["Least-active cells",d.tracked?number(cells.filter(n=>n===min).length)+" at "+number(min)+" clicks":"—"]])+
 (d.elements.length?'<h3>Most used elements</h3>'+list(d.elements.slice(0,5).map(r=>[r.element,number(r.clicks)])):""))+'</div>'+
 panel("Screen-level interaction density","Tracking coverage follows the simulated event schema.",table(d.screens,[["Screen","screen"],["Views","views",number],["Click tracking","tracked",v=>v?"Available":"Not tracked"],["Clicks","clicks",(v,r)=>r.tracked?number(v):"—"],["Clicks per view","clicks_per_view",(v,r)=>r.tracked?number(v,2):"—"]]));
}
function findingList(items){return items.map(r=>'<article class="insight"><h3>'+esc(r.observation)+'</h3><p>'+esc(r.interpretation)+'</p><p><b>Investigate</b> &nbsp;'+esc(r.action)+'</p><p><b>Monitor</b> &nbsp;'+esc(r.monitor)+'</p></article>').join("")||'<p class="hint">No observations in this selection.</p>';}
function assistant(d){
 const examples=["Which login method converts better?","Where are cart sessions lost?","How is D7 retention changing?"];
 return panel("Ask the evidence","Responses use calculated metrics from the current filters.",'<form class="chat-form" id="ask"><input id="question" aria-label="Analytics question" required maxlength="450" placeholder="Ask about conversion, checkout or retention"><button class="button primary" type="submit">Ask question</button></form><div class="chips">'+examples.map(q=>'<button type="button" class="tab" data-question="'+esc(q)+'">'+esc(q)+'</button>').join("")+'</div><div id="answer" aria-live="polite"></div>')+
 panel("Optimization recommendations","Observed signals, proposed investigations and follow-up metrics.",findingList(d.findings));
}
const renderers={overview,login,funnel:d=>funnel(d,false),cart:d=>funnel(d,true),retention,sessions,touchpoints,assistant};
const dimLabels={device:"Device",channel:"Acquisition channel",segment:"User segment",method:"Login method cohort"};
function showFilters(){
 if(!S.meta)return;
 const dateField=(key,label)=>'<label class="field">'+label+'<input type="date" name="'+key+'" required min="'+esc(S.meta.start)+'" max="'+esc(S.meta.end)+'" value="'+esc(S.filters[key]||S.meta[key])+'"></label>';
 $("fields").innerHTML='<div class="date-fields">'+dateField("start","Start date")+dateField("end","End date")+'</div>'+Object.entries(dimLabels).map(([key,label])=>'<label class="field">'+label+'<select name="'+key+'"><option value="">All</option>'+S.meta[key].map(v=>'<option value="'+esc(v)+'" '+(S.filters[key]===v?"selected":"")+'>'+esc(v)+'</option>').join("")+'</select></label>').join("");
 $("filters").showModal();
}
function closeMenu(){ $("rail").classList.remove("open");$("menu").setAttribute("aria-expanded","false");}
function linkState(){
 const u=new URL(location.href);
 u.search="";for(const [k,v] of Object.entries(S.filters)){if(v)u.searchParams.set(k,v);}
 u.hash=S.section;history.replaceState(null,"",u);
}
function readFilters(){const p=new URLSearchParams(location.search);return Object.fromEntries(["start","end",...Object.keys(dimLabels)].filter(k=>p.get(k)).map(k=>[k,p.get(k)]));}
async function loadView(){
 const section=location.hash.slice(1)||"overview";S.section=views[section]?section:"overview";S.filters=readFilters();
 const [label,title,intro]=views[S.section];closeMenu();S.request?.abort();S.chat?.abort();
 const version=++S.generation;S.request=new AbortController();
 $("nav").innerHTML=Object.entries(views).map(([key,[name]])=>'<a href="'+esc(location.search)+'#'+key+'" '+(key===S.section?'aria-current="page"':'')+'>'+svgIcon(key)+esc(name)+'</a>').join("");
 $("crumb").textContent=label;$("title").textContent=title;$("intro").textContent=intro;document.title=title+" · Fieldnote";
 $("content").setAttribute("aria-busy","true");$("content").innerHTML='<div class="loading" role="status">Loading '+esc(label.toLowerCase())+'…</div>';
 $("filter-count").textContent=Object.keys(S.filters).length||"";$("filters-button").disabled=!S.meta;
 const query=new URLSearchParams({...S.filters,report:S.section});if(S.section==="touchpoints"&&S.screen)query.set("screen",S.screen);
 try{
  const r=await fetch("/api/dashboard?"+query,{signal:S.request.signal});const body=await r.json();if(!r.ok)throw new Error(body.error||"Report unavailable");
  if(version!==S.generation)return;
  S.meta=body.filters;S.selection=body.selection;$("filters-button").disabled=false;
  $("period").innerHTML=svgIcon("calendar")+esc(dateText(S.selection.start)+" – "+dateText(S.selection.end));
  $("content").innerHTML=body.empty?'<div class="empty"><h2>No events in this selection</h2><p>Choose a wider observation window or clear the filters.</p><button class="button" id="clear-empty">Clear filters</button></div>':renderers[S.section](body.data);
  if($("clear-empty"))$("clear-empty").onclick=()=>{S.filters={};linkState();loadView();};
  if(S.section==="overview"&&!body.empty)bindTrend(body.data.daily);
  if($("screen"))$("screen").onchange=e=>{S.screen=e.target.value;loadView();};
  if($("ask"))bindAssistant();
 }catch(e){if(e.name!=="AbortError"&&version===S.generation){$("content").innerHTML='<div class="empty" role="alert"><h2>Report unavailable</h2><p>'+esc(e.message||"Check your connection and try again.")+'</p><button class="button" id="retry">Retry</button> <button class="button" id="clear-error">Clear filters</button></div>';$("retry").onclick=loadView;$("clear-error").onclick=()=>{S.filters={};linkState();loadView();};}}
 finally{if(version===S.generation)$("content").setAttribute("aria-busy","false");}
}
function bindAssistant(){
 const form=$("ask"),box=$("answer"),input=$("question");
 document.querySelectorAll("[data-question]").forEach(b=>b.onclick=()=>{input.value=b.dataset.question;form.requestSubmit();});
 form.onsubmit=async e=>{e.preventDefault();const q=input.value.trim();if(!q)return;
 S.chat?.abort();const ctl=new AbortController();S.chat=ctl;const gen=S.generation;
 form.querySelector("button").disabled=true;box.textContent="Finding relevant observations…";
 try{const r=await fetch("/api/dashboard",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({...S.filters,report:"assistant",question:q}),signal:ctl.signal});
 const body=await r.json();if(!r.ok)throw Error(body.error||"Could not answer this question.");
 if(gen===S.generation&&!ctl.signal.aborted)box.innerHTML='<h3>'+esc(body.data.mode==="gemini"?"Gemini answer":"Local evidence summary")+'</h3><p style="white-space:pre-line">'+esc(body.data.answer||'')+'</p>'+(body.data.findings.length?findingList(body.data.findings):'');}
 catch(err){if(err.name!=="AbortError")box.textContent=err.message;}
 finally{if(!ctl.signal.aborted)form.querySelector("button").disabled=false;}};
}
$("menu").onclick=()=>{const open=$("rail").classList.toggle("open");$("menu").setAttribute("aria-expanded",String(open));};
$("filters-button").onclick=showFilters;$("close-filters").onclick=()=>$("filters").close();
$("filters").addEventListener("click",e=>{if(e.target===$("filters")){const b=$("filters").getBoundingClientRect();if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)$("filters").close();}});
$("filter-form").onsubmit=e=>{e.preventDefault();const form=e.currentTarget,p=Object.fromEntries(new FormData(form));
 if(p.end<p.start){form.elements.end.setCustomValidity("Choose an end date on or after the start.");form.elements.end.reportValidity();form.elements.end.setCustomValidity("");return;}
 S.filters=Object.fromEntries(Object.entries(p).filter(([k,v])=>v&&!(k==="start"&&v===S.meta.start)&&!(k==="end"&&v===S.meta.end)));$("filters").close();linkState();loadView();};
$("reset").onclick=()=>{S.filters={};$("filters").close();linkState();loadView();};
document.addEventListener("keydown",e=>{if(e.key==="Escape")closeMenu();});
document.querySelectorAll("[data-icon]").forEach(el=>{el.innerHTML=svgIcon(el.dataset.icon);});
window.addEventListener("hashchange",()=>{window.scrollTo(0,0);loadView();});loadView();


