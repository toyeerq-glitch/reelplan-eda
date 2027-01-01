import { digest } from './hash.js';
import { stepState, routeStatus } from './tasks.js';
import {
  readExerciseEvidence,
  planeAction,
  protectedPlaneIssue,
  untouchedNets,
} from './lesson-evidence.js';
// Bounded ED-01A checks. Numeric layer identifiers are not a physical stack order.
export const LESSON_MM = [
  0.035, 0.0764, 0.0152, 0.6, 0.0152, 0.0918, 0.0152, 0.6, 0.0152, 0.0764, 0.035,
];
export const FOUR_MM = [0.035, 0.2104, 0.0152, 1.065, 0.0152, 0.2104, 0.035];
export const LAYER_IDS = [1, 15, 16, 17, 18, 2];
export const ROLES = [
  ['屏幕通信', 'SCL + SDA', '从 J1 的第 3、4 脚，找到屏幕的时钟线和数据线。'],
  ['地平面', 'GND', '观察哪些通孔接地，哪些孔的周围留有一圈间隙。'],
  ['按键 A', 'KEY_A', '跟着按键 A 的信号，找到它连接的主控引脚。'],
  ['电源平面', '3V3', '沿 J1 的电源脚，观察 3.3 V 怎样连到电容和上拉电阻。'],
  ['地平面', 'GND', '对照第 2 层。两层都是地，检查两处填铜是否齐全。'],
  ['按键 B', 'KEY_B', '切到焊接面，找到按键 B 的走线。留意正反面的左右关系。'],
];
const sorted = (list) => list.slice().sort((a, b) => a - b);
const matches = (arr, expect) =>
  arr.length === expect.length && arr.every((x, i) => x === expect[i]);

export function inspectLayers({
  enabled,
  stack,
  lines,
  pours,
  copper,
  exercise = null,
  tags = [],
  excess = 0,
  rules = null,
  checks = [],
  unsupported = {},
}) {
  const physical = stack.layers.filter((x) => ['dielectric', 'copper'].includes(x.kind));
  const order = physical.filter((x) => x.kind === 'copper').map((x) => x.layerId);
  const notes = [];
  const six = enabled.length === 6 || order.length === 6;
  const four = !six && (enabled.length === 4 || order.length === 4);
  const expected = six ? LAYER_IDS : four ? [1, 15, 16, 2] : [1, 2];
  const mmRef = six ? LESSON_MM : four ? FOUR_MM : [0.035, 1.51, 0.035];
  if (
    !matches(sorted(enabled), sorted(expected)) ||
    !matches(order, expected) ||
    physical.length !== 2 * expected.length - 1 ||
    physical.some(
      (x, i) =>
        x.kind !== (i % 2 ? 'dielectric' : 'copper') ||
        !Number.isFinite(x.zIndex) ||
        !(x.thickness > 0 && Number.isFinite(x.thickness)) ||
        (i > 0 && physical[i - 1].zIndex >= x.zIndex)
    )
  ) {
    notes.push(
      '已启用 ' +
        enabled.length +
        ' 个铜层，物理叠层读到 ' +
        order.length +
        ' 个。请到图层管理器核对层序和介质。'
    );
  }
  const factor = stack.unit === 'mil' ? 0.0254 : stack.unit === 'mm' ? 1 : 0;
  const mm = physical.map((x) => x.thickness * factor);
  if (
    !factor ||
    ((six || four || exercise) &&
      (mm.length !== mmRef.length ||
        mm.some(
          (v, i) => !Number.isFinite(v) || Math.abs(v - mmRef[i]) > (exercise ? 0.002 : 0.0001)
        )))
  )
    notes.push('厚度与教学参考不同。按板厂实际工艺逐层复核，不能据此推断阻抗。');
  const validStack = notes.length === 0;
  const planes = six
    ? [
        [15, 'GND'],
        [17, '3V3'],
        [18, 'GND'],
      ]
    : four
      ? [
          [15, 'GND'],
          [16, '3V3'],
        ]
      : [[2, 'GND']];
  const ground =
    pours.length === planes.length &&
    copper.length === planes.length &&
    new Set(copper).size === copper.length &&
    new Set(pours.map((p) => p.id)).size === pours.length &&
    planes.every(([id, net]) =>
      pours.some((p) => p.layer === id && p.net === net && p.id && copper.includes(p.id))
    );
  if (!ground && exercise && !four && !six) notes.push('请核查 L2 原有 GND 的边界和实际填充。');
  if (!ground && six) notes.push('请核查第 2、5 层 GND 和第 4 层 3V3 的铺铜网络与实际填充。');
  if (!ground && four) notes.push('请核查 L2 的 GND 和 L3 的 3V3 是否有正确的覆铜网络和填充。');
  const required = [
    [1, 'SCL', 6],
    [1, 'SDA', 5],
    [six ? 16 : 1, 'KEY_A', 3],
    [six || four ? 2 : 1, 'KEY_B', 5],
  ];
  if (exercise) {
    if (!four && !six) required.push([1, '3V3'], [2, 'GND']);
    if (
      lines.some(([l, n]) => !required.some(([id, net]) => l === id && n === net)) ||
      required.some(([id, n]) => !lines.some(([l, name]) => l === id && name === n))
    )
      notes.push('检查是否有走错层、缺少或额外的网络。各信号应留在本题指定的层。');
  } else if (six || four) {
    if (
      lines.length !== 19 ||
      !required.every(([id, n, k]) => lines.filter(([l, x]) => l === id && x === n).length === k)
    )
      notes.push(
        six
          ? '教学走线已变化。核查顶层屏幕信号、第 3 层按键 A 和底层按键 B。'
          : '核查顶层屏幕信号、按键 A 和底层按键 B。'
      );
  }
  let detail = {};
  if (exercise) {
    const rightCopy =
      tags.length === 1 &&
      tags[0] === exercise.tag &&
      enabled.length === exercise.layers &&
      order.length === exercise.layers;
    const untouched = !rules || untouchedNets(lines, exercise);
    const planeIssue = rules ? protectedPlaneIssue(exercise.layers, pours, checks, order) : '';
    const failed = checks.find((p) => !p.ok);
    const route = routeStatus(lines, exercise);
    const targetWidths = lines.filter(([, net]) => net === exercise.net).map((l) => l[6]);
    const widthMil = targetWidths.length ? Math.min(...targetWidths) : null;
    const minWidth =
      lines.length && lines.every((l) => Number.isFinite(l[6]))
        ? Math.min(...lines.map((l) => l[6]))
        : null;
    const hint = !rightCopy
      ? '请打开带 ' +
        exercise.tag +
        ' 丝印的 ' +
        exercise.layers +
        ' 层正片实训副本。完整参考板不代替作业。'
      : !validStack
        ? notes[0]
        : rules && !rules.matched
          ? '设计规则或网络规则与本题基准不同。请核对规则设置，必要时在新的练习副本中重做。'
          : !untouched
            ? '本题以外的网络走线也变了。请对照新练习，只修改本题目标网络。'
            : excess
              ? '检测到额外过孔、圆弧或其他范围外图元。请在练习副本里只使用直线段、原通孔焊盘和指定覆铜。'
              : minWidth !== null && minWidth < 9.999
                ? '有走线低于本题 10 mil 下限。请检查线宽，按示例用 14 mil 重画。'
                : planeIssue ||
                  (failed ? planeAction(failed) : stepState(exercise, lines, pours, copper));
    if (hint && !notes.includes(hint)) notes.unshift(hint);
    detail = {
      exercise: exercise.layers,
      rightCopy,
      hint,
      traceCount: lines.length,
      route,
      widthMil,
      minimumWidthMil: minWidth,
      otherNetsUnchanged: untouched,
      otherPlanesUnchanged: rules ? !planeIssue : null,
      validStack,
      rules,
      unsupported,
      layersUsed: [
        ...new Set(
          lines.filter(([, net]) => net === exercise.net).map((l) => order.indexOf(l[0]) + 1)
        ),
      ].sort(),
      planes: pours.map((p) => ({
        layer: order.indexOf(p.layer) + 1,
        net: p.net,
        filled: checks.find((e) => e.id === p.id)?.actualFill ?? copper.includes(p.id),
      })),
      planeEvidence: pours.map((p) => {
        const entry = checks.find((x) => x.id === p.id);
        const { id, ...publicCheck } = entry || {
          net: p.net,
          ok: false,
          reason: 'empty',
          contacts: [],
          missing: [],
        };
        return { layer: order.indexOf(p.layer) + 1, ...publicCheck };
      }),
      geometryDigest: digest([lines, pours, copper, tags, excess, checks]),
    };
  }
  return {
    copperLayers: enabled.length,
    physicalLayers: order.length,
    order,
    ground,
    notes,
    thicknessMm: mm.map((x) => Number(x.toFixed(6))),
    lab: six || four,
    ...detail,
    impedanceValidated: false,
  };
}
export async function readStack(api, exercise = null) {
  if (!api.pcb_Layer?.getStackup || !api.pcb_Layer?.getAllLayers)
    throw Error('专业版没有返回物理叠层，未完成检查。请更新专业版或重新打开 PCB。');
  const enabled = (await api.pcb_Layer.getAllLayers())
    .filter((x) => x.type === 'SIGNAL' && x.layerStatus === 1)
    .map((x) => x.id);
  const stack = await api.pcb_Layer.getStackup();
  if (!Array.isArray(stack?.layers)) throw Error('未取得实际叠层，请重新打开 PCB。');
  const rows = enabled.length === 2 && !exercise ? [] : await api.pcb_PrimitiveLine.getAll();
  if (rows.length > 1000) throw Error('超出教学范围，请选择 ED-01A 练习副本。');
  const lines = rows.map((x) => [
    x.getState_Layer(),
    x.getState_Net(),
    ...(exercise
      ? [
          x.getState_StartX(),
          x.getState_StartY(),
          x.getState_EndX(),
          x.getState_EndY(),
          x.getState_LineWidth(),
        ]
      : []),
  ]);
  const pours = (await api.pcb_PrimitivePour.getAll()).map((p) => ({
    id: p.getState_PrimitiveId(),
    net: p.getState_Net(),
    layer: p.getState_Layer(),
  }));
  const poured = await api.pcb_PrimitivePoured.getAll();
  if (!exercise)
    return inspectLayers({
      enabled,
      stack,
      lines,
      pours,
      copper: poured.map((c) => c.getState_PourPrimitiveId()),
    });
  const evidence = await readExerciseEvidence(api, exercise, pours, poured, enabled);
  const labels = await api.pcb_PrimitiveString.getAll(3);
  if (labels.length > 80) throw Error('请选择本项目练习板。');
  const tags = [];
  for (const s of labels) {
    const tag = await api.pcb_PrimitiveString.get(s.getState_PrimitiveId());
    if (tag?.getState_Layer() === 3 && /^EDU-0[246]$/.test(tag.getState_Text()))
      tags.push(tag.getState_Text());
  }
  return inspectLayers({ enabled, stack, lines, pours, exercise, tags, ...evidence });
}
