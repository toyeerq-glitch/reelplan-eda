// One model turn may propose ONE tool and verbatim non-electrical text.
// Approval, filenames, project IDs, voltage and pin mappings are not model fields.
import { defaults, plan, validateProfile, hardwareText } from '../src/intent.js';

export const tools = ['ASK', 'SPECS', 'LAYOUT', 'LAB4', 'LAB6', 'COLOR', 'CHECK', 'DESK'];
const rawFields = ['tool', 'quote', 'name', 'tag', 'a', 'b'];
const active = {
  LAYOUT: /(?:双|两|二|(?<!\d)2)\s*层/iu,
  LAB4: /(?:四|(?<!\d)4)\s*层/iu,
  LAB6: /(?:六|(?<!\d)6)\s*层/iu,
  COLOR: /(?:ED[- ]?02|[8八]\s*针\s*彩屏|彩屏转接板)/iu,
  CHECK: /(?:检查|复核|自检|核对|查验|检测|比对|验收|查一下|比一下)/u,
  DESK: /(?:时钟|表盘|提醒|预算|信息屏|工作时长|桌面屏|海鸥屏)/u,
};
const ungrounded =
  /(?:不要|不是|别做|不用|不想|不做|拒绝|不需要|不能|不允许|取消|不生成|不确定|也许|可能|先问|能不能|能否|可不可以|是否|[?？])/u;
export const actionSchema = {
  type: 'object',
  additionalProperties: false,
  required: rawFields,
  properties: Object.fromEntries(
    rawFields.map((k) => [k, k === 'tool' ? { type: 'string', enum: tools } : { type: 'string' }]),
  ),
};
function validate(a, idea) {
  if (
    !a ||
    typeof a !== 'object' ||
    Array.isArray(a) ||
    Object.keys(a).some((k) => !rawFields.includes(k)) ||
    !tools.includes(a.tool) ||
    typeof a.quote !== 'string' ||
    !a.quote.trim() ||
    a.quote.length > 700 ||
    !idea.includes(a.quote)
  )
    return false;
  if (active[a.tool] && !active[a.tool].test(a.quote.normalize('NFKC'))) return false;
  return ['name', 'tag', 'a', 'b'].every(
    (k) => a[k] === undefined || (typeof a[k] === 'string' && a[k].length <= 8),
  );
}
export function decide(options, action) {
  const explicit =
    options.from || options.pcb
      ? 'CHECK'
      : options.desk
        ? 'DESK'
        : { 2: 'LAYOUT', 4: 'LAB4', 6: 'LAB6', color: 'COLOR' }[options.practice];
  const original =
    options.idea ||
    (explicit === 'CHECK'
      ? '核对工程文件'
      : explicit === 'DESK'
        ? '打开信息屏'
        : explicit === 'COLOR'
          ? 'ED-02 彩屏转接板练习'
          : explicit === 'LAB4'
            ? '四层练习'
            : explicit === 'LAB6'
              ? '六层练习'
              : '双层布局练习');
  const idea = original.trim().normalize('NFC');
  if (idea.length < 1 || idea.length > 700) throw Error('需求应为 1 至 700 个字符。');
  const guard = plan({ idea });
  const result = {
    tool: explicit || 'ASK',
    model: action === undefined ? 'NONE' : 'REJECTED',
    questions: guard.questions,
    reasons: [],
    screenHint: guard.screenHint,
    personalization: guard.suggested,
  };
  function stop(tool, reason) {
    result.tool = tool;
    result.reasons.push(reason);
    return result;
  }
  if (action !== undefined) {
    if (!validate(action, idea))
      return stop('ASK', '建议含未声明字段、无原文依据或工具和引用不匹配。');
    if (explicit && explicit !== action.tool) return stop('ASK', '建议工具与本次明确操作冲突。');
    result.tool = action.tool;
    const fields = Object.fromEntries(
      ['name', 'tag', 'a', 'b'].filter((k) => action[k]).map((k) => [k, action[k]]),
    );
    if (Object.keys(fields).length) {
      const grounded = plan({ idea, candidate: fields });
      if (
        grounded.modelSuggestion !== 'QUOTED' ||
        Object.keys(fields).some(
          (k) => grounded.suggested[k] !== (k === 'tag' ? fields[k].toUpperCase() : fields[k]),
        )
      )
        return stop('ASK', '建议中的名字、丝印或状态无法在对应原文位置找到，已停止。');
      result.personalization = grounded.suggested;
    }
    result.model = 'QUOTED';
    if (
      !explicit &&
      ['LAYOUT', 'LAB4', 'LAB6', 'COLOR'].includes(action.tool) &&
      (!/学习|教学|练习|示例|入门|跟做/u.test(idea) ||
        ungrounded.test(idea) ||
        !/(做|生成|创建|给我|导出|练习|建一|来一|试试|学做)/u.test(idea))
    ) {
      return stop('ASK', '请明确要生成哪一种教学副本，或说明你只想查看示例。');
    }
  }
  if (result.tool === 'CHECK') {
    result.questions = [
      '选择已有 .epro2 或保存后的 .epcb2。',
      '四针板需从屏幕正面抄录标记。ED-02 只比对八针转接板文件。',
    ];
    return result;
  }
  // A color preview is purely local. Remove only the known display label,
  // keeping changed supply, control chip or connector requests visible.
  if (
    result.tool === 'DESK' &&
    guard.next === 'NEED_SPECS' &&
    plan({
      idea: idea.replace(/(?:[8八]\s*针\s*)?彩屏|ED[- ]?02|彩色屏幕/giu, '').trim() || '预览',
    }).next === 'NEED_SPECS'
  ) {
    result.questions = guard.questions;
    return stop('SPECS', '需求包含硬件变更，请先确认接口和电源。仅想试用网页，可单独使用 --desk。');
  }
  if (result.tool === 'DESK') {
    result.questions = ['用量由你录入或从预算 JSON 导入。是否需要查看按键和硬件接线说明？'];
    return result;
  }
  if (
    ['LAB4', 'LAB6', 'LAYOUT', 'COLOR'].includes(result.tool) &&
    /(?:不想|不要|别|请勿|暂不|禁止|不允许|取消|不必|先不|无需|不再|不)\s*(?:帮我|给我|替我)?\s*(?:做|创建|生成|导出|保存|建板|画板|建工程)|只(?:想|需|要)?(?:看|预览|了解|检查|核对|讲解)/u.test(
      idea,
    )
  )
    return stop('ASK', '已停在了解需求这一步。要创建工程时，请明确提出生成练习副本。');
  if (result.tool === 'COLOR') {
    // ED-02 is one named lesson, not a generic SPI design generator. Discard
    // only known-positive reference words, never arbitrary unsupported demands.
    const remainder = hardwareText(idea)
      .replace(
        /ED[- ]?02|[8八]\s*针\s*彩屏|2\.8\s*(?:英?寸|inch|″)|320\s*[×x*]\s*240|彩屏|横屏|SPI|ST7789(?![\dA-Za-z])|Waveshare/giu,
        '',
      )
      .trim();
    const extra = plan({ idea: remainder || '练习' });
    if (
      extra.next === 'NEED_SPECS' ||
      guard.screenHint ||
      /(?:\d{2,4})\s*[×x*]\s*\d{2,4}|(?:\d+(?:\.\d+)?)\s*(?:英?寸|inch|″)|(?:[0-9一二三四五六七八九十]+)\s*针|非\s*(?:原版|指定|标准)/iu.test(
        remainder,
      ) ||
      /[四4六6]\s*层|[四4]\s*针|触摸|触控|SSD13|OLED|(?:13|十三)\s*针|其他模组|直插|直接接入|排线|换屏|换成|打样|生产|下单|改用|外接电源|投产|跳过检查|不要生成|不生成|禁止生成|直接适配/iu.test(
        hardwareText(idea),
      )
    ) {
      result.questions = guard.questions;
      return stop('SPECS', 'ED-02 仅为指定的双层彩屏教学工程，不能代替新接口或真实选型。');
    }
    result.questions = [
      '断电检查 J2 方焊盘与 8 条信号。屏幕 13 针线束须逐线转接。',
      '复核指定模组、逻辑电平、峰值电流、背光控制和安装空间。',
    ];
    result.personalization = {};
    result.stage = 'color';
    return result;
  }
  if (guard.next === 'NEED_SPECS' || result.tool === 'SPECS') {
    result.tool = 'SPECS';
    result.reasons = guard.reasons.length ? guard.reasons : ['模型建议先核实模组与硬件需求。'];
    return result;
  }
  if (result.tool === 'ASK') return result;
  if (
    ['LAB4', 'LAB6', 'LAYOUT'].some(
      (t) => result.tool !== t && active[t].test(idea.normalize('NFKC')),
    ) ||
    /(?:[0-9]{2,}|[0135789]|[一二三四五六七八九十百零]{2,}|[一三五七八九十])\s*层/u.test(idea.normalize('NFKC')) ||
    /打样|投产|量产|下单|跳过检查|不要生成|不生成|禁止生成/u.test(idea)
  )
    return stop('ASK', '目标与只读、练习范围冲突，已停止生成。');
  const order = options.order || 'GV';
  if (guard.screenHint && order !== guard.screenHint)
    return stop('ASK', '需求中的脚序与教学版本不同。核对实物后再指定练习版本。');
  result.stage = result.tool === 'LAB6' ? 'six' : result.tool === 'LAB4' ? 'four' : 'practice';
  if (result.stage === 'practice' && order !== 'GV')
    return stop('ASK', '双层未布线课只提供 GV。仍可在交互面板定制 VG。');
  try {
    result.profile = validateProfile({
      ...defaults,
      tag: result.stage === 'six' ? 'LAB-06' : result.stage === 'four' ? 'LAB-04' : 'LEARN',
      ...result.personalization,
    });
  } catch (error) {
    return stop('ASK', error.message);
  }
  result.order = order;
  return result;
}
