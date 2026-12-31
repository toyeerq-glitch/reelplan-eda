// Artwork is drawn in a 320 × 240 design space. Preview uses 3× supersampling.
// The actual panel receives RGB565 at its own resolution, with no OS font dependency.
import { balance, hours, hm, nextAlarm, due, reminders, compact, stamp } from '../src/desk.js';
import { encode565, decode565 } from '../src/quantize.js';
const clamp = (v) => Math.max(0, Math.min(1, v));
const tau = Math.PI * 2;
const family =
  '"Segoe UI Variable Display","Segoe UI","Microsoft YaHei UI","PingFang SC",sans-serif';

export function colorDesk(s, page, now, name, theme = 'coast') {
  const bright = theme === 'porcelain';
  const [light, navy, soft, mint] = bright
    ? ['#10283e', '#f6f5f1', '#476172', '#006e67']
    : ['#f7fafc', '#0b1320', '#acbfcd', '#63e7cc'];
  const sky = bright ? ['#067469', '#b74b19', '#2e6499'] : ['#59e7ce', '#ffbe78', '#80bdff'];
  const canvas = document.createElement('canvas');
  canvas.width = 960;
  canvas.height = 720;
  const g = canvas.getContext('2d', { alpha: false });
  g.scale(3, 3);
  const d = new Date(now);
  const fill = (color, x = 0, y = 0, w = 320, h = 240) => {
    g.fillStyle = color;
    g.fillRect(x, y, w, h);
  };
  const ball = (x, y, r, color) => {
    g.beginPath();
    g.arc(x, y, r, 0, tau);
    g.fillStyle = color;
    g.fill();
  };
  const line = (x, y, x1, y1, w, color) => {
    g.beginPath();
    g.moveTo(x, y);
    g.lineTo(x1, y1);
    g.lineWidth = w;
    g.strokeStyle = color;
    g.stroke();
  };
  function arc(x, y, r, w, q, color, start = -0.25) {
    if (!q) return;
    g.beginPath();
    g.arc(x, y, r, start * tau, (start + clamp(q)) * tau);
    g.lineWidth = w;
    g.lineCap = 'round';
    g.strokeStyle = color;
    g.stroke();
  }
  function box(x, y, w, h, r, color) {
    g.beginPath();
    g.roundRect(x, y, w, h, r);
    g.fillStyle = color;
    g.fill();
  }
  function caption(value, x, y, px, w = 400, color = light, align = 'left', max = 278) {
    g.fillStyle = color;
    g.textBaseline = 'middle';
    g.textAlign = align;
    g.font = `${w} ${px}px ${family}`;
    g.fillText(value, x, y, max);
  }
  function radial(x, y, r, color) {
    const t = g.createRadialGradient(x, y, 0, x, y, r);
    t.addColorStop(0, color);
    t.addColorStop(1, color.slice(0, 7) + '00');
    fill(t);
  }
  function shade(values, y0 = 0, y1 = 240) {
    const lg = g.createLinearGradient(0, y0, 0, y1);
    for (const [k, c] of values) lg.addColorStop(k, c);
    return lg;
  }
  function gull(x, y, k, color, rot = 0) {
    g.save();
    g.translate(x, y);
    g.rotate(rot);
    g.scale(k, k);
    g.fillStyle = color;
    g.fill(new Path2D('M0 2 Q7 1 11 7 Q16 -1 25 0 Q16 2 12 10 L10 10 Q7 4 0 2'));
    g.restore();
  }
  function emblem(key, x, y, k, c) {
    g.save();
    g.translate(x, y);
    g.scale(k, k);
    g.translate(-12, -12);
    g.strokeStyle = c;
    g.lineWidth = 1.6;
    g.lineCap = 'round';
    g.lineJoin = 'round';
    g.stroke(
      new Path2D(
        {
          eye: 'M2 12Q12 -1 22 12Q12 25 2 12Z M15 12A3 3 0 1 1 9 12A3 3 0 1 1 15 12Z',
          stand:
            'M9.5 4A2.4 2.4 0 1 0 14.3 4A2.4 2.4 0 1 0 9.5 4M3 8L12 10L21 8M12 10V15M7 22L12 15L17 22',
          water:
            'M12 2 C8 8 4.8 11.2 4.8 15A7.2 7.2 0 0 0 19.2 15C19.2 11.2 16 8 12 2ZM8 15Q8 18 11 18.5',
          clock: 'M22 12A10 10 0 1 1 2 12A10 10 0 1 1 22 12M12 6V12L16 15',
          layers: 'M2 7L12 2L22 7L12 12ZM2 12L12 17L22 12M2 17L12 22L22 17',
        }[key]
      )
    );
    g.restore();
  }
  function horizon() {
    const dawn = theme === 'dawn';
    const grad = dawn
      ? [
          [0, '#241d43'],
          [0.36, '#744567'],
          [0.61, '#dc806c'],
          [0.7, '#ffbe89'],
          [1, '#211c35'],
        ]
      : [
          [0, '#061529'],
          [0.32, '#0a3051'],
          [0.55, '#106582'],
          [0.72, '#65bfc2'],
          [1, '#041329'],
        ];
    fill(shade(grad));
    radial(232, 153, 111, dawn ? '#fec788b0' : '#85f4d967');
    for (let i = 0; i < 66; i++) {
      const x = (Math.sin(i * 632.43) + 1) * 160,
        y = (Math.sin(i * 753.21) + 1) * 74;
      if (y > 28 && y < 119 && x > 51 && x < 267) continue;
      ball(x, y, i % 6 === 0 ? 0.81 : 0.4, i % 5 === 0 ? '#defbff8a' : '#eaf9ff50');
    }
    ball(231, 161, 17, dawn ? '#fff2cd' : '#c9fff0');
    const ocean = shade(
      [
        [0, dawn ? '#c6908d' : '#599dba'],
        [0.25, dawn ? '#795e77' : '#164969'],
        [1, dawn ? '#130f22' : '#05112a'],
      ],
      165,
      240
    );
    fill(ocean, 0, 165, 320, 76);
    for (let i = 0; i < 82; i++) {
      const y = 166 + Math.pow(i / 82, 1.7) * 55;
      const w = 1 + Math.sin(i * 87.6) * 0.43;
      line(
        231 - (1 + i * 0.3) * w,
        y,
        231 + (1 + i * 0.22) * w,
        y,
        0.6,
        i % 4 === 0 ? '#efebca75' : '#fff5c834'
      );
    }
    for (let i = 0; i < 300; i++) {
      const x = (Math.sin(i * 628.57) + 1) * 160,
        y = 166 + Math.abs(Math.sin(i * 753.29)) * 69;
      line(x, y, x + 2 + (i % 9), y, 0.42, i % 2 === 0 ? '#e6fcfc33' : '#142c4740');
    }
    const ridge = (color, curve) => {
      g.fillStyle = color;
      g.fill(new Path2D(curve));
    };
    ridge(
      dawn ? '#6d4b61' : '#155065',
      'M0 124 Q21 127 40 141 L59 139 Q89 153 102 152 Q131 155 175 166 H0Z'
    );
    ridge(dawn ? '#48354c' : '#0a364c', 'M0 138L34 149L48 149Q76 165 120 168L0 175Z');
    ridge(dawn ? '#4b3450' : '#0c3955', 'M320 140L298 147L283 159Q265 162 252 165H320Z');
    ridge(dawn ? '#30243b' : '#0a2237', 'M320 150L301 163L265 173L320 175Z');
    fill(
      shade(
        [
          [0, '#01091600'],
          [1, '#030914eb'],
        ],
        168,
        240
      ),
      0,
      168,
      320,
      72
    );
    gull(70, 128, 0.52, '#f0fafa', -0.2);
    gull(91, 119, 0.34, '#eafafab0', 0.12);
  }
  function timepiece() {
    const x = 93,
      y = 111,
      r = 77,
      accent = '#db4c20';
    const day = d.getMonth() + 1 + '月' + d.getDate() + '日';
    fill(
      shade([
        [0, '#fffef9'],
        [1, '#eeeae3'],
      ])
    );
    g.save();
    g.shadowOffsetY = 8;
    g.shadowBlur = 26;
    g.shadowColor = '#32331a1c';
    ball(x, y, r + 4, '#fffffc');
    g.restore();
    arc(x, y, r + 3, 0.75, 1, '#c1bcc0');
    const end = (j, len) => [x + Math.sin(j * tau) * len, y - Math.cos(j * tau) * len];
    for (let i = 0; i < 60; i++) {
      const major = i % 5 === 0;
      line(
        ...end(i / 60, r - (major ? 12 : 7)),
        ...end(i / 60, r - 3),
        major ? 2.4 : 1,
        major ? light : '#7e898c'
      );
    }
    for (const [k, n] of ['12', '3', '6', '9'].entries()) {
      const [a, b] = end(k / 4, 53);
      caption(n, a, b, 14, 650, light, 'center');
    }
    gull(x - 12, y - 30, 0.9, mint);
    const minute = d.getMinutes() / 60,
      hour = ((d.getHours() % 12) + minute) / 12;
    line(...end(hour, -6), ...end(hour, 37), 6, light);
    line(...end(minute, -9), ...end(minute, 59), 3.6, accent);
    ball(x, y, 5.1, light);
    ball(x, y, 2.4, '#fffdf6');
    caption(day + ' 周' + '日一二三四五六'[d.getDay()], 189, 32, 13, 540, soft, 'left', 115);
    caption(hm(now), 186, 63, 38, 600, light, 'left', 116);
    line(189, 91, 302, 91, 0.9, '#bcc6c7');
    ball(194, 108, 3, s.running ? mint : '#7c898f');
    caption('今日工作', 204, 108, 12, 530, soft);
    caption(hours(s.elapsed), 188, 131, 24, 590, light);
    const m = s.models[s.selected],
      b = balance(m);
    caption(m.name, 189, 158, 13, 600, light, 'left', 110);
    const color = b && b.consumed >= 0.85 ? '#ac3916' : mint;
    caption(
      b
        ? b.over
          ? '超出 ' + compact(b.over) + (m.unit === 'tokens' ? ' Tkn' : m.unit)
          : '预算剩余 ' + b.percent + '%'
        : '预算未设置',
      189,
      177,
      12,
      550,
      color,
      'left',
      112
    );
    box(189, 189, 112, 4, 2, '#cfdad6');
    if (b?.remaining) box(189, 189, Math.max(2, 112 * (1 - b.consumed)), 4, 2, color);
    caption(Array.from(name).slice(0, 6).join(''), 21, 211, 13, 650, light, 'left', 115);
    const alarm = nextDue();
    if (alarm) {
      emblem(reminders[alarm.i].id, 178, 211, 0.69, soft);
      caption(
        reminders[alarm.i].label + ' ' + (alarm.mins ? alarm.mins + ' 分钟' : '到点'),
        300,
        211,
        12,
        550,
        soft,
        'right',
        105
      );
    }
  }
  // Night sailing. Keep critical words above 12 panel pixels and align the
  // four digits to fixed centers so 11:11 and 20:08 occupy the same width.
  function nightWatch() {
    const accent = '#75f0d2',
      ice = '#d8eafa',
      smoke = '#a1bccf';
    fill(
      shade([
        [0, '#070e20'],
        [0.41, '#0c243b'],
        [0.54, '#125066'],
        [0.65, '#0a2136'],
        [1, '#080e1d'],
      ])
    );
    radial(255, 87, 111, '#3291b136');
    radial(266, 88, 39, '#fce9b821');
    for (let i = 0; i < 82; i++) {
      const a = (i * 83.176 + 22) % 319;
      const b = 3 + ((i * i * 5.517 + 3) % 98);
      if ((a < 213 && b > 30) || (b < 36 && (a < 104 || a > 180)) || (a > 232 && a < 291 && b > 54))
        continue;
      ball(a, b, i % 7 === 0 ? 0.9 : 0.5, i % 8 ? '#def6ff80' : '#ecfffc');
    }
    // A thin moon above a distant headland. All contours are original vectors.
    g.save();
    g.translate(262, 77);
    g.rotate(-0.48);
    g.fillStyle = '#ffeec3';
    g.fill(new Path2D('M6 -19 A20 20 0 1 0 17 11 A22 22 0 0 1 6 -19Z'));
    g.restore();
    for (const [x, y, k] of [
      [292, 64, 2.1],
      [234, 49, 1.55],
      [222, 85, 1.1],
    ]) {
      line(x - k, y, x + k, y, 0.8, ice);
      line(x, y - k * 1.55, x, y + k * 1.55, 0.8, ice);
    }
    fill(
      shade(
        [
          [0, '#1e5869'],
          [0.32, '#10334b'],
          [1, '#0b1d32'],
        ],
        117,
        150
      ),
      0,
      117,
      320,
      42
    );
    for (let i = 0; i < 37; i++) {
      const x = 259 + Math.sin(3.11 * i) * 5 + Math.cos(1.61 * i) * (3 + i * 0.22);
      const y = 117 + i * 0.45;
      line(x, y, x + 1 + (i % 5), y, 0.6, i % 4 ? '#bce5db5a' : '#ffe2aebe');
    }
    for (const [color, path] of [
      ['#12394b', 'M320 92L312 96L309 96L289 111L278 112L268 117L320 120Z'],
      ['#0b2a40', 'M320 95L309 100L298 111L288 114L276 120L320 125Z'],
      ['#071a2c', 'M320 104L305 110L302 115L284 120L277 125L252 130L320 136Z'],
      ['#0b283d', 'M0 106L17 110L28 112L45 117L58 120L0 122Z'],
      ['#091b2e', 'M0 112L50 121L72 124L124 132L0 135Z'],
    ]) {
      g.fillStyle = color;
      g.fill(new Path2D(path));
    }
    fill(
      shade(
        [
          [0, '#0a172900'],
          [1, '#091626'],
        ],
        119,
        146
      ),
      0,
      119,
      320,
      27
    );
    fill('#091626', 0, 146, 320, 94);
    gull(17, 18, 0.87, accent);
    caption(Array.from(name).slice(0, 8).join(''), 46, 23, 14, 560, ice, 'left', 120);
    caption(
      d.getMonth() + 1 + '月' + d.getDate() + '日  周' + '日一二三四五六'[d.getDay()],
      302,
      23,
      13,
      490,
      ice,
      'right',
      125
    );
    const time = hm(now);
    for (const [i, x] of [
      [0, 38],
      [1, 83],
      [3, 146],
      [4, 191],
    ])
      caption(time[i], x, 75, 79, 500, '#f6fbff', 'center', 46);
    ball(114.5, 64, 4.4, accent);
    ball(114.5, 91, 4.4, accent);
    const alarm = nextDue();
    ball(21, 150, 3.4, s.running ? accent : smoke);
    caption(s.running ? '工作中' : '已暂停', 31, 150, 13, 540, ice);
    caption(hours(s.elapsed), 81, 149.5, 18, 560, light);
    if (alarm) {
      const item = reminders[alarm.i];
      emblem(item.id, 202, 150, 0.78, accent);
      caption(
        item.label + ' ' + (alarm.mins ? alarm.mins + ' 分钟' : '到点'),
        302,
        150,
        13,
        570,
        ice,
        'right',
        86
      );
    } else caption('提醒已关闭', 302, 150, 12, 490, smoke, 'right');
    line(18, 171, 302, 171, 1, '#24364a');
    const m = s.models[s.selected],
      b = balance(m);
    const ink = b && b.consumed >= 0.85 ? '#ffc58e' : accent;
    const amount = b && (b.over || b.remaining);
    const unit = m.unit === 'tokens' ? ' tokens' : ' ' + m.unit;
    const value = b
      ? (b.over ? '超出 ' : b.remaining ? '剩余 ' : '已用完') +
        (amount ? compact(amount) + unit : '')
      : '未设预算';
    emblem('layers', 26, 190, 0.78, smoke);
    const rawName = Array.from(m.name);
    const model = rawName.length > 13 ? rawName.slice(0, 12).join('') + '…' : m.name;
    caption(model, 42, 190, 14, 580, ice, 'left', 127);
    caption(value, 302, 190, 14, 600, b ? ink : smoke, 'right', 129);
    box(18, 207, 284, 4, 2, '#263b4c');
    if (b?.remaining) box(18, 207, Math.max(3, 284 * (1 - b.consumed)), 4, 2, ink);
  }

  function nextDue() {
    return s.timers
      .map((_, i) => ({ i, mins: nextAlarm(s, i) }))
      .filter((x) => x.mins !== null)
      .sort((a, b) => a.mins - b.mins)[0];
  }
  function toolbar(which) {
    const list = ['clock', 'models', 'wellness'];
    for (let i = 0; i < 3; i++) {
      const x = 143 + i * 14;
      if (which === list[i]) box(x - 1, 227, 10, 3, 1.5, bright ? mint : '#f1ffff');
      else ball(x + 4, 228.5, 1.75, '#98acb986');
    }
  }
  const pending = due(s);
  fill(navy);
  if (page === 'clock' && theme === 'night') nightWatch();
  else if (page === 'clock' && bright) timepiece();
  else if (page === 'clock') {
    horizon();
    gull(20, 21, 0.93, '#d9fffb', -0.06);
    caption(Array.from(name).slice(0, 6).join(''), 51, 26, 14, 600, '#f6ffff', 'left', 94);
    caption(
      d.getMonth() + 1 + '月' + d.getDate() + '日  周' + '日一二三四五六'[d.getDay()],
      300,
      26,
      13,
      500,
      '#ecf5ff',
      'right'
    );
    const digits = hm(now);
    // Fixed character centres avoid shifts between 11:11 and 20:00.
    for (const [i, x] of [81, 127, 160, 193, 239].entries()) {
      if (i === 2) {
        ball(x, 77, 4.1, light);
        ball(x, 99, 4.1, light);
      } else caption(digits[i], x, 83, 84, 350, light, 'center');
    }
    const alarm = nextDue();
    const left = s.running ? '工作中' : '已暂停';
    ball(23, 204, 3.5, s.running ? mint : '#cad5df');
    caption(left, 34, 204, 12, 500, light);
    caption(hours(s.elapsed), 78, 203, 17, 500);
    if (alarm) {
      emblem(reminders[alarm.i].id, 207, 204, 0.75, '#dff7ff');
      caption(
        reminders[alarm.i].label + ' ' + (alarm.mins ? alarm.mins + ' 分钟' : '到点'),
        300,
        204,
        12,
        550,
        light,
        'right',
        81
      );
    }
  } else if (page === 'models') {
    const m = s.models[s.selected],
      b = balance(m);
    const hue = b && b.consumed >= 0.85 ? (bright ? '#b3390d' : '#ffb07c') : mint;
    radial(24, -26, 279, hue + '30');
    emblem('layers', 29, 27, 0.78, hue);
    caption(m.name, 48, 27, 17, 600, light, 'left', 177);
    caption(s.selected + 1 + ' / ' + s.models.length, 299, 27, 14, 550, soft, 'right');
    if (b) {
      caption('自设预算 · ' + b.label, 21, 76, 13, 500, soft);
      const number = compact(b.over || b.remaining);
      caption(number, 19, 114, 46, 550, light, 'left', 152);
      caption(
        m.unit === '元' ? '人民币 · 元' : m.unit === 'tokens' ? 'Tokens' : '调用次数',
        22,
        149,
        13,
        450,
        soft
      );
      const [x, y, r] = [241, 112, 50];
      arc(x, y, r, 10, 1, bright ? '#d4deda' : '#2a3948');
      arc(x, y, r, 10, clamp(1 - b.consumed), hue);
      caption(b.over ? '已超' : b.percent + '%', x, y - 5, 23, 600, light, 'center');
      caption(b.over ? '预算' : '剩余', x, y + 17, 11, 500, soft, 'center');
      line(21, 177, 299, 177, 0.7, '#425365');
      caption(
        '已用 ' + compact(m.used) + ' / ' + compact(m.limit),
        21,
        199,
        13,
        500,
        light,
        'left',
        156
      );
      caption(stamp(m.updated) + ' 录入', 299, 199, 11, 450, soft, 'right', 124);
    } else {
      emblem('layers', 160, 91, 1.58, mint);
      caption('还没有预算', 160, 132, 22, 580, light, 'center');
      caption('在电脑上录入总额和用量', 160, 164, 13, 400, soft, 'center');
    }
  } else if (page === 'alert' && pending.length) {
    const { i, action, id } = pending[0],
      color = sky[i];
    radial(160, 88, 188, color + '40');
    caption(hm(now), 160, 26, 15, 500, light, 'center');
    ball(160, 84, 36, color + '20');
    arc(160, 84, 36, 1, 1, color);
    emblem(id, 160, 84, 1.55, color);
    caption(action, 160, 151, 30, 550, light, 'center');
    caption('今日工作 ' + hours(s.elapsed), 160, 194, 15, 500, soft, 'center');
    return canvas;
  } else {
    radial(145, 0, 190, bright ? '#c1dfd45c' : '#265e7542');
    caption('今日工作', 20, 28, 14, 500, soft);
    caption(hours(s.elapsed), 89, 28, 19, 600, light);
    caption(s.running ? '计时中' : '已暂停', 299, 28, 13, 550, s.running ? mint : soft, 'right');
    for (const [i, item] of reminders.entries()) {
      const val = nextAlarm(s, i),
        x = 58 + i * 102;
      const col = val === null ? soft : sky[i];
      emblem(item.id, x, 68, 0.96, col);
      arc(x, 132, 38.5, 6, 1, bright ? '#d6dfdf' : '#263444');
      if (val !== null)
        arc(x, 132, 38.5, 6, clamp((s.timers[i].at - s.elapsed) / 60 / s.timers[i].minutes), col);
      caption(
        val === null ? '关闭' : val === 0 ? '到点' : val,
        x,
        val === null || !val ? 132 : 125,
        val === null || !val ? 17 : 28,
        550,
        light,
        'center'
      );
      if (val) caption('分钟', x, 148, 11, 480, soft, 'center');
      caption(item.label, x, 195, 15, 550, light, 'center');
    }
  }
  toolbar(page);
  return canvas;
}

export function rgb565(canvas) {
  const scaled = document.createElement('canvas');
  scaled.width = 320;
  scaled.height = 240;
  const g = scaled.getContext('2d', { alpha: false, willReadFrequently: true });
  g.imageSmoothingQuality = 'high';
  g.drawImage(canvas, 0, 0, 320, 240);
  const rgba = g.getImageData(0, 0, 320, 240).data;
  const bytes = encode565(rgba);
  return bytes;
}
export function panel565(bytes) {
  const out = document.createElement('canvas');
  out.width = 320;
  out.height = 240;
  out.getContext('2d').putImageData(new ImageData(decode565(bytes), 320, 240), 0, 0);
  return out;
}
