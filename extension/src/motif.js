// Row-major 1-bit 16 x 16 bitmap, high bit on the left.
// Same grid feeds the OLED and the component-side 8.79 mm silk patch.
import { hash } from './hash.js';
const custom = /^pix:[a-f0-9]{64}$/;
export function isInk(icon) {
  return typeof icon === 'string' && custom.test(icon) && icon !== 'pix:' + '0'.repeat(64);
}
const pictures = {
  orbit: [
    '              ##',
    '         #### ##',
    '      ###    ## ',
    '    ##      ### ',
    '   #       ## # ',
    '  #      #### # ',
    '  #     ###   # ',
    ' #    ###      #',
    ' #   ###      # ',
    ' # ###        # ',
    ' ###         #  ',
    ' ## #       #   ',
    '##   ##    #    ',
    '##     ####     ',
    '             ## ',
    '             ## ',
  ],
  chip: [
    '   #  #  #  #   ',
    '   #  #  #  #   ',
    '  ############  ',
    '###          ###',
    '  #          #  ',
    '  #  ######  #  ',
    '###  ######  ###',
    '  #  ######  #  ',
    '  #  ######  #  ',
    '###  ######  ###',
    '  #  ######  #  ',
    '  #          #  ',
    '###          ###',
    '  ############  ',
    '   #  #  #  #   ',
    '   #  #  #  #   ',
  ],
  sprout: [
    '           #####',
    '         ###  ##',
    '        ##   ## ',
    '####    #   ### ',
    '#####  ##  ## # ',
    '#   ### # ## ## ',
    '##   ### ## ##  ',
    ' ##  ### ####   ',
    '  ##  ####      ',
    '   ######       ',
    '       ##       ',
    '       ##       ',
    '       ##       ',
    '      ###       ',
    '   #########    ',
    '   #########    ',
  ],
};
export function grid(icon) {
  if (isInk(icon))
    return Array.from(icon.slice(4)).flatMap((c) =>
      Array.from(parseInt(c, 16).toString(2).padStart(4, '0'), Number)
    );
  if (!Object.hasOwn(pictures, icon)) throw Error('找不到所选图案');
  return Array.from(pictures[icon].map((row) => row.padEnd(16, ' ').slice(0, 16)).join(''), (x) =>
    x === '#' ? 1 : 0
  );
}
export function encodeGrid(pixels) {
  if (pixels.length !== 256 || !pixels.every((x) => x === 0 || x === 1) || !pixels.includes(1))
    throw Error('先画一点图案，再应用到板上');
  let out = 'pix:';
  for (let i = 0; i < 256; i += 4) out += parseInt(pixels.slice(i, i + 4).join(''), 2).toString(16);
  return out;
}
export function strokes(icon) {
  const data = grid(icon),
    lines = [];
  for (let row = 0; row < 16; row++) {
    let x = 0;
    while (x < 16) {
      if (!data[16 * row + x]) {
        x++;
        continue;
      }
      const col = x;
      while (x < 16 && data[row * 16 + x]) x++;
      const y = 595 - 22 * row;
      lines.push([1905 + 22 * col - 1, y, 'L', 1905 + 22 * (x - 1) + 1, y]);
    }
  }
  return lines;
}
export function markSvg(icon, color = '#e1f6ed') {
  return (
    '<g fill="none" stroke="' +
    color +
    '" stroke-linecap="round" stroke-width="14">' +
    strokes(icon)
      .map(([x, y, , x2]) => '<path d="M' + x + ' ' + (2200 - y) + 'H' + x2 + '"/>')
      .join('') +
    '</g>'
  );
}
const oldMarks = [
  [1980, 360],
  [2050, 302],
  [2120, 384],
  [2190, 330],
].map(([x, y]) => JSON.stringify([x, y, 'L', x, 860 - y]));
export function personalize(board, profile, id) {
  const rows = board.split('\n');
  const k = rows.findLastIndex((row) => row.startsWith('{"type":"DOCHEAD"'));
  if (k < 0) throw Error('缺少 PCB 主文档');
  let ticket = 0,
    tagged = 0;
  const used = new Set(),
    out = rows.slice(0, k),
    removed = new Set();
  for (const line of rows.slice(k)) {
    if (!line) continue;
    const [head, body] = line.split('||');
    const h = JSON.parse(head);
    ticket = Math.max(ticket, h.ticket || 0);
    if (h.id) used.add(h.id);
    if (h.type === 'POLY' || h.type === 'STRING') {
      const t = JSON.parse(body.slice(0, -1));
      if (h.type === 'STRING' && t.layerId === 3 && t.text === 'MY-LAB' && t.x === 230 && t.y === 60) {
        tagged++;
        t.text = profile.tag;
        out.push(head + '||' + JSON.stringify(t) + '|');
        continue;
      }
      if (
        h.type === 'POLY' &&
        t.layerId === 3 &&
        t.width === 15 &&
        t.polyType === 'NORMAL' &&
        t.netName === ''
      ) {
        const key = JSON.stringify(t.path);
        if (oldMarks.includes(key) && !removed.has(key)) {
          removed.add(key);
          continue;
        }
      }
    }
    out.push(line);
  }
  if (tagged !== 1 || removed.size !== 4) throw Error('丝印区与母版不符，停止生成');
  for (const path of strokes(profile.icon)) {
    const uid = hash('silk:' + id + ':' + String(++ticket)).slice(0, 16);
    if (used.has(uid)) throw Error('丝印标识冲突');
    used.add(uid);
    const h = { type: 'POLY', id: uid, ticket };
    const body = {
      partitionId: '',
      groupId: 0,
      netName: '',
      layerId: 3,
      polyType: 'NORMAL',
      path,
      width: 14,
      locked: false,
      zIndex: -1,
    };
    out.push(JSON.stringify(h) + '||' + JSON.stringify(body) + '|');
  }
  return out.join('\n') + '\n';
}
