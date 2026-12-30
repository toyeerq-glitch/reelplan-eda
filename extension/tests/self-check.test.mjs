import test from 'node:test';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { checkSavedBoard, readLegends } from '../src/self-check.js';
import { collect } from '../assets.mjs';
import { boardSource } from '../ui/export.js';
import { personalize } from '../src/motif.js';
const here = (v, kind = 'templates') =>
  readFileSync(
    new URL('../../edge/' + kind + '/' + v + '/pcb/EDGE-' + v + '-01.epcb2', import.meta.url),
    'utf8'
  );
const gv = here('GV'),
  vg = here('VG'),
  mark = 'GND VCC SCL SDA',
  opposite = 'VCC GND SCL SDA';
const inspect = (text) => checkSavedBoard(text, gv, mark);
const changed = (text, condition, change) => {
  const rows = text.split('\n');
  for (let i = 0; i < rows.length; i++) {
    const k = rows[i].indexOf('||');
    if (k < 1) continue;
    const h = JSON.parse(rows[i].slice(0, k));
    const raw = rows[i].slice(k + 2, -1);
    if (!raw) continue;
    const b = JSON.parse(raw);
    if (condition(h, b)) {
      const v = change(b, h);
      rows[i] = v === null ? '' : JSON.stringify(h) + '||' + JSON.stringify(v) + '|';
      return rows.join('\n');
    }
  }
  assert.fail('fixture did not contain target');
};
test('four independent markings reject unsupported clock aliases, unknown levels and incomplete lists', () => {
  assert.equal(readLegends('ＧＮＤ  3.3V ／ SCL，SDA').order, 'GV');
  assert.equal(readLegends('vcc gnd scl sda').order, 'VG');
  for (const x of [
    '',
    'GND VCC SCL',
    'VCC GND SDA SCL',
    '5V GND SCL SDA',
    'GND VCC SCK SDA',
    'GND VCC SCL SCL',
    'GND VCC SCL SDA RST',
    'GND VCC VCC SDA',
    'GV',
    'VCC GND SCL SDA 3V',
  ])
    assert.throws(() => readLegends(x));
});
test('actual GV and VG files explain the supply inversion in both directions', () => {
  for (const [file, reference, legend] of [
    [gv, vg, opposite],
    [vg, gv, mark],
  ]) {
    const r = checkSavedBoard(file, reference, legend);
    assert.equal(r.code, 'POWER_HOLD');
    assert.equal(r.matched, 56);
    assert.deepEqual(
      r.misses.map((x) => x.key),
      ['J1.1', 'J1.2']
    );
    assert.ok(r.j1[2].exact && r.j1[3].exact);
    assert.equal(r.hardwareTested || r.liveCheck || r.releaseAuthorized, false);
  }
});
test('both routing variants match with custom artwork but the layout does not qualify, even at 58/58', async () => {
  process.chdir(fileURLToPath(new URL('..', import.meta.url)));
  const assets = await collect();
  for (const [ord, legend] of [
    ['GV', mark],
    ['VG', opposite],
  ]) {
    const ref = await boardSource(assets, ord);
    assert.equal(ref, here(ord));
    const text = personalize(ref, { tag: 'TEST', icon: 'sprout' }, 'fe9186521bc1');
    const r = checkSavedBoard(text, ref, legend);
    assert.equal(r.matched, 58);
    assert.equal(r.code, 'FILE_MATCH');
    const draft = checkSavedBoard(await boardSource(assets, ord, 'layout'), ref, legend);
    assert.equal(draft.matched, 58);
    assert.equal(draft.code, 'LAYOUT_ONLY');
    assert.equal(draft.traces, 0);
  }
});
test('rotated, mirrored and opposite-side J1 are never marked correct based on the same nets', () => {
  assert.equal(readLegends('VDD GND SCL SDA').order, 'VG');
  for (const patch of [
    { angle: 180 },
    { rotation: 180 },
    { mirror: true },
    { flip: true },
    { layerId: 2 },
    { pinSwap: true },
  ]) {
    const file = changed(
      gv,
      (h, b) => h.type === 'COMPONENT' && b.x === 2040,
      (b) => ({ ...b, ...patch })
    );
    const result = inspect(file);
    assert.equal(result.code, 'PLACEMENT_HOLD');
    assert.equal(result.matched, 54);
    assert.equal(
      result.j1.some((row) => row.exact),
      false
    );
  }
});
test('missing track and missing fill stay distinct from a correct pin map', () => {
  for (const kind of ['LINE', 'POURED']) {
    const file = changed(
      gv,
      (h) => h.type === kind,
      () => null
    );
    const result = inspect(file);
    assert.equal(result.matched, 58);
    assert.equal(result.code, 'WIRING_CHANGED');
  }
});
test('unconnected data, a missing pad assignment and a misplaced MCU are located', () => {
  const id = JSON.parse(
    gv
      .split('\n')
      .find((row) => row.includes('"key":"Designator","value":"J1"'))
      .split('||')[1]
      .slice(0, -1)
  ).parentId;
  const sig = (h) => h.type === 'PAD_NET' && JSON.parse(h.id)[1] === id && JSON.parse(h.id)[2] === '4';
  for (const f of [(x) => ({ ...x, padNet: 'SCL' }), () => null]) {
    const r = inspect(changed(gv, sig, f));
    assert.equal(r.code, 'SIGNAL_HOLD');
    assert.equal(r.matched, 57);
    assert.equal(r.misses[0].key, 'J1.4');
  }
  const offset = changed(
    gv,
    (h, v) => h.type === 'COMPONENT' && v.x === 580,
    (v) => ({ ...v, x: v.x + 10 })
  );
  const r = inspect(offset);
  assert.equal(r.code, 'BOARD_HOLD');
  assert.ok(r.issues.some((x) => x.startsWith('U1')));
  const resized = changed(
    gv,
    (h) => h.type === 'PAD',
    (v) => ({ ...v, hole: { ...v.hole, width: 18 } })
  );
  assert.equal(inspect(resized).matched, 57);
  assert.equal(inspect(resized).code, 'BOARD_HOLD');
});
test('the parser rejects mixed projects, ambiguous assignments, incomplete files, and a wrong reference', () => {
  for (const file of ['', gv + vg, '{}', gv.replace('DOCHEAD', 'UNKNOWN'), 'EdgeDeskGV.eprj3'])
    assert.throws(() => inspect(file));
  const extra = gv.split('\n').find((x) => x.startsWith('{"type":"PAD_NET"'));
  assert.throws(() => inspect(gv + '\n' + extra + '\n'));
  assert.throws(() => checkSavedBoard(gv, vg, mark));
});
