import { digest } from './hash.js';
import {stepState} from './tasks.js';
// Bounded ED-01A checks. Numeric layer identifiers are not a physical stack order.
export const LESSON_MM = [
  0.035, 0.0764, 0.0152, 0.6, 0.0152, 0.0918, 0.0152, 0.6, 0.0152, 0.0764, 0.035,
];
export const FOUR_MM=[0.035,0.2104,0.0152,1.065,0.0152,0.2104,0.035];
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

export function inspectLayers({ enabled, stack, lines, pours, copper, exercise=null, tags=[], excess=0 }) {
  const physical = stack.layers.filter((x) => ['dielectric', 'copper'].includes(x.kind));
  const order = physical.filter((x) => x.kind === 'copper').map((x) => x.layerId);
  const notes = [];
  const six = enabled.length === 6 || order.length === 6;
  const four=!six&&(enabled.length===4||order.length===4);
  const expected=six?LAYER_IDS:four?[1,15,16,2]:[1,2];
  const mmRef=six?LESSON_MM:FOUR_MM;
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
    ((six||four) && mm.some((v, i) => !Number.isFinite(v) || Math.abs(v - mmRef[i]) > 0.0001))
  )
    notes.push('厚度与教学参考不同。按板厂实际工艺逐层复核，不能据此推断阻抗。');
  const planes = six
    ? [
        [15, 'GND'],
        [17, '3V3'],
        [18, 'GND'],
      ]
    : four ? [[15,'GND'],[16,'3V3']] : [[2, 'GND']];
  const ground =
    pours.length === planes.length &&
    copper.length === planes.length &&
    new Set(copper).size === copper.length &&
    new Set(pours.map((p) => p.id)).size === pours.length &&
    planes.every(([id, net]) =>
      pours.some((p) => p.layer === id && p.net === net && p.id && copper.includes(p.id))
    );
  if (!ground && six) notes.push('请核查第 2、5 层 GND 和第 4 层 3V3 的铺铜网络与实际填充。');
  if(!ground && four) notes.push('请核查 L2 的 GND 和 L3 的 3V3 是否有正确的覆铜网络和填充。');
  const required = [[1,'SCL',6],[1,'SDA',5],[six?16:1,'KEY_A',3],[six||four?2:1,'KEY_B',5]];
  if(exercise) {
    if(!four&&!six) required.push([1,'3V3'],[2,'GND']);
    if (lines.some(([l,n])=>!required.some(([id,net])=>l===id&&n===net)) ||
        required.some(([id,n])=>!lines.some(([l,name])=>l===id && name===n)))
      notes.push('检查是否有走错层、缺少或额外的网络。各信号应留在本题指定的层。');
  } else if(six||four) {
    if (lines.length!==19||!required.every(([id,n,k])=>lines.filter(([l,x])=>l===id&&x===n).length===k))
      notes.push(six?'教学走线已变化。核查顶层屏幕信号、第 3 层按键 A 和底层按键 B。':'核查顶层屏幕信号、按键 A 和底层按键 B。');
  }
  let detail={};
  if(exercise) {
    const rightCopy = tags.length===1 && tags[0]===exercise.tag && enabled.length===exercise.layers && order.length===exercise.layers;
    const hint=!rightCopy ? '请打开带 '+exercise.tag+' 丝印的 '+exercise.layers+' 层实训副本。完整参考板不代替作业。'
      : excess ? '本题只用直线段和通孔焊盘。请先复核新增过孔，暂不判定完成。'
      : stepState(exercise,lines,pours,copper);
    if(hint)notes.unshift(hint);
    detail={exercise:exercise.layers,rightCopy,hint,traceCount:lines.length,
      layersUsed:[...new Set(lines.filter(([,net])=>net===exercise.net).map(l=>order.indexOf(l[0])+1))].sort(),
      planes:pours.map(p=>({layer:order.indexOf(p.layer)+1,net:p.net,filled:copper.includes(p.id)})),
      geometryDigest:digest([lines,pours,copper,tags,excess])};
  }
  return {
    copperLayers: enabled.length,
    physicalLayers: order.length,
    order,
    ground,
    notes,
    thicknessMm: mm.map((x) => Number(x.toFixed(6))),
    lab: six||four,
    ...detail,
    impedanceValidated: false,
  };
}
export async function readStack(api,exercise=null) {
  if (!api.pcb_Layer?.getStackup || !api.pcb_Layer?.getAllLayers)
    throw Error('专业版没有返回物理叠层，未完成检查。请更新专业版或重新打开 PCB。');
  const enabled = (await api.pcb_Layer.getAllLayers())
    .filter((x) => x.type === 'SIGNAL' && x.layerStatus === 1)
    .map((x) => x.id);
  const stack = await api.pcb_Layer.getStackup();
  if (!Array.isArray(stack?.layers)) throw Error('未取得实际叠层，请重新打开 PCB。');
  const rows = enabled.length === 2 && !exercise ? [] : await api.pcb_PrimitiveLine.getAll();
  if (rows.length>1000) throw Error('超出教学范围，请选择 ED-01A 练习副本。');
  const lines=rows.map(x=>[x.getState_Layer(),x.getState_Net(),...(exercise?[x.getState_StartX(),x.getState_StartY(),x.getState_EndX(),x.getState_EndY(),x.getState_LineWidth()]:[])]);
  const pours = (await api.pcb_PrimitivePour.getAll()).map((p) => ({
    id: p.getState_PrimitiveId(),
    net: p.getState_Net(),
    layer: p.getState_Layer(),
  }));
  const poured=await api.pcb_PrimitivePoured.getAll();
  if(!exercise) return inspectLayers({enabled,stack,lines,pours,copper:poured.map(c=>c.getState_PourPrimitiveId())});
  if (poured.length>12) throw Error('覆铜数量超出本题范围。');
  const copper=[];
  for(const item of poured){
    const c=await api.pcb_PrimitivePoured.get(item.getState_PrimitiveId());
    if(!c) throw Error('无法读回覆铜填充，请重建后再查。');
    const id=c.getState_PourPrimitiveId(), owner=pours.find(p=>p.id===id);
    const parts=c.getState_PourFills();
    if(owner && owner.layer===c.getState_Layer() && owner.net===c.getState_Net() && Array.isArray(parts) && parts.some(f=>f.fill&&f.path))copper.push(id);
    else throw Error('填充为空或与边框不一致。重建覆铜后再读。');
  }
  const labels=await api.pcb_PrimitiveString.getAll(3);
  if(labels.length>80) throw Error('请选择本项目练习板。');
  const tags=[];
  for (const s of labels) {
    const tag=await api.pcb_PrimitiveString.get(s.getState_PrimitiveId());
    if(tag?.getState_Layer()===3 && tag.getState_X()===230 && tag.getState_Y()===60) tags.push(tag.getState_Text());
  }
  const excess=(await api.pcb_PrimitiveVia.getAll()).length;
  return inspectLayers({enabled,stack,lines,pours,copper,exercise,tags,excess});
}
