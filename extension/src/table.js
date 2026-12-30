// A .csv from the Pro API can be UTF-16LE with tabs. Respect bytes, not the suffix.
export function decode(data) {
  const b = new Uint8Array(data);
  if (!b.length || b.length > 16 * 1024 * 1024) throw Error('表格为空或超过 16 MiB');
  const enc = b[0] === 255 && b[1] === 254 ? 'utf-16le' :
    b[0] === 254 && b[1] === 255 ? 'utf-16be' : 'utf-8';
  try {
    const s = new TextDecoder(enc, {fatal:true}).decode(b);
    if (s.includes('\0')) throw Error();
    return s.replace(/^\uFEFF/, '');
  } catch { throw Error('无法识别表格，请使用 UTF-8 或带字节序标记的 UTF-16 CSV / TSV'); }
}

function records(raw) {
  if (typeof raw !== 'string' || !raw.trim() || raw.length > 16*1024*1024 || raw.includes('\0'))
    throw Error('缺少有效 CSV / TSV 表格');
  const s = raw.replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n');
  const sep = s.split('\n', 1)[0].includes('\t') ? '\t' : ',';
  const out = [];
  let row = [], val = '', quoted = false, closed = false, line = 1, first = 1;
  for (let i=0; i<=s.length; i++) {
    const ch = i===s.length ? '\n' : s[i];
    if (quoted) {
      if (ch === '"') {
        if (s[i+1] === '"') { val += '"'; i++; }
        else { quoted = false; closed = true; }
      } else { if (ch === '\n') line++; val += ch; }
    } else if (ch === sep || ch === '\n') {
      row.push(val.trim()); val = ''; closed = false;
      if (ch === '\n') {
        if (row.some(Boolean)) out.push({line:first, row});
        row = []; first = ++line;
      }
    } else if (ch === '"' && !val && !closed) quoted = true;
    else if (closed && ch !== ' ' || !closed && ch === '"')
      throw Error('第 ' + line + ' 行引号格式异常');
    else if (!closed) val += ch;
    if (row.length>500 || out.length>50000 || val.length>256000) throw Error('表格超出单板处理范围');
  }
  if (quoted) throw Error('第 ' + first + ' 行引号未闭合');
  if (!out.length) throw Error('表格没有标题行');
  return out;
}
const headings = {
  ref:['Designator','Designators','RefDes','Reference','位号','元件位号','参考标号'],
  sku:['Supplier Part','Supplier Part Number','Supplier Part #','LCSC Part #','LCSC Part','LCSC','LCSC Part Number','立创编号','立创商城编号','供应商编号','供应商物料编号','嘉立创编号'],
  vendor:['Supplier','供应商'], mpn:['Manufacturer Part','Manufacturer Part Number','MPN','制造商编号','制造商料号'],
  value:['Value','值','参数'], comment:['Comment','备注','注释','名称'],
  fp:['Footprint','Package','封装','封装名称'], qty:['Quantity','Qty','数量','用量'],
  x:['Mid X','Center X','中心坐标X','中心 X','中点X','中心点 X'], y:['Mid Y','Center Y','中心坐标Y','中心 Y','中点Y','中心点 Y'],
  layer:['Layer','Side','层','层面','所在层','面别'], rot:['Rotation','Angle','旋转角度','角度','旋转'],
  smd:['SMD','贴片','是否贴片','全贴片','是否全贴片'],
};
const norm = s => s.toLowerCase().replace(/\s+/g,'').replace(/\(mm\)$/,'');
export const sortRef = (a,b) => a.localeCompare(b, 'en', {numeric:true}) || (a<b ? -1 : a>b ? 1 : 0);
export function designator(x) {
  const s = typeof x==='string' ? x.trim() : '';
  if (!s || s.length>100 || /[\s,;，；、\x00-\x1f?？]/u.test(s)) throw Error('位号无效或尚未编号');
  return s;
}
function parseNum(v, pos, coord=false) {
  const m = String(v).match(/^([+-]?(?:\d+\.?\d*|\.\d+))\s*(mm|mil|°)?$/i);
  if (!m || Math.abs(Number(m[1]))>1e7 || (coord ? m[2]==='°' : m[2] && m[2]!=='°'))
    throw Error(pos + ' 的数值或单位不明');
  return Number(m[1]) * (m[2]?.toLowerCase()==='mil' ? .0254 : 1);
}
export function table(raw, kind='bom') {
  const [{row:header},...recordsList] = records(raw);
  const col={}, required=kind==='bom'?['ref']:['ref','x','y','layer','rot'];
  for (const [field,aliases] of Object.entries(headings)) {
    const list=aliases.map(norm);
    const found = header.map((x,i)=>list.includes(norm(x))?i:-1).filter(i=>i>=0);
    if (!found.length && required.includes(field)) throw Error('缺少列 ' + aliases[0] + '（' + aliases.at(-1)+'）');
    if (found.length>1 && ['ref','fp','qty','x','y','rot','layer','smd','sku','vendor'].includes(field))
      throw Error('多个列可解释为 ' + aliases[0] + '，请明确列名');
    col[field] = found[0] ?? -1;
  }
  const byRef = new Map(), groups=[];
  for (const {row,line} of recordsList) {
    const pos=(kind==='bom'?'BOM':'坐标')+' 第 '+line+' 行';
    if (row.length!==header.length) throw Error(pos+' 的列数与表头不同');
    const val=k=>row[col[k]] ?? '';
    const refs=kind==='bom'?val('ref').split(/\s*[,，;；、]\s*|\s+/).map(designator):[designator(val('ref'))];
    if (kind==='bom' && col.qty!==-1 && (!/^\d+$/.test(val('qty')) || Number(val('qty'))!==refs.length))
      throw Error(pos+' 的单板数量与位号数不符');
    const common={line,refs,fp:val('fp'),sku:val('sku'),vendor:val('vendor'),mpn:val('mpn'),value:val('value')||val('comment'),comment:val('comment')};
    if (kind==='pnp') {
      const layer=val('layer').toLowerCase().replace(/\s/g,'');
      const side = ['t','top','toplayer','顶层','顶面','正面','上层'].includes(layer)?'T':
        ['b','bottom','bottomlayer','底层','底面','反面','下层'].includes(layer)?'B':'';
      if (!side) throw Error(pos+' 无法识别顶层或底层');
      const smd=val('smd').toLowerCase();
      Object.assign(common,{side,smd:['yes','1','true','是','y'].includes(smd)?true:['no','0','false','否','n'].includes(smd)?false:null,
        x:parseNum(val('x'),pos,true), y:parseNum(val('y'),pos,true), rot:parseNum(val('rot'),pos)});
    }
    for (const ref of refs) {
      if (byRef.has(ref)) throw Error(pos+' 与第 '+byRef.get(ref).line+' 行重复使用 '+ref);
      byRef.set(ref,common);
    }
    if (byRef.size>50000) throw Error('位号数超出处理范围');
    groups.push(common);
  }
  return {byRef,groups,has:k=>col[k]>=0};
}

// RFC 4180 export. Do not allow user-supplied spreadsheet formulae to run.
export function csv(data) {
  const quote=v=>{
    let s=String(v??'');
    if (typeof v==='string' && /^[\s\uFEFF]*[=+\-@]/.test(s)) s="'"+s;
    return '"'+s.replaceAll('"','""')+'"';
  };
  return '\uFEFF'+data.map(r=>r.map(quote).join(',')).join('\r\n')+'\r\n';
}
