import test from 'node:test';
import assert from 'node:assert/strict';
import { collect } from '../assets.mjs';
import { boardSource } from '../ui/export.js';
import { makeTask } from '../agent/work.js';
import { planeCheck } from '../src/plane-check.js';
import { inspectPlane, inspectRules, planeAction, untouchedNets } from '../src/lesson-evidence.js';

import { taskFor } from '../src/tasks.js';
import { readSavedBoard } from '../src/self-check.js';
const rows = (text) =>
  text
    .trim()
    .split(/\r?\n/)
    .filter((s) => /^\{"type":"(?:RULE|RULE_TEMPLATE|POUR|POURED)"/.test(s))
    .map((s) => {
      const [h, b] = s.split('||');
      return { ...JSON.parse(h), value: JSON.parse(b.slice(0, -1)) };
    });
const assets = await collect();
const raw = await boardSource(assets, 'GV', 'four');
const cooked = rows(raw);
const p = cooked.find((x) => x.type === 'POUR' && x.value.netName === '3V3');
const area = { net: '3V3', layer: 16, style: 'solid', boundary: p.value.path, id: p.id };
const fills = cooked
  .find((x) => x.type === 'POURED' && JSON.parse(x.id)[1] === p.id)
  .value.pourFill.map((x) => ({ path: x.path, lineWidth: x.strokeWidth, fill: x.fill }));
const data = { parent: p.id, net: '3V3', layer: 16, parts: fills };
test('The actual four-layer template has five thermal connections and a broad filled plane', () => {
  const res = inspectPlane(data, area);
  assert.ok(res.ok);
  assert.deepEqual(res.contacts.sort(), ['C1.1', 'J1.2', 'R1.1', 'R2.2', 'U1.36']);
  assert.equal(res.samples, 153);
  assert.equal(res.copperHits, 142);
  assert.equal(res.contacts.length, 5);
});
test('L3 shape with all R2.2 spokes removed is not certified by the other four contacts', () => {
  const inputs = fills.filter((f) => f.fill || f.path[0][0] !== 259);
  const result = planeCheck('3V3', 'solid', area.boundary, inputs);
  assert.deepEqual(result.missing, ['R2.2']);
  assert.equal(result.contacts.length, 4);
  assert.equal(result.ok, false);
  assert.match(planeAction(result), /R2\.2/);
});
test('A stale fill outside its owner, empty region, separate islands and unsupported mesh fail', () => {
  for (const change of [{ parent: 'different' }, { net: 'GND' }, { layer: 15 }])
    assert.equal(inspectPlane({ ...data, ...change }, area), null);
  for (const result of [
    planeCheck('3V3', 'solid', ['R', 30, 1900, 1520, 1300, 0, 0], fills),
    planeCheck('3V3', 'solid', area.boundary, [{ fill: true, path: [] }]),
    planeCheck('3V3', 'solid', area.boundary, [{ fill: true, path: [[20, 22, 'ARC', 0, 48, 6]] }]),
    planeCheck('3V3', 'solid', area.boundary, []),
    planeCheck('3V3', 'solid', area.boundary, [...fills, fills[0]]),
    planeCheck('3V3', 'grid', area.boundary, fills),
  ])
    assert.equal(result.ok, false);
});
test('A plane boundary cannot stand in for thermal spokes or a working fill', () => {
  const noThermals = planeCheck('3V3', 'solid', area.boundary, [fills[0]]);
  assert.equal(noThermals.contacts.length, 0);
  assert.equal(noThermals.ok, false);
  const short = structuredClone(fills);
  for (const s of short) if (!s.fill && s.path[0][0] === 259) s.lineWidth = 0.001;
  assert.ok(planeCheck('3V3', 'solid', area.boundary, short).missing.includes('R2.2'));
});
test('Fresh EDU copies select the corresponding design limits and leave the sources untouched', async () => {
  for (const n of [2, 4, 6]) {
    const t = await makeTask(assets, n);
    const r = rows(t.text);
    const routes = readSavedBoard(t.text).lines;
    assert.ok(untouchedNets(routes, taskFor(n)));
    assert.equal(untouchedNets([...routes, [1, 'SCL', 20, 40, 60, 40, 14]], taskFor(n)), false);
    const select = (k) =>
      r.find(
        (x) => x.type === 'RULE' && JSON.parse(x.id)[1] === k && x.value.ruleState === 'DEFAULT'
      ).value.ruleContext;
    assert.match(
      r.find((x) => x.type === 'RULE_TEMPLATE').value.name,
      n === 2 ? /Two Layers/ : /Multiple Layers/
    );
    const minimum = select('TRACK').track.content[0].stroMin * 0.0254;
    assert.ok(Math.abs(minimum - (n === 2 ? 0.127 : 0.102)) < 0.00001);
    const hole = select('RADIUS');
    assert.ok(Math.abs(hole.minInner * 2 * 0.0254 - (n === 2 ? 0.3 : 0.2)) < 0.00001);
    assert.ok(Math.abs(hole.minRadius * 2 * 0.0254 - (n === 2 ? 0.5 : 0.3)) < 0.00001);
  }
  assert.equal(await boardSource(assets, 'GV', 'four'), raw);
});
test('A familiar name alone cannot pass a modified DRC profile', () => {
  assert.equal(
    inspectRules({ name: 'JLCPCB Capability(Multiple Layers Board)', config: {} }, [], 4).matched,
    false
  );
  assert.throws(() => inspectRules({}, [], 6));
});
test('Pro round-trip: subnanodegree arc jitter is stable but a changed copper shape invalidates the digest', () => {
  const probe = structuredClone(data);
  const polygon = probe.parts[0].path[0];
  const at = polygon.indexOf('ARC') + 1;
  assert.ok(at > 0);
  const original = inspectPlane(probe, area).geometryDigest;
  polygon[at] += 1.14e-13;
  assert.equal(inspectPlane(probe, area).geometryDigest, original);
  polygon[at] += 0.001;
  assert.notEqual(inspectPlane(probe, area).geometryDigest, original);
  polygon[at] -= 0.001;
  polygon[0] += 1e-6;
  assert.notEqual(inspectPlane(probe, area).geometryDigest, original);
});

import { protectedPlaneIssue } from '../src/lesson-evidence.js';
test('A frame edited outside the five-pad sampling zone still invalidates stale copper', () => {
  const cropped = planeCheck('3V3', 'solid', ['R', 24, 2176, 2952, 500, 0, 0], fills);
  assert.equal(cropped.reason, 'stale');
  const grown = planeCheck('3V3', 'solid', ['R', 24, 2176, 2952, 2380, 0, 0], fills);
  assert.equal(grown.reason, 'stale');
  assert.equal(planeCheck('3V3', 'solid', area.boundary, fills).frameConsistent, true);
});
test('Existing plane protection checks contour and actual fill, including both six-layer grounds', () => {
  const order = [1, 15, 16, 17, 18, 2];
  const pours = [
    { id: 'a', net: 'GND', layer: 15 },
    { id: 'b', net: '3V3', layer: 17 },
    { id: 'c', net: 'GND', layer: 18 },
  ];
  const checks = pours.map((p) => ({
    ...p,
    ok: true,
    actualFill: true,
    geometryDigest:
      p.net === 'GND'
        ? '589fab45196cd29e9204291252147937942b2f57b38a1581d7ce08c2a4a7652d'
        : 'cc84a43a85869ad0e0d0e12b4fc34fb1757ae502bbc2b5cb79916e64ae27ac80',
  }));
  assert.equal(protectedPlaneIssue(6, pours, checks, order), '');
  assert.match(protectedPlaneIssue(6, pours.slice(1), checks, order), /L2 GND/);
  assert.match(protectedPlaneIssue(6, pours, checks.slice(0, 2), order), /L5 GND/);
  checks[1].geometryDigest = '0'.repeat(64);
  assert.match(protectedPlaneIssue(6, pours, checks, order), /L4 3V3/);
  assert.match(protectedPlaneIssue(2, [], [], [1, 2]), /L2 GND/);
  assert.equal(protectedPlaneIssue(4, [pours[0]], checks, [1, 15, 16, 2]), '');
  checks[0].geometryDigest = '1'.repeat(64);
  assert.match(protectedPlaneIssue(4, [pours[0]], checks, [1, 15, 16, 2]), /L2 GND/);
});
