// Recompute the file checks. Ratline/DRC counts are historical Pro readings only.
import JSZip from 'jszip';
import { qtyValid } from '../src/order.js';
import { pins, release } from '../src/intent.js';
import { inspectReport } from '../src/proof.js';
import { hash } from '../src/hash.js';
import { checkSavedBoard, readLegends, readSavedBoard } from '../src/self-check.js';
import { decode, table } from '../src/table.js';

function requireEvidence(ok, why) {
  if (!ok) throw Error(why);
}

export async function inspectPack({ id, zip, report, reader, references, exported }) {
  const draft = id === 'layout';
  const expectedOrder = draft ? 'GV' : id;
  requireEvidence(['GV', 'VG', 'layout'].includes(id) && report.order === expectedOrder &&
    report.stage === (draft ? 'layout' : 'routed') && report.hardwareTested === false &&
    report.releaseAuthorized === false, '样例类型与报告不符');
  const count = draft ? 16 : 25;
  const manifest = report.packageSHA256;
  requireEvidence(manifest && Object.keys(manifest).length === count &&
    report.checkedFiles === count && ['参考底板-BOM.tsv', '参考底板-坐标.tsv', 'profile.json']
    .every((key) => manifest[key]), '交付清单不完整');
  const sources = Object.entries(report.sourceSHA256);
  requireEvidence(sources.length === 5 &&
    sources.every(([key, value]) => value === manifest['EDA/' + key]), '工程双份摘要不一致');
  if (draft) requireEvidence(report.status === 'LAYOUT_ONLY' && report.traces === 0 &&
    report.ratlines > 0 && report.pcbDrcGroups > 0, '布局报告与状态不符');
  else inspectReport(report, expectedOrder);
  const z = await JSZip.loadAsync(zip, { base64: true, checkCRC32: true });
  const data = new Map();
  for (const [name, expected] of Object.entries(report.packageSHA256)) {
    const src = z.file(name);
    requireEvidence(src, '交付包缺少 ' + name);
    const bytes = await src.async('uint8array');
    requireEvidence(hash(bytes) === expected, '交付文件摘要不符 ' + name);
    data.set(name, bytes);
  }
  const get = (key) => decode(data.get(key));
  const profile = JSON.parse(get('profile.json'));
  requireEvidence(profile.stage === report.stage && profile.order === expectedOrder &&
    profile.id === report.artwork.designId && profile.profile.tag === report.artwork.tag,
  '板号或设计标识与交付记录不符');
  const pcb = get('EDA/pcb/EDGE-' + report.order + '-01.epcb2');
  const bom = get('参考底板-BOM.tsv');
  const pnp = get('参考底板-坐标.tsv');
  const board = readSavedBoard(pcb);
  const seen = new Set();
  for (const [ref, pads] of Object.entries(exported.pads)) {
    for (const [n, , , net] of pads) {
      const key = ref + '.' + n;
      requireEvidence(!seen.has(key) && board.fileNets.has(key) && board.fileNets.get(key) === net,
        '独立导出与交付工程焊盘不符 ' + key);
      seen.add(key);
    }
  }
  requireEvidence(seen.size === board.fileNets.size && exported.ratlines === report.ratlines &&
    exported.pcbDrcGroups === report.pcbDrcGroups &&
    hash(Uint8Array.from(exported.bom)) === manifest['参考底板-BOM.tsv'] &&
    hash(Uint8Array.from(exported.pnp)) === manifest['参考底板-坐标.tsv'],
  '独立导出的两张表、网络或检查记录与交付包不一致');
  requireEvidence(reader.sample === id && reader.version === release && reader.sourceUnchanged === true &&
    reader.locate.selected === true && reader.locate.ref === 'J1' && board.traces === report.traces &&
    board.pads.size === report.pads && board.refs.size === report.positions, '专业版回读记录不符');
  for (const [role, order] of [
    ['matching', expectedOrder],
    ['mismatch', expectedOrder === 'GV' ? 'VG' : 'GV'],
  ]) {
    const saved = reader[role];
    const marking = pins[order].join(' ');
    const actual = checkSavedBoard(pcb, references[order], marking);
    const expected = role === 'mismatch' ? 'POWER_HOLD' : draft ? 'UNROUTED' : 'PCB_MATCH';
    requireEvidence(saved?.liveCheck === true && saved.order === order && saved.reason === expected &&
      saved.padsMatched === actual.matched && saved.ratlines === report.ratlines &&
      saved.pcbDrcGroups === report.pcbDrcGroups && saved.hardwareTested === false &&
      saved.releaseAuthorized === false && saved.links?.length === 4 && actual.j1.every((p, i) => {
        const link = saved.links[i];
        return link.pin === p.pin && link.actual === p.net && link.padNet === p.net &&
          link.expected === p.want && link.exact === p.exact;
      }), role + ' 的 J1 回读、布线状态或焊盘不一致');
  }
  const materials = table(bom, 'bom').byRef;
  const locations = table(pnp, 'pnp').byRef;
  const rows = [];
  requireEvidence(board.refs.size === materials.size && board.refs.size === locations.size,
    'PCB、BOM 与坐标的位号数不相等');
  for (const [ref, footprint] of board.refs) {
    const item = materials.get(ref);
    const pos = locations.get(ref);
    requireEvidence(item?.sku && pos && footprint.title === item.fp && item.fp === pos.fp,
      ref + ' 缺行、原始编号为空或封装不同');
    rows.push({ ref, sku: item.sku, vendor: item.vendor, fp: item.fp,
      bomLine: item.line, pnpLine: pos.line, x: pos.x, y: pos.y, side: pos.side, smd: pos.smd });
  }
  const j1 = rows.find((r) => r.ref === 'J1');
  requireEvidence(j1 && j1.smd === false, '没有可核实的四针接口 J1');
  return {
    id, pcb, references, traces: board.traces,
    summary: {
      j1, rows,
      tag: profile.profile.tag, stage: profile.stage, order: profile.order,
      bom: hash(data.get('参考底板-BOM.tsv')), pnp: hash(data.get('参考底板-坐标.tsv')),
      pcb: hash(data.get('EDA/pcb/EDGE-' + report.order + '-01.epcb2')),
      ratlines: report.ratlines, pcbDrcGroups: report.pcbDrcGroups,
    },
  };
}

export function compare(pack, markings) {
  const order = readLegends(markings).order;
  const check = checkSavedBoard(pack.pcb, pack.references[order], markings);
  return {
    ...pack.summary, code: check.code, matched: check.matched,
    pins: check.j1, markings, hardwareTested: false, orderChecked: order,
    traces: check.traces, liveCheck: false, releaseAuthorized: false,
  };
}

// All seven references are engineering sample positions. This is neither a feeder
// map nor a purchase order. Keep physical markings independent of the bag label.
export function trace(pack, { count, markings, sku }) {
  requireEvidence(qtyValid(count), '板数必须为 1 到 1000000 的整数');
  const file = compare(pack, markings);
  const holds = [];
  if (file.code !== 'FILE_MATCH') holds.push(file.code);
  if (typeof sku !== 'string' || !sku.trim()) holds.push('NEED_PART');
  else if (sku.trim() !== file.j1.sku) holds.push('PART_HOLD');
  const items = new Map();
  for (const { sku: original, vendor, fp, ref } of file.rows) {
    const key = JSON.stringify([vendor, original, fp]);
    if (!items.has(key)) items.set(key, { vendor, sku: original, fp, refs: [], quantity: 0 });
    const item = items.get(key);
    item.refs.push(ref);
    item.quantity += count;
  }
  const partIssue = holds.some((code) => ['PART_HOLD', 'POWER_HOLD', 'NEED_PART'].includes(code));
  return {
    schema: 'edgedesk.sample-review/1', sample: pack.id,
    state: holds.length ? 'HOLD' : 'REVIEW_ONLY', holds, count,
    received: typeof sku === 'string' ? sku.trim() : '', affectedJ1: partIssue ? count : 0,
    demand: [...items.values()], file,
    note: '按原始样例 BOM 逐位号统计，板数和领料是模拟输入。飞线与 DRC 为专业版存档。需另核实物与装配工艺。',
  };
}
