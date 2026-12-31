// Static ordered dithering keeps gradients smooth without temporal noise on a still display.
// Preserve both endpoints, MSB first on the wire, and exact 320 × 240 framing.
const ranks = [
  0, 32, 8, 40, 2, 34, 10, 42, 48, 16, 56, 24, 50, 18, 58, 26, 12, 44, 4, 36, 14, 46, 6, 38, 60, 28,
  52, 20, 62, 30, 54, 22, 3, 35, 11, 43, 1, 33, 9, 41, 51, 19, 59, 27, 49, 17, 57, 25, 15, 47, 7,
  39, 13, 45, 5, 37, 63, 31, 55, 23, 61, 29, 53, 21,
];
function levels(high) {
  return ranks.map((n) =>
    Uint8Array.from({ length: 256 }, (_, i) => Math.floor((i * high) / 255 + (n + 0.5) / 64))
  );
}
const bits5 = levels(31),
  bits6 = levels(63);
export function encode565(rgba) {
  if (!(rgba instanceof Uint8ClampedArray || rgba instanceof Uint8Array) || rgba.length !== 307200)
    throw Error('彩屏要求 320 × 240 的 RGBA 帧。');
  const out = new Uint8Array(153600);
  for (let y = 0, p = 0, i = 0; y < 240; y++)
    for (let x = 0; x < 320; x++, p += 2, i += 4) {
      const q = ((y & 7) << 3) | (x & 7),
        g = bits6[q][rgba[i + 1]];
      out[p] = (bits5[q][rgba[i]] << 3) | (g >> 3);
      out[p + 1] = (g << 5) | bits5[q][rgba[i + 2]];
    }
  return out;
}
export function decode565(bytes) {
  if (!(bytes instanceof Uint8Array) || bytes.length !== 153600) throw Error('彩屏像素不完整。');
  const rgba = new Uint8ClampedArray(307200);
  for (let i = 0, j = 0; i < bytes.length; i += 2, j += 4) {
    const v = (bytes[i] << 8) | bytes[i + 1],
      r = v >> 11,
      g = (v >> 5) & 63,
      b = v & 31;
    rgba[j] = (r << 3) | (r >> 2);
    rgba[j + 1] = (g << 2) | (g >> 4);
    rgba[j + 2] = (b << 3) | (b >> 2);
    rgba[j + 3] = 255;
  }
  return rgba;
}
