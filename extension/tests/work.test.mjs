import test from 'node:test';
import assert from 'node:assert/strict';
import { collect } from '../assets.mjs';
import { makeTask, readTask, taskStream } from '../agent/work.js';
import { taskFor, stepState, pathJoined, routeStatus } from '../src/tasks.js';
import { readSavedBoard } from '../src/self-check.js';
import { boardSource } from '../ui/export.js';
import { inspectLayers, FOUR_MM, LESSON_MM } from '../src/stack.js';
import { assessExercise } from '../src/edge-tools.js';

const assets = await collect();
for (const n of [2, 4, 6]) {
  test(n + 'L: leave exactly one task, keep 58 pads, no pass for a file or reference', async () => {
    const t = taskFor(n);
    const original = await boardSource(assets, 'GV', t.base);
    const { text, entries, check, file } = await makeTask(assets, n);
    const p = Object.keys(entries).find((k) => k.endsWith('.epcb2'));
    const a = readSavedBoard(text);
    assert.match(file.filename, new RegExp('Work' + n + 'L-EDU-0' + n + '-GV-'));
    assert.equal(a.pattern, readSavedBoard(entries[p]).pattern);
    assert.deepEqual(a.training, [t.tag]);
    assert.equal(a.copperLayers, n);
    assert.equal(check.matched, 58);
    assert.equal(check.code, 'WORK_PENDING');
    assert.equal(check.liveCheck, false);
    assert.equal(check.exercisePassed, false);
    assert.equal((await readTask(assets, original, n)).code, 'WRONG_COPY');
    assert.equal((await readTask(assets, text, n === 6 ? 4 : 6)).code, 'LAYER_HOLD');
    const swapped = await readTask(assets, text, n, 'VCC GND SCL SDA');
    assert.equal(swapped.code, 'POWER_HOLD');
    assert.equal(swapped.matched, 56);
    assert.equal(swapped.exercisePassed, false);
    const full = readSavedBoard(original);
    assert.equal(stepState(t, full.lines, full.pours, full.fills), '');
    const rawLines = entries[p].trimEnd().split('\n');
    const retained = new Set(rawLines);
    const missing = original
      .trimEnd()
      .split('\n')
      .filter(
        (line) =>
          !retained.has(line) &&
          (n === 4 ? line.startsWith('{"type":"POUR') : line.startsWith('{"type":"LINE"'))
      );
    assert.equal(missing.length, 2);
    const fixed = [...rawLines, ...missing].join('\n').slice(0, -1);
    const f = await readTask(assets, fixed, n);
    assert.equal(f.code, 'RECHECK_IN_EDA');
    assert.equal(f.liveCheck, false);
    assert.equal(f.exercisePassed, false);
    assert.equal(f.releaseAuthorized, false);
  });
}
test('Routing follows the pads, net and copper layer even if the path has new corners', () => {
  const route = (a, b, c, d, l = 16, net = 'KEY_A') => [l, net, a, b, c, d, 14];
  const t = taskFor(6);
  const valid = [
    route(1472, 519, 1269, 519),
    route(930, 340, 1090, 340),
    route(1269, 519, 1090, 340),
  ];
  assert.ok(pathJoined(valid, t));
  assert.ok(!pathJoined(valid.slice(0, -1), t));
  assert.ok(!pathJoined([...valid, route(300, 300, 400, 300)], t));
  assert.ok(!pathJoined([route(930, 340, 1472, 519, 1)], t));
  assert.ok(!pathJoined([route(930, 340, 1472, 519, 16, 'KEY_B')], t));
  assert.ok(!pathJoined([route(930, 340, 1472, 519), route(930, 340, 930, 340)], t));
  assert.match(stepState(t, [...valid, route(1472, 519, 1728, 519, 1)], [], []), /走错层/);
  assert.throws(() => taskFor(8));
});

test('EDU-02 and EDU-06 retain the third pad but reject stubs, loops and crossings', async () => {
  for (const n of [2, 6]) {
    const task = taskFor(n);
    const original = readSavedBoard(await boardSource(assets, 'GV', task.base));
    const full = original.lines.filter(([, name]) => name === task.net);
    const seg = (p, q) => [task.target, task.net, ...p, ...q, 14];
    const a = task.points[0],
      b = task.points[1],
      p = n === 2 ? [2240, 1910] : [1080, 340];
    const keep = full;
    assert.equal(routeStatus(keep, task), 'chain');
    assert.equal(
      routeStatus(keep.map(([l, net, x, y, u, v, w]) => [l, net, u, v, x, y, w]).reverse(), task),
      'chain'
    );
    const extra = seg(p, n === 2 ? [2000, 1910] : [1080, 400]);
    assert.equal(pathJoined([seg(a, p), seg(p, b), extra], task), false);
    assert.equal(routeStatus([...full, full[0]], task), 'overlap');
    assert.equal(routeStatus([seg(a, p), seg(p, b)], task), 'retained');
    assert.equal(
      routeStatus([seg(a, p), seg(p, b), seg(task.points[task.junction], task.retained)], task),
      'chain'
    );
    assert.notEqual(routeStatus([...full, seg(b, [300, 700])], task), 'chain');
    assert.notEqual(routeStatus([...full, seg([11, 11], [12, 12])], task), 'chain');
    assert.notEqual(routeStatus([...full, seg([0, 0], [0, 0])], task), 'chain');
  }
  const t = taskFor(6),
    s = (x, y, u, v) => [16, 'KEY_A', x, y, u, v, 14];
  assert.equal(
    routeStatus([s(930, 340, 1090, 340), s(1090, 340, 1269, 519), s(1269, 519, 1728, 519)], t),
    'chain'
  );
  assert.equal(
    routeStatus([s(930, 340, 1472, 519), s(1472, 519, 1728, 519), s(1472, 519, 1510, 560)], t),
    'branch'
  );
  assert.equal(
    routeStatus(
      [
        s(930, 340, 1320, 540),
        s(1320, 540, 1320, 300),
        s(1320, 300, 1040, 540),
        s(1040, 540, 1472, 519),
        s(1472, 519, 1728, 519),
      ],
      t
    ),
    'overlap'
  );
});
function stackSpec(t) {
  const layers = t.layers === 4 ? [1, 15, 16, 2] : [1, 15, 16, 17, 18, 2];
  const mm = t.layers === 4 ? FOUR_MM : LESSON_MM;
  const stack = {
    unit: 'mm',
    layers: mm.map((thickness, zIndex) => ({
      thickness,
      zIndex,
      kind: zIndex % 2 ? 'dielectric' : 'copper',
      layerId: layers[zIndex / 2],
    })),
  };
  const lines = [
    [1, 'SCL'],
    [1, 'SDA'],
    [t.layers === 6 ? 16 : 1, 'KEY_A', 930, 340, 1472, 519, 14],
    ...(t.layers === 6 ? [[16, 'KEY_A', 1472, 519, 1728, 519, 14]] : []),
    [2, 'KEY_B'],
  ];
  const pours = [
    { id: 'g', layer: 15, net: 'GND' },
    { id: 'p', layer: t.layers === 4 ? 16 : 17, net: '3V3' },
  ];
  if (t.layers === 6) pours.push({ id: 'g2', layer: 18, net: 'GND' });
  return {
    enabled: layers,
    stack,
    lines,
    pours,
    copper: pours.map((x) => x.id),
    exercise: t,
    tags: [t.tag],
  };
}
test('4L: frame without fill, wrong plane and missing exercise stamp are rejected', () => {
  const args = stackSpec(taskFor(4));
  assert.deepEqual(inspectLayers(args).notes, []);
  assert.match(inspectLayers({ ...args, copper: ['g'] }).hint, /重建/);
  assert.match(inspectLayers({ ...args, pours: [args.pours[0]] }).hint, /3V3/);
  assert.match(inspectLayers({ ...args, lines: [...args.lines, [1, '3V3']] }).hint, /跨接/);
  assert.ok(!inspectLayers({ ...args, tags: [] }).rightCopy);
  assert.ok(!inspectLayers({ ...args, tags: ['EDU-06'] }).rightCopy);
  assert.ok(!inspectLayers({ ...args, copper: ['g', 'g'] }).ground);
  const swapped = structuredClone(args);
  [swapped.stack.layers[2].layerId, swapped.stack.layers[4].layerId] = [16, 15];
  assert.ok(inspectLayers(swapped).notes.length);
});
test('6L: a complete graph that touches the wrong layer still fails', () => {
  const args = stackSpec(taskFor(6));
  assert.deepEqual(inspectLayers(args).notes, []);
  assert.match(inspectLayers({ ...args, excess: 1 }).hint, /过孔/);
  const fail = inspectLayers({
    ...args,
    lines: [...args.lines, [1, 'KEY_A', 1472, 519, 1728, 519, 14]],
  });
  assert.match(fail.hint, /走错层/);
  assert.deepEqual(fail.layersUsed, [1, 3]);
});
test('Saved .epcb2: tolerate Pro standalone line deletions only in the task file path', () => {
  const head = '{"type":"DOCHEAD","ticket":1}||{"docType":"PCB"}|';
  const removed = '{"type":"LINE","id":"0123456789abcdef","ticket":18}|||';
  assert.equal(taskStream(head + '\n' + removed), head + '\n');
  assert.throws(() => taskStream(head + '\n' + removed + '\n' + removed));
  assert.throws(() => taskStream(head + '\n' + removed + '\n' + removed.slice(0, -1) + '{}|'));
  assert.throws(() => taskStream(head + '\n' + removed.replace('abcdef', '?!')));
  assert.throws(() => taskStream(head + '\n{"type":'));
  assert.throws(
    () => readSavedBoard(taskStream(head + '\n' + removed.replace('LINE', 'PAD'))),
    /删除记录/
  );
});
test('Exercise call rejects extra flags, unsupported layers or a number instead of a string', async () => {
  for (const p of [
    { layers: '2', submit: true },
    { layers: '8' },
    { layers: 4 },
    { layers: '04' },
    {},
  ])
    await assert.rejects(() => assessExercise({}, p));
});

import { followPractice, describeChange } from '../src/task-history.js';

test('A reopened panel can compare measures without storing project contents or crossing boards', () => {
  const read = followPractice();
  const signal = (id, signature, used, valid = true) =>
    read({
      document: id,
      snapshot: signature,
      exercise: 6,
      liveCheck: true,
      trainingOnly: true,
      secretText: 'private',
      stack: { rightCopy: valid, layersUsed: used, planes: [] },
      target: 'KEY_A',
      ratlines: 0,
      pcbDrcGroups: 0,
    });
  const first = signal('a', 'bad', [1, 3]);
  assert.equal(first.previous, null);
  assert.equal(signal('other', 'ignored', [], false).previous, undefined);
  const fixed = signal('a', 'good', [3]);
  assert.equal(fixed.previous.secretText, undefined);
  assert.match(describeChange(fixed.previous, fixed), /KEY_A L1\+L3 → L3/);
  const again = signal('a', 'good', [3]);
  assert.match(describeChange(again.previous, again), /未变/);
  const switched = signal('b', 'good', [3]);
  assert.match(describeChange(switched.previous, switched), /已换工程/);
});
test('Width-aware routing rejects a narrow return without banning a normal short segment', () => {
  const t = taskFor(6);
  const trace = (points, w = 14) =>
    points.slice(1).map((end, i) => [16, 'KEY_A', ...points[i], ...end, w]);
  const route = (delta, w) =>
    trace(
      [
        [930, 340],
        [1200, 340],
        [1200, 500],
        [1200 + delta, 500],
        [1200 + delta, 340],
        [1472, 519],
        [1728, 519],
      ],
      w
    );
  for (const lines of [
    route(1, 14),
    route(13.9, 14),
    route(16, 20),
    trace([
      [930, 340],
      [1280, 340],
      [1150, 350],
      [1472, 519],
      [1728, 519],
    ]),
  ]) {
    assert.equal(routeStatus(lines, t), 'overlap');
    assert.equal(
      routeStatus(lines.map(([l, n, x, y, u, v, w]) => [l, n, u, v, x, y, w]).reverse(), t),
      'overlap'
    );
  }
  for (const points of [
    [
      [930, 340],
      [1100, 340],
      [1101, 340],
      [1293, 340],
      [1472, 519],
      [1728, 519],
    ],
    [
      [930, 340],
      [1100, 340],
      [1100, 341],
      [1294, 341],
      [1472, 519],
      [1728, 519],
    ],
    [
      [930, 340],
      [1100, 340],
      [1100, 519],
      [1472, 519],
      [1728, 519],
    ],
  ])
    assert.equal(routeStatus(trace(points), t), 'chain');
});
