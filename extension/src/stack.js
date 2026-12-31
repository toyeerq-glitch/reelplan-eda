// Bounded ED-01A checks. Numeric layer identifiers are not a physical stack order.
export const LESSON_MM = [
  0.035, 0.0764, 0.0152, 0.6, 0.0152, 0.0918, 0.0152, 0.6, 0.0152, 0.0764, 0.035,
];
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

export function inspectLayers({ enabled, stack, lines, pours, copper }) {
  const physical = stack.layers.filter((x) => ['dielectric', 'copper'].includes(x.kind));
  const order = physical.filter((x) => x.kind === 'copper').map((x) => x.layerId);
  const notes = [];
  const six = enabled.length === 6 || order.length === 6;
  const expected = six ? LAYER_IDS : [1, 2];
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
    (six && mm.some((v, i) => !Number.isFinite(v) || Math.abs(v - LESSON_MM[i]) > 0.0001))
  )
    notes.push('厚度与教学参考不同。按板厂实际工艺逐层复核，不能据此推断阻抗。');
  const planes = six
    ? [
        [15, 'GND'],
        [17, '3V3'],
        [18, 'GND'],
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
  if (!ground && six) notes.push('请核查第 2、5 层 GND 和第 4 层 3V3 的铺铜网络与实际填充。');
  if (six) {
    const desired = [
      [1, 'SCL', 6],
      [1, 'SDA', 5],
      [16, 'KEY_A', 3],
      [2, 'KEY_B', 5],
    ];
    if (
      lines.length !== 19 ||
      !desired.every(([id, n, k]) => lines.filter(([l, x]) => l === id && x === n).length === k)
    )
      notes.push('教学走线已变化。核查顶层屏幕信号、第 3 层按键 A 和底层按键 B。');
  }
  return {
    copperLayers: enabled.length,
    physicalLayers: order.length,
    order,
    ground,
    notes,
    thicknessMm: mm.map((x) => Number(x.toFixed(6))),
    lab: six,
    impedanceValidated: false,
  };
}
export async function readStack(api) {
  if (!api.pcb_Layer?.getStackup || !api.pcb_Layer?.getAllLayers)
    throw Error('专业版没有返回物理叠层，未完成检查。请更新专业版或重新打开 PCB。');
  const enabled = (await api.pcb_Layer.getAllLayers())
    .filter((x) => x.type === 'SIGNAL' && x.layerStatus === 1)
    .map((x) => x.id);
  const stack = await api.pcb_Layer.getStackup();
  if (!Array.isArray(stack?.layers)) throw Error('未取得实际叠层，请重新打开 PCB。');
  const lines =
    enabled.length === 2
      ? []
      : (await api.pcb_PrimitiveLine.getAll()).map((x) => [x.getState_Layer(), x.getState_Net()]);
  const pours = (await api.pcb_PrimitivePour.getAll()).map((p) => ({
    id: p.getState_PrimitiveId(),
    net: p.getState_Net(),
    layer: p.getState_Layer(),
  }));
  const copper = (await api.pcb_PrimitivePoured.getAll()).map((c) => c.getState_PourPrimitiveId());
  return inspectLayers({ enabled, stack, lines, pours, copper });
}
