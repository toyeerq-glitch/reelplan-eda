// Shared by the native extension, CLI bridge and the offline builder.
// A language model may suggest text. Electrical choices are only made by the builder.
import { digest } from './hash.js';
import { isInk } from './motif.js';
export const release = '1.4.0';
export const pins = { GV: ['GND', '3V3', 'SCL', 'SDA'], VG: ['3V3', 'GND', 'SCL', 'SDA'] };
export const defaults = { name: '海鸥', tag: 'MY-LAB', a: '专注中', b: '来聊聊', icon: 'orbit' };
// Only remove explicit negative lists of known features. "不确定" stays unresolved.
export function hardwareText(idea) {
  const term =
    '(?:触控|触摸屏|触摸|FPC|排线|锂电池?|电池|充电|联网|蓝牙|Wi[ -]?Fi|音频|喇叭|麦克风|传感器|IMU|语音|摄像头|5\\s*(?:V|伏))';
  // Normalize electrical units without altering quoted names.
  return idea.normalize('NFKC').replaceAll('′′', '″').replace(
    new RegExp(
      '(?:不需要|不用|不要|无需|不带|不接|不加|没有|不包括)\\s*' +
        term +
        '(?:\\s*(?:和|或者|或|、|及|与)\\s*' +
        term +
        ')*',
      'giu'
    ),
    ''
  );
}
function pinCount(t) {
  // Ordinals like "第 1 针是地" don't specify a connector width.
  const digit = '〇一二三四五六七八九';
  const total = (s) => {
    if (/^\d+$/.test(s)) return Number(s);
    if (s.includes('十')) {
      const [a, b] = s.split('十');
      return (a ? digit.indexOf(a) : 1) * 10 + (b ? digit.indexOf(b) : 0);
    }
    return digit.indexOf(s);
  };
  const counts = [];
  for (const m of t.matchAll(
    /(\d{1,3}|[一二三四五六七八九十]{1,3})\s*(?:[- ]?pins?\b|个?引脚|脚排针|针|脚接口|脚模组)/giu
  )) {
    if (!/第\s*$/u.test(t.slice(0, m.index))) counts.push(total(m[1]));
  }
  const list = new Set(
    t.toUpperCase().match(/\b(?:GND|VCC|VDD|SCL|SDA|SCK|MOSI|MISO|D[01]|CS|DC|RES|RST|BLK)\b/g) || []
  );
  return counts.find((n) => n !== 4) ?? (list.size > 4 ? list.size : (counts[0] ?? null));
}
export function questionsFor(idea = '') {
  const t = hardwareText(idea);
  const fpc = /FPC|FFC|排线/iu.test(t),
    round = /圆形|圆板|圆屏|直径|圆的/u.test(t);
  const n = pinCount(t),
    wireless = /ESP|天线|蓝牙|wi[ -]?fi|射频/iu.test(t);
  const ctrl = /墨水屏|电子纸|e[ -]?ink/iu.test(t)
    ? '刷新波形、BUSY 和复位时序'
    : /SPI|MOSI|CS\b|D0.*D1/iu.test(t)
      ? '时钟、数据、片选、复位、电平和初始化序列'
      : '接口协议和初始化序列';
  return [
    [
      'screen',
      fpc ? '屏幕与排线' : '屏幕与接口',
      '具体模组型号、最新版 PDF、' +
        (n ? n + ' 个引脚逐脚定义及 NC' : '完整引脚表及 NC') +
        '、连接器间距、' +
        (fpc ? '上下接触面和 ' : '') +
        '1 脚方向。',
    ],
    ['power', '供电时序', '每路额定电压、峰值电流、上电次序与掉电行为，记录模组是否自带电源电路。'],
    [
      'mechanical',
      '结构尺寸',
      (round ? '圆形外径公差' : '外形长宽与公差') +
        '、' +
        (fpc ? '排线出线方向、折弯半径' : '插接方向与空间') +
        '、开窗、安装点、连接器高度及禁布区。',
    ],
    [
      'radio',
      wireless ? '主控与射频' : '主控与存储',
      '主控准确后缀、存储接口、可用引脚' + (wireless ? '、天线净空和机壳材质' : '和固件支持情况') + '。',
    ],
    ['interfaces', '功能与调试', ctrl + '，额外功能、复位及下载测试点。'],
    ['parts', '物料与工艺', '供应商料号、封装图、库存日期、板厂叠层与最小间距，首板数量和预算。'],
  ];
}
const advanced =
  /AMOLED|FPC|FFC|排线|SPI|ESP[\s-]?32|STM32|ARDUINO|树莓派\s*[345]|圆屏|圆形|圆板|墨水屏|电子纸|e[- ]?(?:ink|paper)|锂电|电池|充电|触控|触摸|咪头|喇叭|麦克风|音频|扬声器|蓝牙|WI[\s-]?FI|联网|摄像|全彩|彩屏|TFT|LCD|IPS|ST7\d+|GC9A|ILI9|HD44780|LCD1602|PICO[\s-]*[2W]|SH110[67]|SSD1(?!306)\d{3}|(?<![\d.])(?:5|五|9|12|24|1\.8)\s*(?:V|伏)|SCK\b|灯带|GROVE|陀螺仪|IMU|传感器|语音|USB[\s-]*C|TYPE[\s-]*C|D0.*D1|MOSI|MISO|(?:只用|改用|想用)(?:裸片|裸芯)|不用(?:Pico|四针|OLED)|不要(?:Pico|四针|OLED)/iu;
function incompatible(t) {
  if (advanced.test(t)) return true;
  if (/(?:VBUS|VSYS|\bVIN\b|USB\s*供电给屏)|(?:另(?:外)?(?:一(?:种|款|个)?)?|不同|其他|其它|别的|未知|不明|非标|更换|换掉|换个|换用|换了|不一样的|新的|自选的).{0,10}(?:控制器|驱动(?:芯片|板|IC)|主控|模组|显示模块)|(?:控制器|主控|驱动(?:芯片|IC)?|模组|接口).{0,6}(?:不同|不一样|未知|换成|换了|不明|不清楚|没定|不确定|未定|不详)/iu.test(t))
    return true;
  // Explicit power and logic voltages must agree with the reference.
  for (const m of t.matchAll(/(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)\s*(?:[vV](?![A-Za-z\d])|伏)/gu))
    if (Number(m[1]) !== 3.3) return true;
  if (/(?:五|九|十二|二十四|一点八)(?:点零)?\s*伏|(?:5V0|1V8|2V8|5伏特)|(?:^|[^\d.])\d+(?:\.\d+)?\s*(?:[-~至到]|～)\s*\d+(?:\.\d+)?\s*(?:V|伏)/iu.test(t))
    return true;
  const n = pinCount(t);
  if (n !== null && n !== 4) return true;
  for (const match of t.matchAll(/(\d{1,4})\s*[xX×*]\s*(\d{1,4})(?!\s*mm)/gu)) {
    if (Number(match[1]) >= 60 && Number(match[2]) >= 30 && (+match[1] !== 128 || +match[2] !== 64))
      return true;
  }
  for (const match of t.matchAll(/(\d+(?:\.\d+)?)\s*(?:英?寸|英吋|吋|inch|″)/giu))
    if (Number(match[1]) !== 0.96) return true;
  for (const match of t.matchAll(/(\d+(?:\.\d+)?)\s*(?:mm|毫米)\s*(?:的)?(?:针距|间距)/giu))
    if (Number(match[1]) !== 2.54) return true;
  for (const match of t.matchAll(
    /(?:针距|引脚间距|排针间距)[:：为是\s]*(\d+(?:\.\d+)?)\s*(?:mm|毫米)/giu
  ))
    if (Number(match[1]) !== 2.54) return true;
  return false;
}
const pinWord = '(GND|VCC|3V3|3\\.3V|VDD|SCL|SCK|SDA|RES|RST|D0|D1|CS|DC|BLK)';
const orderWords = new RegExp(
  '\\b' + Array(4).fill(pinWord).join('[\\s/→,，、;；.→—>:：\\-]+') + '\\b',
  'gi'
);
const supply = /^(VCC|VDD|3V3|3\.3V)$/;
const first = (text, re) => re.exec(text)?.[1]?.trim();
const tagPattern = /^[A-Z0-9][A-Z0-9-]{0,7}$/;
export function cleanField(key, value) {
  if (typeof value !== 'string') throw Error('需要文本字段 ' + key);
  const s = value.normalize('NFC').trim();
  if (key === 'tag' && tagPattern.test(s)) return s;
  if (key === 'icon' && (isInk(s) || ['orbit', 'chip', 'sprout'].includes(s))) return s;
  if (['name', 'a', 'b'].includes(key) && /^[\u3400-\u9fffA-Za-z0-9· .!?！。？+#_-]{1,8}$/u.test(s))
    return s;
  throw Error(
    key === 'tag'
      ? '丝印用 1 至 8 位大写字母、数字或短横线，首位需字母或数字'
      : '屏幕文字限 1 至 8 个汉字、英文字母、数字或简单标点'
  );
}
export const profileKeys = Object.keys(defaults);
export function validateProfile(input) {
  if (!input || typeof input !== 'object' || Object.keys(input).some((k) => !profileKeys.includes(k)))
    throw Error('定制资料字段不正确');
  const p = Object.fromEntries(profileKeys.map((k) => [k, cleanField(k, input[k])]));
  if (p.a === p.b) throw Error('两种状态文字请写得不同，方便识别');
  return p;
}
function grounded(idea, candidate, pieces) {
  if (!candidate || typeof candidate !== 'object' || Array.isArray(candidate)) return false;
  const cues = {
    name: /(?:名字|名称|昵称|名叫|我的名字|我叫|叫做|名牌上写|署名|抬头|主人|称呼|显示名|签名|叫|名为)(?:设置)?[是写为叫用成：:\s“「"]*$/u,
    tag: /(?:丝印|印在板上的字|标识|刻字|编号|板号|板上印|英文代号|刻上|印上|印字|代号)[用为是叫：:\s“「"]*$/u,
    a: /(?:第一种|状态一|上班时|长短短|状态\s*A|A\s*状态|第一行|忙时|第一条)(?:显示|写|用|设置为)?[为是叫：:\s“「"]*$/iu,
    b: /(?:第二种|状态二|下班时|短短长|状态\s*B|B\s*状态|第二行|闲时|第二条)(?:显示|写|用|设置为)?[为是叫：:\s“「"]*$/iu,
  };
  return Object.keys(candidate).every((k) => {
    if (!profileKeys.includes(k) || typeof candidate[k] !== 'string') return false;
    const value = candidate[k].trim();
    if (!value || value.length > 8) return false;
    if (k === 'icon')
      return (
        ['sprout', 'orbit', 'chip'].includes(value) &&
        { sprout: /叶|树|花|芽|植物/, orbit: /星|太空|宇宙/, chip: /焊|芯片|电路/ }[value].test(idea)
      );
    if (!idea.includes(value)) return false;
    if (pieces[k] !== undefined) return value === pieces[k];
    for (let i = idea.indexOf(value); i >= 0; i = idea.indexOf(value, i + 1)) {
      if (
        cues[k].test(idea.slice(Math.max(0, i - 18), i)) &&
        /^(?:$|的|[\s,，。；;”」"！])/u.test(idea.slice(i + value.length))
      )
        return true;
    }
    return false;
  });
}
export function plan({ idea, candidate } = {}) {
  if (typeof idea !== 'string' || idea.length > 700 || !idea.trim())
    throw Error('请用 1 至 700 个字符描述希望做的板子');
  const text = idea.normalize('NFC').trim();
  const tokens = Array.from(text.normalize('NFKC').matchAll(orderWords), (m) => m.slice(1).map((x) => x.toUpperCase()));
  const orders = tokens.map(([a, b, c, d]) =>
    c === 'SCL' && d === 'SDA'
      ? a === 'GND' && supply.test(b)
        ? 'GV'
        : b === 'GND' && supply.test(a)
          ? 'VG'
          : 'other'
      : 'other'
  );
  const uniqueOrders = new Set(orders);
  const screenHint = uniqueOrders.size === 1 && orders[0] !== 'other' ? orders[0] : null;
  const reasons = [];
  if (incompatible(hardwareText(text)))
    reasons.push('描述中有超出四针 OLED 和 Pico H 参考板的功能，先核对专用资料。');
  if (orders.includes('other') || uniqueOrders.size > 1)
    reasons.push('出现未支持或冲突的屏幕脚序，请核对实物。');
  const suggested = {};
  const pieces = {
    name: first(
      text,
      /(?:用|以|取)[“「"\s]*([\u3400-\u9fffA-Za-z0-9·_-]{1,8}?)[”」"\s]*(?:的|这个)(?:名字|昵称|名称)/u
    ) ?? first(
      text,
      /(?:名字(?:是|叫|为)?|署名(?:是|为)?|名牌(?:写|叫|是)|昵称(?:叫|是|为)?|叫(?:做)?|显示名字)[“「"：:\s]*([\u3400-\u9fffA-Za-z0-9·_-]{1,8}?)(?=的(?:桌面电子|桌面|工位|电子)?(?:名牌|牌子|小板|小屏|桌牌)|[\s,，。；;”」"！]|$)/u
    ),
    tag: first(
      text,
      /(?:丝印|板上印|板号|印上|印字|印成|印|标签|编号|刻字)(?:写成|写|设为)?[为是：:\s“「"]*([A-Za-z0-9-]{1,8})(?![A-Za-z0-9-])/iu
    ),
    a: first(
      text,
      /(?:状态\s*A|第一种|(?:^|[，,。；;\s])A\s*(?:状态|显示)?|长短短)(?:显示|写|为|是|叫|[：:\s“「"])[叫为是：:\s“「"]*([\u3400-\u9fffA-Za-z0-9·_-]{1,8})(?=[\s,，。；;”」"！]|$)/iu
    ),
    b: first(
      text,
      /(?:状态\s*B|第二种|(?:^|[，,。；;\s])B\s*(?:状态|显示)?|短短长)(?:显示|写|为|是|叫|[：:\s“「"])[叫为是：:\s“「"]*([\u3400-\u9fffA-Za-z0-9·_-]{1,8})(?=[\s,，。；;”」"！]|$)/iu
    ),
    icon: /叶|树|花|芽|植物/.test(text)
      ? 'sprout'
      : /星|太空|宇宙/.test(text)
        ? 'orbit'
        : /芯片|电路/.test(text)
          ? 'chip'
          : undefined,
  };
  const states =
    /(?:状态|分别显示)(?:分别)?[是为：:\s“「"]*([\u3400-\u9fffA-Za-z0-9·_-]{1,8}?)[”」"\s]*(?:和|与|\/|、)[“「"\s]*([\u3400-\u9fffA-Za-z0-9·_-]{1,8})(?=[\s,，。；;”」"！]|$)/u.exec(
      text
    );
  if (states) {
    pieces.a = states[1];
    pieces.b = states[2];
  }
  const accepted = candidate !== undefined && grounded(text, candidate, pieces) && !reasons.length;
  if (accepted) Object.assign(pieces, candidate);
  for (const k of profileKeys)
    if (!reasons.length && pieces[k]) {
      try {
        suggested[k] = cleanField(k, k === 'tag' ? pieces[k].toUpperCase() : pieces[k]);
      } catch {}
    }
  const next = reasons.length ? 'NEED_SPECS' : 'CONFIRM_SCREEN';
  return {
    schema: 'edgedesk.intent/1',
    next,
    reasons,
    screenHint,
    suggested,
    modelSuggestion: candidate === undefined ? 'NONE' : accepted ? 'QUOTED' : 'REJECTED',
    questions: reasons.length
      ? questionsFor(text).map((r) => r[2])
      : [
          '请确认手上是 3.3 V、128×64、I²C、四针 SSD1306 模组，触点间距 2.54 mm。',
          '屏幕朝向自己且排针朝上，从左到右四个标记是什么？',
          '核对 Pico H 的 USB 方向、板框、按键与结构，再由本人确认布局。',
        ],
    profileId: digest([text, suggested]).slice(0, 12),
    orderConfirmed: false,
    designWritten: false,
    releaseAuthorized: false,
  };
}
export function configuration(input) {
  if (!input || !['GV', 'VG'].includes(input.order) || input.compatible !== true)
    throw Error('需要确认实物的 3.3 V、型号、尺寸和四针顺序');
  if (input.advanced === true) throw Error('此方案需要补充专用资料，不能套用四针工程');
  const profile = validateProfile(input.profile);
  const spec = {
    schema: 'edgedesk.design/1',
    revision: 'ED-01A',
    artVersion: 1,
    order: input.order,
    profile,
  };
  if (input.rhythm != null) {
    const v = input.rhythm;
    if (
      !Array.isArray(v) ||
      v.length !== 2 ||
      !v.every(
        (row) =>
          Array.isArray(row) &&
          row.length === 3 &&
          row.every((x) => Number.isInteger(x) && x > 0) &&
          row[0] + row[1] + row[2] === 1024
      ) ||
      v[0].reduce((s, x, i) => s + (x - v[1][i]) ** 2, 0) < 390 ** 2
    )
      throw Error('节奏数据不合法或过于接近，需要重新录制');
    spec.rhythm = v.map((row) => row.slice());
  }
  return { ...spec, id: digest(spec).slice(0, 12) };
}
