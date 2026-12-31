export const labels = [
  'home',
  'a',
  'b',
  'miss',
  'a1',
  'a2',
  'b1',
  'b2',
  'retry',
  'different',
  'saved',
  'ram',
];
const enc = new TextEncoder();
export function checksum(data) {
  let a = 1,
    b = 0;
  for (const x of data) {
    a = (a + x) % 65521;
    b = (a + b) % 65521;
  }
  return ((b << 16) | a) >>> 0;
}
export function packFrame(bytes) {
  if (bytes.length !== 1024) throw Error('帧尺寸错误');
  const out = new Uint8Array(1028);
  out.set(bytes);
  new DataView(out.buffer).setUint32(1024, checksum(bytes), true);
  return out;
}
export function skin(id, frames) {
  const out = new Uint8Array(12 + 1028 * labels.length);
  out.set(enc.encode('EDK1' + id.slice(0, 8)));
  labels.forEach((k, i) => out.set(packFrame(frames[k]), 12 + 1028 * i));
  return out;
}
function canvas(w, h) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  return c;
}
export function pixelData(c) {
  const bytes = new Uint8Array(1024);
  const pixels = c.getContext('2d').getImageData(0, 0, 128, 64).data;
  for (let y = 0; y < 64; y++)
    for (let x = 0; x < 128; x++) {
      // Canvas RGBA uses unpremultiplied color. Threshold brightness on a black OLED.
      const i = 4 * (128 * y + x);
      if (pixels[i] * pixels[i + 3] >= 114 * 255) bytes[(y >> 3) * 128 + x] |= 1 << y % 8;
    }
  return bytes;
}
import { grid } from '../src/motif.js';
function icon(ctx, key, x, y) {
  grid(key).forEach((v, i) => {
    if (v) ctx.fillRect(x + (i % 16), y + (i >> 4), 1, 1);
  });
}
function type(
  ctx,
  s,
  x,
  y,
  size,
  width,
  weight = 500,
  font = '"Microsoft YaHei UI","PingFang SC","Noto Sans CJK SC","SimHei",sans-serif'
) {
  ctx.font = weight + ' ' + size + 'px ' + font;
  while (ctx.measureText(s).width > width && size > 11) ctx.font = weight + ' ' + --size + 'px ' + font;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(s, x, y, width);
}
export function draw(profile, key) {
  const c = canvas(128, 64),
    ctx = c.getContext('2d', { willReadFrequently: true });
  ctx.fillStyle = '#fff';
  const lines = {
    home: [profile.name, '敲四下试试'],
    a: [profile.a, profile.name],
    b: [profile.b, profile.name],
    miss: ['没认出', '再试一次'],
    a1: ['学习 A', '敲四下  1/2'],
    a2: ['再来一次', '重复 A  2/2'],
    b1: ['学习 B', '新节奏  1/2'],
    b2: ['再来一次', '重复 B  2/2'],
    retry: ['再敲一次', '保持同一节奏'],
    different: ['太相似', '重新录 B'],
    saved: ['学会了', '已保存到板上'],
    ram: ['学会了', '本次有效'],
  };
  const [big, small] = lines[key];
  type(
    ctx,
    key === 'home' ? profile.tag : key === 'a' ? 'TAP / A' : key === 'b' ? 'TAP / B' : 'EDGEDESK',
    64,
    8,
    11,
    82,
    700,
    'Consolas,monospace'
  );
  for (let i = 0; i < 4; i++) ctx.fillRect(109 + i * 4, 10 - i * 2, 2, 3 + i * 2);
  ctx.fillRect(20, 15, 106, 1);
  type(ctx, big, 64, 30, 21, 124, 500);
  type(ctx, small, 64, 50, 12, 122, 500);
  for (let i = 0; i < 4; i++) ctx.fillRect(47 + i * 10, 60, 5, 2);
  // Keep all 256 pixels independent of text shaping and fallback fonts.
  ctx.clearRect(2, 0, 16, 16);
  icon(ctx, profile.icon, 2, 0);
  return pixelData(c);
}
export function renderSkin(profile, id) {
  const pages = Object.fromEntries(labels.map((k) => [k, draw(profile, k)]));
  return { pages, bytes: skin(id, pages) };
}
export function renderNote(note) {
  const clean = String(note).replace(/\s+/g, ' ').trim();
  if (!clean || [...clean].length > 32) throw Error('请准备 1 至 32 个字符的短句');
  const c = canvas(128, 64),
    ctx = c.getContext('2d', { willReadFrequently: true });
  ctx.fillStyle = '#fff';
  type(ctx, 'PC  /  USB', 64, 6, 10, 114, 700, 'Consolas,monospace');
  ctx.fillRect(0, 12, 128, 1);
  const chars = [...clean],
    len = chars.length <= 6 ? 6 : chars.length <= 14 ? 7 : 8,
    n = Math.ceil(chars.length / len);
  for (let i = 0; i < n; i++)
    type(
      ctx,
      chars.slice(i * len, (i + 1) * len).join(''),
      64,
      14 + ((i + 0.5) * 49) / n,
      n <= 2 ? 17 : n === 3 ? 14 : 12,
      126
    );
  return pixelData(c);
}
export function pixelURL(data, dots = 0) {
  const c = canvas(512, 256),
    ctx = c.getContext('2d');
  ctx.fillStyle = '#061425';
  ctx.fillRect(0, 0, 512, 256);
  ctx.fillStyle = '#a1f2ff';
  for (let y = 0; y < 64; y++)
    for (let x = 0; x < 128; x++) {
      if (dots && y >= 56) continue;
      if (data[x + 128 * (y >> 3)] & (1 << y % 8)) ctx.fillRect(x * 4, y * 4, 4, 4);
    }
  if (dots)
    for (let i = 0; i < 4; i++) {
      ctx.fillStyle = i < dots ? '#b5fcff' : '#31546a';
      ctx.fillRect((47 + 10 * i) * 4, 232, 22, 18);
    }
  return c.toDataURL('image/png');
}
export const defaultsModel = [
  [628, 198, 198],
  [198, 198, 628],
];
const dist = (u, v) => u.reduce((s, x, i) => s + (x - v[i]) ** 2, 0);
// Only the two normalized centroids are persisted, never individual tap times.
export function encodeModel(spec) {
  const bytes = new Uint8Array(28),
    view = new DataView(bytes.buffer);
  bytes.set(enc.encode('EDR2' + spec.id.slice(0, 8)));
  (spec.rhythm || defaultsModel).flat().forEach((n, i) => view.setUint16(12 + 2 * i, n, true));
  view.setUint32(24, checksum(bytes.slice(0, 24)), true);
  return bytes;
}
export function exampleGaps(vec) {
  const factor = Math.min(1650 / Math.max(...vec), Math.max(130 / Math.min(...vec), 1.3));
  return vec.map((x) => Math.max(130, Math.min(1650, Math.round(factor * x))));
}
export function feature(gaps) {
  if (gaps.length !== 3 || gaps.some((v) => !Number.isInteger(v) || v < 130 || v > 1650)) return null;
  const total = gaps.reduce((a, b) => a + b, 0);
  const [x, y] = gaps.map((v) => Math.floor((v * 1024 + Math.floor(total / 2)) / total));
  return [x, y, 1024 - x - y];
}
export function classify(vec, model = defaultsModel) {
  if (!vec) return 'miss';
  const [a, b] = model.map((v) => dist(v, vec));
  if (Math.min(a, b) > 180 ** 2 || Math.abs(a - b) < 22000) return 'miss';
  return a < b ? 'a' : 'b';
}
export function fit(samples) {
  const mid = (u, v) => {
    const x = (u[0] + v[0]) >> 1,
      y = (u[1] + v[1]) >> 1;
    return [x, y, 1024 - x - y];
  };
  const [a, b, c, d] = samples;
  if (samples.length !== 4 || samples.includes(null) || dist(a, b) > 220 ** 2 || dist(c, d) > 220 ** 2)
    return null;
  const m = [mid(a, b), mid(c, d)];
  return dist(...m) >= 390 ** 2 && samples.map((v) => classify(v, m)).join('') === 'aabb' ? m : null;
}
export async function transmit(frame, onStatus) {
  if (!navigator.serial) throw Error('请在电脑上用 Chrome 或 Edge 打开独立版，再连接 USB 数据口');
  const port = await navigator.serial.requestPort();
  await port.open({ baudRate: 115200 });
  let reader, writer;
  try {
    await port.setSignals({ dataTerminalReady: true });
    reader = port.readable.getReader();
    let pending = '';
    async function waitLine(re) {
      const due = Date.now() + 4300;
      while (Date.now() < due) {
        const i = pending.indexOf('\n');
        if (i >= 0) {
          const line = pending.slice(0, i).trim();
          pending = pending.slice(i + 1);
          if (re.test(line)) return line;
          continue;
        }
        let timer;
        try {
          const { value, done } = await Promise.race([
            reader.read(),
            new Promise((_, reject) => {
              timer = setTimeout(
                () => reject(Error('未收到专用数据口响应，请核对固件和所选串口')),
                Math.max(1, due - Date.now())
              );
            }),
          ]);
          if (done) break;
          pending = (pending + new TextDecoder().decode(value)).slice(-512);
        } finally {
          clearTimeout(timer);
        }
      }
      throw Error('未发现 EdgeDesk 数据口');
    }
    const hello = await waitLine(/^EDGEDESK\/1 [a-f0-9]{8}$/);
    onStatus('已找到 ' + hello.slice(-8) + '，正在传屏…');
    const data = new Uint8Array(1032);
    data.set(enc.encode('EDP1'));
    data.set(packFrame(frame), 4);
    writer = port.writable.getWriter();
    await writer.write(data);
    const ack = await waitLine(/^(OK|BUSY|ERR)$/);
    if (ack !== 'OK') throw Error(ack === 'BUSY' ? '正在学习或敲击，请结束后再发' : '校验失败，请重发');
    return hello.slice(-8);
  } finally {
    if (reader) {
      try {
        await reader.cancel();
      } catch {}
      reader.releaseLock();
    }
    if (writer) writer.releaseLock();
    await port.close();
  }
}
