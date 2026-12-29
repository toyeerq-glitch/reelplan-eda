"use strict";
(() => {
const $=id=>document.getElementById(id);
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const icons={
 tiles:"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
 diff:"M5 3v12a5 5 0 0 0 5 5h5 M5 12h8a5 5 0 0 0 5-5V3 M14 7l4-4 4 4 M13 17l3 3-3 3",
 file:"M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z M14 2v6h6 M8 13h8 M8 17h5",
 upload:"M12 16V3 M6 9l6-6 6 6 M3 15v4a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4",
 download:"M12 3v13 M6 10l6 6 6-6 M3 15v4a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4",
 spark:"M10 3l2.3 6.5L19 12l-6.7 2.4L10 21l-2.5-6.6L1 12l6.5-2.5z M19 1v6 M16 4h6 M20 17v4 M18 19h4",
 close:"M6 6l12 12M18 6L6 18",plus:"M12 5v14 M5 12h14",down:"M6 9l6 6 6-6",arrow:"M5 12h14 M13 6l6 6-6 6",
 next:"M9 6l6 6-6 6",fit:"M9 3H3v6 M15 3h6v6 M3 15v6h6 M21 15v6h-6",
 check:"M5 12l5 5L20 6",seen:"M5 12l5 5L20 6",ask:"M12 3a9 9 0 1 0 .01 0 M12 7v6m0 4v.1",
 block:"M7 3h10l5 5v8l-5 5H7l-5-5V8z M12 7v6m0 4v.1",info:"M12 3a9 9 0 1 0 .01 0M12 11v6m0-10v.1",
 edit:"M4 16l13-13 4 4-13 13-5 1z M14 6l4 4",copy:"M9 9h12v12H9zM5 15H3V3h12v2",
 search:"M10 3a7 7 0 1 0 .01 0M15 15l6 6", play:"M7 4l13 8-13 8z",
 swap:"M3 7h17l-4-4M21 17H4l4 4",settings:"M3 6h10m4 0h4 M3 12h3m5 0h10 M3 18h9m5 0h4 M14 4h3v4h-3z M7 10h3v4H7z M13 16h3v4h-3z",
 board:"M4 4h16v16H4zM9 9h6v6H9z M9 1v3m6-3v3M1 9h3m-3 6h3m16-6h3m-3 6h3M9 20v3m6-3v3"
};
const ic=(n,z=16)=>`<svg width="${z}" height="${z}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="${icons[n]||icons.info}"/></svg>`;
const offline=!!$("saved"), saved=offline?JSON.parse($("saved").textContent):null;
const names={block:"需处理",ask:"待确认",seen:"有依据",record:"已核对",match:"记录一致",review:"需复核",unavailable:"资料不足",
 include:"应贴",exclude:"工序单列",Top:"顶面",Bottom:"底面",manual:"手动导入",consistent:"摘要一致",mismatch:"摘要冲突",
 optimal:"可排",feasible:"可排",infeasible:"槽位不足",hold:"暂停试算",empty:"本面无料",unknown:"未判定",
 unspecified:"待客户明确",onboard:"必须板载",external:"允许外置",need:"需求",assembly:"装配",engineering:"工程",revision:"改版"};
const sectionNames={home:"工程核对",diff:"改版对比",pass:"交接单"};
const badge=(style,text)=>`<span class="pill tone ${esc(style)}">${esc(text||names[style]||style)}</span>`;
const bit=(text,extra="")=>`<span class="bit ${extra}">${esc(text)}</span>`;
const btn=(act,label,icon="",cls="btn outline",attr="")=>`<button class="${cls}" data-act="${act}" ${attr}>${icon?ic(icon):""}${esc(label)}</button>`;
const link=(act,label,icon="",attr="")=>btn(act,label,icon,"link",attr);
const fmt=x=>x==null?"—":typeof x==="number"?String(Math.round(x*1e4)/1e4):x===true?"是":x===false?"否":String(x);
const kv=(a,b,cls="")=>`<div><dt>${esc(a)}</dt><dd class="${cls}">${esc(b)}</dd></div>`;
const indexOfRef=(ref)=>Object.keys(report.rows).indexOf(ref);
const refBtn=ref=>Object.hasOwn(report.rows,ref)?`<button class="bit ${ref===focusRef?"active":""}" data-act="ref" data-ref="${esc(ref)}">${esc(ref)}</button>`:bit(ref);
let report, reportJSON, request, handoff="", config={}, tab="home", focusRef="", expanded="", drawing="plot", filter="all", latest=0;
let draft=null, task=0, toastTimer, busy=false, modalName="", draftModel="", needle="", sidePick="";
function toast(text){
  clearTimeout(toastTimer);$("toast").textContent=text;$("toast").classList.add("on");
  toastTimer=setTimeout(()=>$("toast").classList.remove("on"),4100);
}
function message(text){
  if($("modal").open){let place=$("modalError");if(!place){place=document.createElement("p");place.id="modalError";place.className="error";$("body").append(place)}
    place.textContent=text;place.scrollIntoView({block:"nearest"});return}
  toast(text);
}
async function send(route,data){
  const res=await fetch("/api/"+route,{method:"POST",headers:{"Content-Type":"application/json","X-ReelPlan-Desk":"1"},body:JSON.stringify(data),cache:"no-store",credentials:"omit"});
  const ans=await res.json();if(!res.ok)throw Error(ans.error||"请求未完成");return ans;
}
function record(doc,req,preserve=false){
  const prior=report?.review_id;reportJSON=doc.json;report=doc.view||JSON.parse(reportJSON);request=req;handoff=doc.handoff;
  if(prior!==report.review_id){draft=null;task++}
  if(!preserve){drawing="plot";filter="all";needle="";sidePick="";tab="home"}
  const first=report.items.find(x=>x.status==="block"&&x.refs.length)||report.items.find(x=>x.status==="ask"&&x.refs.length)||report.items[0];
  if(!preserve || !report.items.find(x=>x.key===expanded)) expanded=first?.key||"";
  if(!preserve || !Object.hasOwn(report.rows,focusRef)){
    const selected=report.items.find(x=>x.key===expanded);
    focusRef=selected?.refs.find(v=>Object.hasOwn(report.rows,v))||Object.keys(report.rows)[0]||"";
  }
  render();
}
async function startReview(req,keep=false){
  const id=++latest;
  const out=offline?saved.records.find(v=>v.view.review_id===req.saved):await send("review",req);
  if(id!==latest)return;
  if(!out)throw Error("无法找到核对记录");
  record(out,req,keep);
}
async function changeOptions(partial,keep=true){
  if(offline)return how();
  await startReview({...request,options:{...report.options,...partial}},keep)
}
function safeId(){return report.review_id.slice(0,12)}
function intro(){
 const m=report.meta,t=report.totals,n=report.nets.counts;
 const lead=report.status==="block"?t.block+" 项需处理":t.ask?t.ask+" 项待确认":"未见规则冲突";
 const stats=[[Object.keys(report.rows).length,"核对位号"],[n.shared_pins??"—","共有引脚"],[n.pcb_nets??"—","PCB 网络"],[m.ratlines??"—","飞线"]];
 const title=report.title;
 const opt=offline?saved.records.length>1:true;
 $("intro").innerHTML=`<div class="lead"><div class="grow"><div class="crumb">${opt?link("cases",offline?"切换记录":(report.sample?"切换案例":"切换工程"),"swap"):"离线核对记录"} ${ic("next",13)}<span class="mono">${esc(m.board)} / ${esc(m.revision)}</span><span>·</span>${esc(report.sample==="mismatch"?"模拟输入":report.sample?"CLI 实测样本":names[m.integrity])}</div><div class="row wrapline"><h1>${esc(title)}</h1>${badge(report.status,lead)}</div></div>
 <div class="stats">${stats.map(([v,k])=>`<div><b>${esc(fmt(v))}</b><span>${esc(k)}</span></div>`).join("")}</div></div>`;
 let warnings=[report.note,report.meta.integrity==="manual"?"手动导入仅检查所给资料，无法证明同版来源。":report.meta.integrity==="mismatch"?"输入摘要与导出记录不符。请重新取数，暂不沿用旧单。":""].filter(Boolean);
 $("notice").innerHTML=warnings.length?`<div class="alert">${ic("ask",18)}${esc(warnings.join(" "))}</div>`:"";
 document.title=title+" · 工程核对台 | 换线尺";
 for(const b of document.querySelectorAll("#nav button"))b.setAttribute("aria-pressed",String(b.dataset.tab===tab))
}
function render(){
 intro();
 $("view").innerHTML=tab==="diff"?diffPage():tab==="pass"?passPage():home();
}
function eligibleArt(){
 return ["airlight","mismatch"].includes(report.sample)&&config.geometry&&report.meta.hashes.pnp===config.geometry.positions_sha256;
}
function canvas(){
 const raw=drawing!=="plot"&&eligibleArt();
 const pie=raw?`<img src="${$(drawing==="pcb"?"rawPcb":"rawSch").src}" alt="嘉立创 EDA 练习工程原始画布">`:eligibleArt()?board():points();
 const t=raw?"":`<span class="corner">${eligibleArt()?"TOP   /   31.75 × 20.32 mm":"PICK & PLACE   /   mm"}</span><span class="legend">${esc(focusRef)} · ${eligibleArt()?"按坐标绘制，器件示意":"坐标示意，不含板框"}</span><span class="axis">＋ X →　＋ Y ↑</span>`;
 return `<div class="canvas">${pie}${t}</div>`;
}
function board(){
 const g=config.geometry, rows=report.rows;
 const leads=g.route.map(t=>`<polyline points="${t.points.map(([x,y])=>x+","+(800-y)).join(" ")}" stroke="${t.layer===1?"#429883":"#225d59"}" stroke-width="${t.width}" fill="none" stroke-linejoin="round" stroke-linecap="round"/>`).join("");
 const vias=g.vias.map(v=>`<g transform="translate(${v.at[0]} ${800-v.at[1]})"><circle r="15" fill="#67b49a"/><circle r="9" fill="#a9a77f"/><circle r="6" fill="#091e21"/></g>`).join("");
 const pads=g.pads.map(([ref,id,x,y,w,h,angle])=>`<g transform="translate(${x} ${800-y}) rotate(${-angle})"><rect x="${-w/2}" y="${-h/2}" width="${w}" height="${h}" rx="${ref==="J1"&&id==="2"?32:4}" fill="url(#metal)" stroke="#92886c" stroke-width="2"/>${ref==="J1"?'<circle r="20" fill="#0f2427" stroke="#e9be71" stroke-width="6"/>':""}</g>`).join("");
 const labels={J1:[-5,-105],C1:[3,116],C2:[-88,-8],U1:[-9,172],C3:[-4,-69],C4:[-2,-49],C5:[0,159],R1:[-68,-8],R2:[0,-53],R3:[0,74],R4:[0,-87],R5:[0,78],R6:[0,-78],D1:[0,80],Q1:[-6,-90]};
 const parts=Object.entries(rows).map(([ref,r])=>{
   const x=r.x_mm/.0254,y=800-r.y_mm/.0254, active=ref===focusRef;
   const [dx,dy]=labels[ref]||[0,-72];
   let w=60,h=36,body="";
   if(ref==="J1"){w=95;h=195;body='<rect x="-52" y="-101" width="104" height="202" rx="8" fill="none" stroke="#faf8d1" stroke-width="5"/><path d="M-26 -92h52" stroke="#fdfce3" stroke-width="7"/>'}
   else if(ref==="U1"){w=206;h=210;body=`<g>${[-75,-25,25,75].map(i=>`<path d="M${i} -110v50m0 120v50" stroke="url(#metal)" stroke-width="18"/>`).join("")}<rect x="-97" y="-80" width="194" height="160" rx="7" fill="url(#chip)" stroke="#11191d" stroke-width="4"/><circle cx="-71" cy="51" r="9" fill="#87999a"/><text style="stroke:none;fill:#d2d9d5;font-size:26px" y="9" text-anchor="middle">TLC555</text></g>`}
   else if(ref==="C5"){w=242;h=244;body='<rect x="-125" y="-125" width="250" height="250" fill="#29493e" stroke="#d5e0c9" stroke-width="4" rx="24"/><circle r="111" fill="url(#cap)" stroke="#cfd6cd" stroke-width="5"/><path d="M54 -87a102 102 0 0 1 0 174" stroke="#344d4a" fill="none" stroke-width="22"/><path d="M-47 -8h85m-43-41v83" stroke="#6b8284" stroke-width="5"/><path d="M-143 111h-30m15-15v30" stroke="#f5f8dd" stroke-width="6"/>'}
   else if(ref==="Q1"){w=143;h=105;body='<path d="M-50 -38h27m-27 76h27M23 0h27" stroke="#e0d9c4" stroke-width="18"/><rect x="-34" y="-59" rx="4" width="68" height="118" fill="url(#chip)" stroke="#102220" stroke-width="3"/><circle cx="-16" cy="-42" r="6" fill="#96a6a8"/>'}
   else{
    let col=ref==="D1"?"#eb7a5c":ref.startsWith("C")?"#bc936c":"#263132";
    const ww=ref==="C3"?115:ref==="C1"?74:58,hh=ref==="C3"?54:ref==="C1"?43:31;
    w=ww;h=hh;
    body=`<g transform="rotate(${-r.rotation})"><rect x="${-ww/2}" y="${-hh/2}" width="${ww}" height="${hh}" rx="4" stroke="#132928" stroke-width="3" fill="${col}"/><rect x="${-ww/2}" y="${-hh/2}" width="10" height="${hh}" fill="url(#metal)"/><rect x="${ww/2-10}" y="${-hh/2}" width="10" height="${hh}" fill="url(#metal)"/>${ref==="D1"?'<rect x="-12" y="-12" width="24" height="24" rx="6" fill="#ffce8a"/>':""}</g>`;
    if(r.rotation%180)[w,h]=[h,w];
   }
   const sw=w+48,sh=h+48;
   return `<g class="hit${active?" selected":""}" transform="translate(${x} ${y})" role="button" tabindex="0" aria-label="定位 ${esc(ref)}" data-act="pin" data-ref="${esc(ref)}"><title>${esc(ref+"  "+r.part)}</title>
   <rect class="halo" x="${-sw/2}" y="${-sh/2}" width="${sw}" height="${sh}" rx="18" stroke-width="6"/>${body}
   ${active?`<rect x="${-sw/2}" y="${-sh/2}" width="${sw}" height="${sh}" rx="18" stroke="#ffbd55" stroke-width="7" fill="none"/>`:""}
   <text text-anchor="middle" x="${dx}" y="${dy+9}">${esc(ref)}</text><rect x="${-sw/2}" y="${-sh/2}" width="${sw}" height="${sh}" fill="transparent"/></g>`;
 }).join("");
 return `<svg class="plot" viewBox="-99 -104 1448 1008" role="group" aria-label="呼吸灯位号图，点选查看零件">
 <defs>
 <linearGradient id="mask" x2=".7" y2="1"><stop stop-color="#176953"/><stop offset="1" stop-color="#0b493d"/></linearGradient>
 <linearGradient id="chip" x2=".9" y2=".7"><stop stop-color="#46504e"/><stop offset=".43" stop-color="#232d2d"/><stop offset="1" stop-color="#182627"/></linearGradient>
 <radialGradient id="cap" cx=".35" cy=".3"><stop stop-color="#dce2d9"/><stop offset=".68" stop-color="#afbcb7"/><stop offset="1" stop-color="#869893"/></radialGradient>
 <linearGradient id="metal" x2=".3" y2="1"><stop stop-color="#f4e5bf"/><stop offset=".5" stop-color="#c7b993"/><stop offset="1" stop-color="#ece3cc"/></linearGradient></defs>
 <rect x="1" y="14" width="1250" height="800" rx="7" fill="#071d1f" opacity=".8"/>
 <rect y="7" width="1250" height="800" rx="6" fill="#637853"/><rect width="1250" height="800" rx="5" fill="url(#mask)" stroke="#70b198" stroke-width="5"/>
 <g opacity=".8">${leads}</g>${vias}${pads}
 <g fill="#d3ebd7" font-family="monospace" font-weight="600" font-size="29"><text x="41" y="79" letter-spacing="3">AIRLIGHT</text><text x="41" y="127" font-size="27">555 / A</text><text x="40" y="699">LOAD</text><text x="40" y="742" font-size="23">J1 · IN</text></g>${parts}</svg>`;
}

function points(){
 const rows=Object.values(report.rows).filter(r=>Number.isFinite(r.x_mm)&&Number.isFinite(r.y_mm));
 if(!rows.length)return '<div class="no-plot">缺少可用的贴片坐标，请查位号表。</div>';
 const xs=rows.map(x=>x.x_mm),ys=rows.map(x=>x.y_mm);
 const a=Math.min(...xs),b=Math.max(...xs),c=Math.min(...ys),d=Math.max(...ys);
 const scale=Math.min(730/(b-a||0.1),348/(d-c||0.1));
 const plot=r=>{
  const x=450+((r.x_mm-a)/2+(r.x_mm-b)/2)*scale,y=247-((r.y_mm-c)/2+(r.y_mm-d)/2)*scale;
  if(!Number.isFinite(x)||!Number.isFinite(y))return "";
  const sel=r.ref===focusRef,size=rows.length<16?14:rows.length<65?8:3;
  return `<g class="hit${sel?" selected":""}" data-act="pin" data-ref="${esc(r.ref)}" role="button" aria-label="定位 ${esc(r.ref)}" tabindex="0" transform="translate(${x} ${y})">
  <title>${esc(r.ref+" · "+r.x_mm+", "+r.y_mm+" mm")}</title>
  <circle class="halo" r="${size+9}" stroke-width="2"/><circle r="${size}" fill="${sel?"#ffdf88":r.side==="Bottom"?"#8fbdfd":"#74ddbb"}" stroke="#153d39" stroke-width="2"/>
  ${rows.length<36||sel?`<text font-family="monospace" font-size="21" y="${-size-10}" text-anchor="middle" fill="#e3efee">${esc(r.ref)}</text>`:""}</g>`;
 };
 return `<svg class="plot" viewBox="0 0 900 500" aria-label="按原始 X 和 Y 坐标绘制的位号分布">${rows.filter(x=>x.ref!==focusRef).map(plot).join("")}${rows.filter(x=>x.ref===focusRef).map(plot).join("")}</svg>`;
}
function focused(){
 const p=report.rows[focusRef];if(!p)return '<div class="pad">请在位号表选择一行。</div>';
 const pins=Object.entries(p.pins||{}),xy=p.x_mm!=null&&p.y_mm!=null?fmt(p.x_mm)+" , "+fmt(p.y_mm):"无完整坐标";
 return `<div class="focuspart"><div class="row"><b class="id" title="${esc(p.ref)}">${esc(p.ref)}</b><div class="grow">
 <div class="mainname">${esc(p.part||p.mpn||p.value||"料号未标注")}</div><small>${esc(p.origin)}</small></div>
 <div class="right">${badge(p.disposition==="include"?"seen":p.disposition==="exclude"?"record":"ask",names[p.disposition])}${link("part","详情","next")}</div></div>
 <dl class="keygrid">${kv("制造商型号",p.mpn||p.value||"—")}${kv("封装",p.footprint||"—")}${kv("中心坐标 / mm",xy)}</dl>
 ${pins.length?`<div class="pinbar"><small>PCB 引脚</small>${pins.slice(0,6).map(([pin,net])=>`<code>${esc(pin)} · ${esc(net||"空网")}</code>`).join("")}${pins.length>6?link("part","+"+(pins.length-6)):""}</div>`:""}</div>`;
}
const tone=s=>["match","optimal","consistent","record","feasible"].includes(s)?"seen":["mismatch","infeasible","block"].includes(s)?"block":"ask";
const tabs=(action,opts,active)=>`<div class="tabs">${opts.map(([val,label])=>btn(action,label,"",val===active?"on":"",`data-value="${esc(val)}" aria-pressed="${val===active}"`)).join("")}</div>`;
const datum=(label,html)=>`<div class="dotline"><span>${esc(label)}</span><span>${html}</span></div>`;
function figHead(large=false){
 return `<div class="cardtop"><h2>${eligibleArt()?"工程定位":"贴片位置"}</h2><div class="right">
 ${eligibleArt()?tabs("draw",[["plot","位号图"],["pcb","PCB 原图"],["sch","原理图"]],drawing):""}
 ${large?"":btn("fit","","fit","icon",'aria-label="放大工程图" title="放大工程图"')}</div></div>`;
}
function engineering(){
 const {nets:n,meta:m}=report,c=n.counts,ip=n.ipc?.status||"unavailable";
 const count=(val,suffix)=>val==null?"—":val+suffix;
 const data=[["原理图",c.sch_pins,c.sch_nets],["PCB 网表",c.pcb_pins,c.pcb_nets],["IPC-D-356A",c.ipc_pins,c.ipc_nets]];
 return `<section class="card order4"><div class="cardtop"><h2>连接记录交叉核对</h2><div class="right">${badge(tone(n.status),names[n.status])}</div></div>
 <div class="readings">${data.map(([label,pins,nets])=>`<div><small>${label}</small><strong>${count(pins," 脚")}</strong><small>${count(nets," 网络")}</small></div>`).join("")}</div>
 <div class="tally pad">${datum("原理图 ↔ PCB",`拆分 ${fmt(c.splits)}　合并 ${fmt(c.merges)}　改名 ${fmt(c.renamed)}`)}
 ${datum("PCB ↔ IPC 电测文件",names[ip]+(c.ipc_vias==null?"":" · "+c.ipc_vias+" 个过孔"))}
 ${datum("DRC 报告 / 飞线","原理图 "+fmt(m.sch_drc)+"　PCB "+fmt(m.pcb_drc)+"　飞线 "+fmt(m.ratlines))}
 </div><div class="cardfoot"><span class="grow">仅对比导出记录，未反推铜皮或验证实物。</span>${link("about","查看口径","info")}</div></section>`;
}
function demand(){
 const o=report.options;
 const charge=report.items.some(x=>x.topic==="charge"||x.key==="need:power")||o.boundary!=="unspecified";
 return `<section class="card demand order1"><div class="cardtop"><h2>客户需求</h2><div class="right">${offline?badge("record","保存时的输入"):`${typeof request.current==="string"?link("snapshot","下载本版快照","download"):""}${link("options","编辑需求","edit")}`}</div></div>
 <div class="pad"><p class="source-text">${esc(o.need||"未提供需求，请补充客户原话或锁料条件。")}</p>
 ${charge?`<div class="row wrapline choice"><span class="sm">充电范围</span><div class="right">${offline?bit(names[o.boundary]):tabs("boundary",[["unspecified","待确认"],["onboard","必须板载"],["external","允许外置"]],o.boundary)}</div></div>`:""}
 ${o.evidence?`<p class="tiny mtop">外置说明 · ${esc(o.evidence)}</p>`:""}</div></section>`;
}
function detail(x,idx){
 const open=expanded===x.key;
 return `<li class="item ${x.status} ${open?"isopen":""}"><button class="item-button" data-act="issue" data-pos="${idx}" aria-expanded="${open}">
 <span class="marker">${ic(x.status,17)}</span><strong class="grow">${esc(x.title)}</strong><span class="owner">${esc(x.owner)}</span>${badge(x.status)}<span class="chev">${ic("down")}</span></button>
 ${open?`<div class="item-detail"><p>${esc(x.detail)}</p><div class="row wrapline"><span class="tiny">${esc(x.source)}</span>${x.refs.slice(0,20).map(x.key.startsWith("revision:scan:")?v=>bit("旧版 "+v):refBtn).join("")}${x.refs.length>20?bit("另 "+(x.refs.length-20)):""}</div>
 ${x.question?`<div class="askline"><div class="row"><b>向${esc(x.owner)}确认</b><div class="right">${link("copyask","复制","copy",`data-pos="${idx}"`)}</div></div>${esc(x.question)}</div>`:""}
 ${x.section==="revision"?btn("diff","查看改版影响","diff","btn mini soft mtop"):!offline&&x.key.startsWith("need:")&&report.options.boundary==="external"?link("options","补充外置模块依据","edit"):!offline&&x.section==="assembly"?link("options","核对装配工序","edit"):""}</div>`:""}</li>`;
}
function issues(){
 const t=report.totals,rows=report.items,shown=rows.map((x,i)=>filter==="all"||x.status===filter?detail(x,i):"").join("");
 return `<section class="card order3" id="issues"><div class="cardtop line wrapline"><h2>核对清单</h2><div class="right">${tabs("filter",[["all","全部 "+rows.length],...["block","ask","seen"].filter(k=>t[k]).map(k=>[k,names[k]+" "+t[k]])],filter)}</div></div>
 ${shown?`<ul class="items">${shown}</ul>`:'<p class="blank">当前筛选下没有记录。</p>'}
 <div class="cardfoot"><span class="grow">${rows.filter(x=>x.question).length} 条待追问 · 按岗位整理</span>${report.delta?link("diff","改版影响","diff"):""}${btn("pass","查看交接单","file","btn primary mini")}</div></section>`;
}
function refRows(){
 const q=needle.trim().toLowerCase();
 const list=Object.values(report.rows).filter(r=>(!sidePick||r.disposition===sidePick)&&(!q||[r.ref,r.part,r.mpn,r.footprint,r.value,...Object.values(r.pins||{})].some(s=>String(s||"").toLowerCase().includes(q))));
 const html=list.slice(0,500).map(r=>`<tr class="jump ${r.ref===focusRef?"active":""}" data-act="part-row" data-ref="${esc(r.ref)}"><td>${btn("part-row",r.ref,"","link mono",`data-ref="${esc(r.ref)}"`)}</td><td class="mono">${esc(r.part||"—")}</td><td>${esc(r.mpn||r.value||"—")}</td><td>${esc(r.footprint||"—")}</td><td>${esc(names[r.side]||r.side||"—")}</td>
 <td>${esc(fmt(r.x_mm))} / ${esc(fmt(r.y_mm))}</td><td>${r.rotation!=null?esc(fmt(r.rotation))+"°":"—"}</td><td>${badge(r.disposition==="include"?"seen":r.disposition==="exclude"?"record":"ask",names[r.disposition])}</td><td class="hint">${esc(r.origin)}</td></tr>`).join("");
 return `<div class="tablebox"><table class="list"><thead><tr>${["位号","原始料号","型号 / 数值","封装","板面","X / Y (mm)","角度","装配","出处"].map(k=>`<th>${k}</th>`).join("")}</tr></thead><tbody>${html}</tbody></table></div>
 <div class="cardfoot"><span class="grow">匹配 ${list.length} 个位号${list.length>500?"，显示前 500 行，请缩小搜索范围":""} · 选择行查看详情</span>${link("json","导出核对记录","download")}</div>`;
}
function traceTable(){
 const t=report.totals;
 return `<section class="card below"><div class="cardtop wrapline"><h2>用料与坐标</h2><small>${t.include} 应贴 · ${t.exclude} 单列 · ${t.review} 待核</small>
 <div class="right wrapline"><select id="selState" aria-label="装配筛选">${["","include","review","exclude"].map(k=>`<option value="${k}" ${k===sidePick?"selected":""}>${names[k]||"全部工序"}</option>`).join("")}</select>
 <div class="search">${ic("search")}<input type="search" placeholder="位号、料号、网络…" aria-label="搜索位号或网络" value="${esc(needle)}" id="needle"></div></div></div><div id="tablearea">${refRows()}</div></section>`;
}
function home(){
 return `<div class="panes home"><div class="stack left-col"><section class="card boardfig order2" id="locator">${figHead()}${canvas()}${focused()}</section>${engineering()}</div><div class="stack right-col">${demand()}${issues()}</div></div>${traceTable()}`;
}

function settings(o,prefix="trial"){
 return `<div class="formline"><label>试算板面<select id="${prefix}Side" name="side"><option value="Top">顶面</option><option value="Bottom" ${o.side==="Bottom"?"selected":""}>底面</option></select></label>
 <label>可用槽位<input id="${prefix}Slots" name="slots" type="number" min="1" max="96" value="${o.slots}" required></label>
 <label>生产板数<input id="${prefix}Qty" name="quantity" type="number" min="1" max="1000000" value="${o.quantity}" required></label></div>`;
}
function trialOpts(form){
 const {side,slots,quantity}=form.elements;
 return {side:side.value,slots:slots.valueAsNumber,quantity:quantity.valueAsNumber};
}
const heading=(name,extra="")=>`<div class="cardtop"><h2>${esc(name)}</h2><div class="right">${extra}</div></div>`;
const facts=rows=>`<div class="numbers">${rows.map(([num,name])=>`<div><small>${esc(name)}</small><strong>${esc(num)}</strong></div>`).join("")}</div>`;
function changes(){
 const d=report.delta;
 if(!d)return `<section class="card">${heading("对比两版工程")}<div class="pad">
 <div class="callout"><b>当前仅有 ${esc(report.meta.revision)} 一版记录</b><p class="desc">要看一次改料带来的影响，请打开指示灯板改料案例。也可以在本地核对台同时导入同一块板的两版快照。</p></div>
 <div class="row wrapline mtop">${!offline||saved.records.some(v=>v.view.sample==="change")?btn("tryChange","看 R1 改料案例","diff","btn primary"):""}${offline?btn("how","如何重跑","play"):btn("import","导入两版","upload")}</div></div></section>`;
 const fmtRev=(key,word)=>key==null?"未对比":key?word+"一致":word+"有变";
 const diffs=d.changes.map(item=>`<div class="trace"><span>${refBtn(item.ref)}</span><div>
 <div class="line2"><b>${({add:"新增位号",remove:"删除位号",change:"字段变化"})[item.kind]||"位号变化"}</b></div>
 ${item.diffs.map(v=>`<p>${esc(v.label)}　<code>${esc(fmt(v.before))}</code> → <b><code>${esc(fmt(v.after))}</code></b></p>`).join("")}
 <div class="tiny">旧版 · ${esc(item.origin_before||"—")}　新版 · ${esc(item.origin_after||"—")}</div></div></div>`).join("");
 const g=d.geometry,n=d.net;
 return `<section class="card">${heading("工程差异",bit(d.before.revision+" → "+report.meta.revision))}
 <div class="pad">${facts([[d.changes.length,"变化位号"],[fmt(n.counts?.shared_pins),"共有引脚"],[fmt(g.counts?.changed_pins),"焊盘记录变化"]])}
 <div class="tally mtop">${datum("原始导出文件",esc(fmtRev(d.same_bom,"BOM")+" · "+fmtRev(d.same_coordinates,"坐标文件")))}
 ${datum("两版 PCB 网络分组",badge(tone(n.status),names[n.status]))}${datum("IPC 焊盘字段",badge(tone(g.status),names[g.status]))}</div>
 <p class="tiny">${esc(g.detail)}</p>${g.changes?.length?`<details class="mtop"><summary>展开焊盘记录</summary><pre>${esc(JSON.stringify(g.changes,null,2))}</pre></details>`:""}</div>
 ${report.items.filter(x=>x.key.startsWith("revision:base:")||x.key==="revision:origin").map(x=>`<div class="pad"><div class="callout ${esc(x.status)}"><b>${esc(x.title)}</b><p>${esc(x.detail)}</p></div></div>`).join("")}
 ${diffs||'<div class="cardfoot">受检位号字段未发现变化，仍须核对网络与来源。</div>'}</section>`;
}
function followup(){
 const d=report.delta;if(!d)return "";
 const label=k=>report.items.find(r=>r.key===k)?.title||d.old_labels[k]||k;
 return `<section class="card">${heading("需求与工程问题跟踪")}<div class="pad"><div class="tally">${[["appeared","本次新增"],["persistent","两版均有"],["no_longer_seen","本次未见"]].map(([key,title])=>{
 const entries=d.followup[key];return datum(title+" · "+entries.length,esc(entries.map(label).join("、")||"—"))}).join("")}</div>
 <p class="tiny mtop">${report.options.previous_separate?"需求相同，工序按前后版分别填写。":"两版共用需求，工序按各版实际位号核对。"}“本次未见”只表示当前规则没再触发，仍需人工确认是否关闭。</p></div></section>`;
}
function capacity(){
 const t=report.trial,prev=t.previous,now=t.current,old=t.previous_plan;
 const slotCount=v=>Object.keys(v.demand).length;
 const pane=(v,tit)=>{
  const size=slotCount(v),can=v.status==="optimal"||v.status==="feasible"||v.status==="infeasible";
  const slots=can&&Math.max(size,t.slots)<=24?Array.from({length:Math.max(size,t.slots)},(_,i)=>`<span class="slot ${i>=t.slots?"missing":i>=size?"free":""}">${i>=t.slots?"+":""}${i+1}</span>`).join(""):"";
  return `<div class="tile"><div class="row wrapline"><b>${esc(tit)}</b>${badge(tone(v.status),names[v.status]||"待核")}</div>
  <div class="row mtop"><strong class="num">${size} / ${t.slots}</strong></div>
  <div class="rack">${slots}</div><small>所需料种 / 可用槽位</small>
  ${v.pending.length?`<p class="tiny">工序待核 · ${esc(v.pending.join("、"))}</p>`:""}
  ${v.separate.length?`<p class="tiny">工序单列 · ${esc(v.separate.join("、"))}</p>`:""}</div>`;
 };
 const demand=prev?t.diff:Object.entries(now.demand).map(([part,after])=>({part,after}));
 return `<section class="card">${heading("供料器试算",bit(names[t.side]+" · "+t.quantity+" 板"))}<div class="pad">
 ${offline?"":`<form id="trialForm" class="form">${settings(report.options)}<div class="row"><span class="tiny grow">修改试算条件会同步刷新交接单。</span>${btn("trial","重新试算","play","btn mini primary",'type="submit"')}</div></form>`}
 <div class="matrix mtop">${prev?pane(prev,report.delta.before.revision):""}${pane(now,report.meta.revision)}</div>
 ${old?`<div class="callout mtop ${old.ok?"seen":"block"}"><div class="row wrapline"><b>旧排程复验 · ${old.ok?"本次未见缺料":"未通过"}</b>${bit(old.code||"OK")}</div><p>${esc(old.message)}</p></div>`:""}
 ${t.reason?`<div class="callout ask mtop">${esc(t.reason)}</div>`:""}
 <p class="desc mtop">${esc(t.assumed)} 槽位条只表示容量。复验通过也需核对原始料号与客户授权。</p></div>
 <div class="tablebox"><table class="list"><thead><tr><th>${prev?"用量变化 / 料号":"试算用料 / 料号"}</th>${prev?"<th>旧版</th>":""}<th>当前用量</th>${prev?"<th>增减</th>":""}</tr></thead>
 <tbody>${demand.map(d=>`<tr><td class="mono">${esc(d.part)}</td>${prev?`<td>${d.before}</td>`:""}<td>${d.after}</td>${prev?`<td>${d.after>d.before?"+":""}${d.after-d.before}</td>`:""}</tr>`).join("")||'<tr><td colspan="4">无对应条目</td></tr>'}</tbody></table></div>
 <div class="cardfoot">${link("options",offline?"核对输入条件":"调整工序与需求","settings")}<div class="right">${btn("pass","核对交接单","file","btn soft mini")}</div></div></section>`;
}

function orderCard(){
 const d=report.delta,order=d?.order;
 if(d?.order_hold)return `<section class="card">${heading("旧工单追溯")}<div class="pad"><p class="desc">${esc(d.order_hold)}</p></div></section>`;
 if(!order)return "";
 const alerts=report.items.filter(i=>i.key.startsWith("revision:scan:"));
 const binder=({unbound:"未绑定，仅供演示",paired:"摘要与旧单相符",none:"未附扫码记录"})[order.binding];
 const matches=order.matched.map(j=>datum("旧工单 "+j.job+" · 第 "+j.step+" 步",esc(names[j.side]+" · "+j.quantity+" 板 · "+j.refs.length+" 处变化"))).join("");
 return `<section class="card" id="orderTrace">${heading("旧工单追溯",badge(order.demo?"ask":"record",order.demo?"模拟工单与扫码":"旧动作已回放"))}
 <div class="pad"><p class="desc">旧批次 ${order.jobs} 单 · ${order.slots} 槽。按板号、版次、配置、原文件摘要和位号表定位。此处始终使用原机台，不受右侧试算影响。</p><div class="tally">${matches}</div>
 ${alerts.map(i=>`<div class="callout mtop ${esc(i.status)}"><b>${esc(i.title)}</b><p>${esc(i.detail)}</p></div>`).join("")}
 ${order.trace.map(row=>`<div class="callout mtop"><div class="row wrapline"><b>工单 ${esc(row.job)} · ${row.slot===null?"新增装配点":"旧槽 "+row.slot}</b>${bit(row.old_part||"原单无此料")}</div>
 ${Object.entries(row.targets).map(([ref,part])=>`<div class="row wrapline mtop">${refBtn(ref)}→ <b class="mono">${esc(part||"不在本面贴装")}</b></div>`).join("")}
 ${row.peers.length?`<div class="row wrapline mtop"><small>同槽未改位号</small>${row.peers.slice(0,30).map(refBtn).join("")}${row.peers.length>30?bit("共 "+row.peers.length+" 项"):""}</div>`:""}
 ${row.history.map(rec=>datum(rec.id,`<span class="mono">${esc(rec.observed.join(" · ")||"未扫")}</span>　${esc(rec.slot_result)} <small>整轮${rec.overall==="passed"?"一致":"有异常"}</small>`)).join("")}
 </div>`).join("")}
 ${order.missing_feeders.length?`<p class="desc bad mtop">机台未登记新料 · ${esc(order.missing_feeders.join("、"))}</p>`:""}
 <p class="tiny mtop">扫码绑定 · ${binder}。旧记录不能证明新版装配正确。${order.other_jobs.length?"另有 "+order.other_jobs.length+" 张工单不在本版对照范围。":""}</p>
 <details class="mtop"><summary>原批次摘要与回放</summary><pre>${esc(JSON.stringify({digests:order.digests,replay:order.replay},null,2))}</pre></details></div></section>`;
}
function diffPage(){
 return `<div class="panes"><div class="stack">${changes()}${orderCard()}${followup()}</div><div class="stack">${capacity()}</div></div>`;
}
function manifest(){
 const m=report.meta;
 return `<section class="card">${heading("核对依据",badge(tone(m.integrity),names[m.integrity]))}<div class="pad">
 <div class="tally">${datum("版次 / 变体",esc(m.board+" "+m.revision+" / "+m.variant))}${datum("嘉立创 EDA 专业版",esc(m.client||"未声明"))}${datum("导出明细","BOM "+fmt(m.bom_rows)+" 行 · 贴片表 "+fmt(m.pnp_rows)+" 行")}
 ${datum("核对记录摘要",bit(safeId()+"…"))}</div>
 <details class="mtop"><summary>展开 SHA-256 与输入条件</summary><pre>${esc(JSON.stringify({review_id:report.review_id,meta:m,previous:report.delta?.before,options:report.options},null,2))}</pre></details>
 <p class="desc mtop">摘要用于发现输入变化，无法证明资料签发人或数据真实性。${esc(report.limits)}</p></div></section>`;
}
function questions(){
 const qs=report.items.filter(x=>x.question),roles=[...new Set(qs.map(x=>x.owner))];
 let i=0;
 return `<section class="card">${heading("岗位追问",bit(qs.length+" 条"))}
 ${roles.map(role=>`<div class="sourcehead">${esc(role)}</div>${qs.filter(x=>x.owner===role).map(x=>`<div class="trace"><span class="seq">${++i}</span><div>
 <div class="line2">${badge(x.status)}<b>${esc(x.title)}</b><div class="right">${link("copyask","复制","copy",`data-pos="${report.items.indexOf(x)}"`)}</div></div>
 <p class="question">${esc(x.question)}</p>
 <details><summary>核对依据${x.source?" · "+esc(x.source):""}</summary><p class="desc">${esc(x.detail)}</p>${x.refs.slice(0,30).map(x.key.startsWith("revision:scan:")?v=>bit("旧版 "+v):refBtn).join("")}</details></div></div>`).join("")}`).join("")||'<div class="pad"><div class="callout seen">本次规则未生成追问。请结合实物与工艺要求复查。</div></div>'}
 <div class="cardfoot"><span class="grow">规则生成 · 保留原始依据</span>${btn("copy","复制交接单","copy","btn mini soft")}</div></section>`;
}
function modelCard(){
 const count=report.items.filter(x=>x.question).length;
 if(!count||offline)return "";
 return `<section class="card" id="aiCard">${heading("AI 追问草稿",ic("spark",20))}<div class="pad">
 ${draft?`<p class="tiny">${esc(draft.model)} · 按问题和岗位归组，需人工校对</p>${draft.draft.map((x,i)=>{
 const orig=x.keys.map(k=>report.items.find(v=>v.key===k)).filter(Boolean);
 return `<div class="callout mtop"><div class="row wrapline">${bit(x.id)}<b>${esc(orig[0]?.owner)}</b><div class="right">${link("copyai","复制","copy",`data-pos="${i}"`)}</div></div><p class="question">${esc(x.ask)}</p><p class="tiny">依据 · ${esc(orig.map(r=>r.title).join("、"))}</p></div>`}).join("")}`:
 `<p class="desc">可用${config.local?"本地模型或 ":""}DeepSeek 将同岗位的同类追问合并，生成便于转发的说法。先预览数据，再选择是否生成。</p>`}
 <div class="row mtop wrapline">${btn("model",draft?"重新生成":"预览匿名问题","spark","btn primary mini")}${draft?btn("draft","下载草稿","download","btn outline mini"):""}</div>
 <p class="tiny mtop">AI 草稿单独保存，不更改核对结论，也不会自动发送给客户。</p></div></section>`;
}
function passPage(){
 return `<div class="panes"><div class="stack">${questions()}${modelCard()}</div>
 <div class="stack"><section class="card">${heading("交接单",bit(safeId()))}<div class="pad"><div class="row wrapline">${btn("txt","下载文本","download","btn primary")}${btn("json","核对 JSON","file")}${offline?"":btn("html","离线报告","download")}</div><pre class="clip" id="plain">${esc(handoff)}</pre>
 <small>包含需求原文与工程信息，转发前请核对范围。</small></div></section>${manifest()}</div></div>`;
}

function show(key,title,html,large=false){
 const m=$("modal");modalName=key;
 m.classList.toggle("large",large);$("modal-title").textContent=title;
 $("body").innerHTML=html;
 if(!m.open)m.showModal();
 m.scrollTop=0;
}
function close(){
 $("modal").close();$("body").replaceChildren();modalName="";
}
function enlarge(){
 show("large","定位 · "+report.title,figHead(true)+canvas()+focused(),true);
}
function partInfo(){
 const r=report.rows[focusRef];if(!r)return;
 const pins=new Set([...Object.keys(r.sch_pins||{}),...Object.keys(r.pins||{})]);
 const pin=(row,k)=>!row||!Object.hasOwn(row,k)?"—":row[k]||"空网";
 const data=[["原始料号",r.part],["制造商型号",r.mpn],["器件",r.device],["封装",r.footprint],["参数",r.value],["装配面",names[r.side]||r.side],["中心坐标 (mm)",fmt(r.x_mm)+" / "+fmt(r.y_mm)],["角度 (°)",r.rotation],["SMD",r.smd],["导出位置",r.origin]];
 show("part",r.ref+" · 位号核对",`<div class="callout ${r.disposition==="review"?"ask":"seen"}"><b>${esc(names[r.disposition])}</b>　${esc(r.reason)}${report.options.separate[r.ref]?`<p>工序依据 · ${esc(report.options.separate[r.ref])}</p>`:""}</div>
 <div class="tally">${data.map(([k,v])=>datum(k,esc(fmt(v)||"—"))).join("")}</div>
 ${pins.size?`<div class="tablebox mtop"><table class="list"><thead><tr><th>引脚</th><th>原理图</th><th>PCB</th></tr></thead><tbody>${[...pins].map(k=>`<tr><td>${esc(k)}</td><td>${esc(pin(r.sch_pins,k))}</td><td>${esc(pin(r.pins,k))}</td></tr>`).join("")}</tbody></table></div><p class="tiny">网络名称不同也可能等价，请结合连接分组核对。</p>`:""}
 <div class="operations">${r.process_only&&!offline?btn("options","记录工序","edit"):""}${btn("ref","回到工程定位","board","btn primary",`data-ref="${esc(r.ref)}"`)}</div>`);
}
const caseText={
 airlight:"客户要 Type-C 充电，工程里找到了什么？从 J1 起查。",
 indicator:"改料前的基准，核对 R1、R2 原始料号与 4 个槽位。",
 change:"同一坐标表，R1 换了料。重放旧排程，定位缺料。",
 sensor:"手焊与贴片分开，复核两只电容的合并用量。",
 mismatch:"模拟修改 C1 的网络，查看三方记录与来源摘要冲突。"
};
function cases(){
 const opts=offline?saved.records.map(v=>[v.view.review_id,v.view.title,v.view.sample]):Object.entries(config.samples).map(([k,v])=>[k,v,k]);
 show("cases",offline?"切换离线记录":"选择工程案例",`<div class="choices">${opts.map(([id,label,key],i)=>`<button class="select-card ${(offline?id===report.review_id:key===report.sample)?"on":""}" data-act="case" data-value="${esc(id)}"><span class="seq">0${i+1}</span><span class="grow"><b>${esc(label)}</b>${esc(caseText[key]||"使用已保存的输入条件。")}</span>${ic("next")}</button>`).join("")}</div>
 <p class="desc mtop">${offline?"此文件保存了本次核对结果。更改输入或运行模型需要在本地启动核对台。":"选择案例后，用默认条件重新核对，未下载的编辑与草稿不会保留。最后一例为模拟故障。其余来自嘉立创 EDA 专业版实际导出。"}</p>`);
}
const textEntry=o=>`<label>客户需求原文<textarea rows="3" maxlength="4000" id="need" placeholder="例如，做一块 555 呼吸灯板，或指定 R1=C25804">${esc(o.need||"")}</textarea></label>
 <p class="tiny">可检查 555、呼吸灯、Type-C 充电、供电范围和精确锁料。其他要求请人工核对。</p>`;
function oldProcess(notes){
 const specific=notes!==undefined;
 return `<label>两版工序设置<select id="baselineMode"><option value="shared">共用说明，按各版实际位号核对</option><option value="distinct" ${specific?"selected":""}>单独填写基准版工序</option></select></label>
 <label id="baselineNotes" ${specific?"":"hidden"}>基准版单列工序 · 留空表示上版不单列<textarea rows="2" id="oldSeparate" placeholder="例如 J1=上版接线区手焊">${esc(Object.entries(notes||{}).map(([k,v])=>k+"="+v).join("\n"))}</textarea></label>`;
}
function oldNotes(){
 return $("baselineMode")?.value==="distinct"?readSeparate($("oldSeparate").value):null;
}
function options(){
 const o=report.options;
 if(offline)return show("options","核对输入条件",`<pre>${esc(JSON.stringify(o,null,2))}</pre><div class="operations">${btn("how","查看重跑步骤","play")}</div>`);
 show("options","编辑核对条件",`<form id="optionsForm" class="form">${textEntry(o)}
 <label>充电交付范围<select id="scope">${["unspecified","onboard","external"].map(key=>`<option value="${key}" ${o.boundary===key?"selected":""}>${names[key]}</option>`).join("")}</select></label>
 <label id="evField" ${o.boundary!=="external"?"hidden":""}>外置说明 · 客户确认与供货依据<textarea rows="2" id="ev" maxlength="500" placeholder="仅作人工备注，仍需复核">${esc(o.evidence)}</textarea></label>
 <label>单列的装配工序 · 每行写一个位号和依据<textarea rows="3" id="separate" placeholder="例如 J1=连接器单独手焊">${esc(Object.entries(o.separate).map(([k,v])=>k+"="+v).join("\n"))}</textarea></label>
 ${report.delta?oldProcess(o.previous_separate):""}
 <p class="tiny">只可对待定的非贴片工序作说明。新增、移除的位号仅在存在的版本核对。若同一位号的工序改变，请分别填写。</p>
 ${settings(o,"options")}<div class="operations"><button type="button" class="btn outline" data-act="close">取消</button><button type="submit" class="btn primary">重新核对</button></div></form>`);
}
function readSeparate(text){
 const separate=Object.create(null);
 for(const line of text.split("\n")){
  if(!line.trim())continue;
  const i=line.indexOf("="),ref=line.slice(0,i).trim(),why=line.slice(i+1).trim();
  if(i<1||!ref||!why||Object.hasOwn(separate,ref))throw Error("另列工序需逐行填写不重复的 位号=依据");
  separate[ref]=why;
 }
 return separate;
}
function getOptions(form){
 const separate=readSeparate($("separate").value);
 return {...trialOpts(form),previous_separate:oldNotes(),need:$("need").value,boundary:$("scope").value,evidence:$("ev").value,separate};
}
const captureCmd="python -m reelplan.desk.capture hardware/indicator/Indicator.eprj3 --board RP-I --revision A1 --out rp-i.json";
function importer(mode="snapshot"){
 const input=(id,label,accept,required=true)=>`<label>${label}<input type="file" id="${id}" ${required?"required":""} accept="${accept}"></label>`;
 const snap=mode==="snapshot",eda=mode==="eda";
 const choices=[...(config.picker?[["eda","专业版取数"]]:[]),["snapshot","CLI 快照"],["tables","BOM 与坐标表"]];
 const labels=`<div class="gridrow"><label>板号<input id="board" type="text" maxlength="96" required placeholder="例如 RP-I"></label><label>版次<input id="rev" type="text" maxlength="96" required placeholder="例如 A2"></label></div>`;
 show("import","导入工程资料",`<form id="importForm" class="form" data-mode="${mode}"><div>${tabs("impMode",choices,mode)}</div>
 ${eda?`<div class="callout"><b>从本机已保存的工程副本取数</b><p class="desc">请先打开嘉立创 EDA 专业版。填写板号与版次后，在系统窗口选择自己有权读取的 .eprj3 主文件。限单板 folder 工程。</p></div>
 ${labels}<p class="tiny">仅在临时副本中导出，不保存原工程路径。完成后请下载快照，方便下次对比。</p>`:snap?`<p class="desc">请选择核对台从嘉立创 EDA 导出的 JSON 文件。对比两版时，板号和变体必须相同。每份不超过 12 MiB。</p>
 ${input("fileCurrent","当前版本 *",".json")}${input("filePrev","上一版本 · 可选",".json",false)}
 <details><summary>追溯旧批次 · 可选</summary><div class="form mtop">
 <p class="tiny">选择上版运行目录里的原文件，需要同时导入前后两版快照。追溯要求旧单含位号和原始来源摘要。扫码须带需求和动作单两份摘要，缺少时不选扫码文件，系统会列为待确认。</p>
 ${input("fileProblem","旧需求 problem.json",".json",false)}${input("filePlan","旧动作 plan.json",".json",false)}${input("fileScans","旧扫码 scans.json · 可选",".json",false)}
 <label>单列装配工序<textarea rows="2" id="importSeparate" placeholder="J1=接线区单独手焊"></textarea></label>
 ${oldProcess()}
 </div></details>
 <details><summary>如何生成工程快照</summary><p class="tiny">打开专业版，保存工程。在换线尺仓库根目录执行以下示例。换成自己的工程路径、板号与版本即可。</p><pre>${esc(captureCmd)}</pre></details>`:
 `<div class="callout ask">部分核对。需要专业版导出的文本表，不支持 Excel 二进制文件。手动表格缺少网表、DRC 和同版来源，无法据此判定连接一致。</div>
 ${labels}
 ${input("fileBom","BOM 文本 *",".csv,.tsv,.txt")}${input("filePnp","贴片坐标文本 *",".csv,.tsv,.txt")}`}
 ${textEntry({})}
 <div class="operations"><span class="tiny grow">资料只交给本机服务，不会自动发给模型。</span><button class="btn primary" type="submit">${eda?"选择工程并取数":"开始核对"}</button></div></form>`);
}
async function contents(input){
 const f=input.files[0];if(!f)return null;
 if(f.size>12*1024*1024)throw Error("文件超出 12 MiB，请按板拆分");
 const bytes=new Uint8Array(await f.arrayBuffer());
 const enc=bytes[0]===255&&bytes[1]===254?"utf-16le":bytes[0]===254&&bytes[1]===255?"utf-16be":"utf-8";
 try{return new TextDecoder(enc,{fatal:true}).decode(bytes)}
 catch{throw Error("文件编码无法识别，请使用 UTF-8 或带字节序标记的 UTF-16 文本")}
}
async function importRequest(form){
 const get=id=>form.querySelector("#"+id),o={need:get("need").value};
 if(form.dataset.mode==="eda"){
  const b=form.querySelector('[type="submit"]');
  b.disabled=true;b.textContent="等待选择或取数…";
  try{
   const result=await send("capture",{board:get("board").value.trim(),revision:get("rev").value.trim()});
   return {current:result.snapshot,options:o};
  }finally{b.disabled=false;b.textContent="选择工程并取数"}
 }
 if(form.dataset.mode==="tables"){
  const [bom,pnp]=await Promise.all([contents(get("fileBom")),contents(get("filePnp"))]);
  return {current:{schema:"reelplan.desk.input.v1",board:get("board").value,revision:get("rev").value,bom,pnp},options:o};
 }
 const [current,previous]=await Promise.all([contents(get("fileCurrent")),contents(get("filePrev"))]);
 const [problem,plan,scans]=await Promise.all(["fileProblem","filePlan","fileScans"].map(id=>contents(get(id))));
 o.separate=readSeparate(get("importSeparate").value);
 o.previous_separate=oldNotes();
 if([problem,plan,scans].some(x=>x!==null)){
  if(!problem||!plan||!previous)throw Error("追溯旧批次需同时选择两版快照、旧需求和旧动作单");
  return {current,previous,options:o,order:{problem,plan,...(scans===null?{}:{scans})}};
 }
 return {current,previous,options:o};
}
function how(){
 show("how","在本机重新核对",`<div class="form"><p class="desc">当前文件保存了真实运行结果。要修改条件、核对自己的工程或调用模型，请使用 Python 3.10 及以上版本，在换线尺源码目录运行以下命令。</p><pre>python -m reelplan.desk serve</pre>
 <h3>重算原始案例</h3><pre>python -m reelplan.desk check --sample change --out review-a2</pre>
 <p class="desc">改料案例会返回退出码 3，提示需要处理。查看 review-a2 目录的核对记录和交接单。每次使用新输出路径。</p>
 <h3>导出本人工程</h3><pre>${esc(captureCmd)}</pre>
 <p class="desc">需要已打开的嘉立创 EDA 专业版。工程快照含用料、连接和内部命名，请在授权范围内保管。</p></div>`);
}
function about(){
 show("about","核对口径与来源",`<div class="form"><h3>以工程导出记录为依据</h3><p class="desc">BOM 与贴片表按位号展开，保留原始料号和来源行。原理图、PCB 和 IPC-D-356A 按引脚分组交叉核对，独立标出网络拆分、合并或空网。摘要只能检查数据有无变化。</p>
 <h3>需求与装配由人确认</h3><p class="desc">规则只识别有限的需求词与型号。器件存在不代表功能已实现。单槽供料器、料量足够、指定板面是试算前提。模型只起草追问。禁止用本页直接下发生产指令。</p>
 <h3>边界与来源</h3><p class="desc">未反向求解 Gerber 物理连接，未做电池适配、实物测试、来料检验或安规认证。555 图示按该案例导出的坐标和走线绘制，外形为示意。模拟换网沿用原版画布。其他板仅显示器件坐标。</p>
 <p class="tiny">换线尺 ReelPlan　·　#嘉立创EDA AI生态热身赛<br>github.com/toyeerq-glitch/reelplan-eda</p></div>`);
}

async function model(){
 if(offline)return how();
 const running=busy;
 const options=[...(config.local?[["local-gguf","本机 · "+config.local]]:[]),...config.models.map(k=>[k,"云端 · "+k])];
 const v=draftModel||(config.local?"local-gguf":config.models[0]),loc=v==="local-gguf";
 const work=report.items.some(x=>x.question);
 show("model","AI 追问 · 可选",`<div class="form"><label>模型<select id="modelPick" ${running?"disabled":""}>${options.map(([key,label])=>`<option value="${esc(key)}" ${key===v?"selected":""}>${esc(label)}</option>`).join("")}</select></label>
 <p class="desc">${loc?"使用本机 llama.cpp 与已配置的 GGUF 权重。只处理下方匿名类别，全程离线。":"账号由你自行配置。仅在点击生成后，将下方匿名类别和固定提示发往 api.deepseek.com，可能产生费用。密钥仅用于本次请求。"}</p>
 <p class="tiny">不向模型提供客户原文、备注、工程文件、位号或料号。模型只生成草稿，逐项检查编号、覆盖和措辞，仍需人工审阅。</p>
 <div id="modelBody">${running?"正在生成，关闭窗口后仍会继续。":work?"正在生成本机预览…":"当前没有待追问项目，无需调用模型。"}</div></div>`);
 if(!work||running)return;
 const target=$("modelBody"),cur=report.review_id;
 const preview=await send("model-preview",{request,review_id:cur,model:v});
 if(!target.isConnected||cur!==report.review_id)return;
 const rows=loc?preview.rows:JSON.parse(preview.messages[1].content);
 target.innerHTML=`<div class="form"><div><h3>匿名问题预览 · ${rows.length} 组</h3>${rows.map(row=>`<div class="callout mtop"><div class="row">${bit(row.id)}<b>${esc(row.role)}</b><small>${esc(row.priority)}</small></div>${esc(row.topic)}</div>`).join("")}</div>
 ${loc?"":`<details><summary>完整请求体 · 不含密钥</summary><pre>${esc(JSON.stringify(preview,null,2))}</pre></details>
 <label>临时 API 密钥<input type="password" id="apiKey" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="仅限本次云端调用" maxlength="256"></label>`}
 <label class="inline"><input id="agree" type="checkbox">${loc?"已核对问题，使用此本机模型起草":"确认发送上述匿名内容并承担本次调用费用"}</label>
 <div class="operations">${btn("run",loc?"本机生成草稿":"发送并生成","spark","btn primary",'id="runAI" disabled')}</div></div>`;
}
async function runAI(){
 if(offline||busy||!$("agree")?.checked||$("runAI")?.disabled)return;
 const v=$("modelPick").value,loc=v==="local-gguf",cur=report.review_id;
 const data={request,model:v,review_id:cur,confirm:true};
 if(!loc){
  data.key=$("apiKey").value.trim();$("apiKey").value="";
  if(!data.key)throw Error("请填写本次云端调用密钥");
 }
 const own=++task;busy=true;
 $("modelPick").disabled=true;
 $("modelBody").innerHTML='<div class="callout">正在起草追问。可关闭窗口继续核对，切换资料将弃用本次草稿。</div>';
 try{
  const response=send("model",data);delete data.key;
  const result=await response;
  if(task!==own||report.review_id!==cur||result.review_id!==cur){toast("输入已更改，已丢弃上次草稿");return}
  draft=result;
  if(modalName==="model"){close();tab="pass";render();document.querySelector("#aiCard")?.scrollIntoView({block:"center"})}
  else if(tab==="pass")render();
  toast("草稿已生成，请在交接单中逐条核实");
 }catch(err){
  if(modalName==="model")$("modelBody").innerHTML=btn("model","重新预览","swap");
  if(task===own)message(err.message);
 }finally{busy=false}
}
async function copy(text){
 try{await navigator.clipboard.writeText(text);toast("已复制，请核实后再转发")}
 catch{show("clipboard","请手动复制",`<textarea rows="9" readonly id="toCopy">${esc(text)}</textarea>`);$("toCopy").select()}
}
function save(data,ext,type,tag="review"){
 const a=document.createElement("a"),u=URL.createObjectURL(new Blob([data],{type:type+";charset=utf-8"}));
 a.href=u;a.download="reelplan-"+tag+"-"+safeId()+"."+ext;
 document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),30000);
}
function go(next){
 if(!Object.hasOwn(sectionNames,next))return;
 tab=next;render();window.scrollTo(0,0)
}
function locate(ref,where){
 if(!Object.hasOwn(report.rows,ref))return;
 focusRef=ref;drawing="plot";
 if(where==="part-row"){render();partInfo();return}
 if(where==="pin"&&modalName==="large"){render();enlarge();return}
 if($("modal").open)close();
 tab="home";render();
 if(where!=="pin")$("locator")?.scrollIntoView({block:"center"});
}
async function onAction(b){
 const {act,tab:group,value,pos,ref}=b.dataset;
 if(group)return go(group);
 if(offline&&["import","impMode","boundary","run","trial","html"].includes(act))return how();
 switch(act){
 case "case":
 case "tryChange":{
  const chosen=act==="tryChange"?(offline?saved.records.find(v=>v.view.sample==="change").view.review_id:"change"):value;
  await startReview(offline?{saved:chosen}:{sample:chosen});close();go(act==="tryChange"?"diff":"home");break;
 }
 case "cases":return cases();
 case "model":return model();
 case "run":return runAI();
 case "close":return close();
 case "how":return how();
 case "about":return about();
 case "import":return importer(config.picker?"eda":"snapshot");
 case "impMode":return importer(value);
 case "options":return options();
 case "fit":return enlarge();
 case "draw":drawing=value;render();if(modalName==="large")enlarge();break;
 case "pin":case "part-row":case "ref":return locate(ref,act);
 case "part":return partInfo();
 case "diff":case "pass":return go(act);
 case "boundary":await changeOptions({boundary:value});break;
 case "issue":{
  const row=report.items[Number(pos)];expanded=expanded===row.key?"":row.key;
  if(expanded){const focus=row.refs.find(k=>Object.hasOwn(report.rows,k));if(focus){focusRef=focus;drawing="plot"}}
  render();break;
 }
 case "filter":filter=value;expanded=report.items.find(r=>filter==="all"||filter===r.status)?.key||"";render();break;
 case "copyask":return copy(report.items[Number(pos)].question);
 case "copyai":return copy(draft.draft[Number(pos)].ask);
 case "copy":return copy(handoff);
 case "snapshot":if(!offline&&typeof request.current==="string")return save(request.current,"json","application/json","input");break;
 case "json":return save(reportJSON,"json","application/json");
 case "draft":if(draft)return save(JSON.stringify(draft,null,2),"json","application/json","ai-draft");break;
 case "txt":return save(handoff,"txt","text/plain","handoff");
 case "html":{
  const cur=report.review_id,resp=await send("export",{request,review_id:cur});
  if(report.review_id===cur)save(resp.html,"html","text/html");break;
 }
 }
}
const fail=e=>message(e.message||"操作未完成，请检查资料后重试");
function initEvents(){
 $("modal").addEventListener("cancel",e=>{e.preventDefault();close()});
 document.addEventListener("click",e=>{
  const b=e.target.closest("[data-act],[data-tab]");if(!b||!report||b.disabled||b.dataset.act==="trial")return;
  e.preventDefault();onAction(b).catch(fail);
 });
 document.addEventListener("keydown",e=>{
  if(["Enter"," "].includes(e.key)&&e.target.matches('.hit[role="button"]')){
   e.preventDefault();onAction(e.target).catch(fail);
  }
 });
 document.addEventListener("input",e=>{
  if(e.target.id==="needle"){needle=e.target.value;$("tablearea").innerHTML=refRows()}
 });
 document.addEventListener("change",e=>{
  switch(e.target.id){
   case "baselineMode":$("baselineNotes").hidden=e.target.value!=="distinct";break;
   case "scope":$("evField").hidden=e.target.value!=="external";break;
   case "selState":sidePick=e.target.value;$("tablearea").innerHTML=refRows();break;
   case "modelPick":draftModel=e.target.value;model().catch(fail);break;
   case "agree":$("runAI").disabled=!e.target.checked;break;
  }
 });
 document.addEventListener("submit",async e=>{
  e.preventDefault();const f=e.target;if(offline||f.dataset.wait==="1")return;
  f.dataset.wait="1";
  try{
   if(f.id==="trialForm"){await changeOptions(trialOpts(f));toast("试算已更新");return}
   if(f.id==="optionsForm"){await changeOptions(getOptions(f));if(f.isConnected)close();toast("已按新条件重新核对");return}
   if(f.id==="importForm"){
    const req=await importRequest(f);if(!f.isConnected)return;
    await startReview(req);if(f.isConnected)close();window.scrollTo(0,0);
   }
  }catch(err){fail(err)}finally{f.dataset.wait="0"}
 });
}
async function init(){
 document.body.classList.toggle("offline",offline);
 document.querySelectorAll("[data-i]").forEach(n=>{n.innerHTML=ic(n.dataset.i,17)});
 $("env").textContent=offline?"离线记录":"本机核对";
 initEvents();
 try{
  if(offline){config=saved;for(const doc of saved.records)doc.view=JSON.parse(doc.json);await startReview({saved:saved.records[0].view.review_id})}
  else{
   const r=await fetch("/api/index",{cache:"no-store",credentials:"omit"});if(!r.ok)throw Error("无法加载本机服务");
   config=await r.json();await startReview({sample:"airlight"})
  }
 }catch(err){$("intro").textContent="无法加载核对台，请检查本机服务或报告文件。"+err.message}
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();
