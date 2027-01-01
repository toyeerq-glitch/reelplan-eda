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
    guide: '用实心覆铜覆盖 U1.36、J1.2、C1.1、R1.1、R2.2。保留其他网络的避空。',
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
    why: '用同一块小板练习分层。这里要求走 L3 是教学约束，实际设计应结合回流路径与成本选层。',
    hint: 'U1.22 → SW1.1　·　内层 L3',
    guide: '先向右，再以 45° 接到 SW1.1。原有 SW1.1 到 SW1.2 的短线要保留。',
  },
};
export function taskFor(n) {
  if (![2, 4, 6].includes(n)) throw Error('请选择二层、四层或六层练习。');
  return tasks[n];
}
// Work in native mil units. The task concerns one uninterrupted, straight-segment route
// between the two through-hole centres on a named layer. No score is given to a stray stub.
export function pathJoined(lines, task) {
  if (task.layers === 4) return false;
  const usable = lines.filter(([layer, name]) => layer === task.target && name === task.net);
  if (!usable.length || usable.length > 512) return false;
  const close = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]) <= 0.1;
  const [from, to] = task.points;
  const reached = [from],
    used = new Set();
  for (let k = 0; k < reached.length; k++) {
    for (const line of usable) {
      if (used.has(line)) continue;
      const [, , x, y, u, v, w] = line;
      if (![x, y, u, v, w].every(Number.isFinite) || w <= 0 || Math.hypot(x - u, y - v) < 0.1)
        return false;
      const a = [x, y],
        b = [u, v];
      if (close(a, reached[k]) || close(b, reached[k])) {
        used.add(line);
        reached.push(close(a, reached[k]) ? b : a);
      }
    }
  }
  return reached.some((p) => close(p, to)) && used.size === usable.length;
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
  if (!pathJoined(lines, task)) return task.task + ' 本题按直线段端点核对，请吸附到焊盘中心。';
  return '';
}
