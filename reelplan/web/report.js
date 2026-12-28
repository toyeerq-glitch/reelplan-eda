'use strict';
(() => {
const $ = id => document.getElementById(id);
const data = JSON.parse($('payload').textContent);
const {audit, problem, checks, comparison, replay, oracle} = data;
const machine = problem?.machine;
const jobs = problem?.jobs || audit?.jobs || [];
const plans = comparison?.plans || {};
const selected = comparison?.selected;
const names = {input:'原始顺序', greedy:'单起点贪心', multistart:'多起点贪心', joint:'联合排程'};
const labels = {
  optimal:'已证最优', feasible:'可行 · 未证最优', infeasible:'不可行', unknown:'未决',
  passed:'标识通过', blocked:'已拦截', pending:'待补扫', include:'应贴', exclude:'排除', review:'待核'
};
const tones = {optimal:'good', feasible:'warn', infeasible:'bad', unknown:'warn', passed:'good',
  blocked:'bad', pending:'warn', include:'good', exclude:'neutral', review:'bad'};
const side = s => ({Top:'顶面',Bottom:'底面'}[s] || s || '');
const jobName = j => [j.board, j.revision, j.variant, side(j.side)].filter(Boolean).join(' / ');
const state = {page:problem ? 'plan' : 'source', method:selected, index:0, before:false,
  round:0, filter:'all', query:'', job:'', ref:''};
const num = x => String(x).padStart(2, '0');
const xy = p => [p.x_mm, p.y_mm].every(Number.isFinite) ? p.x_mm + ', ' + p.y_mm : '—';
const identity = () => jobs.map(j => j.board || j.id).join(' · ');
const MAX_CARDS = 250;

function h(tag, cls, ...content) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  for (const item of content.flat(2)) {
    if (item !== null && item !== undefined && item !== false) n.append(item);
  }
  return n;
}
const div = (c,...v) => h('div',c,...v);
const txt = (c,...v) => h('span',c,...v);
const strong = (...v) => h('strong','',...v);
const hint = (...v) => h('p','hint',...v);
const mono = v => txt('mono', v);
const badge = (tone,v) => txt('badge ' + tone,v);
const tag = k => badge(tones[k],labels[k]);
const panel = (...v) => h('section','panel',...v);
const heading = (v,...meta) => div('heading', h('h2','',v), div('right',...meta));
const title = (v,sub,...meta) => div('page-title',div('',h('h1','',v), sub && hint(sub)),div('right',...meta));
function btn(cls, label, action, props={}) {
  const b = h('button',cls, label);
  b.type = 'button';
  b.addEventListener('click', action);
  for (const [k,v] of Object.entries(props)) b.setAttribute(k, String(v));
  return b;
}
function choice(cls, yes, label, fn, props={}) {
  return btn(cls + (yes ? ' active' : ''),label,fn,{'aria-pressed':yes,...props});
}
function table(head, rows, cls='') {
  return div('scroll', h('table',cls,
    h('thead','',h('tr','',head.map(v=>h('th','',v)))),
    h('tbody','',rows.map(row=>h('tr','',row.map((v,i)=>{
      const cell=h('td','',v);
      cell.dataset.label=head[i];
      return cell;
    }))))));
}
function svgNode(tag, attrs, content) {
  const n = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k,v] of Object.entries(attrs)) n.setAttribute(k,String(v));
  if (content !== undefined) n.textContent=content;
  return n;
}
function spool(){
  const s = svgNode('svg',{viewBox:'0 0 96 96','aria-hidden':true, class:'spool'});
  const disk = (r,fill) => svgNode('circle',{cx:48,cy:48,r,fill});
  s.append(disk(45,'#061b23'),disk(42,'currentColor'),disk(36,'#173944'),disk(32,'currentColor'));
  for (let i=0;i<6;i++) {
    s.append(svgNode('path',{d:'M43 21 Q48 17 53 21 L52 31 Q48 34 44 31 Z',
      fill:'#163844', transform:'rotate('+(i*60)+' 48 48)'}));
  }
  s.append(disk(13,'#12313c'),disk(10,'currentColor'),disk(5,'#12313c'));
  return s;
}
function scanState() {
  if (!checks) return badge('neutral','未附扫码');
  if (checks.all_jobs_ok) return badge('good','各工单末轮通过');
  if (!checks.checked_jobs_ok) return badge('bad','扫码需处理');
  return badge('warn', checks.unscanned.length + ' 单未扫码');
}
function refreshHeader(){
  const summary = (jobs.length || 0)+' 张工单'+(machine ? '  /  '+machine.slots+' 槽' : '');
  $('project').replaceChildren(txt('summary',summary),txt('subtitle',identity()));
  $('flags').replaceChildren(replay ? badge('good','✓ 动作已回放') :
    badge('warn','无可执行动作单'), replay ? scanState() : '');
  const menus = [['plan','换线计划'],['check','上料复核'],['source','物料来源'],['proof','独立验算']];
  $('tabs').replaceChildren(...menus.map(([id,label],i)=>{
    const b=btn('nav-link', [txt('no',num(i+1)),label],()=>go(id),{'data-focus':'tab-'+id});
    if (state.page===id) b.setAttribute('aria-current','page');
    return b;
  }));
}
function go(page) {
  state.page=page;
  render();
  window.scrollTo(0,0);
}
function drill(job,ref) {
  state.job=job;
  state.ref=ref;
  state.filter='all';
  state.query='';
  go('source');
}
function seek(i){
  state.index=Math.max(0,Math.min(plans[state.method].steps.length-1,i));
  state.before=false;
  render();
}
function shelf(entries,newLoads=[],initial=false) {
  const ordered=[...entries].sort((a,b)=>a.slot-b.slot);
  const locks=new Set((machine.initial || []).filter(x=>x.locked).map(x=>x.slot));
  const adds=new Set(newLoads.map(x=>x.slot));
  const breaks=new Set(machine.breaks || []);
  const grid=div('rack');
  const compact=machine.slots>12;
  grid.style.setProperty('--bays', Math.min(12,machine.slots));
  if(machine.slots<=4) grid.classList.add('short');
  if(!compact) grid.style.gridTemplateColumns='repeat('+machine.slots+', minmax(112px,1fr))';
  else grid.classList.add('compact');
  let cursor=1;
  function empty(end) {
    if(cursor>end) return;
    const first=cursor;
    const card=div('bay empty',txt('slotnum',num(first)+(end>first?' – '+num(end):'')),
      div('vacancy','＋'),strong('空槽'));
    if(breaks.has(end)) card.classList.add('break');
    grid.append(card);
    cursor=end+1;
  }
  function gap(end) {
    if(compact){empty(end);return;}
    while(cursor<=end) empty(cursor);
  }
  for(const {slot,part} of ordered){
    const f=machine.feeders[part];
    const end=slot+f.width-1;
    gap(slot-1);
    const mode=locks.has(slot)?'locked':adds.has(slot)?'loaded':'kept';
    const badgeText=mode==='locked'?'锁定':mode==='loaded'?'装入':initial?'预装':'保留';
    const cell=div('bay '+mode,div('bay-head',txt('slotnum',num(slot)+(end>slot?' – '+num(end):'')),
      txt('mode',badgeText)),spool(),strong(part),txt('reel-code',f.code));
    if(!compact) cell.style.gridColumn='span '+f.width;
    if(breaks.has(end)) cell.classList.add('break');
    grid.append(cell);
    cursor=end+1;
  }
  gap(machine.slots);
  return div('deck',div('rack-window',grid),
    div('rack-base',txt('','起始槽号从 01 起'),txt('',compact?'宽盘与空段以范围表示':
      breaks.size?'虚线标识分区边界':'同一料盘只核对起始槽')));
}
function moves(step) {
  const list = [['unload','卸下','out'],['keep','保留','stay'],['load','装入','in']];
  return div('moves',list.map(([key,label,cls])=>div('move '+cls,
    txt('pill',label+' '+step[key].length),
    div('tokens',step[key].length?step[key].map(x=>txt('token',mono(num(x.slot)),x.part)):'—'))));
}
function compare() {
  const chosen=plans[selected];
  const origin=plans.input.totals?.loads;
  const current=chosen.totals.loads;
  const saved=origin-current;
  const scale=Math.max(1,...Object.values(plans).map(p=>p.totals?.loads || 0));
  const chart=Object.entries(plans).map(([key,p])=>{
    const cost=p.totals?.loads;
    const fill=div('fill');
    fill.style.width=100*(cost || 0)/scale+'%';
    const label=div('chart-label',txt('',names[key]),key===selected&&badge('good','采用'),
      strong(cost===undefined?labels[p.status]:cost+' 次'));
    const row=choice('method',key===state.method,[label, div('track',fill),
      txt('path',p.steps.map(s=>s.job).join(' → ') || p.reason)],()=>{
        state.method=key;state.index=0;state.before=false;render();
        if(window.innerWidth<=900) $('view').scrollIntoView();
      },{'data-focus':'chart-'+key});
    row.disabled=!p.totals;
    return row;
  });
  return panel(heading('装入次数对比',tag(chosen.status)),
    div('metric',div('',txt('giant',current),txt('unit','次装入')),
      Number.isFinite(saved) && div('saving',strong(saved?'比原序少 '+saved+' 次':'与原序持平'),
        saved>0 && txt('rate','↓ '+(saved*100/origin).toFixed(1)+'%'))),
    div('methods',chart),hint('点选策略可查看对应槽位。预装和原位保留计零次，移槽计一次。'),
    div('footnote',strong('采用 '+names[selected]),h('p','',chosen.reason)));
}
function planView(){
  if(!problem) return unavailable('位号核对未通过','没有生成换线计划。','source','查看待核项');
  const p=plans[state.method];
  if(!replay) {
    return [title('暂不生成动作单',identity(),tag(p.status)),
      div('columns',panel(heading('机台初态',machine.slots+' 槽'),shelf(machine.initial||[],[],true),
        div('alert '+tones[p.status],strong(p.reason)),
        btn('link','查看独立验算 →',()=>go('proof'))),
        panel(heading('工单占宽'),jobs.map(j=>div('feed-list',strong('工单 '+j.id),
          Object.keys(j.needs).map(k=>div('row',mono(k),txt('',machine.feeders[k].width+' 槽')))))))];
  }
  const index=state.index;
  const s=p.steps[index];
  const job=jobs.find(j=>j.id===s.job);
  const before=index===0?(machine.initial||[]):p.steps[index-1].after;
  const stepButtons=p.steps.map((step,i)=>choice('step',i===index,[
    txt('number',num(i+1)),strong(step.job),txt('extra','装入 '+step.load.length)
  ],()=>seek(i),{'data-focus':'step-'+i}));
  const prev=btn('arrow','‹',()=>seek(index-1),{'aria-label':'上一步','data-focus':'prev'});
  const next=btn('arrow','›',()=>seek(index+1),{'aria-label':'下一步','data-focus':'next'});
  prev.disabled=index===0; next.disabled=index===p.steps.length-1;
  const unit=div('unit-head',div('',h('h3','','工单 '+s.job),
    txt('minor', [jobName(job),job.quantity?job.quantity+' 板':''].filter(Boolean).join(' · ')||'简化需求')),
    div('toggle',[true,false].map(b=>choice('switch',b===state.before,b?'换线前':'换线后',
      ()=>{state.before=b;render();},{'data-focus':'toggle-'+b}))));
  const parts=Object.entries(job.needs).map(([part,quantity])=>{
    const spec=machine.feeders[part];
    const x=s.after.find(v=>v.part===part);
    const pts=job.placements?.filter(v=>v.part===part) || [];
    const loaded=s.load.some(v=>v.part===part);
    return [mono(num(x.slot)),mono(part),mono(spec.code),spec.width,quantity,
      pts.length?pts.map(point=>audit ? btn('ref',point.ref,()=>drill(job.id,point.ref)):mono(point.ref+' ')):'—',
      badge(loaded?'good':'neutral',loaded?'装入':'保留')];
  });
  const found=checks?.history.findIndex(r=>r.job===job.id);
  return [div('columns',panel(heading('换线顺序', txt('minor',names[state.method]+' · '+(index+1)+' / '+p.steps.length),prev,next),
    div('steps',stepButtons),unit,shelf(state.before?before:s.after,state.before?[]:s.load,state.before && !index),
    moves(s),state.method!==selected&&div('alert warn','正在预览对比方案。动作 CSV 和扫码记录仍对应 '+names[selected]+'。')),
    compare()),
    panel(heading('工单 '+job.id+' 的用料',state.method===selected && found>=0 &&
      btn('link','查看扫码历史 →',()=>{state.round=found;go('check');})),
      table(['起始槽','料号','盘码','占槽','需求件数','位号','动作'],parts,'uses'))];
}
function unavailable(v,sub,to,action) {
  return panel(title(v,sub),to && btn('link',action+' →',()=>go(to)));
}
function diagram(check) {
  const pts=jobs.find(j=>j.id===check.job)?.placements || [];
  if(!pts.length) return hint('简化需求未提供逐位号坐标。');
  const bad=new Set(check.rows.filter(r=>r.issues.length).flatMap(r=>r.placements.map(p=>p.ref)));
  if(pts.length>1500) return hint('点位过多，改用下方位号列表查看相关坐标。');
  const width=440, height=266, pad=45;
  const xs=pts.map(p=>p.x_mm), ys=pts.map(p=>p.y_mm);
  const minX=Math.min(...xs), minY=Math.min(...ys);
  const spanX=Math.max(...xs)-minX, spanY=Math.max(...ys)-minY;
  const scale=Math.min((width-2*pad)/(spanX||1),(height-2*pad)/(spanY||1));
  if(!Number.isFinite(spanX+spanY+scale)) return hint('坐标超出图示范围，请用位号表查看。');
  const fig=svgNode('svg',{viewBox:'0 0 '+width+' '+height,
    'aria-label':'装配点位图，异常位号 '+([...bad].join('、') || '无'),role:'img'});
  fig.append(svgNode('path',{d:'M22 217V244H49M18 222L22 217L26 222M44 240L49 244L44 248',
    fill:'none',stroke:'#80a2a9','stroke-width':1.5}));
  for(const [x,y,t] of [[14,211,'Y'],[55,249,'X']])
    fig.append(svgNode('text',{x,y,fill:'#9cb9bf','font-size':12},t));
  for(const p of [...pts].sort((a,b)=>Number(bad.has(a.ref))-Number(bad.has(b.ref)))){
    const x=(width-spanX*scale)/2+(p.x_mm-minX)*scale;
    const y=(height+spanY*scale)/2-(p.y_mm-minY)*scale;
    const hit=bad.has(p.ref);
    const color=hit?(check.status==='pending'?'#ffca71':'#ff8d76'):'#61e3bc';
    const g=svgNode('g',{transform:'translate('+x+' '+y+')'});
    g.append(svgNode('title',{},p.ref+' · '+p.part+' · '+xy(p)+' mm'));
    if(hit)g.append(svgNode('circle',{r:16,fill:color,'fill-opacity':.16,stroke:color,'stroke-width':1.6}));
    g.append(svgNode('circle',{r:pts.length>80?3:7,fill:color,stroke:'#0f2e35','stroke-width':2}));
    if(pts.length<=24 || hit)
      g.append(svgNode('text',{x:0,y:hit?-21:-14,'text-anchor':'middle',fill:hit?color:'#e7f4f5',
        'paint-order':'stroke',stroke:'#12323a','stroke-width':4,'font-size':14,'font-weight':700},p.ref));
    fig.append(g);
  }
  return div('map',fig,div('map-key',txt('','● 装配点'),bad.size>0 && txt('hit','◎ 异常关联'),
    txt('','mm · 原始坐标')));
}
function checkView() {
  if(!checks) return unavailable('没有扫码记录',
    replay?'可用 record 追加一轮盘码，再运行 run 并指定 --scans。当前计划只验证动作可执行性。':
    '没有可执行计划，无法复查上料。',problem?'plan':'source','返回输入与计划');
  const c=checks.history[state.round];
  const log=checks.history.map((r,i)=>choice('round',i===state.round,[
    mono(r.id),txt('','工单 '+r.job),tag(r.status)
  ],()=>{state.round=i;render();},{'data-focus':'round-'+i}));
  const flags=c.rows.filter(r=>r.issues.length);
  const incidents=flags.flatMap(r=>r.placements);
  const rows=c.rows.map(r=>[
    mono(num(r.slot)),div('',mono(r.expected_code||'空槽'),div('minor',r.part||'')),
    r.observed.length?r.observed.map(o=>div('',mono(o.code),div('minor',o.part||'未登记'))):'—',
    badge(r.issues.length?(r.issues.every(k=>k==='missing')?'warn':'bad'):'good',r.message),
    r.placements.length?r.placements.map(p=>audit?
      btn('ref',p.ref,()=>drill(c.job,p.ref)):mono(p.ref+' ')):'—'
  ]);
  const complete=Object.entries(checks.latest).map(([id,v])=>btn('chip',
    [strong(id),txt('dot '+tones[v.status],'●'),v.id],()=>{
      state.round=checks.history.findIndex(r=>r.id===v.id);render();
    }));
  const subtitle = (checks.binding==='paired'?'双摘要已匹配':'演示记录未绑定需求与计划')+
    ' · 每次完整复查 · 历史轮次保留';
  const latest = Object.values(checks.latest).some(v=>v.id===c.id);
  const roundState=latest ? '当前为本单末轮' : '历史轮次 · 本单最新 '+checks.latest[c.job].id;
  return [title('上料复核',subtitle,badge('neutral',roundState)),div('rounds',log),
    div('columns checks',panel(heading('槽位核对',mono(c.id),tag(c.status)),
      div('byline',strong('工单 '+c.job),txt('minor',jobName(c))),
      div('alert '+tones[c.status],strong(flags.length?
        flags.map(r=>'槽 '+num(r.slot)+' '+r.message+'  ·  应扫 '+(r.expected_code||'空槽')+
          '，实扫 '+(r.observed.map(o=>o.code).join('、')||'无')).join(' / '):'本轮各槽盘码与计划一致'),
        c.previous && txt('','上次 '+c.previous)),
      table(['槽号','计划盘码','实扫盘码','判定','涉及位号'],rows,'reads'),
      c.trace_available && flags.length>0 && hint('异常相关 '+incidents.length+' 个装配点。可点位号回查原始行。'),
      !c.trace_available && hint('此简化工单未提供位号，无法定位 PCB。')),
      panel(heading('装配坐标',txt('minor',side(c.side))),diagram(c),
        incidents.length>0 && table(['位号','X / Y  (mm)','要求料号'],
          incidents.map(p=>[strong(p.ref),mono(xy(p)),mono(p.part)]),'tiny'),
        hint('按贴片坐标等比投点，未绘制板框或底面镜像。'))),
    panel(heading('各工单最近一轮',txt('minor','选择工单可跳转')),
      div('recent',complete,checks.unscanned.map(id=>badge('warn',id+' 未扫码'))),
      hint('复查仅核对标识。盘内实物、料量、极性和设备状态需另行确认。'))];
}
function sourceView(){
  if(!audit) {
    if(!problem) return unavailable('无来源信息','本次没有有效的输入。');
    const entries=Object.entries(machine.feeders).map(([part,f])=>[
      mono(part),mono(f.code),f.width,f.starts?f.starts.join('、'):'任意合法起点',
      (machine.initial||[]).find(r=>r.part===part)?.slot||'—',
      jobs.filter(j=>Object.hasOwn(j.needs,part)).map(j=>j.id+' × '+j.needs[part]).join('，') || '无本批需求']);
    return panel(title('简化机台需求','直接输入物料需求，未经过 BOM 或坐标关联。'),
      table(['料号','盘码','占槽','允许起点','预装槽','工单 × 件数'],entries),
      hint('供料区边界在以下槽位后方 · '+(machine.breaks?.join('、')||'无')));
  }
  const all=audit.jobs.flatMap(j=>j.records.map(r=>({j,r})));
  const controls=div('filters');
  const list=div('result');
  let page=0;
  function draw(){
    let items=all.filter(({j,r})=> (!state.job || j.id===state.job)
      &&(!state.ref || r.ref===state.ref) && (state.filter==='all'||r.disposition===state.filter)
      && [j.id,j.board,j.revision,j.variant,r.part,r.ref,r.value,r.reason,r.footprint,r.supplier,r.mpn]
        .join(' ').toLowerCase().includes(state.query.toLowerCase()));
    const start=page*MAX_CARDS;
    const subset=items.slice(start,start+MAX_CARDS);
    const records=subset.map(({j,r})=>{
      const src=j.sources;
      const line=(kind,lines)=>lines?.length?div('lines',txt('minor',src[kind].file),mono('L'+lines.join(', '))):'—';
      const detail=h('details','trace',h('summary','',r.reason),
        hint('制造商型号 '+(r.mpn||'—')+' · 供应商 '+(r.supplier||'—')+' · 旋转 '+(r.rotation??'—')+'°'));
      return [div('',strong(j.id+' / '+r.ref),div('minor',jobName(j))),tag(r.disposition),
        div('',mono(r.part||'—'),div('minor',[r.footprint,r.value].filter(Boolean).join(' · '))),
        div('',mono(xy(r)),div('minor',side(r.side))),line('bom',r.bom_lines),
        line('pnp',r.pnp_lines),detail];
    });
    const pager=div('pager',txt('minor',items.length?
      (start+1)+'–'+(start+records.length)+' / '+items.length+' 条':'没有匹配的位号'),
      page>0 && btn('link','上一页',()=>{page--;draw();}),
      start+MAX_CARDS<items.length && btn('link','下一页',()=>{page++;draw();}));
    list.replaceChildren(pager,table(['工单 / 位号','判定','料号 / 规格','X / Y (mm)','BOM 行','坐标表行','原因与详情'],records,'sources'));
  }
  const input=h('input','search');
  input.type='search';input.value=state.query;input.placeholder='搜索位号、板号或料号';
  input.setAttribute('aria-label','搜索来源');
  input.addEventListener('input',()=>{state.query=input.value;page=0;draw();});
  const options=[['all','全部',all.length],['include','应贴',audit.counts.include],
    ['exclude','排除',audit.counts.exclude],['review','待核',audit.counts.review]];
  for(const [v,t,n] of options)controls.append(choice('filter',v===state.filter,t+' '+n,()=>{
    state.filter=v;state.job='';state.ref='';render();
  },{'data-focus':'filter-'+v}));
  controls.append(input);
  if(state.job) controls.append(btn('chip',[state.job+' / '+state.ref,' ×'],()=>{
    state.job='';state.ref='';render();
  }));
  draw();
  const hashes=audit.jobs.flatMap(j=>['bom','pnp'].map(k=>[j.id, j.sources[k].file,
    j.sources[k].encoding,j.sources[k].rows,mono(j.sources[k].sha256)]));
  return [title('物料来源','来自输入表的原始行号 · 保留原始料号 · 坐标单位 mm',
    audit.ok?badge('good','位号核对通过'):badge('bad','停止排程')),
    audit.errors.length>0 && div('alert bad',div('',strong('需要确认的输入'),
      audit.errors.slice(0,100).map(s=>h('p','',s)),audit.errors.length>100 && hint('更多见 audit.json'))),
    panel(controls,list),h('details','panel',h('summary','','原始文件与 SHA-256'),
      table(['工单','文件','编码','数据行','SHA-256'],hashes,'hashes'))];
}
function proofView(){
  if(!problem) return unavailable('没有可验算的动作单','请先核对输入表。','source','查看来源');
  const p=plans[selected];
  const all=Object.entries(plans).map(([k,v])=>{
    const t=comparison.replayed[k]?.totals;
    return [[names[k], k===selected && replay && badge('good','采用')],tag(v.status),
      v.steps.map(s=>s.job).join(' → ')||'—',t?.first_loads??'—',t?.changeover_loads??'—',
      t?.loads??'—',t?.unloads??'—',t?badge('good','回放通过'):'无完整动作单'];
  });
  const o=oracle?.stats;
  const facts=oracle?[['排列数',o.orders],['合法布局',o.layouts],['布局转换',o.transitions],
    ['真值装入数',oracle.loads??'—']]:[];
  const entry=Object.entries(data.digests).map(([k,v])=>[mono(k+'.json'),mono(v)]);
  return [title('独立验算','回放检查动作和计数。小例穷举独立判断最优性。',badge('neutral','运行退出码 '+data.exit)),
    div('proof-grid',
      panel(heading('排程依据',tag(p.status)),h('p','reason',p.reason),
        div('stats',[['装入下界',p.lower_bound],['装入次数',p.totals?.loads??'—'],
          ['搜索节点',p.stats.nodes],['节点上限',p.stats.budget]].map(([n,v])=>div('',txt('minor',n),strong(v))))),
      panel(heading('微型穷举',oracle?tag(oracle.status):badge('neutral','未启用')),
        h('p','reason',oracle?.reason||'小规模案例可加 --oracle 重跑，对照工单和合法布局的枚举结果。'),
        div('stats',facts.map(([n,v])=>div('',txt('minor',n),strong(v)))))),
    panel(heading('从机台初态重放',replay && badge('good','采用方案核对通过')),
      table(['策略','求解状态','顺序','首批装入','批间装入','装入合计','卸下','独立检查'],all),
      hint('原位保留不计，移槽按装入一次计，卸下另记。这里没有把装入次数折算为工时或费用。'),
      replay && h('pre','cmd','python reelplan/replay.py problem.json plan.json'),
      replay && hint('从仓库根目录执行时，将两个 JSON 换成输出目录内对应文件的路径。')),
    panel(heading('证据索引'),hint('下表为 JSON 结构规范化后的摘要。逐文件字节摘要请核对 run.json。摘要用于比对，不能证明来源身份。'),
      checks && hint((checks.binding==='paired'?'扫码输入已双绑定':'扫码为未绑定的演示输入')+
        (data.requireAll?' · 要求全部工单通过':' · 仅要求已扫工单通过')+
        (data.requireBound?' · 强制双绑定':'')),
      table(['记录','SHA-256'],entry,'hashes'))];
}
function render(){
  const focus=document.activeElement?.dataset?.focus;
  refreshHeader();
  const view=$('view');
  const contents=({plan:planView,check:checkView,source:sourceView,proof:proofView})[state.page]();
  view.replaceChildren(...[contents].flat().filter(Boolean));
  if(focus) Array.from(document.querySelectorAll('[data-focus]')).find(x=>x.dataset.focus===focus)
    ?.focus({preventScroll:true});
  for(const el of view.querySelectorAll('.steps .active,.rounds .active')) {
    const parent=el.parentElement;
    parent.scrollLeft=el.offsetLeft-parent.offsetLeft-(parent.clientWidth-el.offsetWidth)/2;
  }
}
$('print').addEventListener('click',()=>window.print());
document.addEventListener('keydown',e=>{
  if(e.altKey||e.ctrlKey||e.metaKey||e.shiftKey||state.page!=='plan'||!replay||
    !['ArrowLeft','ArrowRight'].includes(e.key)) return;
  e.preventDefault();
  seek(state.index+(e.key==='ArrowLeft'?-1:1));
});
render();
})();
