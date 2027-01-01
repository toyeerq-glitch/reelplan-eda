// Original vector illustration and numerals. Co-ordinates are panel pixels.
// Only the computer composites the art, so the RP2040 never loads an image asset.
import { chosenLight } from '../src/desk-look.js';

const periods = {
  dawn: {
    sky: ['#97bed6', '#f4d9cc', '#fff3cb'],
    sun: '#fff8df',
    sy: 97,
    glint: '#ffe8ba',
    cliff: ['#ac929a', '#756e88', '#35485f', '#182e43'],
    sea: ['#e7ae92', '#795f74', '#172938', '#111f30'],
    ink: '#132d49',
    tint: '#ffcd9f',
  },
  day: {
    sky: ['#5fbad7', '#b3e4ed', '#fff2d2'],
    sun: '#fff8d4',
    sy: 65,
    glint: '#fffce3',
    cliff: ['#8bb3bf', '#6297a4', '#20566c', '#09354c'],
    sea: ['#67b9c5', '#207688', '#093b50', '#082335'],
    ink: '#062c46',
    tint: '#86f8e1',
  },
  sunset: {
    sky: ['#bb91b3', '#f5ac90', '#ffdc92'],
    sun: '#fff9c3',
    sy: 99,
    glint: '#ffe678',
    cliff: ['#b27b7d', '#825571', '#482f55', '#221e42'],
    sea: ['#f89072', '#b65766', '#352245', '#1a1831'],
    ink: '#251637',
    tint: '#ffca98',
  },
  dark: {
    sky: ['#08122d', '#143461', '#258eab'],
    sun: '#fff6ce',
    sy: 64,
    glint: '#bcf7fa',
    cliff: ['#236588', '#164367', '#0a2645', '#050f2b'],
    sea: ['#398eb3', '#124069', '#0b203b', '#081326'],
    ink: '#f3faff',
    tint: '#82efdc',
  },
};
// Monospaced softly rounded strokes; the 1 has a short flag and a baseline.
const glyphs = [
  'M15 0C5 0 0 7 0 17V32C0 42 5 49 15 49S30 42 30 32V17C30 7 25 0 15 0Z',
  'M4 9L16 0V49M6 49H27',
  'M0 12C1 -5 29 -4 29 12C29 23 21 26 12 34Q2 42 0 49H30',
  'M1 0H28V2L10 21H15C34 20 36 49 15 49C7 49 2 45 0 39',
  'M23 49V0H21L0 33V35H32',
  'M28 0H4L2 23Q6 18 15 18C36 18 35 49 15 49Q4 49 0 40',
  'M28 7Q24 0 16 0C3 0 0 11 0 28V34C0 54 30 54 30 34C30 14 1 14 0 33',
  'M0 0H30V2C19 18 13 32 10 49',
  'M15 22C33 22 33 0 15 0S-3 22 15 22C35 22 35 49 15 49S-5 22 15 22Z',
  'M2 42Q6 49 14 49C27 49 30 38 30 21V15C30 -5 0 -5 0 15C0 35 29 35 30 16',
];
function clockDigits(g, value, color) {
  g.save();
  g.strokeStyle = g.fillStyle = color;
  g.lineWidth = 6.4;
  g.lineCap = g.lineJoin = 'round';
  for (const [i, x] of [21, 63, 111, 129, 171].entries()) {
    if (i === 2) {
      for (const y of [60, 83]) {
        g.beginPath();
        g.arc(x, y, 4.15, 0, Math.PI * 2);
        g.fill();
      }
    } else {
      g.save();
      g.translate(x, 47);
      g.stroke(new Path2D(glyphs[Number(value[i])]));
      g.restore();
    }
  }
  g.restore();
}
export function harbor(kit, date, time, name, choice) {
  const { g, fill, ball, line, shade, radial, gull, caption } = kit;
  const key = chosenLight(date.getHours(), choice);
  const night = key === 'dark';
  const p = periods[key];
  const { ink, tint, glint } = p;
  const path = (color, d) => {
    g.fillStyle = color;
    g.fill(new Path2D(d));
  };
  const rect = (x, y, w, h, c) => fill(c, x, y, w, h);
  const glow = (x, y, r, c) => {
    g.save();
    g.beginPath();
    g.rect(0, 0, 320, 119);
    g.clip();
    radial(x, y, r, c);
    g.restore();
  };
  fill(
    shade(
      [
        [0, p.sky[0]],
        [0.71, p.sky[1]],
        [1, p.sky[2]],
      ],
      0,
      118
    )
  );
  glow(235, p.sy, 83, night ? '#85d5fc27' : glint + 'ac');
  glow(235, p.sy, 33, night ? '#dbeaff40' : '#fffaca96');
  if (night) {
    for (let i = 1; i < 78; i++) {
      const x = (i * 211.93) % 319,
        y = (i * i * 13.17) % 108;
      if ((x < 213 && y > 33 && y < 102) || (x > 210 && y < 33) || (x < 114 && y < 32)) continue;
      ball(x, y, i % 3 ? 0.48 : 0.72, i % 2 ? '#ffffffbb' : '#b5e9ff99');
    }
    for (const [x, y, s] of [
      [215, 32, 1.5],
      [299, 43, 1.05],
      [157, 17, 1.4],
    ]) {
      line(x - s, y, x + s, y, 0.9, '#fffadacc');
      line(x, y - 2 * s, x, y + 2 * s, 0.9, '#fffada');
    }
    ball(235, p.sy, 14, p.sun);
    for (const [x, y, r] of [
      [231, 57, 4.6],
      [225, 65, 1.6],
      [239, 70, 3.9],
      [234, 73, 1.9],
    ])
      ball(x, y, r, '#e9d7a257');
  } else {
    ball(235, p.sy, 19.6, p.sun);
    for (const [x, y, k] of [
      [271, 41, 0.84],
      [198, 35, 0.49],
      [253, 90, 1.05],
      [87, 109, 0.56],
      [9, 37, 0.5],
    ]) {
      g.save();
      g.translate(x, y);
      g.scale(k, k);
      path('#fff6e869', 'M-19 2Q-9 1 -4 0Q0 -4 10 -4Q13 -10 20 -10Q29 -10 33 -5Q41 -6 48 0L58 2Z');
      rect(-2, 4, 36, 0.9, '#fff6eb77');
      g.restore();
    }
  }
  path(p.cliff[0], 'M0 103L18 107L25 106L35 108L45 107L61 112L75 111L94 115L110 114L142 119H0Z');
  path(p.cliff[0], 'M146 119L171 114L194 116L209 113L220 113L238 109L250 111L259 108L280 115V120Z');
  path(p.cliff[1], 'M0 109L12 110L24 112L31 110L39 111L58 115L82 116L96 120H0Z');
  path(p.cliff[1], 'M320 91L309 97L306 96L299 101L289 102L278 109L264 113L245 113L222 119H320Z');
  fill(
    shade(
      [
        [0, p.sea[0]],
        [0.12, p.sea[1]],
        [0.31, p.sea[2]],
        [1, p.sea[3]],
      ],
      118,
      240
    ),
    0,
    118,
    320,
    122
  );
  rect(73, 118, 166, 0.7, glint + 'bd');
  for (let i = 0; i < 168; i++) {
    const x = (i * 101.314 + 8) % 321;
    const y = 119 + ((i * i * 7.189) % 24);
    rect(
      x,
      y,
      1 + ((i * 3.714) % 9),
      0.34 + (i % 8) * 0.053,
      i % 3 === 0 ? '#00113130' : glint + '44'
    );
  }
  for (let i = 0; i < 36; i++) {
    const x = 235 + Math.cos(i * 6.82) * (1.9 + i * 0.24);
    const len = 1.2 + ((i * 6.55) % 7);
    rect(x - len / 2, 118 + 0.62 * i, len, 0.55, i > 18 ? glint + '6d' : glint + 'cd');
  }
  // Two small sails left of the light.
  path(night ? '#cde8ef' : '#fffeef', 'M175 119V108L169 119Z M176 119V111L181 119Z');
  path(p.cliff[2], 'M167 120H182L179 122H169Z');
  rect(170, 123, 10, 0.45, '#fffbdaaa');
  if (night) {
    const beam = g.createLinearGradient(208, 0, 277, 0);
    beam.addColorStop(0, '#fff1aa00');
    beam.addColorStop(1, '#ffe68b98');
    path(beam, 'M277 65L201 50L201 79L277 67Z');
  }
  path(
    p.cliff[2],
    'M320 100L309 103L307 101L299 109L289 111L281 109L252 115L236 121L260 122L287 127H320Z'
  );
  // Tower, its keeper's cottage, railing and lantern room.
  const white = night ? '#d6e1e6' : '#fff6df',
    red = night ? '#e76b50' : '#df432e',
    dark = '#152c40';
  path(white, 'M272 74L284 74L289 113L267 113Z');
  path(red, 'M271 81H285L286.1 90H270Z M268.8 99H287.2L288.5 109H267.4Z');
  path('#13213e55', 'M280 74H284L289 113H280Z');
  rect(277, 102, 3.5, 8, dark);
  rect(277, 92, 2, 4, dark);
  rect(277, 78, 2, 2, dark);
  rect(270, 72, 16, 3, red);
  rect(268, 70, 20, 2.4, dark);
  rect(272, 62, 12, 8, dark);
  rect(273, 63, 10, 6, night ? '#ffe487' : '#bdecf1');
  rect(276, 63, 1, 6, dark);
  rect(280, 63, 1, 6, dark);
  path(red, 'M269 62L278 56L287 62Z');
  rect(277.5, 53, 1, 4, dark);
  ball(278, 53, 1, red);
  rect(268, 66, 20, 0.8, dark);
  for (const x of [268, 271, 284, 287]) rect(x, 66, 0.85, 5, dark);
  if (night) glow(278, 66, 16, '#ffde777a');
  path(white, 'M250 103L256 98H267V113H250Z');
  path(red, 'M248 103L255 97H266L269 103Z');
  rect(252, 105, 3, 4, night ? '#ffdb7a' : dark);
  rect(259, 105, 3, 6, dark);
  path(
    p.cliff[3],
    'M320 108L308 112L299 108L288 111L281 109L258 110L249 112L243 118L252 116L264 123L277 125L289 134L320 137Z'
  );
  path(p.cliff[2], 'M320 115L301 118L292 126L275 128L250 131L266 134L320 143Z');
  path(p.cliff[3], 'M320 119L306 122L300 129L278 131L264 136L248 138L320 149Z');
  path(p.cliff[2], 'M0 113L19 117L34 118L58 122L0 125Z');
  path(p.cliff[3], 'M0 117L16 120L22 122L42 125L103 132L0 140Z');
  fill(
    shade(
      [
        [0, p.sea[2] + '00'],
        [1, p.sea[2]],
      ],
      123,
      148
    ),
    0,
    123,
    320,
    25
  );
  gull(217, 92, 0.47, ink, -0.18);
  gull(231, 87, 0.33, ink, 0.1);
  gull(240, 92, 0.27, ink, -0.21);
  gull(17, 17, 0.87, ink, -0.07);
  caption(name, 46, 22, 14, 650, ink, 'left', 112);
  caption(
    date.getMonth() + 1 + '月' + date.getDate() + '日  周' + '日一二三四五六'[date.getDay()],
    302,
    22,
    13,
    580,
    ink,
    'right',
    129
  );
  clockDigits(g, time, ink);
  return tint;
}
