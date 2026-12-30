// Replay the actual three compressed deliveries and saved Pro evidence without launching a client.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
import JSZip from 'jszip';
import { hash } from '../src/hash.js';
import { pairFiles, inspectReport } from '../src/proof.js';
import { checkSavedBoard } from '../src/self-check.js';
import { release } from '../src/intent.js';
const root = new URL('../../edge/acceptance/', import.meta.url);
const read = (name) => fs.readFileSync(new URL(name, root));
const json = (name) => JSON.parse(read(name));
const marks = { GV: 'GND VCC SCL SDA', VG: 'VCC GND SCL SDA' };
for (const sample of ['GV', 'VG', 'layout']) {
  test('delivered ' + sample + ' archive, live Pro results and saved PCB agree', async () => {
    const r = json(sample + '/report.json'),
      native = json(sample + '/inspector.json'),
      ord = r.order;
    const dir = fileURLToPath(new URL(sample + '/', root));
    const zips = fs.readdirSync(dir).filter((n) => n.endsWith('.zip'));
    assert.equal(zips.length, 1);
    const zip = await JSZip.loadAsync(read(sample + '/' + zips[0]), { checkCRC32: true });
    const draft = sample === 'layout';
    const files = [];
    for (const [name, digest] of Object.entries(r.packageSHA256)) {
      const contents = await zip.file(name).async('uint8array');
      assert.equal(hash(contents), digest);
      files.push({
        name: name.split('/').at(-1),
        size: contents.length,
        webkitRelativePath: 'export/' + name,
        arrayBuffer: () => contents,
      });
    }
    assert.equal(files.length, draft ? 16 : 25);
    if (draft) assert.throws(() => inspectReport(r, ord), /布局/);
    else assert.equal(await pairFiles(r, ord, files), 25);
    const pcb = await zip.file('EDA/pcb/EDGE-' + ord + '-01.epcb2').async('string');
    for (const mode of ['matching', 'mismatch']) {
      const session = native[mode],
        direction = mode === 'matching' ? ord : ord === 'GV' ? 'VG' : 'GV';
      const template = fs.readFileSync(
        new URL(
          '../../edge/templates/' + direction + '/pcb/EDGE-' + direction + '-01.epcb2',
          import.meta.url
        ),
        'utf8'
      );
      const checked = checkSavedBoard(pcb, template, marks[direction]);
      assert.equal(checked.matched, session.padsMatched);
      assert.equal(session.order, direction);
      assert.equal(session.hardwareTested, false);
      assert.equal(session.releaseAuthorized, false);
      assert.equal(session.ratlines, r.ratlines);
      assert.equal(session.pcbDrcGroups, r.pcbDrcGroups);
      assert.equal(session.liveCheck, true);
      assert.equal(session.links.length, 4);
      assert.equal(
        checked.code,
        mode === 'mismatch' ? 'POWER_HOLD' : draft ? 'LAYOUT_ONLY' : 'FILE_MATCH'
      );
    }
    assert.equal(native.version, release);
    assert.equal(native.locate.selected, true);
    assert.equal(native.locate.ref, 'J1');
    assert.equal(native.incomplete.liveCheck, false);
    assert.equal(native.matching.reason, draft ? 'UNROUTED' : 'PCB_MATCH');
    assert.equal(native.mismatch.reason, 'POWER_HOLD');
    assert.equal(native.sourceUnchanged, true);
  });
}
