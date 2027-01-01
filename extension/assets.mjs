import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import JSZip from 'jszip';

export async function collect() {
  const at = (name) => path.resolve('../edge', name);
  const files = new JSZip(),
    tracks = {},
    layouts = {},
    six = {},
    four = {},
    atlas = {},
    projection = {},
    evidence = {},
    records = {};
  const add = (name, b) =>
    files.file(name, b, { createFolders: false, date: new Date('2026-01-01T00:00:00Z') });
  const json = (name) => JSON.parse(fs.readFileSync(at(name), 'utf8'));
  const str = (name) => fs.readFileSync(at(name), 'utf8');
  for (const order of ['GV', 'VG']) {
    const report = json('evidence/' + order + '/report.json');
    evidence[order] = report;
    if (
      report.status !== 'CHECKED_IN_EDA' ||
      report.pads !== 58 ||
      report.pcbDrcGroups ||
      report.schDrc ||
      report.ratlines
    )
      throw Error('Missing validated reference ' + order);
    for (const stage of ['routed', 'layout', 'four', 'six']) {
      const base =
        { routed: 'templates', layout: 'layouts', six: 'six', four: 'four' }[stage] +
        '/' +
        order +
        '/';
      const kit = json(
        { routed: 'evidence', layout: 'draft-evidence', six: 'six', four: 'four' }[stage] +
          '/' +
          order +
          '/report.json',
      );
      const filesIn = kit.sourceSHA256;
      if (stage === 'layout') layouts[order] = filesIn;
      if (stage === 'four') {
        if (
          kit.status !== 'FOUR_LAYER_LAB_CHECKED' ||
          kit.pads !== 58 ||
          kit.traces !== 19 ||
          kit.copperIds.join() !== '1,15,16,2' ||
          kit.fills.join() !== '15,GND,16,3V3' ||
          kit.ratlines !== 0 ||
          kit.pcbDrcGroups !== 0 ||
          kit.schDrc !== 0 ||
          kit.schNetEqualsPcbNet !== true ||
          kit.hardwareTested !== false ||
          kit.releaseAuthorized !== false
        )
          throw Error('Missing verified four-layer reference');
        four[order] = kit;
      }
      if (stage === 'six') {
        if (
          kit.status !== 'SIX_LAYER_LAB_CHECKED' ||
          kit.pads !== 58 ||
          kit.traces !== 19 ||
          kit.copperIds.join() !== '1,15,16,17,18,2' ||
          kit.ratlines ||
          kit.pcbDrcGroups ||
          kit.schDrc
        )
          throw Error('Missing verified learning board');
        six[order] = kit;
        projection[order] = { pads: json(base + 'projection.json') };
        if (projection[order].pads.length !== kit.pads) throw Error('Missing pad geometry');
      }
      for (const [name, want] of Object.entries(filesIn)) {
        if (!/^[\w./-]+$/.test(name) || name.includes('..')) throw Error(name);
        const b = fs.readFileSync(at(base + name));
        if (createHash('sha256').update(b).digest('hex') !== want)
          throw Error('Reference changed ' + base + name);
        add(stage + '/' + order + '/' + name, b);
        if (!name.endsWith('.epcb2') || stage === 'layout') continue;
        const lines = b.toString('utf8').split(/\r?\n/).filter(Boolean);
        const last = lines.findLastIndex((s) => s.startsWith('{"type":"DOCHEAD"'));
        const paths = lines
          .slice(last)
          .filter((s) => s.startsWith('{"type":"LINE"'))
          .map((s) => {
            const v = JSON.parse(s.split('||')[1].slice(0, -1));
            const a = [v.layerId, v.startX, v.startY, v.endX, v.endY, v.width];
            return [...a, v.netName];
          });
        if (paths.length !== kit.traces) throw Error('Layout differs from report');
        if (stage === 'six') projection[order].paths = paths;
        else if (stage === 'routed') tracks[order] = paths.map((row) => row.slice(0, 6));
        if (order === 'GV') atlas[stage] = paths;
      }
    }
    for (const name of [
      'report.json',
      'readback.json',
      'independent.json',
      'bom.tsv',
      'pnp.tsv',
      'schematic.png',
      'preview.png',
      'pcb.png',
    ])
      add('evidence/' + order + '/' + name, fs.readFileSync(at('evidence/' + order + '/' + name)));
  }
  for (const name of ['review.js', 'verify.py', 'docio.py'])
    add('verify/' + name, str('hardware/' + name));
  for (const name of ['code.py', 'boot.py', 'device.py', 'packets.py', 'oled.py', 'rhythm.py'])
    add('CIRCUITPY/' + name, str('firmware/' + name));
  for (const name of ['indicator', 'alt', 'sensor'])
    records[name] = JSON.parse(fs.readFileSync('./fixtures/' + name + '.json', 'utf8'));
  add('LICENSE.txt', fs.readFileSync('../LICENSE'));
  const carrierFiles = new JSZip();
  const base = 'gull/board/';
  const report = json(base + 'evidence/report.json');
  if (
    report.status !== 'CHECKED_IN_EDA' ||
    report.board !== 'ED-02' ||
    report.pads !== 58 ||
    report.traces !== 47 ||
    report.pcbDrcGroups ||
    report.schDrc ||
    report.ratlines ||
    report.hardwareTested ||
    report.releaseAuthorized
  )
    throw Error('Missing verified ED-02');
  for (const [name, want] of Object.entries(report.sourceSHA256)) {
    if (!/^[\w./-]+$/.test(name) || name.includes('..')) throw Error(name);
    const b = fs.readFileSync(at(base + 'ED-02/' + name));
    if (createHash('sha256').update(b).digest('hex') !== want)
      throw Error('ED-02 reference changed ' + name);
    carrierFiles.file(name, b, { createFolders: false, date: new Date('2026-01-01T00:00:00Z') });
  }
  const carrier = {
    report,
    packed: await carrierFiles.generateAsync({
      type: 'base64',
      compression: 'DEFLATE',
      compressionOptions: { level: 8 },
    }),
  };
  return {
    carrier,
    packed: await files.generateAsync({
      type: 'base64',
      compression: 'DEFLATE',
      compressionOptions: { level: 8 },
    }),
    tracks,
    four,
    atlas,
    layouts,
    six,
    projection,
    evidence,
    records,
  };
}
