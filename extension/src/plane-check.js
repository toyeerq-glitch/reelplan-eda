// Limited to ED-01A's positive solid pours in Pro 4.1.148. Line positions /
// POUR boundaries use mil, POURED fill coordinates and widths use 10 mil.
// No approval is inferred from a POUR id or the mere existence of a polygon.
const powerPads = [
  ['U1.36', 930, 1740],
  ['C1.1', 1320, 1740],
  ['J1.2', 1990, 1810],
  ['R1.1', 1310, 2010],
  ['R2.2', 2590, 2010],
];
const groundPads = [
  ['U1.3', 230, 1940],
  ['U1.8', 230, 1440],
  ['U1.13', 230, 940],
  ['U1.18', 230, 440],
  ['U1.23', 930, 440],
  ['U1.28', 930, 940],
  ['U1.38', 930, 1940],
  ['C1.2', 1320, 1640],
  ['J1.1', 1890, 1810],
  ['SW1.3', 1472, 341],
  ['SW1.4', 1728, 341],
  ['SW2.3', 2412, 341],
  ['SW2.4', 2668, 341],
];
const finite = (a) => a.every((x) => Number.isFinite(x) && Math.abs(x) < 1e5);
function list(path) {
  if (!Array.isArray(path) || !path.length) throw Error('Missing polygon');
  return Array.isArray(path[0]) ? path : [path];
}
// Use a signed swept angle for circular cut-outs. This only estimates fill
// coverage; it is not a replacement for Pro's netlist, ratline and DRC checks.
function ring(source, scale) {
  if (!Array.isArray(source) || source.length > 8192 || source.length < 5)
    throw Error('Unknown boundary');
  if (source[0] === 'R') {
    const [, x, y, w, h, r = 0, angle = 0] = source;
    if (source.length > 7 || !finite([x, y, w, h, r, angle]) || r || angle || w <= 0 || h <= 0)
      throw Error('Non-rectangular outline');
    return [
      [x, y],
      [x, y - h],
      [x + w, y - h],
      [x + w, y],
    ].map((p) => p.map((a) => a * scale));
  }
  let index = 0;
  const points = [];
  const next = () => {
    const pt = [source[index++], source[index++]];
    if (!finite(pt)) throw Error('Malformed path');
    return pt.map((n) => n * scale);
  };
  points.push(next());
  while (index < source.length) {
    if (source[index] === 'ARC') {
      index++;
      const angle = source[index++];
      if (!Number.isFinite(angle) || !angle || Math.abs(angle) > 180.001)
        throw Error('Unsupported arc');
      const a = points.at(-1),
        b = next(),
        theta = (angle * Math.PI) / 180,
        dx = b[0] - a[0],
        dy = b[1] - a[1];
      const k = 0.5 / Math.tan(theta / 2),
        x = (a[0] + b[0]) / 2 - dy * k,
        y = (a[1] + b[1]) / 2 + dx * k;
      const steps = Math.ceil(Math.abs(angle) / 10);
      for (let t = 1; t < steps; t++) {
        const c = Math.cos((theta * t) / steps),
          s = Math.sin((theta * t) / steps);
        points.push([x + (a[0] - x) * c - (a[1] - y) * s, y + (a[0] - x) * s + (a[1] - y) * c]);
      }
      points.push(b);
    } else {
      if (source[index] === 'L') index++;
      points.push(next());
    }
    if (points.length > 8192) throw Error('Polygon too large');
  }
  if (points.length < 3) throw Error('Not an area');
  return points;
}
function polygon(source, scale) {
  const paths = list(source);
  if (paths.length > 128) throw Error('Too many rings');
  let count = 0;
  const contours = paths.map((s) => {
    const p = ring(s, scale);
    count += p.length;
    if (count > 10000) throw Error('Plane out of scope');
    const xs = p.map((v) => v[0]),
      ys = p.map((v) => v[1]);
    return {
      p,
      left: Math.min(...xs),
      right: Math.max(...xs),
      top: Math.max(...ys),
      bottom: Math.min(...ys),
    };
  });
  const insidePoint = (x, y) => {
    let inside = false;
    for (const { p, left, right, top, bottom } of contours) {
      if (x < left || x > right || y < bottom || y > top) continue;
      for (let k = 0, j = p.length - 1; k < p.length; j = k++) {
        const [a, b] = p[k],
          [c, d] = p[j];
        if (b > y !== d > y && x < ((c - a) * (y - b)) / (d - b) + a) inside = !inside;
      }
    }
    return inside;
  };
  insidePoint.rings = contours.map((c) => c.p);
  insidePoint.count = count;
  insidePoint.bounds = [
    Math.min(...contours.map((c) => c.left)),
    Math.min(...contours.map((c) => c.bottom)),
    Math.max(...contours.map((c) => c.right)),
    Math.max(...contours.map((c) => c.top)),
  ];
  return insidePoint;
}
// EDU-only consistency screen outside the pad window. Check actual copper
// vertices and chord midpoints against the contour. Small edge clearances are
// normal, so only a gross inward discrepancy raises a rebuild request.
function frameConsistent(area, body) {
  if (area.count * body.count > 1000000) throw Error('Contour over exercise budget');
  if (
    body.bounds.some((v, k) => {
      const inset = k < 2 ? v - area.bounds[k] : area.bounds[k] - v;
      return inset < -0.01 || inset > 75;
    })
  )
    return false;
  for (const path of body.rings) {
    let prev = path.at(-1);
    for (const point of path) {
      if (!area(...point) || !area((point[0] + prev[0]) / 2, (point[1] + prev[1]) / 2))
        return false;
      prev = point;
    }
  }
  return true;
}
function contacts(part, x, y, inside) {
  if (part.fill !== false || !Number.isFinite(part.lineWidth) || part.lineWidth <= 0) return false;
  const lines = list(part.path);
  if (lines.length !== 1 || lines[0].length !== 5 || lines[0][2] !== 'L') return false;
  const [a, b, , c, d] = lines[0];
  if (!finite([a, b, c, d])) return false;
  // A pad-centred thermal spoke must reach the body, not end in its anti-pad.
  for (const [p, q, u, v] of [
    [a, b, c, d],
    [c, d, a, b],
  ]) {
    if (Math.hypot(x - 10 * p, y - 10 * q) > 0.2) continue;
    const len = Math.hypot(u - p, v - q);
    if (len < 3 || len > 9) continue;
    const t = (part.lineWidth * 0.49) / len;
    if (inside((u + t * (u - p)) * 10, (v + t * (v - q)) * 10)) return true;
  }
  return false;
}
// Bound the sampling rectangle by the intended pad centres. A thin trace-like
// polygon can connect all five pads yet still fail the area exercise.
// The 60% screen is our documented teaching threshold, NOT a fab requirement.
export function planeCheck(net, style, boundary, parts) {
  const pads = net === '3V3' ? powerPads : net === 'GND' ? groundPads : [];
  const out = {
    net,
    style,
    contacts: [],
    missing: pads.map((p) => p[0]),
    count: pads.length,
    samples: 0,
    copperHits: 0,
    coveragePct: 0,
    ok: false,
  };
  const fail = (reason) => ({ ...out, reason });
  if (!pads.length || style !== 'solid') return fail('style');
  if (!Array.isArray(parts) || !parts.length) return fail('empty');
  if (parts.length > 160) return fail('unsupported');
  try {
    const bodies = parts.filter((p) => p.fill === true);
    if (!bodies.length) return fail('empty');
    if (bodies.length !== 1) return fail('islands');
    const body = polygon(bodies[0].path, 10);
    const area = polygon(boundary, 1);
    out.frameConsistent = frameConsistent(area, body);
    if (!out.frameConsistent) return fail('stale');
    const inside = (x, y) => body(x, y) && area(x, y);
    for (const [ref, x, y] of pads) {
      if (!area(x, y)) continue;
      const direct = [
        [26, 0],
        [-26, 0],
        [0, 26],
        [0, -26],
      ].every(([dx, dy]) => inside(x + dx, y + dy));
      if (direct || parts.some((f) => contacts(f, x, y, inside))) out.contacts.push(ref);
    }
    out.missing = out.missing.filter((k) => !out.contacts.includes(k));
    const [x0, x1, y0, y1] = net === '3V3' ? [930, 2590, 1740, 2010] : [230, 2668, 341, 1940];
    for (let i = 0; i < 17; i++)
      for (let j = 0; j < 9; j++) {
        const x = x0 + ((i + 0.5) * (x1 - x0)) / 17,
          y = y0 + ((j + 0.5) * (y1 - y0)) / 9;
        out.samples++;
        if (inside(x, y)) out.copperHits++;
        else if (body(x, y) && !area(x, y)) return fail('stale');
      }
    out.coveragePct = Math.round((1000 * out.copperHits) / out.samples) / 10;
    if (out.missing.length) return fail('contacts');
    if (100 * out.copperHits < 60 * out.samples) return fail('narrow');
    return { ...out, ok: true, reason: 'observed' };
  } catch {
    return fail('unsupported');
  }
}
