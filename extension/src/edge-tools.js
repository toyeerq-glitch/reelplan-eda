import { plan, pins, release } from './intent.js';
import { capture, locate } from './eda.js';
import { digest } from './hash.js';
import { readStack } from './stack.js';
import { taskFor } from './tasks.js';
import { readLegends } from './self-check.js';
import { install as assembly } from './tools.js';

const ns = 'edgedesk';
const string = (name, description) => ({ name, type: 'string', description, required: true });
const idea = string('idea', '用户的原始描述，禁止添加推断的电压或引脚');
const candidate = {
  name: 'candidate',
  type: 'object',
  required: false,
  description: '可选。仅提取原文中的 name、tag、a、b 文本，可另带 icon 取 orbit、chip、sprout',
};
const order = string(
  'order',
  '由人确认的实物排针，正面朝人且排针在上。GV 指 GND VCC SCL SDA，VG 指 VCC GND SCL SDA'
);
const defs = {
  plan: [
    '整理新手板需求',
    [idea, candidate],
    '输出待核对资料或四针名牌定制建议。任何建议均不代表电气确认。',
    "{idea:'做个叫小电工的名牌，丝印 LAB-07'}",
  ],
  check: [
    '核对当前桌面屏 PCB',
    [order],
    '读取实际活动 PCB，检查 58 个引脚、板框、放置、飞线及 PCB DRC。原理图复核需用生成包的 verify.py。',
    "{order:'GV'}",
  ],
  exercise: [
    '分层实训 · 读取并复核当前作业',
    [string('layers','实训题的铜层数量，字符串 2、4 或 6')],
    '只读 ED-01A 的 EDU-02/04/06 专用教学副本。检查目标网络、物理层、覆铜、焊盘、飞线和 PCB DRC。禁止将其用于真实模组的脚序确认。',
    "{layers:'4'}"
  ],
  checkScreen: [
    '新手自检 · 屏幕标记与当前 PCB',
    [string('markings', '请本人按实物或原厂引脚表抄下四个标记，空格分隔，禁止模型猜测')],
    '读取当前 PCB 并返回 J1 四脚差异、焊盘、飞线、DRC 和复查建议。只读，不能代替实物核验。',
    "{markings:'GND VCC SCL SDA'}",
  ],
  locate: [
    '定位需要复核的元件',
    [order, string('snapshot', 'check 给出的图形与连接标记'), string('ref', '精确位号，例如 J1')],
    '重读并比对，选中对应器件。不会写入。',
    "{order:'GV',snapshot:result.snapshot,ref:'J1'}",
  ],
  open: [
    '在专业版打开定制面板',
    [idea, candidate],
    '需要已安装扩展的可见窗口。只预填文字，交由本人复核脚序和布局。',
    "{idea:'做一块桌面名牌'}",
  ],
};
const help = Object.fromEntries(
  Object.entries(defs).map(([key, [t, params, description, example]]) => [
    key,
    {
      title: 'EdgeDesk ' + release + ' · ' + t,
      params,
      description,
      returns: { type: 'Promise<object>', description: '仅供人工复核，不表示可投产。' },
      example: 'await external.edgedesk.' + key + '(' + example + ')',
    },
  ])
);
function normalize(p, k) {
  if (
    !p ||
    typeof p !== 'object' ||
    Array.isArray(p) ||
    Object.keys(p).some((key) => !help[k].params.some((f) => f.name === key))
  )
    throw Error('只接收工具定义中的参数');
  for (const f of help[k].params) {
    if (!(f.name in p) && !f.required) continue;
    if (
      typeof p[f.name] !== f.type ||
      p[f.name] == null ||
      (f.type === 'string' && !p[f.name].trim())
    )
      throw Error('参数不正确 ' + f.name);
  }
  if (p.order !== undefined && !['GV', 'VG'].includes(p.order))
    throw Error('请确认屏幕正面从左到右四针实物标识，不能猜测');
  return p;
}
function expected(order) {
  const u = Array(40).fill('');
  for (const i of [3, 8, 13, 18, 23, 28, 38]) u[i - 1] = 'GND';
  u[35] = '3V3';
  u[20] = 'KEY_B';
  u[21] = 'KEY_A';
  u[25] = 'SDA';
  u[26] = 'SCL';
  return {
    U1: [u, 580, 1190, 0, 'ED_PICO_H_SOCKET_2x20', 'PICO H'],
    J1: [pins[order], 2040, 1810, 0, 'ED_OLED_' + order + '_4P', 'SSD1306 / ' + order],
    R1: [['3V3', 'SCL'], 1460, 2010, 0, 'ED_R_AXIAL_762', '4.7k'],
    R2: [['SDA', '3V3'], 2440, 2010, 0, 'ED_R_AXIAL_762', '4.7k'],
    C1: [['3V3', 'GND'], 1320, 1690, 270, 'ED_C_DTH_254', '100nF'],
    SW1: [['KEY_A', 'KEY_A', 'GND', 'GND'], 1600, 430, 0, 'ED_B3F_1000', 'B3F-1000'],
    SW2: [['KEY_B', 'KEY_B', 'GND', 'GND'], 2540, 430, 0, 'ED_B3F_1000', 'B3F-1000'],
  };
}
function padMatches(ref, n, net, p) {
  const mm = (v, t) => Number.isFinite(v) && Math.abs(v - t * 0.0254) < 0.00005;
  let x, y;
  if (ref === 'U1') {
    x = n <= 20 ? 230 : 930;
    y = n <= 20 ? 2240 - 100 * n : 240 + 100 * (n - 21);
  } else if (ref === 'J1') {
    x = 1790 + n * 100;
    y = 1810;
  } else if (ref === 'C1') {
    x = 1320;
    y = 1840 - 100 * n;
  } else if (ref[0] === 'R') {
    x = (ref === 'R1' ? 1310 : 2290) + 300 * (n - 1);
    y = 2010;
  } else {
    x = (ref === 'SW1' ? 1600 : 2540) + (n % 2 ? -128 : 128);
    y = n <= 2 ? 519 : 341;
  }
  const size = /^[CR]/.test(ref) ? 64 : 68,
    hole = size === 64 ? 36 : ref[0] === 'S' ? 40 : 42;
  const shape = n === 1 && ['U1', 'J1'].includes(ref) ? 'RECT' : 'ELLIPSE';
  return (
    !!p &&
    p.net === net &&
    mm(p.x, x) &&
    mm(p.y, y) &&
    mm(p.w, size) &&
    mm(p.h, size) &&
    mm(p.hole, hole) &&
    p.shape === shape &&
    p.drill === 'ROUND' &&
    p.layer === 12 &&
    p.rot === (ref === 'C1' ? 270 : 0)
  );
}
function geometry(parts) {
  return parts.map((p) => [p.ref, p.pads?.slice().sort((a, b) => Number(a.n) - Number(b.n))]);
}
export function compareBoard({ record, net, ratlines, groups, ground, stack }, order) {
  if (!['GV', 'VG'].includes(order)) throw Error('请先确认屏幕脚序');
  const issues = [],
    req = expected(order);
  const warn = (ref, reason) => issues.push({ ref, reason });
  const eps = (x, y) => Number.isFinite(x) && Math.abs(x - y) < 0.002;
  const list = record.parts;
  const shape = record.outlines[0];
  if (
    record.outlines.length !== 1 ||
    shape?.length !== 5 ||
    ![
      [0, 0],
      [76.2, 0],
      [76.2, 55.88],
      [0, 55.88],
    ].every(([x, y]) => shape.some((v) => eps(v[0], x) && eps(v[1], y)))
  )
    warn('', '板框不符或无法读取，应为 76.20 × 55.88 mm');
  if (list.length !== 7 || Object.keys(net).length !== 7) warn('', '位号数量不符，应为 7 个');
  const j1Pads = [];
  let good = 0;
  for (const [ref, [ns, x, y, a, fp, value]] of Object.entries(req)) {
    const part = list.find((p) => p.ref === ref),
      obs = net[ref];
    if (!part || !obs) {
      warn(ref, '缺器件或连接表记录');
      continue;
    }
    const placementOK =
      part.side === 'T' && eps(part.x, x * 0.0254) && eps(part.y, y * 0.0254) && eps(part.rot, a);
    if (!placementOK) warn(ref, '位置、方向或板面已变化');
    if (obs.fp !== fp || obs.value !== value) warn(ref, '封装或数值不符，请核对 ' + value);
    if (Object.keys(obs.pins).length !== ns.length) warn(ref, '引脚数量不符');
    if (part.pads?.length !== ns.length) warn(ref, '实测焊盘数量不符');
    ns.forEach((v, i) => {
      const pad = part.pads?.find((p) => p.n === String(i + 1));
      if (ref === 'J1')
        j1Pads.push({
          pin: i + 1,
          expected: v,
          actual: obs.pins[i + 1] ?? null,
          padNet: pad?.net ?? null,
          placementOK,
          exact: placementOK && v === obs.pins[i + 1] && padMatches(ref, i + 1, v, pad),
        });
      if (v === obs.pins[i + 1]) {
        if (!placementOK) return;
        if (padMatches(ref, i + 1, v, pad)) good++;
        else warn(ref, '第 ' + (i + 1) + ' 脚实际焊盘位置、孔径、方向、形状或网络不符');
      } else
        warn(
          ref,
          '第 ' +
            (i + 1) +
            ' 脚应为 ' +
            (v || '未连接') +
            '，读到 ' +
            (obs.pins[i + 1] || '未连接或缺失')
        );
    });
  }
  if (groups !== 0) warn('', 'PCB DRC 有 ' + groups + ' 组待核查项');
  if (ratlines !== 0) warn('', '仍有 ' + ratlines + ' 条飞线。布局版不能用于生产');
  for (const issue of stack?.notes || []) warn('', issue);
  if (!ground && !stack?.lab) warn('', '未读到底层已填充的 GND 区域');
  const snapshot = digest([
    record.snapshot,
    record.outlines,
    geometry(list),
    net,
    ratlines,
    groups,
    ground,
    ...(stack ? [stack] : []),
    order,
  ]);
  return {
    outcome: issues.length ? 'HOLD' : 'PCB_CHECKED',
    snapshot,
    board: record.title,
    padsMatched: good,
    expectedPads: 58,
    J1: net.J1?.pins ?? null,
    j1Pads,
    order,
    ratlines,
    pcbDrcGroups: groups,
    ground,
    ...(stack ? { stack } : {}),
    issues,
    schematicChecked: false,
    hardwareTested: false,
    releaseAuthorized: false,
    designWritten: false,
  };
}
async function map(api) {
  const f = await api.pcb_ManufactureData.getNetlistFile('EdgeDesk', 'JLCEDA');
  if (!f?.size || f.size > 8 * 1024 * 1024) throw Error('连接表为空或超过 8 MiB');
  const doc = JSON.parse((await f.text()).replace(/^\uFEFF/, ''));
  const net = Object.create(null);
  for (const v of Object.values(doc.components)) {
    const ref = v.props.Designator;
    if (!ref || net[ref]) throw Error('连接表存在重复或空位号');
    net[ref] = {
      fp: v.props.FootprintName,
      value: v.props.Value,
      pins: Object.fromEntries(Object.entries(v.pinInfoMap).map(([n, p]) => [n, p.net])),
    };
  }
  return net;
}
export async function boardCheck(api, p, task=null) {
  normalize(p, 'check');
  const before = await capture(api);
  if (before.parts.length > 50) throw Error('该工程与七器件参考板不符，请切换到 ED-01 PCB');
  const net = await map(api);
  const drc = await api.pcb_Drc.check(true, false, true);
  const rat = await api.pcb_Document.getRatlines();
  const stack = await readStack(api,task);
  const ground = stack.ground;
  if (!Array.isArray(drc) || !Number.isInteger(rat?.total) || rat.total < 0)
    throw Error('未取得完整 DRC 或飞线');
  const after = await capture(api);
  if (task) {
    // Pro assigns transient IDs and timings to individual DRC markers. Compare
    // stable group names/counts and ratlines. Any nonempty list still blocks a pass.
    const summary=groups=>digest(groups.map(g=>[g.name,g.list?.length]).sort());
    const repeat=await api.pcb_Drc.check(true,false,true);
    if(!Array.isArray(repeat)||rat.total!==(await api.pcb_Document.getRatlines())?.total || summary(drc)!==summary(repeat))
      throw Error('检查期间飞线或 DRC 变化，请保存后重新读取。');
  }
  if (
    before.snapshot !== after.snapshot ||
    digest(geometry(before.parts)) !== digest(geometry(after.parts)) ||
    digest(before.outlines) !== digest(after.outlines) ||
    digest(net) !== digest(await map(api)) ||
    digest(stack) !== digest(await readStack(api,task))
  )
    throw Error('工程已变化，停止核对');
  return {
    summary: compareBoard(
      { record: after, net, ratlines: rat.total, groups: drc.length, ground, stack },
      p.order
    ),
    record: after,
  };
}
export async function assessExercise(api,p) {
  normalize(p,'exercise');
  if(!['2','4','6'].includes(p.layers)) throw Error('只接受题号 2、4 或 6。');
  const task=taskFor(Number(p.layers));
  // This reference order belongs to the named practice copy. Never infer a physical order.
  const {summary:r,record}=await boardCheck(api,{order:'GV'},task);
  const current=guidance(r,['GND','3V3','SCL','SDA']);
  const evidence={...current,version:release,exercise:task.layers,exercisePassed:false,
    trainingOnly:true,physicalOrderTested:false,
    document:digest([record.documentKey,record.pcbKey]),target:task.net,focus:task.focus};
  const hold=(reason,headline,next)=>({...evidence,reason,headline,next,outcome:'HOLD'});
  if (!r.stack.rightCopy) return hold('WRONG_COPY','请确认当前练习',r.stack.hint);
  if (r.padsMatched!==58 || r.issues.some(x=>x.ref)) {
    if(current.reason==='POWER_HOLD')return {...evidence,focus:'J1'};
    return hold('BOARD_HOLD','元件或焊盘有变化',r.issues.find(x=>x.ref)?.reason || '请复核元件和网表。');
  }
  if(r.stack.hint){
    const s=r.stack;
    if(!s.validStack)return hold('STACK_HOLD','先核对物理叠层',s.hint);
    if(!s.rules.matched)return hold('PROFILE_HOLD','练习规则有变化',s.hint);
    if(!s.otherNetsUnchanged)return hold('OTHER_NET_HOLD','检查其他网络',s.hint);
    if(Object.values(s.unsupported).some(Boolean))return hold('SCOPE_HOLD','本题暂时不能判定',s.hint);
    if(s.minimumWidthMil!==null&&s.minimumWidthMil<9.999)return hold('WIDTH_HOLD','请检查线宽',s.hint);
    if(s.otherPlanesUnchanged!==true||s.planeEvidence.some(p=>!p.ok))return hold('POUR_HOLD','覆铜还需要复核',s.hint);
    if(s.route==='layer')return hold('LAYER_HOLD',task.net+' 走错层了',s.hint);
    if(['overlap','branch','retained','unsupported'].includes(s.route))return hold('PATH_HOLD','检查 '+task.net+' 的连接路径',s.hint);
    return hold('WORK_PENDING',task.name,s.hint);
  }
  if(r.outcome!=='PCB_CHECKED'||current.reason!=='PCB_MATCH') return {...evidence, next:
    r.ratlines>0 ? '还有未完成的连接。'+(task.layers===4?'请确认 L3 的五个电源孔都接入实际铜面，再重建覆铜。':'检查飞线两端和焊盘中心是否吸附。'):current.next};
  return {...evidence,exercisePassed:true,reason:'TASK_CHECKED',headline:task.layers+' 层练习符合本题要求',
    next:'本次 PCB 实读通过。请保存并重开同一副本再查。尚未核对真实屏幕方向、电平和上电结果。'};
}
export async function pickTask(api,p) {
  if(!p || typeof p.snapshot!=='string' || !['2','4','6'].includes(p.layers)) throw Error('请先复查当前练习。');
  const t=taskFor(+p.layers);
  const {summary,record}=await boardCheck(api,{order:'GV'},t);
  if(!summary.stack.rightCopy||summary.snapshot!==p.snapshot)throw Error('练习已修改或切换，请重新读取。');
  return locate(api,{ref:summary.j1Pads.slice(0,2).some(x=>!x.exact)?'J1':t.focus,snapshot:record.snapshot});
}
export async function pick(api, p) {
  normalize(p, 'locate');
  const x = await boardCheck(api, { order: p.order });
  if (x.summary.snapshot !== p.snapshot) throw Error('核对结果过期，请重新读板');
  return locate(api, { ref: p.ref, snapshot: x.record.snapshot });
}
export function guidance(r, labels) {
  const links = r.j1Pads.map((row) => ({ ...row, mark: labels[row.pin - 1] }));
  const base = { ...r, links, liveCheck: true, physicalOrderTested: false };
  const advise = (reason, headline, next) => ({ ...base, reason, headline, next });
  if (links.length !== 4)
    return advise(
      'MISSING_HEADER',
      '未找到完整的 J1 插座',
      '只支持 EdgeDesk 的 Pico H 载板。请确认当前文档，检查 J1 的位号和四个焊盘。'
    );
  if (links.some((p) => !p.placementOK))
    return advise(
      'PLACEMENT_HOLD',
      'J1 的位置、朝向或板面有变化',
      '不要通电。定位 J1，核实元件面与方形第 1 脚，修正后再查。'
    );
  if (links.slice(0, 2).some((v) => !v.exact)) {
    const swapped = links[0].actual === links[1].expected && links[1].actual === links[0].expected;
    return advise(
      'POWER_HOLD',
      swapped ? 'J1 与录入的供电脚序相反' : 'J1 供电脚需要核对',
      '先别通电。定位 J1，对照方形的第 1 脚。若标记无误，按实物选 ' +
        r.order +
        ' 版重新生成并复查。不要反插。'
    );
  }
  if (links.slice(2).some((v) => !v.exact))
    return advise(
      'SIGNAL_HOLD',
      'J1 信号脚不一致',
      '核对第 3 脚 SCL 和第 4 脚 SDA。检查原理图，修正后同步 PCB，再读一次。'
    );
  if (r.ratlines > 0)
    return advise(
      'UNROUTED',
      '还有 ' + r.ratlines + ' 条飞线',
      '即使焊盘都匹配，飞线仍表示连接没有完成。请确认打开的是布线版，解决未连接网络后重查。'
    );
  if (r.pcbDrcGroups > 0)
    return advise(
      'RULE_HOLD',
      '规则检查有待处理项',
      '打开专业版的 DRC 列表，查清对应位置，修正后重查。'
    );
  if (r.stack?.notes?.length)
    return advise('STACK_HOLD', '层叠或铺铜与样板不一致', r.stack.notes[0]);
  if (!r.ground)
    return advise(
      'GROUND_HOLD',
      '底层地铜需要核对',
      '检查底层 GND 铺铜与实际填充区域，在专业版重新铺铜后复核。'
    );
  if (r.outcome !== 'PCB_CHECKED' || r.padsMatched !== 58 || r.issues.length)
    return advise(
      'BOARD_HOLD',
      '工程有差异',
      '按下方位号定位差异。核对放置和封装后保存副本，重新检查。'
    );
  return advise(
    'PCB_MATCH',
    '本次 PCB 核对通过',
    r.stack?.lab
      ? r.stack.copperLayers+' 层教学板已核对。请继续复查原理图。未验证阻抗及实物，不可直接下单。'
      : '再用交付包 verify.py 复核原理图和固件。打样前须核实实物脚序、电压与尺寸。'
  );
}
export async function checkScreen(api, p) {
  normalize(p, 'checkScreen');
  let typed;
  try {
    typed = readLegends(p.markings);
  } catch (e) {
    return {
      outcome: 'HOLD',
      reason: 'NEED_MARKINGS',
      headline: '请先核对屏幕上的标记',
      next: e.message,
      liveCheck: false,
      designWritten: false,
      hardwareTested: false,
      releaseAuthorized: false,
      physicalOrderTested: false,
    };
  }
  const { summary } = await boardCheck(api, { order: typed.order });
  return guidance(summary, typed.labels);
}
export async function registerEdge(api, open) {
  const tools = {
    plan: (p) => plan(p),
    check: async (p) => (await boardCheck(api, p)).summary,
    locate: (p) => pick(api, p),
    checkScreen: (p) => checkScreen(api, p),
    exercise: (p) => assessExercise(api,p),
  };
  if (open)
    tools.open = async (p) => ({
      opened: await open({ page: 'start', idea: p.idea, advice: plan(p) }),
      designWritten: false,
    });
  const added = [];
  for (const [key, tool] of Object.entries(tools)) {
    let old;
    try {
      old = await api.sys_Help.help('external', ns, key);
    } catch {}
    if (old?.title && old.title !== help[key].title) throw Error('同名接口冲突 ' + key);
    if (!old?.title) {
      api.sys_ExternalApi.register(
        ns,
        key,
        async (params) => {
          try {
            return await tool(normalize(params, key));
          } catch (e) {
            return {
              outcome: 'ERROR',
              issue: String(e?.message || e).slice(0, 320),
              designWritten: false,
              releaseAuthorized: false,
            };
          }
        },
        help[key]
      );
      added.push(key);
    }
    if ((await api.sys_Help.help('external', ns, key))?.title !== help[key].title)
      throw Error('工具注册失败 ' + key);
  }
  return {
    namespace: ns,
    version: release,
    tools: Object.keys(tools),
    added,
    designWritten: false,
  };
}
export async function installAll(api, open) {
  const primary = await registerEdge(api, open);
  const secondary = await assembly(
    api,
    open ? (p) => open({ page: 'assembly', request: p }) : undefined
  );
  return { ...primary, assembly: secondary };
}
