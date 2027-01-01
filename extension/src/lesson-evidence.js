import { digest } from './hash.js';
import { planeCheck } from './plane-check.js';

// Baselines measured through Pro 4.1.148 from the newly generated EDU files.
// A different profile calls for review, even if its name was left unchanged.
// No config or user-defined net names are copied into the public report.
const templateDigests = {
  two: 'e712f9990c655ccc5975f2578a8e8d869f86bb299a90670c1a6eb76ecfbe5acf',
  multi: '5e458e7e71a3f7654b5a8f7ea1444a1a53c4fe2ea99c48c2cc97d1b80f859a01',
};
const netDigest = '740949f7accc79c038d1e1d5eb8aee64ce1b496eb2577de3640a54a4b2ccd611';
export function inspectRules(profile, nets, n) {
  const name = n === 2 ? 'Two Layers Board' : 'Multiple Layers Board';
  if (!profile?.config || !Array.isArray(nets) || nets.length > 100)
    throw Error('无法核对练习的设计规则。请在专业版重新打开 PCB。');
  const configuration = digest(profile.config);
  const assignment = digest(
    nets.slice().sort((a, b) => (a.name === b.name ? 0 : a.name < b.name ? -1 : 1))
  );
  return {
    configuration,
    assignment,
    expected: name,
    matched:
      profile.name === 'JLCPCB Capability(' + name + ')' &&
      configuration === templateDigests[n === 2 ? 'two' : 'multi'] &&
      assignment === netDigest,
  };
}
const otherNets = {
  2: '6dde3c344edb6e7274be7c24db7546ab82aeb323300b43d818eab06eee02f878',
  4: '78f119416cf04427c49b9f1afd0e7e42cd64755992701b27b665f1a8e79a01d6',
  6: 'b5566bb188c51ac5fa9b2f8f17f6870ddb258d950f10f71515a1818522d0636a',
};
export function untouchedNets(lines, task) {
  const retained = lines
    .filter(([, net]) => net !== task.net)
    .map(([l, net, x, y, u, v, w]) => [
      l,
      net,
      ...[
        [x, y],
        [u, v],
      ].sort(),
      w,
    ])
    .sort();
  return digest(retained) === otherNets[task.layers];
}
// Pro may reopen an ARC sweep as 90.00000000000023 instead of
// 90.00000000000011. Stabilize only angle precision, never coordinates,
// widths, counts, nets, layers, fill modes or rule configuration.
function stableArc(a) {
  if (!Array.isArray(a)) return a;
  return a.map((v, i) =>
    Array.isArray(v)
      ? stableArc(v)
      : a[i - 1] === 'ARC' && Number.isFinite(v)
        ? Number(v.toFixed(9))
        : v
  );
}
export function inspectPlane(fill, owner) {
  if (
    !owner ||
    !fill ||
    owner.layer !== fill.layer ||
    owner.net !== fill.net ||
    owner.id !== fill.parent
  )
    return null;
  const check = planeCheck(owner.net, owner.style, owner.boundary, fill.parts);
  const exact = fill.parts.map((part) => ({ ...part, path: stableArc(part.path) }));
  const actualFill = fill.parts.some(
    (part) => part.fill === true && Array.isArray(part.path) && part.path.length > 0
  );
  return { ...check, actualFill, geometryDigest: digest([owner.boundary, owner.style, exact]) };
}
export function planeAction(plane) {
  if (plane.reason === 'empty') return '已有覆铜边框，但没有可用填充。请重建覆铜再查。';
  if (plane.reason === 'contacts' && plane.missing.length)
    return (
      plane.net +
      ' 还缺少 ' +
      plane.missing.join('、') +
      ' 的接入证据。请核对覆铜边界和热焊盘，重建后再查。'
    );
  if (plane.reason === 'narrow')
    return (
      plane.net +
      ' 孔间采样覆盖仅 ' +
      plane.coveragePct +
      '%。本题要求至少 60%，请扩展整片覆铜后重建。'
    );
  if (plane.reason === 'stale') return '填充与当前边界不一致，请重建覆铜。';
  return (
    '请检查 ' + plane.net + ' 的实心覆铜。仅支持单个铜面，孤岛、网格及不能识别的轮廓请人工复核。'
  );
}
export async function readExerciseEvidence(api, task, pours, poured, enabled) {
  if (pours.length > 12 || poured.length > 12) throw Error('覆铜数量超出本题范围。');
  const rules = inspectRules(
    await api.pcb_Drc.getCurrentRuleConfiguration(),
    await api.pcb_Drc.getNetRules(),
    task.layers
  );
  const copper = [],
    checks = [],
    seen = new Set();
  for (const owner of pours) {
    const contour = await api.pcb_PrimitivePour.get(owner.id);
    if (!contour) throw Error('未读到当前覆铜边框，请重建后再查。');
    owner.boundary = contour.getState_ComplexPolygon()?.getSource();
    owner.style = contour.getState_PourFillMethod();
  }
  for (const item of poured) {
    const c = await api.pcb_PrimitivePoured.get(item.getState_PrimitiveId());
    if (!c) throw Error('未读到已有填充，请重建后再查。');
    const id = c.getState_PourPrimitiveId(),
      owner = pours.find((p) => p.id === id);
    if (!id || !owner || seen.has(id))
      throw Error('本题仅支持正片信号层上的一对一覆铜边框与填充。');
    seen.add(id);
    const parts = c.getState_PourFills();
    if (!Array.isArray(parts) || parts.length > 160)
      throw Error('当前覆铜格式超出这道练习，请退回教学副本。');
    const check = inspectPlane(
      {
        parent: id,
        net: c.getState_Net(),
        layer: c.getState_Layer(),
        parts: parts.map((p) => ({
          lineWidth: p.lineWidth,
          fill: p.fill,
          path: p.path?.getSource?.(),
        })),
      },
      owner
    );
    if (!check) throw Error('填充与边框的层或网络不同，请重新铺铜。');
    if (check.ok) copper.push(id);
    checks.push({ id, ...check });
  }
  const count = async (kind) => {
    const primitive = api['pcb_Primitive' + kind];
    if (!primitive?.getAll) throw Error('无法核对额外图元，当前专业版不支持本题检查。');
    const list = await primitive.getAll();
    if (!Array.isArray(list) || list.length > 1100) throw Error('图元数量超出教学范围。');
    if (kind === 'Pad') return Math.abs(list.length - 58);
    if (kind === 'Polyline') return list.filter((x) => enabled.includes(x.getState_Layer())).length;
    return list.length;
  };
  const unsupported = {};
  for (const kind of ['Via', 'Arc', 'Fill', 'Region', 'Polyline', 'Pad'])
    unsupported[kind] = await count(kind);
  return {
    rules,
    copper,
    checks,
    unsupported,
    excess: Object.values(unsupported).reduce((v, k) => v + k, 0),
  };
}
