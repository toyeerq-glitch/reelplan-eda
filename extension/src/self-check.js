// Narrow file check for EdgeDesk ED-01A exports. The live CLI is authoritative for DRC and ratlines.
import { digest, hash } from './hash.js';
import { pins } from './intent.js';
const unknown = '暂时无法识别此工程。请选择 EdgeDesk 导出目录 EDA/pcb 中的一份 .epcb2 文件。';
const requireValue = (ok, text = unknown) => {
  if (!ok) throw Error(text);
};
function single(list, text) {
  requireValue(list.length === 1, text);
  return list[0];
}
export function readLegends(raw) {
  const label = String(raw ?? '')
    .normalize('NFKC')
    .trim()
    .toUpperCase();
  const names = label.split(/[\s,，|/、·;；]+/u);
  requireValue(
    label.length <= 90 && names.length === 4,
    '需要从左到右的 4 个标记。请换到屏幕正面，排针向上，每个标记用空格分隔。看不清就先查原厂资料。'
  );
  const n = names.map((x) => (['VCC', 'VDD', '3V3', '3.3V'].includes(x) ? '3V3' : x));
  requireValue(
    !names.some((x) => ['5V', '5.0V', 'VBUS', 'VIN'].includes(x)),
    '这个供电标记不能按 3.3 V 参考设计处理。先核对模组的供电和逻辑电平，不要试插。'
  );
  requireValue(
    new Set(n).size === 4 &&
      n.includes('GND') &&
      n.includes('3V3') &&
      n.includes('SCL') &&
      n.includes('SDA'),
    '标记重复、缺失或含未支持的缩写。请对照原厂引脚表，不能把 SCK、RST 或不明标记自动当作 SCL。'
  );
  requireValue(
    n[2] === 'SCL' && n[3] === 'SDA',
    n[2] === 'SDA' && n[3] === 'SCL'
      ? '第 3、4 脚的时钟和数据顺序相反。此屏不能直接套用两款参考板，请按资料核对 SCL、SDA。'
      : '四针排列超出本板支持范围。先查清接口定义，再单独设计转接。'
  );
  const order = n[0] === 'GND' ? 'GV' : 'VG';
  requireValue(pins[order].every((v, i) => n[i] === v));
  return { order, labels: names };
}

function records(text) {
  requireValue(typeof text === 'string' && text.length > 0 && text.length <= 3000000);
  const docs = [];
  let doc;
  const lines = text.replace(/^\uFEFF/, '').split(/\r?\n/);
  requireValue(lines.length < 12000);
  try {
    for (const line of lines) {
      if (!line.trim()) continue;
      const at = line.indexOf('||');
      requireValue(at > 0 && line.endsWith('|'));
      const head = JSON.parse(line.slice(0, at)),
        raw = line.slice(at + 2, -1);
      const body = raw ? JSON.parse(raw) : null;
      requireValue(typeof head?.type === 'string');
      if (head.type === 'DOCHEAD') {
        doc = { kind: body.docType, id: body.uuid, rows: [] };
        docs.push(doc);
        continue;
      }
      if (doc && body === null && ['NET', 'RULE_SELECTOR'].includes(head.type)) continue;
      requireValue(
        doc && body && typeof body === 'object' && !Array.isArray(body),
        '检测到删除记录或未知结构。请用专业版重开后复核。'
      );
      doc.rows.push({ type: head.type, id: head.id, b: body });
    }
  } catch (err) {
    if (err instanceof SyntaxError || err instanceof TypeError) throw Error(unknown);
    throw err;
  }
  return docs;
}
const by = (doc, type) => doc.rows.filter((r) => r.type === type);
const onePad = (n) => typeof n === 'string' && /^[1-9][0-9]?$/.test(n);
const groupDigest = (rows) => digest(rows.map(({ type, b }) => digest([type, b])).sort());
export function readSavedBoard(text) {
  const docs = records(text);
  const pcb = single(
    docs.filter((d) => d.kind === 'PCB'),
    '需要单一 PCB 文档。请勿把原理图、工程入口或多个版本混在一起。'
  );
  const footprints = docs.filter((d) => d.kind === 'FOOTPRINT');
  const attr = by(pcb, 'ATTR'),
    components = by(pcb, 'COMPONENT');
  const own = (id, key) =>
    single(
      attr.filter((x) => x.b.parentId === id && x.b.key === key),
      '缺失或重复位号、封装引用。请在专业版检查元件属性。'
    ).b.value;
  const index = new Map(),
    refs = new Map(),
    pads = new Map(),
    fileNets = new Map();
  requireValue(components.length > 0 && components.length <= 80);
  for (const { id, b } of components) {
    const ref = own(id, 'Designator');
    requireValue(
      typeof id === 'string' &&
        typeof ref === 'string' &&
        /^[A-Z]{1,4}\d{1,3}$/.test(ref) &&
        !index.has(id) &&
        !refs.has(ref),
      '发现重复位号或无法识别的元件引用。先在专业版检查位号。'
    );
    const fp = own(id, 'Footprint'),
      doc = single(
        footprints.filter((d) => d.id === fp),
        ref + ' 的封装定义不存在或重复。'
      );
    const title = single(by(doc, 'META')).b.title;
    const body = {
      title,
      place: digest([
        b.x,
        b.y,
        b.layerId,
        b.angle,
        b.rotation ?? 0,
        b.mirror ?? false,
        b.flip ?? false,
        b.flipX ?? false,
        b.flipY ?? false,
        b.pinSwap ?? false,
        b.transform ?? null,
        b.footprintPrimitives ?? null,
      ]),
    };
    refs.set(ref, body);
    index.set(id, ref);
    for (const pad of by(doc, 'PAD')) {
      const n = pad.b.num,
        point = ref + '.' + n;
      requireValue(
        onePad(n) && !pads.has(point) && typeof pad.id === 'string',
        ref + ' 存在重复或缺失的焊盘编号。'
      );
      pads.set(point, { pid: pad.id, geometry: digest(pad.b), ref, n });
    }
  }
  requireValue(
    refs.get('U1')?.title === 'ED_PICO_H_SOCKET_2x20',
    '没有找到本项目的 Pico H 底板。其他板型请按独立工程复核。'
  );
  for (const { id, b } of by(pcb, 'PAD_NET')) {
    let k;
    try {
      k = JSON.parse(id);
    } catch {
      throw Error('无法识别焊盘网络标记。请在专业版复核。');
    }
    requireValue(
      Array.isArray(k) && k.length === 4 && k[0] === 'PAD_NET' && onePad(k[2]) && index.has(k[1]),
      '发现未归属的焊盘网络。请在专业版核查对应位号。'
    );
    const point = index.get(k[1]) + '.' + k[2];
    requireValue(
      !fileNets.has(point) && pads.get(point)?.pid === k[3] && typeof b.padNet === 'string',
      point + ' 重复，或焊盘和封装引用不一致。请检查引脚映射。'
    );
    fileNets.set(point, b.padNet);
  }
  const enabled = by(pcb, 'LAYER')
    .filter((x) => x.b.use === true && ['TOP', 'BOTTOM', 'SIGNAL', 'POWER'].includes(x.b.layerType))
    .map((x) => x.b.layerId)
    .sort((a, b) => a - b);
  const traces = by(pcb, 'LINE').filter(
    (x) => [1, 2].includes(x.b.layerId) || (x.b.layerId >= 15 && x.b.layerId <= 44)
  ).length;
  const physical = by(pcb, 'LAYER_PHYS')
    .map((x) => [JSON.parse(x.id)[1], x.b.zIndex, x.b.thickness, x.b.material])
    .sort((a, b) => a[1] - b[1]);
  const copper = pcb.rows.filter(
    (r) =>
      ['LINE', 'VIA', 'POUR', 'POURED', 'FILL', 'ARC', 'PAD', 'REGION', 'TRACK'].includes(r.type) ||
      (r.type === 'POLY' && r.b.layerId !== 3)
  );
  return {
    refs,
    pads,
    fileNets,
    lines: by(pcb,'LINE').map(({b})=>[b.layerId,b.netName,b.startX,b.startY,b.endX,b.endY,b.width]),
    pours: by(pcb,'POUR').map(({id,b})=>({id,net:b.netName,layer:b.layerId})),
    fills: by(pcb,'POURED').filter(({b})=>Array.isArray(b.pourFill)&&b.pourFill.some(f=>f?.fill===true&&f.path?.length)).map(({id})=>{
      const key=JSON.parse(id);
      requireValue(Array.isArray(key)&&key.length===2&&key[0]==='POURED'&&typeof key[1]==='string');
      return key[1];
    }),
    training:by(pcb,'STRING').filter(({b})=>b.layerId===3 && b.x===230 && b.y===60).map(({b})=>b.text),
    traces,
    hasFill: by(pcb, 'POURED').length > 0,
    copperLayers: enabled.length,
    stackPattern: digest([enabled, physical]),
    pattern: groupDigest(copper),
    id: hash(text).slice(0, 12),
  };
}

export function checkSavedBoard(text, reference, marks) {
  const { order, labels } = readLegends(marks);
  const board = readSavedBoard(text),
    standard = readSavedBoard(reference);
  requireValue(
    standard.pads.size === 58 &&
      standard.fileNets.size === 58 &&
      standard.traces > 0 &&
      standard.hasFill &&
      standard.refs.get('J1')?.title === 'ED_OLED_' + order + '_4P' &&
      pins[order].every((v, i) => standard.fileNets.get('J1.' + (i + 1)) === v),
    '参考板不匹配，已停止比较。'
  );
  const misses = [],
    issues = [];
  const describe = (x) => (x === undefined ? '缺记录' : x || '不连接');
  let matched = 0;
  const j1 = [];
  for (const [k, pad] of standard.pads) {
    const actual = board.fileNets.get(k),
      target = standard.fileNets.get(k);
    const placementOK = board.refs.get(pad.ref)?.place === standard.refs.get(pad.ref).place;
    const exact = placementOK && actual === target && board.pads.get(k)?.geometry === pad.geometry;
    if (exact) matched++;
    else
      misses.push({
        key: k,
        reason:
          actual !== target
            ? '应为 ' + describe(target) + '，读到 ' + describe(actual)
            : !placementOK
              ? '元件位置、朝向或板面不符'
              : '焊盘几何或孔径不同',
      });
    if (pad.ref === 'J1')
      j1.push({
        pin: +pad.n,
        label: labels[pad.n - 1],
        placementOK,
        net: describe(actual),
        want: describe(target),
        exact,
      });
  }
  j1.sort((a, b) => a.pin - b.pin);
  for (const [ref, part] of standard.refs) {
    const chosen = board.refs.get(ref);
    if (!chosen) issues.push(ref + ' 缺失');
    else {
      if (chosen.title !== part.title) issues.push(ref + ' 封装不同');
      if (chosen.place !== part.place) issues.push(ref + ' 位置、朝向或板面已变');
    }
  }
  if (board.refs.size !== 7 || board.pads.size !== 58 || board.fileNets.size !== 58)
    issues.push('元件、焊盘或网络记录数量与参考板不同');
  const wiring = board.pattern === standard.pattern && board.stackPattern === standard.stackPattern;
  const unrouted = board.traces === 0 && !board.hasFill;
  if (!wiring)
    issues.push(unrouted ? '未发现参考走线和铺铜' : '叠层、走线、板框或覆铜与参考工程不同');
  const power = j1.slice(0, 2).some((v) => !v.exact);
  const switched = power && j1[0].net === j1[1].want && j1[1].net === j1[0].want;
  let code = 'FILE_MATCH',
    headline = '文件中的接线与参考设计一致',
    next = '再用专业版打开同一工程，核对原理图、飞线和 DRC。打样前还要核实模组电压、方向与尺寸。';
  if (j1.some((p) => !p.placementOK)) {
    code = 'PLACEMENT_HOLD';
    headline = 'J1 缺失或安装方向、位置异常';
    next =
      '暂停装配。将元件面朝上，核对 J1 所在板面、方形第 1 脚和插座朝向。修正工程后重新保存并检查。';
  } else if (power) {
    code = 'POWER_HOLD';
    headline = switched ? 'J1 第 1、2 脚的电源与地相反' : 'J1 电源脚不匹配';
    next =
      '先别接电。重新看屏幕正面和资料。若抄录无误，请回到选屏，按实物重新选 ' +
      order +
      ' 版，导出新工程后重新选文件自检。不要翻插或改答案。';
  } else if (j1.some((v) => !v.exact)) {
    code = 'SIGNAL_HOLD';
    headline = 'J1 的信号脚需要核对';
    next =
      '对照屏幕的时钟 SCL 和数据 SDA，定位 J1 第 3、4 脚。修正原理图并同步 PCB 后重新保存检查。';
  } else if (matched !== 58 || issues.length > (wiring ? 0 : 1)) {
    code = 'BOARD_HOLD';
    headline = '元件或焊盘和参考设计不同';
    next =
      '按下方位号检查原理图、封装和位置。主动改过设计也需要重新验证，保存新副本后再选文件检查。';
  } else if (unrouted) {
    code = 'LAYOUT_ONLY';
    headline = '只有布局，尚未布线';
    next =
      '先用原尺寸纸样核对接口、按钮和屏幕位置。确认完成后下载布线版，再选布线版的 .epcb2 文件。';
  } else if (!wiring) {
    code = 'WIRING_CHANGED';
    headline = '叠层、走线、板框或覆铜已有变动';
    next = '变化可能是有意改版。请在专业版复查铺铜、飞线和 DRC，并用 verify.py 复核修改后的副本。';
  }
  return {
    code,
    headline,
    next,
    order,
    matched,
    issues,
    misses,
    j1,
    traces: board.traces,
    copperLayers: board.copperLayers,
    wiring,
    source: board.id,
    liveCheck: false,
    hardwareTested: false,
    releaseAuthorized: false,
  };
}
