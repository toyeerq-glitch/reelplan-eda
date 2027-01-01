import {capture,locate} from './eda.js';
import {inspect,review,checkDelivery,revisedBom,compare} from './review.js';
import {digest} from './hash.js';

export const NS='reelplan';
export const version='1.4.1';
const textParam={name:'source',type:'string',required:true,description:'用户原始工单。写清数量和位号，如 17 块，R2 不贴，J1 后焊'};
const snapshotParam={name:'snapshot',type:'string',required:true,description:'inspect 返回的当前 PCB 快照标识，切板或改版后须重读'};
const candidateParam={name:'candidate',type:'object',description:'可选 AI 提议 {qty,uncertain,rules:[{ref,mode,source}]}。逐项校验原句与动作 mount、hand、skip'};
const reportParams=[snapshotParam,textParam,candidateParam];
const defs={
  inspect:['读取本板装配范围','读取当前 PCB、BOM、坐标，找出未进 BOM 或非全贴片位号。',[],'{}'],
  review:['核对本批工单','按原话逐项核对。返回待追问项、拆行与批量，不改工程。',reportParams,
    "{snapshot:s.snapshot,source:'17 块，R2 不贴，J1 后焊'}"],
  checkBom:['复验待发机贴清单','用本批要求审查待发单板 BOM，指出旧料号、漏项、多贴及封装分歧。',
    [...reportParams,{name:'bom',type:'string',description:'待发 BOM 表正文，UTF-8 解码后的 TSV 或 CSV 文本',required:true}],
    "{snapshot:s.snapshot,source:order,bom:csvText}"],
  locate:['回到 PCB 选中位号','核实工程和数据未改变，选中并缩放到指定位号，回读选中集。',
    [snapshotParam,{name:'ref',type:'string',description:'PCB 精确位号',required:true}],"{snapshot:s.snapshot,ref:'R2'}"],
  report:['取回可复算的本地核对资料','只在用户需要本地报告时调用。返回本板制造表、几何与核对结果，切勿把全表放进模型上下文。',
    reportParams,"{snapshot:s.snapshot,source:order}"],
  open:['在专业版显示核对面板','需已安装换线尺扩展并使用可见 PCB 页。只传入待核对工单，面板重读工程。',reportParams,
    "{snapshot:s.snapshot,source:order}"],
};
export const help=Object.fromEntries(Object.entries(defs).map(([k,[title,description,params,sample]])=>[k,{
  title:'换线尺 '+version+' · '+title,description,params,returns:{type:'Promise<object>',description:'JSON 核对结果。禁止视作生产放行。'},
  example:'await external.'+NS+'.'+k+'('+sample+')'
}]));
function summarize(r) {
  return {schema:r.schema,id:r.id,snapshot:r.snapshot,board:r.title,outcome:r.outcome,qty:r.qty,
    counts:r.counts,issues:r.issues.slice(0,60),issueTotal:r.issues.length,
    corrections:r.corrections.slice(0,60),correctionCount:r.corrections.length,
    plannedExceptions:r.rows.filter(x=>x.mode!=='mount').slice(0,100).map(x=>({
      ref:x.ref,mode:x.mode,bomLine:x.bomLine,pnpLine:x.pnpLine,proof:x.proof})),
    originalBomUsable:r.originalBomUsable,
    demand:r.outcome==='DRAFT'?r.demand.slice(0,80):[],demandGroups:r.outcome==='DRAFT'?r.demand.length:null,
    releaseAuthorized:false,designWritten:false};
}
export function packageReport(record,request) {
  const result=review(record,request);
  const bom=result.outcome==='DRAFT'?revisedBom(result):null;
  const echo=bom!==null?checkDelivery(result,bom):null;
  if (echo && echo.outcome!=='MATCH') throw Error('新清单回读不一致，停止交接');
  const body={format:'reelplan.packet/1',version,record,request,result,bom,echo};
  return {...body,digest:digest(body)};
}
export function validatePacket(packet) {
  if (packet?.format!=='reelplan.packet/1') throw Error('请载入换线尺的核对 JSON');
  const {digest:supplied,...body}=packet;
  if (digest(body)!==supplied || packageReport(packet.record,packet.request).digest!==supplied)
    throw Error('资料摘要或复算结果不符，不能作为上版依据');
  return packet;
}
export function comparePacket(packet,r) {
  return compare(validatePacket(packet).result,r);
}
function normalize(input,method) {
  const p=input??{};
  if (Array.isArray(p) || typeof p!=='object' || Object.keys(p).some(k=>!help[method].params.some(i=>i.name===k)))
    throw Error('参数不在本工具允许范围');
  for(const f of help[method].params) {
    if (p[f.name]===undefined && !f.required) continue;
    if (typeof p[f.name]!==f.type || p[f.name]===null) throw Error('缺少或无法识别参数 '+f.name);
  }
  if (p.bom?.length>2_000_000) throw Error('待发表过大，请在面板选择本地文件');
  if (p.source?.length>1800) throw Error('工单过长，请按单板单批提供');
  return p;
}
export function makeTools(api,nativeOpen) {
  const tools={
    inspect:async()=>inspect(await capture(api,{geometry:false})),
    review:async p=>summarize(review(await capture(api),p)),
    checkBom:async p=>{
      const r=review(await capture(api),p);
      if (r.outcome==='HOLD') return summarize(r);
      return checkDelivery(r,p.bom);
    },
    locate:async p=>locate(api,p),
    report:async p=>packageReport(await capture(api),p),
    open:async p=>{
      if (!nativeOpen) throw Error('会话版请使用 report 生成本地面板，可见客户端请导入扩展');
      const r=review(await capture(api),p);
      return {opened:await nativeOpen(p),outcome:r.outcome,releaseAuthorized:false,designWritten:false};
    }
  };
  return Object.fromEntries(Object.entries(tools).filter(([k])=>k!=='open'||nativeOpen).map(([k,fn])=>[k,async p=>{
    try {return await fn(normalize(p,k));}
    catch (e) {return {outcome:'ERROR',issue:String(e?.message||e).slice(0,400),releaseAuthorized:false,designWritten:false};}
  }]));
}
export async function install(api,nativeOpen) {
  const tools=makeTools(api,nativeOpen), names=Object.keys(tools);
  const missing=[];
  for(const name of names) {
    let old;
    try {old=await api.sys_Help.help('external',NS,name);}catch {}
    if (old?.title) {
      if (old.title!==help[name].title) throw Error('同名接口已存在，停止注册。请检查扩展版本。');
    } else missing.push(name);
  }
  for (const name of missing)
    api.sys_ExternalApi.register(NS,name,tools[name],help[name]);
  const checked=[];
  for(const name of names) {
    const meta=await api.sys_Help.help('external',NS,name);
    if (meta?.title!==help[name].title) throw Error('工具说明回读失败 '+name);
    checked.push(name);
  }
  return {namespace:NS,version,tools:checked,added:missing,designWritten:false};
}
