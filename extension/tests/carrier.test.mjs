import { test } from 'node:test';
import assert from 'node:assert/strict';
import { collect } from '../assets.mjs';
import { carrierProject, carrierSources } from '../ui/portable.js';
import { fileText } from '../src/lesson-file.js';
import { compareCarrier, header } from '../src/carrier.js';
import { checkSavedBoard } from '../src/self-check.js';
import { boardSource } from '../ui/export.js';
import { encode565, decode565 } from '../src/quantize.js';

const assets = await collect(),
  { pcb } = await carrierSources(assets.carrier);
test('ED-02 packages a separate 8-way display and reopens all 58 pads', async () => {
  const file = await carrierProject(assets.carrier);
  const board = await fileText(file.filename, file.bytes);
  const check = compareCarrier(board, pcb);
  assert.equal(check.code, 'FILE_MATCH');
  assert.deepEqual(
    check.j2.map((j) => j.net),
    header
  );
  assert.equal(check.matched, 58);
  assert.equal(check.traces, 47);
  assert.equal(check.releaseAuthorized, false);
  assert.equal(check.hardwareTested, false);
  assert.equal(check.liveCheck, false);
  const four = await boardSource(assets, 'GV');
  assert.throws(() => compareCarrier(four, pcb), /J1/);
  assert.notEqual(checkSavedBoard(board, four, 'GND 3V3 SCL SDA').code, 'FILE_MATCH');
  const tamper = JSON.parse(JSON.stringify(assets.carrier));
  tamper.report.sourceSHA256['pcb/GULL-ED-02.epcb2'] = '0'.repeat(64);
  await assert.rejects(carrierProject(tamper));
});
test('a wrong signal, missed ground and changed trace cannot pass', () => {
  for (const [want, wrong, reason] of [
    ['LCD_RST', 'LCD_DC', 'SIGNAL_HOLD'],
    ['3V3', 'GND', 'POWER_HOLD'],
  ]) {
    const corrupted = pcb.replaceAll('"padNet":"' + want + '"', '"padNet":"' + wrong + '"');
    const r = compareCarrier(corrupted, pcb);
    assert.equal(r.code, reason);
    assert.ok(r.matched < 58);
  }
  const broken = pcb
    .split('\n')
    .filter((l) => !(l.startsWith('{"type":"LINE"') && l.includes('"netName":"MOSI"')))
    .join('\n');
  const r = compareCarrier(broken, pcb);
  assert.equal(r.code, 'BOARD_HOLD');
  assert.equal(r.matched, 58);
  assert.equal(r.wiring, false);
});
test('320 × 240 / RGB565 has fixed endpoints, byte order and bounded mean error on all 256 greys', () => {
  const pixels = new Uint8ClampedArray(320 * 240 * 4);
  for (let y = 0; y < 240; y++)
    for (let x = 0; x < 320; x++) {
      const k = 4 * (y * 320 + x),
        v = (y >> 3) * 40 + (x >> 3);
      pixels.fill(v, k, k + 3);
      pixels[k + 3] = 255;
    }
  pixels.set(
    [255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 255, 255],
    pixels.length - 16
  );
  const frame = encode565(pixels),
    recovered = decode565(frame);
  assert.equal(frame.length, 153600);
  assert.deepEqual([...frame.slice(-8)], [248, 0, 7, 224, 0, 31, 255, 255]);
  assert.deepEqual([...frame.slice(0, 2)], [0, 0]);
  assert.deepEqual(encode565(pixels), frame);
  for (let i = 0; i <= 255; i++)
    for (let c = 0; c < 3; c++) {
      let amount = 0;
      for (let k = 0; k < 64; k++) {
        const x = (i % 40) * 8 + (k & 7),
          y = ((i / 40) | 0) * 8 + (k >> 3);
        amount += recovered[(320 * y + x) * 4 + c];
      }
      assert.ok(Math.abs(amount / 64 - i) < 1);
    }
  assert.throws(() => decode565(frame.slice(2)));
  assert.throws(() => encode565(frame));
});
