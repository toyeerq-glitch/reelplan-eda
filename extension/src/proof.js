// A JSON report alone cannot prove which open files were checked.
// Compare the five EDA originals or all 25 exported sources locally. Never claim live state.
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
    typeof r.version !== 'string' ||
    !/^\d+\.\d+\.\d+(?:[.\-+][\w.-]+)?$/.test(r.version)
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
    Number.isInteger(r.traces) &&
    r.traces > 0 &&
    r.bottomGndFills === 1 &&
    r.hardwareTested === false &&
    r.releaseAuthorized === false &&
    ['.epcb2', '.esch2', '.ecfg'].every((k) => r.format?.[k]?.warning === 0 && r.format[k].error === 0);
  if (!passed) throw Error('报告缺少新版焊盘检查，或仍有待处理项。请用最新脚本重跑。');
  const bundle = r.packageSHA256;
  if ('artwork' in r || 'checkedFiles' in r || 'packageSHA256' in r) {
    const a = r.artwork;
    if (
      !a ||
      a.matched !== true ||
      r.checkedFiles !== 25 ||
      a.skinFrames !== 12 ||
      !Number.isInteger(a.pixels) ||
      a.pixels < 1 ||
      a.pixels > 256 ||
      !Number.isInteger(a.silkRuns) ||
      a.silkRuns < 1 ||
      a.silkRuns > a.pixels ||
      !['default', 'personal'].includes(a.rhythm) ||
      typeof a.designId !== 'string' ||
      !/^[a-f0-9]{12}$/.test(a.designId) ||
      typeof a.tag !== 'string' ||
      !/^[A-Z0-9-]{1,8}$/.test(a.tag)
    ) {
      throw Error('图案、文件或节奏记录不完整，请重新复核。');
    }
    // Old reports did not store non-EDA digests. These can only be paired with the EDA subdirectory.
    if ('packageSHA256' in r) {
      const required = [
        ...names.map((n) => 'EDA/' + n),
        'profile.json',
        '先读我.md',
        '采购和装配.csv',
        '逐脚接线.tsv',
        '参考底板-BOM.tsv',
        '参考底板-坐标.tsv',
        '实物对照-原尺寸.html',
        '首板点亮记录.html',
        'LICENSE.txt',
        'verify/verify.py',
        'verify/review.js',
        'verify/docio.py',
        ...[
          'boot.py',
          'code.py',
          'device.py',
          'oled.py',
          'packets.py',
          'rhythm.py',
          'skin.bin',
          'rhythm.bin',
        ].map((n) => 'CIRCUITPY/' + n),
      ];
      if (
        !bundle ||
        Object.keys(bundle).length !== required.length ||
        required.some((n) => !hex(bundle[n])) ||
        names.some((n) => r.sourceSHA256[n] !== bundle['EDA/' + n])
      ) {
        throw Error('定制包的 25 份文件摘要缺失或与工程冲突。');
      }
      return required;
    }
  }
  return names;
}
export async function pairFiles(r, order, files) {
  const names = inspectReport(r, order);
  const full = !!r.packageSHA256;
  const root = full ? '解压后的工程包根目录' : '解压包中的 EDA 文件夹';
  const docs = new Map();
  let top;
  const wanted = new Set(names);
  for (const file of Array.from(files)) {
    const parts = (file.webkitRelativePath || '').split('/');
    const base = parts.shift(),
      rel = parts.join('/');
    if (!rel || !base || (top && top !== base)) throw Error('请只选择一个' + root);
    top = base;
    if (!wanted.has(rel)) {
      if ((!full || rel.startsWith('EDA/')) && suffixes.includes(ext(file.name)))
        throw Error('目录里出现其他工程文件，请只选择一个' + root);
      if (full && rel.startsWith('CIRCUITPY/')) throw Error('固件目录有额外文件，请用原始解压包复核');
      continue;
    }
    if (docs.has(rel)) throw Error('文件重名，请选择一个' + root);
    docs.set(rel, file);
  }
  if (docs.size !== names.length)
    throw Error('请选择' + root + '，应包含 ' + names.length + ' 份原始文件');
  const sums = full ? r.packageSHA256 : r.sourceSHA256;
  for (const name of names) {
    const f = docs.get(name);
    if (!f || f.size > 20e6) throw Error('文件缺失或过大，请检查 ' + name);
    const bytes = new Uint8Array(await f.arrayBuffer());
    if (hash(bytes) !== sums[name]) throw Error(name + ' 与复核记录不一致，请重新检查工程');
    if (full && name === 'profile.json') {
      const cfg = JSON.parse(new TextDecoder().decode(bytes));
      if (
        cfg.id !== r.artwork.designId ||
        cfg.profile?.tag !== r.artwork.tag ||
        cfg.order !== order ||
        cfg.stage !== 'routed' ||
        cfg.schema !== 'edgedesk.design/1' ||
        (cfg.rhythm ? 'personal' : 'default') !== r.artwork.rhythm
      )
        throw Error('报告中的设计、脚序或节奏与 profile.json 不一致。');
    }
  }
  return docs.size;
}
