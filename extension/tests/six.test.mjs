import { test } from 'node:test';
import assert from 'node:assert/strict';
import JSZip from 'jszip';
import { collect } from '../assets.mjs';
import { defaults } from '../src/intent.js';
import { readSavedBoard, checkSavedBoard } from '../src/self-check.js';
import { inspectLayers, LESSON_MM } from '../src/stack.js';
import { portableProject } from '../ui/portable.js';
import { boardSource, createArchive } from '../ui/export.js';

const assets = await collect();
const profile = { ...defaults, tag: 'LAB-06', icon: 'chip' };
const labels = { GV: 'GND VCC SCL SDA', VG: 'VCC GND SCL SDA' };
for (const order of ['GV', 'VG']) {
  test('6L lab ' + order + ' · opens as a distinct unapproved lesson with all layers', async () => {
    const file = await portableProject({ profile, lessonOrder: order }, assets, 'six');
    const z = await JSZip.loadAsync(file.bytes, { checkCRC32: true });
    const raw = await z.file(file.title + '.epru').async('string');
    const reference = await boardSource(assets, order, 'six');
    const actual = checkSavedBoard(raw, reference, labels[order]);
    assert.equal(actual.matched, 58);
    assert.equal(actual.copperLayers, 6);
    assert.equal(actual.traces, 19);
    assert.equal(actual.code, 'FILE_MATCH');
    assert.equal(file.releaseAuthorized, false);
    assert.equal(file.hardwareTested, false);
    const other = order === 'GV' ? 'VG' : 'GV';
    const bad = checkSavedBoard(raw, await boardSource(assets, other, 'six'), labels[other]);
    assert.equal(bad.code, 'POWER_HOLD');
    assert.equal(bad.matched, 56);
    const changed = raw.replace('"thickness":3.008', '"thickness":3.9');
    assert.notEqual(changed, raw);
    assert.equal(checkSavedBoard(changed, reference, labels[order]).code, 'WIRING_CHANGED');
    assert.equal(readSavedBoard(await boardSource(assets, order)).copperLayers, 2);
    assert.match(file.title, /^EdgeDesk-Lab6L-LAB-06/);
  });
}
test('6L lab · no silent screen selection or route receipt, no flash zip', async () => {
  await assert.rejects(portableProject({ profile }, assets, 'six'), /请选择/);
  await assert.rejects(
    portableProject({ profile, lessonOrder: 'VG', compatible: true }, assets, 'six'),
    /不继承/
  );
  await assert.rejects(
    createArchive({ profile, order: 'GV', compatible: true }, assets, 'six'),
    /未知/
  );
});
function live() {
  const report = assets.six.GV;
  const layers = report.physicalIds.map((layerId, i) => ({
    layerId,
    zIndex: 100 + i,
    kind: i % 2 ? 'dielectric' : 'copper',
    thickness: report.readThickness[i],
  }));
  const stack = { layers, unit: 'mil' };
  const enabled = report.copperIds.slice();
  const lines = [
    [1, 'SCL', 6],
    [1, 'SDA', 5],
    [16, 'KEY_A', 3],
    [2, 'KEY_B', 5],
  ].flatMap(([n, s, k]) => Array.from({ length: k }, () => [n, s]));
  const pours = report.fills.map(([layer, net]) => ({ id: 'id' + layer, layer, net }));
  return { enabled, stack, lines, pours, copper: pours.map((x) => x.id) };
}
test('6L lab · active layers must agree with actual z-order and dielectric separation', () => {
  const ok = inspectLayers(live());
  assert.deepEqual(ok.notes, []);
  assert.equal(ok.ground, true);
  assert.equal(ok.copperLayers, 6);
  assert.equal(ok.thicknessMm.length, 11);
  assert.equal(ok.impedanceValidated, false);
  for (const tamper of [
    (a) => a.stack.layers.splice(2, 8),
    (a) => a.stack.layers.reverse(),
    (a) => a.enabled.pop(),
    (a) => (a.stack.layers[2].zIndex = 100),
    (a) => (a.stack.layers[5].thickness = 0),
    (a) => (a.stack.layers[3].thickness *= 2),
    (a) => (a.stack.unit = 'inch'),
    (a) => a.copper.pop(),
    (a) => (a.pours[1].net = 'GND'),
    (a) => (a.lines[1][0] = 2),
    (a) => a.lines.pop(),
    (a) => (a.copper[1] = a.copper[0]),
  ]) {
    const data = live();
    tamper(data);
    assert.ok(inspectLayers(data).notes.length);
  }
  const inMM = live();
  inMM.stack.unit = 'mm';
  inMM.stack.layers.forEach((x, i) => (x.thickness = LESSON_MM[i]));
  assert.deepEqual(inspectLayers(inMM).notes, []);
});
