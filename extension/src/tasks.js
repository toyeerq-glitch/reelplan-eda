// Three bounded edits on the bundled ED-01A. Never applied to a user document.
export const tasks = {
  2: {
    layers: 2,
    base: 'routed',
    variant: 'two',
    tag: 'EDU-02',
    target: 1,
    name: '补一条数据线',
    skill: '从焊盘开始布线',
    net: 'SDA',
    focus: 'J1',
    ends: ['J1.4', 'R2.1'],
    retained: [930, 740], // U1.26 → J1.4 already present in EDU-02
    junction: 0,
    points: [
      [2190, 1810],
      [2290, 2010],
    ],
    titles: ['信号与电源', '地铜'],
    task: '在顶层把屏幕插座 J1 的第 4 脚接到电阻 R2 的第 1 脚。',
    steps: [
      '切到顶层 L1，找到 J1 的方孔，再向右数到第 4 脚。',
      '用单路布线，从 J1.4 拉到 R2.1。确认两端都提示 SDA。',
      '结束布线，保存。检查飞线是否消失，并重跑 PCB 规则检查。',
    ],
    why: '先用两层认识焊盘和网络。这张小屏底板用两层就能实现。',
    hint: 'J1.4 → R2.1　·　顶层 L1',
    guide: '先向上，再向右上方 45° 转到 R2.1。示例线宽 14 mil，允许不同折点。',
  },
  4: {
    layers: 4,
    base: 'four',
    variant: 'four',
    tag: 'EDU-04',
    target: 16,
    name: '补回电源平面',
    skill: '给内层指定网络',
    net: '3V3',
    focus: 'J1',
    ends: ['J1.2', 'U1.36', 'C1.1', 'R1.1', 'R2.2'],
    titles: ['信号', '地平面', '电源平面', '按键 B'],
    task: '在第三层新建 3V3 覆铜，连接五个电源焊盘。第二层保留给 GND。',
    steps: [
      '在图层管理器确认四个铜层。选 L3_3V3，别在地层上画。',
      '选择矩形覆铜，指定网络 3V3。在板框内画出包含五个电源孔的区域。',
      '重建覆铜并保存。核对 J1.2 接入铜面，J1.1 与它保持间隙。',
    ],
    why: '把地和电源分开，观察通孔怎样接入内层。只有边框、没有实际填充不能完成练习。',
    hint: 'L2 保留 GND　·　L3 铺 3V3',
    guide: '选实心覆铜，覆盖五孔并重建。孔间 153 个样点至少覆盖 60%，仅为本题标准。',
  },
  6: {
    layers: 6,
    base: 'six',
    variant: 'six',
    tag: 'EDU-06',
    target: 16,
    name: '把按键接到内层',
    skill: '看懂同一网络的走线层',
    net: 'KEY_A',
    focus: 'SW1',
    ends: ['U1.22', 'SW1.1'],
    retained: [1728, 519], // SW1.1 → SW1.2 already present in EDU-06
    junction: 1,
    points: [
      [930, 340],
      [1472, 519],
    ],
    titles: ['屏幕通信', '地平面', '按键 A', '电源平面', '地平面', '按键 B'],
    task: '在第三层连接 U1.22 和左键 SW1.1。即使没有飞线，仍要核对走线在哪一层。',
    steps: [
      '在图层管理器选 L3_KEY_A。核对相邻的 L2 地和 L4 电源。',
      '从 U1.22 拉线至 SW1.1，两端都是通孔，本题不用加过孔。',
      '保存并复查。若提示走错层，撤销刚画的线，切回 L3 重做。',
    ],
    why: 'L3 是本题指定层。它距 L4 电源面约 0.092 mm，距 L2 地面约 0.600 mm。走对层只完成本题，回流路径还要看参考面的连续性、去耦和切层位置。',
    hint: 'U1.22 → SW1.1　·　内层 L3',
    guide: '用 14 mil 先向右，再以 45° 接到 SW1.1。保留 SW1.1 到 SW1.2 的短线。',
  },
};
export function taskFor(n) {
  if (![2, 4, 6].includes(n)) throw Error('请选择二层、四层或六层练习。');
  return tasks[n];
}
// The homework has exactly three named pads on each signal. The user's missing
// leg, plus the retained leg, must be ONE simple chain through the middle pad.
// Copper-layer ID 16 is L3 only after the physical stack was checked. Coordinates
// are native mil. This is a geometric exercise, not a general electrical solver.
const near = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]) <= 0.1;
const cross = (p, q, r) => (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]);
const dot = (p, q, r) => (q[0] - p[0]) * (r[0] - p[0]) + (q[1] - p[1]) * (r[1] - p[1]);
function onInterior(p, q, r) {
  return (
    dot(p, q, r) > 0 &&
    dot(q, p, r) > 0 &&
    Math.abs(cross(p, q, r)) <= 0.0001 * Math.hypot(p[0] - q[0], p[1] - q[1])
  );
}
// Compare the drawn width of each pair on an already connected simple path.
// Do not flag tiny subdivisions of a straight line or an ordinary 90° bend.
// At such a bend the distance along the path is at most sqrt(2) × the chord.
// This threshold is an EDU exercise criterion, not a fabrication clearance.
function foldsOntoItself(nodes, adj, edges) {
  const offset = new Map([[adj.findIndex((s) => s.size === 1), 0]]);
  const length = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  for (const [i, at] of offset) {
    for (const j of adj[i]) if (!offset.has(j)) offset.set(j, at + length(nodes[i], nodes[j]));
    if (adj[i].size === 2) {
      const [a, b] = [...adj[i]].map((k) => nodes[k]),
        p = nodes[i];
      if (dot(p, a, b) > Math.SQRT1_2 * length(p, a) * length(p, b) + 1e-6) return true;
    }
  }
  function touches(i, j, k, radius) {
    const a = nodes[i],
      b = nodes[j],
      p = nodes[k];
    const t = Math.max(0, Math.min(1, dot(a, b, p) / dot(a, b, b)));
    const gap = Math.hypot(p[0] - a[0] - t * (b[0] - a[0]), p[1] - a[1] - t * (b[1] - a[1]));
    if (gap >= radius - 0.001) return false;
    const along = Math.abs(offset.get(k) - offset.get(i) - t * (offset.get(j) - offset.get(i)));
    return along > Math.SQRT2 * gap + 0.001;
  }
  for (let i = 0; i < edges.length; i++) {
    const [a, b, w] = edges[i];
    for (let j = i + 1; j < edges.length; j++) {
      const [c, d, v] = edges[j];
      if (a === c || a === d || b === c || b === d) continue;
      const radius = (w + v) / 2;
      if (
        touches(a, b, c, radius) ||
        touches(a, b, d, radius) ||
        touches(c, d, a, radius) ||
        touches(c, d, b, radius)
      )
        return true;
    }
  }
  return false;
}
export function routeStatus(lines, task, whole = true) {
  if (task.layers === 4) return 'plane';
  const present = lines.filter(([, net]) => net === task.net);
  if (present.some(([id]) => id !== task.target)) return 'layer';
  if (!present.length) return 'open';
  if (present.length > 512) return 'unsupported';
  if (present.some((l) => Number.isFinite(l[6]) && l[6] < 10 - 0.001)) return 'thin';
  const [first, last] = task.points;
  const anchors = whole ? [first, last, task.retained] : [first, last];
  const nodes = anchors.slice(),
    adj = anchors.map(() => new Set()),
    edges = [];
  function vertex(p) {
    const index = nodes.findIndex((q, i) =>
      i < anchors.length ? Math.hypot(q[0] - p[0], q[1] - p[1]) <= 1 : near(p, q)
    );
    if (index >= 0) return index;
    nodes.push(p);
    adj.push(new Set());
    return nodes.length - 1;
  }
  for (const [, , x, y, u, v, w] of present) {
    if (![x, y, u, v, w].every(Number.isFinite) || w <= 0 || near([x, y], [u, v]))
      return 'unsupported';
    const i = vertex([x, y]),
      j = vertex([u, v]);
    if (i === j) return 'unsupported';
    const a = nodes[i],
      b = nodes[j];
    // A straight segment may cross a named pad without a stored vertex there.
    const middle = anchors
      .map((_, k) => k)
      .filter((k) => k !== i && k !== j && onInterior(a, b, nodes[k]))
      .sort((k, l) => dot(a, b, nodes[k]) - dot(a, b, nodes[l]));
    let end = i;
    for (const other of [...middle, j]) {
      if (adj[end].has(other)) return 'overlap';
      adj[end].add(other);
      adj[other].add(end);
      edges.push([end, other, w]);
      end = other;
    }
  }
  for (let i = 0; i < edges.length; i++) {
    const a = nodes[edges[i][0]],
      b = nodes[edges[i][1]];
    for (let j = i + 1; j < edges.length; j++) {
      const c = nodes[edges[j][0]],
        d = nodes[edges[j][1]];
      if (
        onInterior(a, b, c) ||
        onInterior(a, b, d) ||
        onInterior(c, d, a) ||
        onInterior(c, d, b) ||
        (cross(a, b, c) * cross(a, b, d) < 0 && cross(c, d, a) * cross(c, d, b) < 0)
      )
        return 'overlap';
    }
  }
  if (adj.some((s, i) => s.size > (i < anchors.length && !(whole && i === task.junction) ? 1 : 2)))
    return 'branch';
  const visited = new Set([0]);
  for (const k of visited) for (const v of adj[k]) visited.add(v);
  if (!visited.has(1)) return 'open';
  if (whole && !visited.has(2)) return 'retained';
  if (visited.size !== nodes.length || edges.length !== nodes.length - 1) return 'branch';
  return foldsOntoItself(nodes, adj, edges) ? 'overlap' : 'chain';
}
// Exposed for segment-only callers that have isolated the missing leg.
export function pathJoined(lines, task) {
  return routeStatus(lines, task, false) === 'chain';
}
export function stepState(task, lines, pours, copper) {
  if (task.layers === 4) {
    const p = pours.filter((p) => p.layer === 16 && p.net === '3V3');
    if (p.length !== 1) return '请在第三层添加一块 3V3 覆铜。不要改第二层的 GND。';
    if (!copper.includes(p[0].id)) return '已有 3V3 覆铜边框，还需要重建并检查填充。';
    if (lines.some(([, n]) => n === '3V3')) return '本题练习完整电源面，不能用额外导线跨接电源孔。';
    return '';
  }
  if (lines.some(([id, n]) => n === task.net && id !== task.target))
    return (
      task.net +
      ' 走错层了。' +
      (task.layers === 2 ? '请改到顶层 L1。' : '请改到内层 L3_KEY_A。') +
      '即使飞线已经归零也要改。'
    );
  const status = routeStatus(lines, task);
  if (status === 'thin')
    return task.net + ' 线宽低于本题 10 mil 下限，请按示例用 14 mil 重画该段。';
  if (status === 'retained')
    return task.layers === 6
      ? '请复原 SW1.1 到 SW1.2 的原有短线。'
      : '请复核 U1.26 到 J1.4 的原有数据线。';
  if (status === 'branch' || status === 'overlap')
    return (
      task.net +
      ' 出现额外支线、回环、急折返或线宽范围内的交叠。保留原有连接，检查最近添加的折点和线尾。'
    );
  if (status !== 'chain') return task.task + ' 本题按直线段端点核对，请吸附到焊盘中心。';
  return '';
}
