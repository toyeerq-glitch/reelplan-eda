// Separate harness and template. ED-02 must never be auto-treated as a four-pin board.
import { readSavedBoard } from './self-check.js';
export const header = ['3V3', 'GND', 'SCLK', 'MOSI', 'LCD_CS', 'LCD_DC', 'LCD_RST', 'LCD_BL'];
const signalPins = [36, 13, 14, 15, 16, 17, 19, 20];
export const pinLegend = ['3V3 OUT', 'GND', 'GP10', 'GP11', 'GP12', 'GP13', 'GP14', 'GP15'];

export function compareCarrier(text, reference) {
  const ref = readSavedBoard(reference);
  if (
    ref.refs.get('J2')?.title !== 'ED_SPI_EXT_8P' ||
    ref.refs.size !== 5 ||
    ref.pads.size !== 58 ||
    ref.traces !== 47 ||
    ref.copperLayers !== 2 ||
    !ref.hasFill ||
    ref.fileNets.size !== 58 ||
    !header.every(
      (net, i) =>
        ref.fileNets.get('J2.' + (i + 1)) === net && ref.fileNets.get('U1.' + signalPins[i]) === net
    )
  )
    throw Error('ED-02 校验基准无效。');
  const board = readSavedBoard(text);
  if (board.refs.has('J1') || !board.refs.has('J2'))
    throw Error('这不是 ED-02 的八针彩屏转接板。四针 J1 工程请回到新手自检。');
  const misses = [],
    issues = [];
  for (const [k, part] of ref.refs) {
    const actual = board.refs.get(k);
    if (!actual || actual.title !== part.title || actual.place !== part.place)
      issues.push(k + ' 器件、封装或摆放位置不同');
  }
  for (const [k, pad] of ref.pads) {
    const val = board.fileNets.get(k),
      want = ref.fileNets.get(k);
    if (
      val !== want ||
      board.pads.get(k)?.geometry !== pad.geometry ||
      board.refs.get(pad.ref)?.place !== ref.refs.get(pad.ref).place
    ) {
      misses.push({
        key: k,
        reason:
          val !== want
            ? '应为 ' + (want || 'NC') + '，读到 ' + (val === undefined ? '缺记录' : val || 'NC')
            : '位置、孔径或焊盘形状不同',
      });
    }
  }
  const mismatches = new Set(misses.map((m) => m.key));
  const rows = header.map((want, i) => ({
    pin: i + 1,
    want,
    via: signalPins[i],
    net: board.fileNets.get('J2.' + (i + 1)),
    exact: !mismatches.has('J2.' + (i + 1)) && !mismatches.has('U1.' + signalPins[i]),
  }));
  const wiring = board.pattern === ref.pattern && board.stackPattern === ref.stackPattern;
  if (!wiring) issues.push('走线、板框、铺铜或叠层发生变化');
  if (board.refs.size !== 5 || board.pads.size !== 58 || board.fileNets.size !== 58)
    issues.push('器件数、焊盘数或网络记录数不符');
  const code = rows.slice(0, 2).some((x) => !x.exact)
    ? 'POWER_HOLD'
    : rows.some((x) => !x.exact)
      ? 'SIGNAL_HOLD'
      : misses.length || issues.length
        ? 'BOARD_HOLD'
        : 'FILE_MATCH';
  const headline = {
    FILE_MATCH: 'ED-02 接线与参考文件一致',
    POWER_HOLD: 'J2 供电或接地方向需复核',
    SIGNAL_HOLD: 'J2 屏幕信号脚需复核',
    BOARD_HOLD: '板上其他位置发生变化',
  }[code];
  const next =
    code === 'FILE_MATCH'
      ? '再用专业版重开，查原理图、飞线和 DRC。实物排线、电流余量、方向与显示效果仍需验证。'
      : '停止接线。按位号和原厂资料复核，再用专业版检查工程副本。';
  return {
    code,
    headline,
    next,
    board: 'ED-02',
    matched: 58 - misses.length,
    misses,
    issues,
    j2: rows,
    traces: board.traces,
    copperLayers: board.copperLayers,
    wiring,
    source: board.id,
    liveCheck: false,
    hardwareTested: false,
    releaseAuthorized: false,
  };
}
