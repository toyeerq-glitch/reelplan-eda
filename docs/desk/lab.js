"use strict";
// Narrow, independent browser calculation. It accepts only the fixed sample exports.
// User projects use the full reader and the replay code in reelplan/desk/.
function tryReel(data, version, quantity, capacity, checkId) {
  if (![0,1].includes(version)) throw Error("请在 A1 与 A2 之间选择版次。");
  if (!Number.isInteger(capacity) || capacity < 1 || capacity > 96) throw Error("槽数应为 1 到 96 之间的整数。");
  if (!Number.isInteger(quantity) || quantity < 1 || quantity > 1e6) throw Error("请输入 1 到 1,000,000 的整数板数。");
  const invalid = () => { throw Error("示例原表与试算格式不一致，请重新下载完整文件。"); };
  function table(s) {
    const rows=s.trimEnd().split(/\r?\n/);
    const names=rows.shift().split("\t");
    return rows.map((row,i)=>{
      const fields=row.split("\t");
      if(fields.length!==names.length) invalid();
      const result=Object.fromEntries(names.map((k,j)=>[k,fields[j].replace(/^"|"$/g,"")]));
      return {...result,line:i+2};
    });
  }
  const points=table(data.pnp).map(p=>{
    const xy=["Mid X","Mid Y"].map(k=>Number(p[k].replace(/mm$/,"")));
    if(!xy.every(Number.isFinite) || p.Layer !== "T" ||
       !(p.SMD==="Yes" || (p.SMD==="No" && Object.hasOwn(data.separate,p.Designator)))) invalid();
    return {ref:p.Designator,x:xy[0],y:xy[1],line:p.line,fp:p.Footprint,fit:p.SMD==="Yes"};
  });
  const fitted=points.filter(p=>p.fit);
  const mats=data.bom.map(input=>{
    const items=new Map();
    for(const row of table(input)) {
      const refs=row.Designator.split(","), part=row["Supplier Part"];
      if(!part || refs.length!==Number(row.Quantity)) invalid();
      for(const ref of refs) {
        const p=fitted.find(x=>x.ref===ref);
        if(!p || p.fp!==row.Footprint || items.has(ref)) invalid();
        items.set(ref,{part,line:row.line});
      }
    }
    if(items.size!==fitted.length) invalid();
    return items;
  });
  const before=mats[0], current=mats[version];
  const usage=new Map();
  for(const p of fitted) {
    for(const [index,material] of [before,current].entries()) {
      const {part}=material.get(p.ref);
      if(!usage.has(part)) usage.set(part,{part,before:0,now:0,refs:[]});
      const row=usage.get(part);
      row[index?"now":"before"]+=quantity;
      if(index) row.refs.push(p.ref);
    }
  }
  const demand=Array.from(usage.values()).sort((a,b)=>a.part<b.part?-1:a.part>b.part?1:0);
  const oldParts=new Set(data.after.map(item=>item.part));
  const needs=demand.filter(item=>item.now);
  const missing=needs.filter(item=>!oldParts.has(item.part));
  const slot=data.after.find(x=>x.slot===3);
  if(!slot || !data.codes[slot.part]) invalid();
  const expected=data.codes[slot.part];
  const target=fitted.filter(p=>before.get(p.ref).part===slot.part)
    .map(p=>({...p,old:before.get(p.ref),now:current.get(p.ref)}));
  if(!target.length) invalid();
  const check=data.checks.find(c=>c.id===checkId);
  if(!check && checkId!=="none") invalid();
  const selected=check?.readings.filter(row=>row.slot===slot.slot) || [];
  if(check && selected.length!==1) invalid();
  const observed=selected[0]?.code || "";
  const scan=observed===""?"pending":observed===expected?"passed":"blocked";
  const changed=target.filter(p=>p.old.part!==p.now.part).map(p=>p.ref);
  return {board:data.board,revision:data.versions[version],quantity,capacity,checkId,observed,expected,scan,
          kinds:needs.length,deficit:Math.max(0,needs.length-capacity),missing,changed,demand,target,points};
}

function runLab(data) {
  const $=id=>document.getElementById(id);
  const node=(tag,text="",style="")=>{
    const e=document.createElement(tag);e.textContent=text;if(style)e.className=style;return e;
  };
  const svg=(tag,attrs,text="")=>{
    const e=document.createElementNS("http://www.w3.org/2000/svg",tag);
    for(const [key,v] of Object.entries(attrs))e.setAttribute(key,String(v));
    e.textContent=text;return e;
  };
  let version=1,last=null;
  const num=n=>n.toLocaleString("zh-CN");
  for(const c of data.checks) {
    const code=c.readings.find(r=>r.slot===3)?.code;
    $("reading").add(new Option(c.id+" · "+code,c.id));
  }
  $("reading").add(new Option("第 3 槽漏扫","none"));
  $("raw").textContent=data.versions.map((ver,i)=>ver+"　BOM\n"+data.bom[i]).join("\n")+
    "\n共同坐标表\n"+data.pnp+"\n\n旧动作、盘码与模拟扫码\n"+
    JSON.stringify({job:data.job,after:data.after,codes:data.codes,checks:data.checks,separate:data.separate},null,2)+
    "\n快照 SHA-256（A1、A2）\n"+data.source.join("\n");
  function draw(r) {
    $("oldJob").textContent="工单 "+data.job+" · "+data.versions[0]+" 原机台";
    $("rack").replaceChildren();
    for(const {slot,part} of data.after) {
      const active=slot===3;
      const box=node("div","",active?({passed:"active",pending:"active ask",blocked:"active block"})[r.scan]:"");
      box.append(node("small",slot+" 槽"+(active?" · 模拟":" · 旧单")),node("strong",active?r.observed||"漏扫":data.codes[part]));
      $("rack").append(box);
    }
    const placed=r.points.filter(p=>p.fit).length;
    $("axis").textContent=r.revision+" · "+placed+" 贴片 + "+(r.points.length-placed)+" 手焊";
    $("marks").replaceChildren();
    $("origins").replaceChildren();
    const x=r.points.map(p=>p.x),y=r.points.map(p=>p.y);
    const mid=a=>(Math.min(...a)+Math.max(...a))/2;
    const span=a=>Math.max(...a)-Math.min(...a);
    const scale=Math.min(364/span(x),137/span(y));
    for(const p of r.points) {
      const target=r.target.find(t=>t.ref===p.ref), moved=r.changed.includes(p.ref);
      const color=moved?"#ffbf62":target?"#68ebc3":"#b5cdd2";
      const g=svg("g",{transform:`translate(${240+(p.x-mid(x))*scale} ${115-(p.y-mid(y))*scale})`});
      g.append(svg("title",{},`${p.ref} · (${p.x}, ${p.y}) mm`));
      g.append(svg("rect",{x:-25,y:-13,width:50,height:26,rx:6,fill:target?color:"#163d47",stroke:color,"stroke-width":1.6}));
      g.append(svg("text",{"text-anchor":"middle",y:6,"font-size":18,"font-weight":650,fill:target?"#12303a":color},p.ref));
      if(!p.fit)g.append(svg("text",{"text-anchor":"middle",y:-21,"font-size":16,"font-weight":550,fill:color},"手焊"));
      if(target){
        const word=moved?"改料":"原料";
        g.append(svg("text",{"text-anchor":"middle",y:-21,"font-size":16,"font-weight":600,fill:color},word));
        const line=node("div","",moved?"change":"");
        const part=node("div");
        part.append(node("span",target.now.part,"name"));
        part.append(node("small",`${r.revision} BOM 第 ${target.now.line} 行 · 坐标第 ${p.line} 行 · ${p.x}, ${p.y} mm`));
        line.append(node("b",p.ref),part);$("origins").append(line);
      }
      $("marks").append(g);
    }
    $("summary").textContent=`${r.revision} · ${num(r.quantity)} 块 · ${r.capacity} 槽`;
    const notice=r.missing.length?"缺 "+num(r.missing[0].now)+" 颗新料":"清单覆盖";
    const count=r.deficit?"少 "+r.deficit+" 槽":"容量足够";
    $("mobile").textContent=["第 3 槽"+{passed:"相符",blocked:"错料",pending:"漏扫"}[r.scan],notice,count].join(" · ");
    $("decisions").replaceChildren();
    function step(state,tag,title,detail){
      const wrap=node("div"),h=node("h3");
      h.append(node("span",tag,"pill "+state),document.createTextNode(title));
      wrap.append(h,node("p",detail));$("decisions").append(wrap);
    }
    const slotRefs=r.target.map(x=>x.ref).join("、");
    if(r.scan==="passed")step("","标识相符","第 3 槽符合旧单",`${r.expected} 是 A1 上 ${slotRefs} 的共同盘码。此次核对只说明旧单第 3 槽。`);
    else if(r.scan==="blocked")step("block","料号不符","先处理旧单错料",`旧单要求 ${r.expected}，读到 ${r.observed}。复查 A1 上的 ${slotRefs}，核清后重新扫码。`);
    else step("ask","待复扫","缺少本轮第 3 槽记录",`旧单应读到 ${r.expected}。不能用上一次的读数填补本次漏扫。`);
    if(r.missing.length)step("block","旧单缺料",`${r.changed.join("、")} 换了料号`,`旧槽位缺少 ${r.missing.map(x=>x.part+" × "+num(x.now)).join("、")}。R2 仍用原料，不能整盘替换。`);
    else step(r.scan==="passed"?"":"ask","清单覆盖","旧单列出本版全部料号",
              `共 ${r.kinds} 种，仅比较清单。`+(r.scan==="passed"?"仍须确认实物、余量和装配版本。":"扫码尚未核清，不能据此判断现场物料齐全。"));
    if(r.deficit)step("block","槽位不足",`至少还缺 ${r.deficit} 槽`,`本版需要 ${r.kinds} 种料，试算机台仅有 ${r.capacity} 槽。板数只改变用量。`);
    else step("","容量足够",`${r.kinds} 种料，余 ${r.capacity-r.kinds} 槽`,"仅按空机每种料占一槽估算。"+(r.missing.length?"新增的槽位不会补齐旧单缺少的料号。":"数量和上机条件仍需单独核实。"));
    const card=$("decisions");
    $("mobile").className=card.querySelector(".block")?"block":card.querySelector(".ask")?"ask":"";
    const next=[];
    if(r.scan!=="passed")next.push(r.scan==="blocked"?"先隔离旧单错料并复扫。":"先补扫旧单。");
    if(r.deficit)next.push("试试 "+r.kinds+" 槽。");
    if(r.missing.length)next.push("确认 R1 新料获批后，再登记新料、重排并重新扫码。");
    if(!next.length)next.push("当前仅核实旧盘码、料种与容量下界。切到 A2，看看同一盘码为何不够。");
    $("next").textContent=next.join("");
    $("qty").textContent=`每版 ${num(r.quantity)} 块 · 单位为颗`;
    $("demand").replaceChildren();
    for(const line of r.demand) {
      const tr=node("tr","",line.before!==line.now?"moved":"");
      const diff=line.now-line.before;
      for(const value of [line.part,line.refs.join("、")||"—",num(line.before),num(line.now),diff>0?"+"+num(diff):diff?num(diff):"—"])tr.append(node("td",value));
      $("demand").append(tr);
    }
  }
  function refresh() {
    for(const i of [0,1])$("v"+i).setAttribute("aria-pressed",String(i===version));
    last=null;
    try {
      const report=tryReel(data,version,$("boards").valueAsNumber,Number($("slots").value),$("reading").value);
      draw(report);last=report;
      $("problem").hidden=true;$("result").hidden=false;
    }catch(err){
      $("result").hidden=true;
      $("problem").textContent=err.message;$("problem").hidden=false;
    }
  }
  function reset(){
    version=1;$("reading").value=data.checks.at(-1).id;$("boards").value="10";$("slots").value="4";refresh();
  }
  for(const i of [0,1])$("v"+i).onclick=()=>{version=i;refresh()};
  $("reset").onclick=reset;
  $("controls").addEventListener("input",refresh);
  $("save").onclick=()=>{
    if(!last)return;
    const doc={schema:"reelplan.demo.slot.v1",scope:"仅为公开样例试算。非现场证明，不能用于投产。",source:data.source,
               originalSlots:data.after,trial:last};
    const url=URL.createObjectURL(new Blob([JSON.stringify(doc,null,2)+"\n"],{type:"application/json"}));
    const a=node("a");a.href=url;a.download="RP-I-"+last.revision+"-"+last.quantity+"-demo.json";
    a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  };
  reset();
}
if(typeof document!=="undefined")runLab(reelSample);
