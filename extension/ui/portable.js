// Offline adapter for the single-board, single-sheet ED-01A and ED-02 samples. The bundle
// uses the unencrypted project2.json + .epru container exported by Pro 4.1.140.
// Only trusted, hash-checked bundled sources reach this file.
import JSZip from 'jszip';
import { compareCarrier } from '../src/carrier.js';
import { hash } from '../src/hash.js';
import { checkSavedBoard } from '../src/self-check.js';
import { boardSource, projectSources } from './export.js';

const kinds = ['FOOTPRINT', 'SYMBOL', 'DEVICE', 'BOARD', 'SCH', 'SCH_PAGE', 'PCB', 'CONFIG'];
function must(test, text = '工程记录不完整，已停止生成。') {
  if (!test) throw Error(text);
}
function only(a) {
  must(a.length === 1);
  return a[0];
}
const line = (h, b) => JSON.stringify(h) + '||' + JSON.stringify(b) + '|';
const meta = (data, n = 1) => line({ type: 'META', ticket: n, id: 'META' }, data);
function indexDocs(entries) {
  const docs = new Map();
  for (const [path, body] of Object.entries(entries)) {
    if (path.endsWith('.eprj3')) continue;
    if (path.endsWith('.evar')) {
      must(!body.trim());
      continue;
    }
    for (const part of body.split(/(?=^\{"type":"DOCHEAD")/m)) {
      const rows = part.trim().split(/\r?\n/);
      const raw = rows.shift();
      const split = raw.indexOf('||');
      must(split > 0 && raw.endsWith('|') && rows.length);
      const head = JSON.parse(raw.slice(0, split));
      const info = JSON.parse(raw.slice(split + 2, -1));
      must(head.type === 'DOCHEAD' && kinds.includes(info.docType));
      const key = info.docType + ':' + info.uuid;
      const other = docs.get(key);
      if (other) {
        must(
          ['FOOTPRINT', 'DEVICE', 'SYMBOL'].includes(info.docType) &&
            other.rows.join('\n') === rows.join('\n'),
          '板和原理图中的器件定义不一致。',
        );
        continue;
      }
      docs.set(key, { head, info, rows });
    }
  }
  return docs;
}
// Pro 4.1.140 local .esch2 is Y-up. A .epru stream stores schematic and
// symbol coordinates Y-down. Rotations stay unchanged. Leaving 'up' on
// 90/270° parts swaps the apparent pin nets when imported by the desktop.
function toStream(kind, rows) {
  if (!['SCH_PAGE', 'SYMBOL'].includes(kind)) return rows;
  return rows.map((raw) => {
    const n = raw.indexOf('||');
    const header = JSON.parse(raw.slice(0, n));
    const body = JSON.parse(raw.slice(n + 2, -1) || 'null');
    if (!body || body.yAxisDirection !== 'up' || header.type === 'WIRE') return raw;
    must(
      ['ATTR', 'PIN', 'TEXT', 'CANVAS', 'COMPONENT', 'POLY', 'LINE'].includes(header.type),
      '原理图包含未知坐标类型，已停止转换。',
    );
    delete body.yAxisDirection;
    for (const k of ['y', 'startY', 'endY']) if (Number.isFinite(body[k])) body[k] = -body[k];
    if (body.points)
      for (const p of body.points) {
        must(Number.isFinite(p.y));
        p.y = -p.y;
      }
    return line(header, body);
  });
}
function records(entries, entry, title, count = 5) {
  const index = JSON.parse(entries[entry]);
  const board = only(Object.values(index.profile.boards));
  const docs = indexDocs(entries);
  const list = Array.from(docs.values());
  const group = (type) => list.filter((d) => d.info.docType === type);
  const pcb = only(group('PCB'));
  const sch = only(group('SCH'));
  const page = only(group('SCH_PAGE'));
  const attrs = ({ rows }) => JSON.parse(rows[0].split('||')[1].slice(0, -1));
  must(
    attrs(sch).board === board.uuid &&
      attrs(pcb).board === board.uuid &&
      attrs(page).schematic === sch.info.uuid &&
      index.profile.pcbs[pcb.info.uuid] &&
      index.profile.sheets[page.info.uuid] &&
      index.profile.schematics[sch.info.uuid],
  );
  must(!group('BOARD').length && !group('CONFIG').length && group('FOOTPRINT').length === count);
  const updateTime = Math.max(...list.map((d) => d.info.updateTime));
  const client = hash('edgedesk:portable:' + title).slice(0, 16);
  function add(docType, uuid, body, ticket) {
    list.push({
      head: { type: 'DOCHEAD', ticket },
      info: { docType, uuid, updateTime, version: String(updateTime), editVersion: '4.1.140' },
      rows: [meta(body, ticket)],
    });
  }
  add('BOARD', board.uuid, { title: board.title, zIndex: board.zIndex }, 2);
  add('CONFIG', 'CONFIG', { defaultSheet: '' }, 1);
  return (
    kinds
      .flatMap((kind) =>
        group(kind).map(({ head, info, rows }) => {
          const clean = { ...info, user: {}, client };
          return [line(head, clean), ...toStream(kind, rows)].join('\n');
        }),
      )
      .join('\n') + '\n'
  );
}

export async function carrierSources(carrier) {
  must(carrier?.report?.status === 'CHECKED_IN_EDA' && carrier.report.board === 'ED-02');
  const zip = await JSZip.loadAsync(carrier.packed, { base64: true, checkCRC32: true });
  const entries = {};
  for (const [path, want] of Object.entries(carrier.report.sourceSHA256)) {
    must(/^[\w./-]+$/.test(path) && !path.includes('..'));
    const raw = await zip.file(path).async('uint8array');
    must(hash(raw) === want, 'ED-02 来源变动。');
    entries[path] = new TextDecoder('utf-8', { fatal: true }).decode(raw);
  }
  const entry = only(Object.keys(entries).filter((k) => k.endsWith('.eprj3')));
  const pcb = entries[only(Object.keys(entries).filter((k) => k.endsWith('.epcb2')))];
  const id = hash(pcb);
  return { entry, entries, pcb, id };
}
export async function carrierProject(carrier) {
  const { entry, entries, pcb, id } = await carrierSources(carrier);
  const title = 'EdgeDesk-Gull-ED-02-SPI-' + id.slice(0, 6);
  const stream = records(entries, entry, title, 4);
  const assembled = compareCarrier(stream, pcb);
  must(
    assembled.code === 'FILE_MATCH' &&
      assembled.matched === 58 &&
      assembled.j2.every((x) => x.exact),
    '彩屏工程打包后复核失败。',
  );
  return wrap(title, stream, '八针彩屏教学 · 未确认实物，不可直插', 'color', 'SPI', id, assembled);
}

export async function portableProject(input, assets, stage) {
  if (stage === 'color') return carrierProject(assets.carrier);
  // practice has no physical confirmations; only an unrouted GV layout is possible.
  const { entries, entry, spec } = await projectSources(input, assets, stage);
  const role = {
    practice: 'Learn',
    four: 'Lab4L',
    six: 'Lab6L',
    layout: 'Layout',
    routed: 'Board',
  }[stage];
  must(role);
  const { order, profile, id } = spec;
  const title = ['EdgeDesk', role, profile.tag, order, id.slice(0, 6)].join('-');
  const desc =
    stage === 'four'
      ? '四层教学 · 内层地与电源 · 未确认实物'
      : stage === 'six'
        ? '六层教学 · 布线示例 · 未确认实物'
        : stage === 'practice'
          ? '教学布局 · 未布线 · 未确认实物'
          : stage === 'layout'
            ? '布局版 · 未布线'
            : '布线候选版 · 请重新检查工程与实物';
  const stream = records(entries, entry, title);
  const pcb = only(Object.keys(entries).filter((x) => x.endsWith('.epcb2')));
  const reference = await boardSource(
    assets,
    order,
    ['six', 'four'].includes(stage) ? stage : 'routed',
  );
  const marks = order === 'GV' ? 'GND VCC SCL SDA' : 'VCC GND SCL SDA';
  const expected = ['six', 'four', 'routed'].includes(stage) ? 'FILE_MATCH' : 'LAYOUT_ONLY';
  const check = checkSavedBoard(entries[pcb], reference, marks);
  const assembled = checkSavedBoard(stream, reference, marks);
  must(
    check.code === expected &&
      assembled.code === expected &&
      check.matched === 58 &&
      assembled.matched === 58 &&
      assembled.traces === check.traces,
    '合并后接线不一致，未保存工程。',
  );
  return wrap(title, stream, desc, stage, order, id, assembled);
}

export async function workPackage(data, task) {
  const title='EdgeDesk-Work'+task.layers+'L-'+task.tag+'-GV-'+data.spec.id.slice(0,6);
  const source=records(data.entries, data.entry, title);
  const pcb=only(Object.entries(data.entries).filter(([name])=>name.endsWith('.epcb2')))[1];
  const packed=checkSavedBoard(source,pcb,'GND VCC SCL SDA');
  must(packed.matched===58 && packed.code==='FILE_MATCH' && packed.copperLayers===task.layers,'练习封装前后不一致。');
  return wrap(title,source,'待完成 · '+task.name+' · 禁止直接下单',task.variant,'GV',data.spec.id,packed);
}

async function wrap(title, stream, desc, stage, order, id, assembled) {
  const project = {
    uuid: hash((stage === 'color' ? 'ED-02:' : 'ED-01A:') + title),
    title,
    cbb_project: false,
    editorVersion: '4.1.140',
    introduction: desc,
    description: desc + ' / 仅含原理图和 PCB，不含固件。',
    custom_tags: '',
  };
  const zip = new JSZip();
  const options = { createFolders: false, date: new Date('2026-01-01T00:00:00Z') };
  const name = title + '.epru';
  const description = JSON.stringify(project, null, 2);
  zip.file('project2.json', description, options);
  zip.file(name, stream, options);
  const bytes = await zip.generateAsync({
    type: 'uint8array',
    compression: 'DEFLATE',
    compressionOptions: { level: 7 },
  });
  const copy = await JSZip.loadAsync(bytes, { checkCRC32: true });
  must(
    (await copy.file(name).async('string')) === stream &&
      (await copy.file('project2.json').async('string')) === description,
    '工程写入校验失败。',
  );
  return {
    bytes,
    id,
    title,
    copperLayers: stage === 'six' ? 6 : stage === 'four' ? 4 : 2,
    filename: title + '.epro2',
    order,
    stage,
    matched: assembled.matched,
    traces: assembled.traces,
    releaseAuthorized: false,
    hardwareTested: false,
  };
}
