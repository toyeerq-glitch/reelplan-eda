import { inspectPack, trace } from './check.js';

const $ = (id) => document.getElementById(id);
const txt = (id, v) => { $(id).textContent = v; };
const states = [
  ['GV', 1, 0], ['GV', 0, 1], ['layout', 0, 0], ['GV', 0, 0], ['VG', 1, 1],
];
const buttons = [...document.querySelectorAll('[data-example]')];
const data = JSON.parse($('payload').textContent);
const packs = new Map();
let sample, chosen, record;

function save(file, body) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([body], { type: file.endsWith('.zip') ?
    'application/zip' : 'application/json' }));
  link.download = file;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60000);
}

function row(body, fields, warn = false) {
  const tr = $(body).insertRow();
  if (warn) tr.className = 'warn';
  for (const v of fields) tr.insertCell().textContent = v;
}

function draw() {
  record = undefined;
  $('facts').hidden = true;
  $('detail').hidden = true;
  $('batch').replaceChildren();
  $('pins').replaceChildren();
  const selected = $('marks').selectedIndex;
  const part = $('sku').selectedIndex;
  buttons.forEach((el, i) => {
    const [id, m, p] = states[i];
    el.setAttribute('aria-pressed', String(sample === id && m === selected && part === p));
  });
  try {
    const count = $('qty').valueAsNumber;
    const res = trace(chosen, { count, markings: $('marks').value, sku: $('sku').value });
    const { file: f, holds } = res;
    const mismatch = holds.includes('POWER_HOLD');
    const draft = f.stage === 'layout';
    const notes = [];
    if (mismatch) notes.push('J1.1 和 J1.2 的电源与地相反。暂停装配，先核实实物朝向和屏幕型号。');
    if (mismatch && !holds.includes('PART_HOLD') && !holds.includes('NEED_PART'))
      notes.push('领料编号相符也要复查。');
    if (holds.includes('PART_HOLD')) notes.push('领料编号与 BOM 不符。');
    if (holds.includes('NEED_PART')) notes.push('领料编号未核实，不能从脚序推定。');
    if (res.affectedJ1) notes.push(res.affectedJ1 + ' 个 J1 待复查。');
    if (draft) notes.push('这份布局只有元件位置，还剩 ' + f.ratlines + ' 条飞线，应单独核对布线版。');
    if (!holds.length) notes.push('文件与输入标记、领料编号相符。实物尺寸、供电与逻辑电平还需要单独确认。');
    if (!notes.length) throw Error('参考工程发生变化，请重新核对。');
    const title = mismatch ? '供电脚相反' : draft ? '布局未布线' :
      holds.length ? '领料待复核' : '样例相符';
    $('verdict').className = holds.length ? 'box bad' : 'box';
    txt('headline', title + '　' + f.matched + '/58 个焊盘匹配');
    txt('explain', notes.join(''));
    for (const pin of f.pins) row('pins', ['J1.' + pin.pin, pin.label, pin.net,
      pin.exact ? '相符' : '不符'], !pin.exact);
    const j = f.j1;
    if (j.side !== 'T') throw Error('请先复核屏幕板面。');
    txt('source', 'BOM 第 ' + j.bomLine + ' 行 · ' + j.sku + '　/　坐标表第 ' + j.pnpLine +
        ' 行 · 顶层 (' + j.x.toFixed(3) + ', ' + j.y.toFixed(3) + ') mm');
    for (const item of res.demand) {
      const refs = item.refs;
      const loc = f.rows.filter((r) => refs.includes(r.ref));
      const lines = (k) => [...new Set(loc.map((v) => v[k]))].join('、');
      row('batch', [item.sku, refs.join('、'), lines('bomLine'), lines('pnpLine'),
        item.quantity], refs.includes('J1') && !!res.affectedJ1);
    }
    $('facts').hidden = false;
    $('detail').hidden = false;
    record = res;
  } catch (error) {
    $('verdict').className = 'box bad';
    txt('headline', '需要补充输入');
    txt('explain', error.message);
  }
}

function choose(i) {
  const [id, m, p] = states[i];
  sample = id;
  chosen = packs.get(id);
  $('marks').selectedIndex = m;
  $('sku').selectedIndex = p;
  const f = chosen.summary;
  txt('title', f.tag + '　' + (f.stage === 'layout' ? '布局版' : '布线版'));
  $('picture').src = 'data:image/png;base64,' + data[id].image;
  txt('caption', 'J1 位于板图右上方，方形焊盘是第 1 脚。');
  txt('traceN', chosen.traces);
  txt('rats', f.ratlines);
  txt('drc', f.pcbDrcGroups);
  $('digests').replaceChildren();
  for (const [k, label] of [['bom', 'BOM'], ['pnp', '坐标'], ['pcb', 'PCB']]) {
    const line = document.createElement('p'), code = document.createElement('code');
    code.textContent = f[k];
    line.append(label + '　', code);
    $('digests').append(line);
  }
  draw();
}

async function boot() {
  for (const button of buttons) button.disabled = true;
  for (const id of ['GV', 'VG', 'layout']) {
    const pack = await inspectPack({ ...data[id], references: data.references });
    packs.set(id, pack);
  }
  const a = packs.get('GV').summary, b = packs.get('layout').summary, c = packs.get('VG').summary;
  if (a.bom !== b.bom || a.pnp !== b.pnp || a.pcb === b.pcb ||
      a.j1.x !== c.j1.x || a.j1.y !== c.j1.y || a.j1.sku === c.j1.sku)
    throw Error('对照样例已改变，不能套用以前的结论。');
  txt('pair', '已核实小宇两份文件的 BOM、坐标表摘要相同，PCB 摘要不同。飞线存档为 ' +
    b.ratlines + ' 条和 ' + a.ratlines + ' 条。');
  buttons.forEach((b,i) => { b.disabled = false; b.onclick = () => choose(i); });
  for (const k of ['qty','sku','marks']) $(k).oninput = draw;
  $('record').onclick = () => {
    if (record) save(record.file.tag + '-' + sample + '-' + record.count + '.json',
                     JSON.stringify(record, null, 2) + '\n');
  };
  $('pack').onclick = () => save(data[sample].name,
    Uint8Array.from(atob(data[sample].zip), (c) => c.charCodeAt(0)));
  choose(0);
  txt('error', '');
  $('results').hidden = false;
}
boot().catch((err) => txt('error', '工程资料核对失败，已停止显示结论。' + err.message));
