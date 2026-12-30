// Keep the engineer's words alongside every proposed exception. This is a
// deliberately small grammar. Unknown instructions require a human decision.
export const modes = {mount:'机贴',skip:'不贴',hand:'后焊',hold:'待确认'};
const clue = {
  skip: /(?:不(?:用|要|需|需要)?(?:贴|装|焊)(?:片|装|接)?|留空|空焊|预留|空着|空位|空贴|不放|省略|不打件|\bDN[PI]\b|\bNF\b)/iu,
  hand: /(?:手(?:工)?焊|后焊|补焊|后装|自(?:己|行)?(?:焊|装)|人工(?:焊|装)|回(?:来|头)再焊|焊接时再装|自己(?:再|来)?焊|拿回来焊)/u,
  mount: /(?:机贴|正常贴|照常(?:贴|装)|照贴|必须贴|要贴|保留贴装|工厂贴|贴上|照旧贴|需要贴)/u,
};
const unsure = /(?:[?？]|待定|看情况|不确定|未定|可能|或[者是]?|是否|任选|取消|别把|去掉不贴|不(要|用|需)?[再把将]*(?:后焊|手焊|预留|留空|不贴|不装|不焊)|不(?:是|能)(?:不|把|将)|不要改|先别|别再|不要再|除外|除了|其一|其中|大约|暂定|应该|还没|改为|改成|算了|再说|看库存|改料|换料|替换|换成|改成|缺料|备品|忽略|放行|全部不|以前|原来|之前|上次|上批|下次|下批)/u;
const countRE=/(?:^|[^A-Za-z0-9.+\-零〇一二两三四五六七八九十百千万])([0-9]+|[零〇一二两三四五六七八九十百千]+)\s*(?:块|片|张|套|pcs\b)(?!电阻|芯片)/giu;
const refRE=/(?<![A-Za-z0-9_.])([A-Za-z]{1,12}\d+[A-Za-z]?(?:[._]\d+)?)(?![A-Za-z0-9_.])/g;
function number(s) {
  if (/^\d+$/.test(s)) return Number(s);
  const digits='零一二三四五六七八九';
  s=s.replaceAll('两','二').replaceAll('〇','零');
  if (!/^(?:[一二三四五六七八九]千零?)?(?:[一二三四五六七八九]百零?)?(?:[一二三四五六七八九]?十)?[一二三四五六七八九]?$/.test(s)
    || /[百千][一二三四五六七八九]$/.test(s) || /零$/.test(s)) return NaN;
  let n=0, digit=0;
  for (const c of s) {
    const p=({千:1000,百:100,十:10})[c];
    if (p) {n+=(digit||1)*p;digit=0;} else digit=digits.indexOf(c);
  }
  return n+digit;
}
function issue(code,reason,ref='',source='') {return {code,reason,ref,source};}
export function qtyValid(q) {return Number.isSafeInteger(q) && q>=1 && q<=1000000;}
export function parseOrder(source, refs, candidate) {
  if (typeof source!=='string' || source.length>1800) throw Error('请提供不超过 1800 个字符的原始工单');
  const rules=[], issues=[], seen=new Map(), refSet=new Set(refs);
  const text=source.trim().normalize('NFKC');
  const counts=[...text.matchAll(countRE)].map(m=>number(m[1]));
  const qty=counts.length===1 && qtyValid(counts[0]) ? counts[0] : null;
  if (!qty) issues.push(issue('QTY','请明确本批唯一的单板数量，例如「17 块」。'));
  // Commas before a following reference list may be normal separators. Only
  // accept joined refs using the explicit ideographic list separator or space.
  const parts=text.split(/[,，;；。\n!！]+/).map(s=>s.trim()).filter(Boolean);
  for (const line of parts) {
    const targets=[...line.matchAll(refRE)].map(t=>t[1]);
    const hits=Object.keys(clue).filter(mode=>clue[mode].test(line));
    if (unsure.test(line) || /(?:\d+|[零一二三四五六七八九十])\s*(?:-|~|至|到|或|\/)\s*(?:[A-Za-z]*\d|[一二三四五六七八九十])/.test(line)) {
      issues.push(issue('AMBIGUOUS','有疑问、条件、范围或改料指令。请逐个位号确认本批装配状态。',targets.length===1?targets[0]:'',line));continue;
    }
    if (!targets.length && !hits.length) {
      if (!Array.from(line.matchAll(countRE)).length && !/^(?:请)?(?:帮我)?(?:核对|检查|复核|计算|试算|看看|审核|校验|其余按(?:原)?(?:工程|板图|BOM)|其他按BOM|其余照旧)/i.test(line))
        issues.push(issue('UNSUPPORTED','请核对未识别的工单文字。','',line));
      continue;
    }
    if (!targets.length && hits.length===1 && hits[0]==='mount' && /其余|其他|剩下/.test(line)) continue;
    if (hits.length!==1 || !targets.length) {
      issues.push(issue('UNSCOPED','需要把明确位号与一种动作写在同一句，用逗号分开不同动作。',targets.length===1?targets[0]:'',line)); continue;
    }
    const mode=hits[0];
    for (const ref of targets) {
      if (!refSet.has(ref)) {issues.push(issue('UNKNOWN_REF','工单中的位号不在当前 PCB 或大小写不符。',ref,line));continue;}
      if (seen.has(ref)) {
        if (seen.get(ref)!==mode) issues.push(issue('CONFLICT','同一位号收到相互矛盾的要求。',ref,line));
        continue;
      }
      seen.set(ref,mode);rules.push({ref,mode,source:line});
    }
  }
  if (candidate!==undefined) {
    const mismatch=reason=>issues.push(issue('AGENT_DISAGREES',reason));
    if (!candidate || typeof candidate!=='object'||!Array.isArray(candidate.rules)||candidate.rules.length>1000 ||
        !Object.keys(candidate).every(k=>['qty','rules','uncertain'].includes(k))) mismatch('AI 提议的结构超出许可范围。');
    else {
      if (candidate.qty!==qty) mismatch('AI 提议数量与工单不符。');
      if (candidate.uncertain!==false) mismatch('AI 对工单有疑问，请人工复核。');
      const got=new Set();
      for (const x of candidate.rules) {
        if (!x || typeof x.ref!=='string'||!Object.keys(x).every(k=>['ref','mode','source'].includes(k))||
          got.has(x.ref)||seen.get(x.ref)!==x.mode||typeof x.source!=='string'||!x.source.trim()||
          !rules.some(a=>a.ref===x.ref && a.source===x.source.normalize('NFKC').trim()))
          {mismatch('AI 给出的位号、动作或引文无法在工单中逐项复核。');break;}
        got.add(x.ref);
      }
      if (seen.size!==got.size) mismatch('AI 提议缺少工单中的位号。');
    }
  }
  return {source:text,qty,rules,issues};
}
