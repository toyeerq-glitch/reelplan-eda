import JSZip from 'jszip';
import { personalize, encodeGrid, grid } from '../src/motif.js';
import { configuration, pins, validateProfile } from '../src/intent.js';
import { hash, digest } from '../src/hash.js';
import { encodeModel, renderSkin } from './display.js';
import { guide, parts } from './manual.js';
import { bringup, padSheet } from './bringup.js';
import { paper } from './paper.js';

const utf8 = new TextEncoder();
let cache, source;
async function getAssets(assets) {
  if (!cache || source !== assets.packed) {
    source = assets.packed;
    cache = JSZip.loadAsync(source, { base64: true, checkCRC32: true });
  }
  return cache;
}
function trusted(assets, order, stage) {
  if (stage === 'six' || stage === 'four') return assets[stage][order].sourceSHA256;
  if (stage === 'layout') return assets.layouts[order];
  if (stage === 'routed') return assets.evidence[order].sourceSHA256;
  throw Error('未知底板');
}
export async function boardSource(assets, order, stage = 'routed') {
  if (!['GV', 'VG'].includes(order) || !['layout', 'routed', 'four', 'six'].includes(stage))
    throw Error('未支持的工程样例');
  const archive = await getAssets(assets);
  const file = 'pcb/EDGE-' + order + '-01.epcb2';
  const value = await archive.file(stage + '/' + order + '/' + file).async('string');
  const expected = trusted(assets, order, stage);
  if (hash(value) !== expected[file]) throw Error('参考工程已变更');
  return value;
}
export async function proof(assets, order, which) {
  if (!['GV', 'VG'].includes(order) || !['schematic', 'preview', 'pcb'].includes(which))
    throw Error('未知参考图');
  const repo = await getAssets(assets);
  return (
    'data:image/png;base64,' +
    (await repo.file('evidence/' + order + '/' + which + '.png').async('base64'))
  );
}
export function receipt(input, assets) {
  const spec = configuration(input);
  return digest([spec, assets.evidence[spec.order].sourceSHA256, 'layout-v1']);
}
export function permit(input, assets, stage) {
  const spec = configuration(input);
  if (!['layout', 'routed'].includes(stage)) throw Error('未知工程阶段');
  if (stage === 'routed' && (input.accept !== true || input.reviewId !== receipt(input, assets)))
    throw Error('请本人核对当前布局并确认。定制或脚序改变后请重新确认。');
  return spec;
}
// Both exports go through the same source checks and silk personalization.
async function designFiles(spec, assets, stage) {
  const { id, order, profile } = spec;
  const source = await getAssets(assets);
  const prefix = stage + '/' + order + '/';
  const entries = {};
  const file = (name) => source.file(prefix + name);
  const entry = 'EdgeDesk' + order + '.eprj3';
  const index = JSON.parse(await file(entry).async('string'));
  const ids = ['boards', 'schematics', 'sheets', 'pcbs'].map(
    (k) => Object.keys(index.profile[k])[0],
  );
  if (new Set(ids).size !== 4 || ids.some((v) => !/^[a-f0-9]{16}$/.test(v)))
    throw Error('工程目录索引异常');
  const convert = (text) =>
    ids.reduce((s, v) => s.replaceAll(v, hash(v + id + stage).slice(0, 16)), text);
  let edits = 0;
  for (const key of Object.keys(source.files).filter((v) => v.startsWith(prefix))) {
    const path = key.slice(prefix.length);
    let txt = await source.file(key).async('string');
    const expected = trusted(assets, order, stage);
    if (hash(txt) !== expected[path]) throw Error('底板文件与复核记录不符 ' + path);
    if (path === entry) {
      index.name =
        'EdgeDesk-' +
        order +
        '-' +
        profile.tag +
        '-' +
        { layout: 'L', routed: 'R', four: '4L', six: '6L' }[stage] +
        '-' +
        id.slice(0, 5);
      txt = JSON.stringify(index, null, 2) + '\n';
    }
    txt = convert(txt);
    if (path.endsWith('.epcb2')) {
      txt = personalize(txt, profile, id);
      edits++;
      const mainDoc = txt.lastIndexOf('{"type":"DOCHEAD"');
      if (mainDoc < 0) throw Error('未读取到 PCB 主文档');
      if (stage === 'layout' && /"type":"(?:POUR|POURED|VIA|LINE)"/.test(txt.slice(mainDoc)))
        throw Error('布局版检测到铜线');
    }
    entries[path] = txt;
  }
  if (edits !== 1 || Object.keys(entries).length !== 5) throw Error('工程结构不符，已停止导出');
  return { entries, entry, source };
}

// Lessons are independent of the real-screen flow. Never issue confirmation or firmware.
export async function projectSources(input, assets, stage) {
  const spec = ['practice', 'four', 'six', 'two'].includes(stage)
    ? exercise(input, stage)
    : permit(input, assets, stage);
  const { entries, entry } = await designFiles(
    spec,
    assets,
    stage === 'practice' ? 'layout' : stage === 'two' ? 'routed' : stage,
  );
  return { entries, entry, spec };
}

function exercise(input, stage) {
  const profile = validateProfile(input.profile);
  if (input.advanced || input.order != null || input.accept || input.compatible)
    throw Error('练习工程不继承选屏或实物确认，请返回练习。');
  if (['six', 'four', 'two'].includes(stage)) {
    if (!['GV', 'VG'].includes(input.lessonOrder)) throw Error('请选择教学屏幕 GV 或 VG。');
    return {
      profile,
      order: input.lessonOrder,
      id: digest([
        { six: 'ED-6L-v1', four: 'ED-4L-v1', two: 'ED-2L-v1' }[stage],
        profile,
        input.lessonOrder,
      ]).slice(0, 12),
    };
  }
  return { profile, order: 'GV', id: digest(['lesson-v1', profile]).slice(0, 12) };
}

export async function createArchive(input, assets, stage) {
  const spec = permit(input, assets, stage);
  const { id, order, profile } = spec;
  const { entries, entry, source } = await designFiles(spec, assets, stage);
  const out = new JSZip(),
    manifest = {},
    files = {};
  function add(name, value) {
    const bytes = typeof value === 'string' ? utf8.encode(value) : value;
    manifest[name] = hash(bytes);
    out.file(name, bytes, { createFolders: false });
  }
  for (const [path, txt] of Object.entries(entries)) {
    add('EDA/' + path, txt);
    files[path] = manifest['EDA/' + path];
  }
  for (const name of Object.keys(source.files)) {
    if (
      name.startsWith('verify/') ||
      name === 'LICENSE.txt' ||
      (stage === 'routed' && name.startsWith('CIRCUITPY/'))
    )
      add(name, await source.file(name).async('uint8array'));
  }
  if (stage === 'routed') {
    add('CIRCUITPY/skin.bin', renderSkin(profile, id).bytes);
    add('CIRCUITPY/rhythm.bin', encodeModel(spec));
  }
  add('先读我.md', guide(spec, stage, entry));
  add('采购和装配.csv', parts(order));
  const reference = 'evidence/' + order + '/';
  const boardData = JSON.parse(await source.file(reference + 'readback.json').async('string'));
  add('逐脚接线.tsv', padSheet(boardData));
  for (const [k, name] of [
    ['bom', '参考底板-BOM.tsv'],
    ['pnp', '参考底板-坐标.tsv'],
  ])
    add(name, await source.file(reference + k + '.tsv').async('uint8array'));
  if (stage === 'routed') add('首板点亮记录.html', bringup(spec));
  add('实物对照-原尺寸.html', paper(spec));
  add(
    'profile.json',
    JSON.stringify(
      {
        ...spec,
        stage,
        motif: encodeGrid(grid(profile.icon)),
        physicalOrder: pins[order],
        files,
        templateSHA256: assets.evidence[order].sourceSHA256,
        layoutConfirmed: stage === 'routed',
        customProjectReopened: false,
        hardwareTested: false,
        releaseAuthorized: false,
      },
      null,
      2,
    ) + '\n',
  );
  add(
    'SHA256SUMS.txt',
    Object.keys(manifest)
      .sort()
      .map((name) => manifest[name] + '  ' + name)
      .join('\n') + '\n',
  );
  const bytes = await out.generateAsync({
    type: 'uint8array',
    compression: 'DEFLATE',
    compressionOptions: { level: 7 },
  });
  const copy = await JSZip.loadAsync(bytes, { checkCRC32: true });
  for (const [name, sum] of Object.entries(manifest)) {
    if (hash(await copy.file(name).async('uint8array')) !== sum)
      throw Error('复核归档失败 ' + name);
  }
  return {
    bytes,
    id,
    filename: 'EdgeDesk-' + profile.tag + '-' + order + '-' + stage + '-' + id.slice(0, 6) + '.zip',
  };
}
