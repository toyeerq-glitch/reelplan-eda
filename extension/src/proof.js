// A JSON report alone cannot prove which open files were checked.
// Compare the five user-selected originals locally, then describe only the saved record.
import { pins } from './intent.js';
import { hash } from './hash.js';
const suffixes = ['eprj3', 'epcb2', 'esch2', 'ecfg', 'evar'];
const ext = (name) => name.split('.').at(-1).toLowerCase();
const hex = (s) => typeof s === 'string' && /^[a-f0-9]{64}$/.test(s);
export function inspectReport(r, order) {
  if (!['GV', 'VG'].includes(order)) throw Error('先核对实物脚序');
  if (
    !r ||
    typeof r !== 'object' ||
    !['GV', 'VG'].includes(r.order) ||
    !['layout', 'routed'].includes(r.stage) ||
    !r.sourceSHA256 ||
    !Array.isArray(r.pin1To4) ||
    !Number.isInteger(r.ratlines) ||
    r.ratlines < 0 ||
    !Number.isInteger(r.pcbDrcGroups) ||
    r.pcbDrcGroups < 0 ||
    typeof r.version !== 'string'
  )
    throw Error('请选择 verify.py 输出的原始 report.json');
  const names = Object.keys(r.sourceSHA256);
  if (
    names.length !== 5 ||
    !suffixes.every((s) => names.some((name) => ext(name) === s)) ||
    names.some(
      (k) => !hex(r.sourceSHA256[k]) || !/^[-\w./]+$/.test(k) || k.startsWith('/') || k.includes('..')
    )
  )
    throw Error('报告中的五份工程文件摘要不完整');
  if (JSON.stringify(r.pin1To4) !== JSON.stringify(pins[order]) || r.order !== order)
    throw Error('报告脚序与所选实物不一致，停止核对');
  if (r.stage === 'layout' || r.status === 'LAYOUT_ONLY')
    throw Error('这是一份布局记录，仍有 ' + r.ratlines + ' 条飞线。不能用于打样。');
  const passed =
    r.status === 'CHECKED_IN_EDA' &&
    r.pads === 58 &&
    r.physicalPads === 58 &&
    r.connectedPins === 30 &&
    r.noConnect === 28 &&
    r.positions === 7 &&
    r.widthMm === 76.2 &&
    r.heightMm === 55.88 &&
    r.schDrc === 0 &&
    r.pcbDrcGroups === 0 &&
    r.ratlines === 0 &&
    r.bottomGndFills === 1 &&
    r.hardwareTested === false &&
    r.releaseAuthorized === false &&
    ['.epcb2', '.esch2', '.ecfg'].every((k) => r.format?.[k]?.warning === 0 && r.format[k].error === 0);
  if (!passed) throw Error('报告缺少新版焊盘检查，或仍有待处理项。请用最新脚本重跑。');
  return names;
}
export async function pairFiles(r, order, files) {
  const names = inspectReport(r, order);
  const docs = Array.from(files).filter((f) => suffixes.includes(ext(f.name)));
  if (docs.length !== 5) throw Error('请选择解压包中的 EDA 文件夹，应只有一个完整工程');
  for (const name of names) {
    const f = docs.find((f) => f.webkitRelativePath.split('/').slice(1).join('/') === name);
    if (!f || f.size > 20e6 || hash(new Uint8Array(await f.arrayBuffer())) !== r.sourceSHA256[name])
      throw Error(name + ' 与复核记录不一致，请重新检查工程');
  }
  return docs.length;
}
