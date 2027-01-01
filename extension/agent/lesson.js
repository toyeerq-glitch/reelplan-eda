import { hash, digest } from '../src/hash.js';
import { pins, validateProfile, release } from '../src/intent.js';
import { fileText } from '../src/lesson-file.js';
import { checkSavedBoard, readSavedBoard, readLegends } from '../src/self-check.js';
import { compareCarrier } from '../src/carrier.js';
import { portableProject, carrierSources } from '../ui/portable.js';
import { boardSource, projectSources } from '../ui/export.js';

function requireValue(ok, text) {
  if (!ok) throw Error(text);
}
const marks = (k) => pins[k].join(' ');
const sourceOf = (entries, ext) => Object.keys(entries).find((k) => k.endsWith(ext));
export async function makeLesson(assets, stage, order, profile) {
  const input = stage === 'color' ? {} : { profile: validateProfile(profile), lessonOrder: order };
  requireValue(
    (stage === 'color' && order === 'SPI') ||
      (['four', 'six'].includes(stage) && ['GV', 'VG'].includes(order)) ||
      (stage === 'practice' && order === 'GV'),
    '不支持的练习版本。',
  );
  const data =
    stage === 'color'
      ? await carrierSources(assets.carrier)
      : await projectSources(input, assets, stage);
  const file = await portableProject(input, assets, stage);
  const text = await fileText(file.filename, file.bytes);
  const check = await inspect(assets, text, stage === 'color' ? undefined : marks(order));
  requireValue(
    check.code === (stage === 'practice' ? 'LAYOUT_ONLY' : 'FILE_MATCH') && check.matched === 58,
    '导出后重读不一致。',
  );
  const sources = Object.fromEntries(Object.entries(data.entries).map(([k, v]) => [k, hash(v)]));
  const meta = {
    stage,
    order,
    profile: stage === 'color' ? null : profile,
    id: file.id,
    entry: data.entry,
    filename: file.filename,
    archive: hash(file.bytes),
    sources,
    educational: true,
    hardwareTested: false,
  };
  return { entries: data.entries, file, text, check, meta };
}
export async function inspect(assets, text, markings) {
  const board = readSavedBoard(text);
  if (board.refs.has('J2') && !board.refs.has('J1')) {
    requireValue(!markings, '八针 J2 不能套用四针屏标记。请移除四针参数，只比对 ED-02 文件。');
    return compareCarrier(text, (await carrierSources(assets.carrier)).pcb);
  }
  requireValue([2, 4, 6].includes(board.copperLayers), '仅识别本项目二层、四层或六层的单板。');
  if (!markings)
    return {
      code: 'ASK_MARKINGS',
      headline: '还需要四个标记',
      next: '面对屏幕并让排针在上，按从左到右的顺序逐个抄录标记。不清楚就先看资料。',
      liveCheck: false,
      hardwareTested: false,
      releaseAuthorized: false,
    };
  const { order } = readLegends(markings);
  const ref = await boardSource(
    assets,
    order,
    { 2: 'routed', 4: 'four', 6: 'six' }[board.copperLayers],
  );
  return checkSavedBoard(text, ref, markings);
}
export async function propose(assets, source, markings) {
  const before = await inspect(assets, source.text, markings);
  const proposal = { before };
  if (
    !markings ||
    source.meta.stage !== 'six' ||
    before.code !== 'POWER_HOLD' ||
    before.matched !== 56
  )
    return proposal;
  const { order } = readLegends(markings);
  if (
    order === source.meta.order ||
    before.misses
      .map((m) => m.key)
      .sort()
      .join(',') !== 'J1.1,J1.2'
  )
    return proposal;
  // Only an unchanged six-layer reference twin is eligible. Never patch arbitrary files.
  requireValue(
    source.check.code === 'FILE_MATCH' && source.check.wiring,
    '来源不是未改动的教学设计。',
  );
  const code = digest([
    'review-only',
    release,
    source.meta,
    order,
    readLegends(markings).labels,
  ]).slice(0, 12);
  return { ...proposal, code, target: order };
}
export async function compareAgain(assets, source, markings, approval) {
  const p = await propose(assets, source, markings);
  requireValue(
    p.code && approval === p.code,
    '确认码无效或复核目标发生变化。请重新核对来源、脚序和方案。',
  );
  const after = await makeLesson(assets, 'six', p.target, source.meta.profile);
  const follow = await inspect(assets, after.text, markings);
  const a = readSavedBoard(source.text),
    b = readSavedBoard(after.text);
  const changed = [...a.fileNets]
    .filter(([k, v]) => b.fileNets.get(k) !== v)
    .map(([slot, from]) => ({ slot, from, to: b.fileNets.get(slot) }));
  requireValue(
    changed
      .map((x) => x.slot)
      .sort()
      .join(',') === 'J1.1,J1.2' &&
      follow.code === 'FILE_MATCH' &&
      follow.matched === 58 &&
      a.pattern !== b.pattern &&
      a.copperLayers === 6 &&
      b.copperLayers === 6 &&
      [...a.pads].every(([k, v]) => v.geometry === b.pads.get(k)?.geometry) &&
      [...a.refs].every(([k, v]) => v.place === b.refs.get(k)?.place),
    '改版后对照不符，已停止。',
  );
  const boardHash = (meta) => meta.sources[sourceOf(meta.sources, '.epcb2')];
  return {
    after,
    follow,
    before: p.before,
    diff: {
      from: source.meta.order,
      to: after.meta.order,
      fromPcb: boardHash(source.meta),
      toPcb: boardHash(after.meta),
      changedNets: changed,
      changedCopper: true,
      unchangedGeometry: 58,
      unchangedPlacements: 7,
      referenceVariant: true,
      releaseAuthorized: false,
    },
  };
}
