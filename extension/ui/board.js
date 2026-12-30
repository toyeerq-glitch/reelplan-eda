import { markSvg } from '../src/motif.js';
// All positions are mils. Copper paths are read from the respective EDA design at build time.
export function escape(s) {
  return String(s).replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]
  );
}
const rect = (x, y, w, h, r, c, more = '') =>
  `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${c}" ${more}/>`;
const circ = (x, y, r, c, more = '') => `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}" ${more}/>`;
const path = (d, c, w = 6, more = '') =>
  `<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" ${more}/>`;
const white = '#e1f6ed',
  gold = 'url(#gold)',
  metal = 'url(#steel)',
  dark = '#11232c';
const text = (x, y, size, t, c = white, anchor = 'middle') =>
  `<text x="${x}" y="${y}" font-size="${size}" text-anchor="${anchor}" fill="${c}" font-family="Consolas,'SFMono-Regular',monospace" font-weight="bold" letter-spacing="1">${escape(t)}</text>`;
const many = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join('');
const defs = `<defs>
  <linearGradient id="edmask" x1="0" y1="0" x2=".88" y2="1">
    <stop stop-color="#256666"/><stop offset=".34" stop-color="#0e5157"/><stop offset="1" stop-color="#0a3e45"/>
  </linearGradient>
  <linearGradient id="steel"><stop stop-color="#778d9c"/><stop offset=".15" stop-color="#d6ddd9"/><stop offset=".32" stop-color="#fffef0"/><stop offset=".78" stop-color="#afbdc1"/><stop offset=".99" stop-color="#6c8592"/></linearGradient>
  <linearGradient id="gold" x1="0" y1=".2" x2=".8" y2=".7"><stop stop-color="#f8d459"/><stop offset=".5" stop-color="#ffea9c"/><stop offset="1" stop-color="#d48a2b"/></linearGradient>
  <linearGradient id="pico" x2=".9" y2=".9"><stop stop-color="#409a83"/><stop offset="1" stop-color="#198070"/></linearGradient>
  <linearGradient id="glass" x2=".2" y2="1"><stop stop-color="#0a2340"/><stop offset=".67" stop-color="#06172b"/><stop offset="1" stop-color="#070f1d"/></linearGradient>
  <radialGradient id="push" cx=".33" cy=".18" r=".85"><stop stop-color="#43515a"/><stop offset=".64" stop-color="#233444"/><stop offset="1" stop-color="#102130"/></radialGradient>
  <filter id="lift" x="-.4" y="-.4" width="1.8" height="1.9"><feDropShadow dx="10" dy="20" stdDeviation="15" flood-color="#00131b" flood-opacity=".5"/></filter>
  <filter id="shade" x="-.16" y="-.16" width="1.4" height="1.5"><feDropShadow dx="7" dy="42" stdDeviation="47" flood-color="#14342f" flood-opacity=".24"/></filter>
</defs>`;
const lifted = (s) => '<g filter="url(#lift)">' + s + '</g>';
const pin = (x, y, first = false) =>
  (first ? rect(x - 34, y - 34, 68, 68, 5, gold) : circ(x, y, 34, gold)) +
  circ(x, y, 21, '#03161f') +
  circ(x, y, 13, '#31424a');
const modulePin = (x, y) =>
  circ(x, y, 34, gold) + rect(x - 15, y - 15, 30, 30, 3, metal, 'stroke="#5a5042" stroke-width="4"');
function pico() {
  let s =
    rect(167, 6, 826, 2008, 47, '#07554f') +
    rect(167, -6, 826, 2008, 47, 'url(#pico)', 'stroke="#5eac9b" stroke-width="4"');
  for (const x of [230, 930])
    for (let i = 0; i < 20; i++) {
      let y = 60 + 100 * i;
      s += rect(x === 230 ? 167 : 930, y - 21, 63, 42, 5, '#d3dacf') + modulePin(x, y);
      s += path('M' + (x === 230 ? 276 : 884) + ' ' + y + 'h' + (x === 230 ? 45 : -45), '#81c49c', 8);
    }
  for (const x of [347, 813])
    for (const y of [90, 1904])
      s += circ(x, y, 50, '#135e52') + circ(x, y, 41, '#14454b', 'stroke="#bccb9f" stroke-width="4"');
  for (let j = 0; j < 4; j++)
    for (let i = 0; i < 10; i++) {
      let y = 330 + i * 151,
        x = 360 + (j % 2) * 400;
      s += path(
        'M' + x + ' ' + y + ' v33 l' + (j % 2 ? -51 : 51) + ' 51 v' + (j < 2 ? 55 : 88),
        '#5fb392',
        5
      );
    }
  s +=
    rect(438, -28, 284, 259, 15, '#26454e') +
    rect(451, -39, 258, 253, 13, metal) +
    rect(429, -52, 302, 70, 12, '#98a4af') +
    rect(445, -42, 270, 43, 8, '#202b36') +
    rect(477, -28, 207, 17, 6, '#765c38') +
    rect(475, 65, 28, 78, 6, '#68818b') +
    rect(655, 65, 28, 78, 6, '#68818b');
  s +=
    text(580, 292, 43, 'USB') +
    rect(483, 353, 194, 157, 11, metal) +
    circ(580, 431, 53, '#dfdecf', 'stroke="#7a8f8e" stroke-width="6"') +
    text(579, 585, 47, 'BOOTSEL') +
    rect(362, 342, 43, 88, 5, metal) +
    rect(366, 365, 35, 41, 4, '#e3f98c');
  s +=
    rect(405, 795, 350, 350, 26, '#13252e') +
    rect(412, 787, 336, 340, 24, '#293a41', 'stroke="#526064" stroke-width="6"') +
    circ(446, 830, 12, '#778588') +
    text(580, 950, 63, 'RP2040', '#afbfbb') +
    text(580, 1016, 34, 'MCU', '#91a9a6');
  for (let i = 0; i < 13; i++) {
    const a = 429 + 25 * i,
      b = 804 + 25 * i;
    s +=
      rect(394, b, 15, 12, 0, metal) +
      rect(750, b, 15, 12, 0, metal) +
      rect(a, 770, 12, 15, 0, metal) +
      rect(a, 1128, 12, 15, 0, metal);
  }
  s += rect(416, 1350, 165, 136, 12, '#25333d') + rect(635, 1364, 128, 87, 12, metal);
  for (let i = 0; i < 4; i++)
    s += rect(425 + i * 44, 1330, 15, 21, 2, metal) + rect(425 + i * 44, 1485, 15, 21, 2, metal);
  for (const [x, y] of [
    [468, 646],
    [640, 646],
    [360, 1257],
    [710, 1257],
    [310, 1550],
    [744, 1550],
    [516, 1792],
    [616, 1792],
    [305, 511],
    [798, 520],
  ]) {
    s += rect(x, y, 74, 40, 4, metal) + rect(x + 16, y, 42, 40, 2, '#cdb287');
  }
  s += text(580, 1717, 81, 'PICO H') + text(580, 1934, 45, '2 × 20');
  return lifted(s);
}
function oled(order) {
  let x = 1502,
    y = 305,
    s =
      rect(x, y + 15, 1076, 1094, 41, '#082447') +
      rect(x, y, 1076, 1094, 41, '#214e94', 'stroke="#527cd2" stroke-width="5"');
  for (const x of [1581, 2499])
    for (const y of [386, 1318]) s += circ(x, y, 55, gold) + circ(x, y, 41, '#12283a');
  const names = order === 'GV' ? ['G', 'V'] : order === 'VG' ? ['V', 'G'] : ['?', '?'];
  s +=
    rect(1831, 334, 418, 111, 14, '#0b2239') +
    many(
      4,
      (i) =>
        modulePin(1890 + 100 * i, 390) +
        text(1890 + 100 * i, 497, 48, [...names, 'CL', 'DA'][i], i < 2 ? '#ffe096' : white)
    );
  s +=
    rect(1545, 544, 990, 698, 26, '#071220', 'stroke="#526279" stroke-width="6"') +
    rect(1562, 559, 956, 652, 16, 'url(#glass)');
  s += rect(1600, 647, 880, 440, 4, '#061426');
  s +=
    '<image id="screenImage" x="1600" y="647" width="880" height="440" style="image-rendering:pixelated" preserveAspectRatio="none"/>';
  s += text(2040, 1340, 55, 'SSD1306   •   128×64');
  return lifted(s);
}
function tactile(cx) {
  let r = rect(cx - 118, 1652, 236, 236, 24, '#102a31') + rect(cx - 109, 1661, 218, 218, 16, metal);
  for (let x of [cx - 86, cx + 86]) for (let y of [1685, 1855]) r += circ(x, y, 16, '#4b5557');
  r +=
    circ(cx, 1770, 83, '#061f2d') +
    circ(cx, 1759, 75, 'url(#push)', 'stroke="#0a191e" stroke-width="4"');
  return lifted(r);
}
function resistor(x) {
  let r = rect(x - 150, 181, 300, 18, 5, metal) + rect(x - 95, 149, 190, 82, 31, '#81c8e3');
  for (const [i, c] of ['#ffd448', '#8c43b2', '#bd3321', '#b78933'].entries())
    r += rect(x - 64 + i * 37 + (i === 3 ? 11 : 0), 150, 16, 80, 3, c);
  return lifted(r);
}
function labels(order, tag, icon) {
  return (
    text(75, 2112, 55, 'RP', white, 'start') +
    path('M176 2058v98', white) +
    text(226, 2126, 69, tag, white, 'start') +
    text(1680, 2110, 78, 'EDGEDESK') +
    text(2640, 2108, 57, '01 / ' + (order || '--')) +
    text(1600, 1590, 60, 'A / TAP') +
    text(2540, 1590, 60, 'B / MODE') +
    text(2798, 352, 55, 'I2C') +
    text(2798, 431, 55, '3V3') +
    text(2798, 508, 50, 'ONLY') +
    path('M2688 553h220', white) +
    text(2810, 1430, 88, '01') +
    path('M1148 1555V2140 M1252 2044v70h88', white, 7) +
    markSvg(icon, white) +
    text(1149, 209, 45, 'R1') +
    text(2760, 209, 45, 'R2') +
    text(1157, 562, 45, 'C1') +
    text(1410, 1984, 43, 'SW1') +
    text(2350, 1984, 43, 'SW2')
  );
}
function silk(order) {
  return (
    path(
      'M180 15h100v2000H180Z M880 15h100v2000H880Z M1837 339h406v103h-406Z M1490 390v-90h90 M2500 300h90v90 M1490 1370v90h90 M2590 1370v90h-90',
      white,
      6
    ) +
    path('M575 104V30m-29 25l29-29 29 29 M144 35l30 26-30 26Z M1813 367l18 23-18 23Z', white, 8) +
    text(580, 193, 64, 'USB') +
    text(580, 932, 84, 'PICO H') +
    text(580, 1020, 59, '2 × 20') +
    text(2040, 855, 105, 'OLED') +
    text(2040, 969, 58, '128 × 64   /   I2C') +
    text(
      2040,
      1111,
      51,
      (order === 'VG' ? '3V3 GND' : order === 'GV' ? 'GND 3V3' : '?   ?') + '  SCL  SDA'
    ) +
    many(4, (i) => text(1890 + 100 * i, 304, 46, [...(order || '??'), 'CL', 'DA'][i])) +
    text(1776, 410, 43, '1') +
    text(2330, 412, 45, 'J1') +
    text(580, 790, 49, 'U1') +
    many(2, (i) => {
      const x = i ? 2440 : 1460;
      return path('M' + (x - 93) + ' 136h186v108h-186Z', white) + text(x, 208, 47, '4K7');
    }) +
    path('M1260 412h120v198h-120Z M1518 1653h164v234h-164Z M2458 1653h164v234h-164Z', white)
  );
}
export function boardSVG({ tag, order, view, tracks, focus = false, icon = 'orbit' }) {
  const back = view === 'back',
    installed = view === 'front',
    active = order ? tracks[order] : [];
  const traces = active
    .filter((row) => row[0] === (back ? 2 : 1))
    .map(([, x, y, X, Y, w]) =>
      path(
        `M${x} ${2200 - y} L${X} ${2200 - Y}`,
        back ? '#75b7ac' : '#6ab7ab',
        w,
        'stroke-linecap="round"'
      )
    )
    .join('');
  let pads =
    many(20, (i) => pin(230, 60 + i * 100, i === 0) + pin(930, 60 + i * 100)) +
    many(4, (i) => pin(1890 + 100 * i, 390, !i));
  for (const x of [1310, 1610, 2290, 2590]) pads += pin(x, 190);
  pads += pin(1320, 460) + pin(1320, 560);
  for (const x of [1472, 1728, 2412, 2668]) pads += pin(x, 1681) + pin(x, 1859);
  const topParts =
    pico() +
    oled(order) +
    resistor(1460) +
    resistor(2440) +
    tactile(1600) +
    tactile(2540) +
    lifted(rect(1277, 427, 86, 165, 28, '#df8548') + rect(1293, 459, 18, 98, 8, '#f5a760'));
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-143 -200 3340 2550" role="img" aria-label="EdgeDesk ${back ? '焊接面镜像' : installed ? '装配示意' : '元件面插装示意'}，76.20 × 55.88 毫米">
  ${defs}
  <g stroke-linecap="round">${path('M0 -71V-154 M3000 -71V-154 M0 -116H1145 M1855 -116H3000 M3057 0H3144 M3057 2200H3144 M3100 0V818 M3100 1382V2200', '#739791', 5)}
  ${path('M-18 -92L18 -140 M2982 -92L3018 -140 M3076 20L3124 -20 M3076 2220L3124 2180', '#739791', 7)}
  ${text(1500, -83, 80, '76.20 mm', '#476660')}<g transform="translate(3124,1100) rotate(-90)">${text(0, 0, 76, '55.88 mm', '#476660')}</g></g>
  <g filter="url(#shade)">${rect(0, 17, 3000, 2200, 9, '#16332f')}${rect(0, 0, 3000, 2200, 9, 'url(#edmask)', 'stroke="#346e65" stroke-width="6"')}</g>
  <g ${back ? 'transform="translate(3000,0) scale(-1,1)"' : ''}><g opacity="${installed ? 0.32 : 0.46}">${traces}</g>${pads}${back ? '' : labels(order, tag, icon) + (installed ? topParts : silk(order))}</g>
  ${focus && !back ? rect(1780, 242, 523, 289, 42, 'none', 'stroke="#ffbb55" stroke-width="20" stroke-dasharray="38 16"') : ''}
  </svg>`;
}
