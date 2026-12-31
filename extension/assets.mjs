import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import JSZip from 'jszip';

export async function collect() {
  const at = (name) => path.resolve('../edge', name);
  const files = new JSZip(),
    tracks = {},
    layouts = {},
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
    for (const stage of ['routed', 'layout']) {
      const base = (stage === 'routed' ? 'templates' : 'layouts') + '/' + order + '/';
      const filesIn = json(
        (stage === 'routed' ? 'evidence' : 'draft-evidence') + '/' + order + '/report.json'
      ).sourceSHA256;
      if (stage === 'layout') layouts[order] = filesIn;
      for (const [name, want] of Object.entries(filesIn)) {
        if (!/^[\w./-]+$/.test(name) || name.includes('..')) throw Error(name);
        const b = fs.readFileSync(at(base + name));
        if (createHash('sha256').update(b).digest('hex') !== want)
          throw Error('Reference changed ' + base + name);
        add(stage + '/' + order + '/' + name, b);
        if (!name.endsWith('.epcb2') || stage === 'layout') continue;
        const lines = b.toString('utf8').split(/\r?\n/).filter(Boolean);
        const last = lines.findLastIndex((s) => s.startsWith('{"type":"DOCHEAD"'));
        tracks[order] = lines
          .slice(last)
          .filter((s) => s.startsWith('{"type":"LINE"'))
          .map((s) => {
            const v = JSON.parse(s.split('||')[1].slice(0, -1));
            return [v.layerId, v.startX, v.startY, v.endX, v.endY, v.width];
          });
        if (tracks[order].length !== report.traces) throw Error('Layout differs from report');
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
  return {
    packed: await files.generateAsync({
      type: 'base64',
      compression: 'DEFLATE',
      compressionOptions: { level: 8 },
    }),
    tracks,
    layouts,
    evidence,
    records,
  };
}
