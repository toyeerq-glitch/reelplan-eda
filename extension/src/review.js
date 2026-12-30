import {table,sortRef,designator,csv} from './table.js';
import {parseOrder,qtyValid,modes} from './order.js';
import {digest,hash} from './hash.js';
const union = (...sets)=>[...new Set(sets.flatMap(s=>[...s]))].sort(sortRef);
const distance=(a,b)=>Math.abs(((a-b+540)%360+360)%360-180);
const qtyOf = (byRef,ref)=>byRef.get(ref)?.refs.length || 0;
const diff = (a,b)=>Boolean(a && b && a!==b);
const clean = s=>typeof s==='string'?s.trim():'';
const noSKU=s=>!s || /^(?:-|\/|N\/A|null|none|NA|DNP|NC|无|待定)$/i.test(s);
function split(rows,action) {
  const groups=new Map();
  for (const r of rows.filter(v=>v.mode===action)) {
    const key=JSON.stringify([r.sku,r.vendor,r.fp,r.value,r.mpn]);
    if (!groups.has(key)) groups.set(key,{sku:r.sku,vendor:r.vendor,fp:r.fp,value:r.value,mpn:r.mpn,refs:[],perBoard:0,batch:0,lines:[]});
    const g=groups.get(key);
    g.refs.push(r.ref);g.perBoard++;
    g.batch=r.count===null?null:g.batch+r.count;
    if (r.bomLine && !g.lines.includes(r.bomLine)) g.lines.push(r.bomLine);
  }
  return [...groups.values()];
}
export function indexBoard(s) {
  if (s?.format!=='reelplan.assembly.pcb/1' || !s?.snapshot || !Array.isArray(s.parts)|| !s.parts.length)
    throw Error('无有效 PCB 数据，请重新读取当前工程');
  const pcb=new Map();
  for (const p of s.parts) {
    const ref=designator(p.ref);
    if (ref!==p.ref || pcb.has(ref)) throw Error('PCB 位号不唯一或格式异常 '+ref);
    pcb.set(ref,p);
  }
  const bom=table(s.bom,'bom'), pnp=table(s.pnp,'pnp');
  const refs=union(pcb.keys(),bom.byRef.keys(),pnp.byRef.keys());
  return {pcb,bom,pnp,refs};
}
export function inspect(s) {
  const {pcb,bom,pnp}=indexBoard(s), exceptions=[];
  for (const p of pcb.values()) {
    const b=bom.byRef.get(p.ref), loc=pnp.byRef.get(p.ref);
    if (!b || p.inBom!==true || !loc || loc.smd!==true || !b.sku)
      exceptions.push({ref:p.ref,inBom:p.inBom,bomLine:b?.line??null,pnpLine:loc?.line??null,smd:loc?.smd??null});
  }
  return {schema:'reelplan.inspect/1',title:s.title,client:s.client,snapshot:s.snapshot,
    counts:{pcb:pcb.size,bom:bom.byRef.size,rows:bom.groups.length,positions:pnp.byRef.size},exceptions,
    releaseAuthorized:false,designWritten:false};
}
function manualOrder(options,refs) {
  const issues=[], rules=[], seen=new Set();
  if (!qtyValid(options.qty)) issues.push({code:'QTY',reason:'请输入 1 至 1,000,000 的整数板数。',ref:''});
  if (!Array.isArray(options.rules)) throw Error('人工设定需要逐项位号');
  for (const r of options.rules) {
    if (!refs.has(r?.ref)||seen.has(r.ref)||!['skip','mount','hand','hold'].includes(r.mode))
      throw Error('人工设定含重复、未知位号或未知动作');
    seen.add(r.ref);rules.push({ref:r.ref,mode:r.mode,source:'面板逐项指定'});
  }
  return {qty:qtyValid(options.qty)?options.qty:null,rules,issues,source:'人工核对'};
}
export function review(s,options={},manual=false) {
  const {pcb,bom,pnp,refs}=indexBoard(s);
  if (options.snapshot!==s.snapshot) throw Error('工程或清单已改变，请先重新读取当前 PCB');
  const order=manual?manualOrder(options,pcb):parseOrder(options.source,pcb.keys(),options.candidate);
  const plan=new Map(order.rules.map(r=>[r.ref,r]));
  const rows=[],issues=order.issues.slice(),corrections=[],positions=new Map(),skuFacts=new Map();
  function issue(ref,code,reason,source=''){issues.push({ref,code,reason,source});}
  for (const ref of refs) {
    const p=pcb.get(ref), b=bom.byRef.get(ref), pos=pnp.byRef.get(ref), rule=plan.get(ref);
    let mode=rule?.mode || (p?.inBom===true && b && pos?.smd===true ? 'mount':'hold');
    if (!p) {issue(ref,'NO_PCB','表中有位号，PCB 上找不到器件。');mode='hold';}
    if (p && p.inBom!==false && p.inBom!==true) issue(ref,'UNKNOWN_BOM_FLAG','未能确认工程中的加入 BOM 属性。');
    if (p?.inBom===true && !b) issue(ref,'BOM_MISSING','工程要求加入 BOM，原表却缺少位号。');
    if (p?.inBom===false && b) issue(ref,'BOM_FLAG','工程已排除这颗器件，原 BOM 却包含它。');
    if (p && b && diff(p.sku,b.sku)) issue(ref,'PART_CONFLICT','PCB 与 BOM 的原始供应商编号不同。');
    if (p && b && diff(p.vendor,b.vendor)) issue(ref,'VENDOR_CONFLICT','供应商不同，不能按编号合并。');
    if (p && b && diff(p.mpn,b.mpn)) issue(ref,'MPN_CONFLICT','制造商编号不同。');
    if (diff(pos?.sku,b?.sku)) issue(ref,'CPL_SKU','坐标中的供应商编号与 BOM 不符。');
    if (diff(b?.fp,p?.fp)||diff(p?.fp,pos?.fp)||diff(b?.fp,pos?.fp)) issue(ref,'FOOTPRINT','封装名称不一致。');
    if (p && pos) {
      if (p.side!==pos.side) issue(ref,'SIDE','PCB 与坐标顶底面不符。');
      if (!Number.isFinite(p.rot)||distance(pos.rot,p.rot)>.01) issue(ref,'ROTATION','PCB 与坐标角度不符，请确认底层镜像和导出设置。');
      const key=JSON.stringify([pos.side,pos.x,pos.y]);
      if (mode==='mount') {
        if (positions.has(key)) {
          const other=positions.get(key);
          issue(ref,'OVERLAP','贴装中心与 '+other+' 重合。');issue(other,'OVERLAP','贴装中心与 '+ref+' 重合。');
        }
        positions.set(key,ref);
      }
    }
    const sku=b?.sku || (mode==='hand'?p?.sku:'') || '';
    if (mode==='mount') {
      if (!b||p?.inBom!==true) issue(ref,'NOT_LISTED','要求机贴，但未列入工程 BOM，需核实排除原因。');
      if (!pos) issue(ref,'MISSING_CPL','要求机贴，但坐标缺失。');
      else if (pos.smd!==true) issue(ref,'NOT_SMD','全贴片属性未证实，请明确工艺，不能自动列入机贴。');
      if (noSKU(sku)) issue(ref,'MISSING_SKU','机贴缺少原始供应商料号，不能以 Device、阻值或封装替代。');
      if (!p?.fp || !b?.fp || !pos?.fp) issue(ref,'MISSING_FP','机贴器件的封装信息不完整。');
      if (b?.value && pos?.value && diff(b.value,pos.value)) issue(ref,'VALUE','BOM 与坐标值不同，需复核型号。');
      if (b && /(?:\bDNP\b|\bDNI\b|不贴|不焊|不装|预留|后焊|手焊)/iu.test(b.comment+' '+b.value) && !rule)
        issue(ref,'COMMENT_ONLY','备注可能表示不贴或后焊，请明确工单，不能仅依赖备注。');
      if (sku) {
        const facts=[b?.fp,b?.value,b?.mpn,b?.vendor];
        const prev=skuFacts.get(sku);
        if (prev && facts.some((v,i)=>diff(v,prev.facts[i]))) {
          issue(ref,'SKU_COLLISION','同号 '+prev.ref+' 的封装、值、型号或供应商不同。');
          issue(prev.ref,'SKU_COLLISION','同号 '+ref+' 的封装、值、型号或供应商不同。');
        } else if(!prev) skuFacts.set(sku,{ref,facts});
        else prev.facts=prev.facts.map((x,i)=>x||facts[i]);
      }
    } else if (mode==='hold' && p) {
      const why=!b?'有 PCB 实体但未进 BOM，请确认预留、后焊还是漏料。':
        !pos?'BOM 有料，坐标缺失，请核实后焊或漏坐标。':pos.smd!==true?'非全贴片或工艺不明，请明确后焊或预留。':'请确认本批装配方式。';
      issue(ref,'NEED_INTENT',why);
    } else if (b && ['skip','hand'].includes(mode)) {
      corrections.push({ref,code:'SPLIT_BOM',line:b.line,group:b.refs,reason:'原 BOM 第 '+b.line+' 行含 '+ref+'，本批'+modes[mode]+'，从机贴清单拆出。'});
    }
    rows.push({ref,mode,sku,fp:p?.fp||b?.fp||pos?.fp||'',value:b?.value||p?.value||'',
      vendor:b?.vendor||p?.vendor||'',mpn:b?.mpn||p?.mpn||'',inBom:p?.inBom??null,
      bomLine:b?.line??null,pnpLine:pos?.line??null,smd:pos?.smd??null,qtyOriginal:qtyOf(bom.byRef,ref),
      side:p?.side||pos?.side||'?',x:pos?.x??p?.x??null,y:pos?.y??p?.y??null,rot:pos?.rot??p?.rot??null,
      pin1:p?.pads?.filter(t=>t.n==='1').map(t=>[t.x,t.y])??[],
      count:mode==='skip'?0:mode==='hold'?null:order.qty,proof:rule?.source || (mode==='mount'?'PCB、BOM、坐标一致的默认机贴候选':'无本批明确指令')});
  }
  const demand=split(rows,'mount'), hand=rows.filter(p=>p.mode==='hand'), skips=rows.filter(p=>p.mode==='skip');
  const counts=Object.fromEntries(Object.keys(modes).map(k=>[k,rows.filter(p=>p.mode===k).length]));
  const outcome=issues.length?'HOLD':'DRAFT';
  const id=digest([s.snapshot,order,rows,issues]);
  return {schema:'reelplan.review/1',id,title:s.title,pcbKey:s.pcbKey,snapshot:s.snapshot,sources:s.sources,
    outcome,qty:order.qty,counts,order,issues,corrections,rows,demand,hand,skips,
    originalBomUsable:outcome==='DRAFT'&&!corrections.length,
    releaseAuthorized:false,designWritten:false};
}
export function checkDelivery(r,raw) {
  if (r.outcome!=='DRAFT') throw Error('工单仍有待确认项，请先处理，再核对待发清单');
  const sent=table(raw,'bom'), expected=new Map(r.rows.map(p=>[p.ref,p])), findings=[];
  const add=(ref,code,line,reason)=>findings.push({ref,code,line,reason});
  for (const ref of union(expected.keys(),sent.byRef.keys())) {
    const p=expected.get(ref), b=sent.byRef.get(ref);
    if (!p) add(ref,'EXTRA',b.line,'待发表中多出当前板没有的位号');
    else if (p.mode!=='mount' && b) add(ref,'NOT_FOR_SMT',b.line,'本批'+modes[p.mode]+'，仍在待发机贴 BOM');
    else if (p.mode==='mount' && !b) add(ref,'OMITTED',null,'待发 BOM 漏掉应贴位号');
    else if (b) {
      if (!sent.has('qty')) add(ref,'MISSING_QTY',b.line,'未提供可核对的单板数量列');
      if (!b.sku || b.sku!==p.sku) add(ref,'WRONG_PART',b.line,'应为 '+p.sku+'，实际 '+(b.sku||'缺料号'));
      if (!b.fp || b.fp!==p.fp) add(ref,'WRONG_FP',b.line,'待发封装缺失或与工程不同');
      if (diff(p.vendor,b.vendor) || diff(p.mpn,b.mpn) || diff(p.value,b.value)) add(ref,'ATTR_CHANGED',b.line,'供应商、制造商编号或值发生变化');
    }
  }
  return {scope:'单板机贴 BOM',reviewId:r.id,outcome:findings.length?'HOLD':'MATCH',findings,sourceSha256:hash(raw),releaseAuthorized:false};
}
export function revisedBom(r) {
  if (r.outcome!=='DRAFT') throw Error('请先完成本批核对。待确认状态不能生成机贴清单');
  return csv([['Quantity','Designator','Footprint','Value','Manufacturer Part','Supplier Part','Supplier'],
    ...r.demand.map(p=>[p.perBoard,p.refs.join(','),p.fp,p.value,p.mpn,p.sku,p.vendor])]);
}
export function compare(old,current) {
  if (!old?.pcbKey || old.pcbKey!==current.pcbKey) throw Error('PCB 身份不同，不能按同名位号套用另一块板的清单');
  const a=new Map(old.rows.map(p=>[p.ref,p])), b=new Map(current.rows.map(p=>[p.ref,p]));
  const changes=[];
  for(const ref of union(a.keys(),b.keys())){
    const left=a.get(ref),right=b.get(ref);
    const fields=['mode','sku','vendor','mpn','value','fp','side','x','y','rot','count','pin1']
      .filter(f=>JSON.stringify(left?.[f])!==JSON.stringify(right?.[f]));
    if (fields.length) changes.push({ref,fields,old:left||null,current:right||null,
      stillUsed:left?.sku?current.rows.filter(x=>x.mode==='mount'&&x.sku===left.sku&&x.vendor===left.vendor).map(x=>x.ref):[]});
  }
  return {from:old.id,to:current.id,samePlacementFile:old.sources.pnp===current.sources.pnp,
    changes,needsReview:!!changes.length||old.outcome!=='DRAFT'||current.outcome!=='DRAFT',releaseAuthorized:false};
}
