// Public inputs only. No file selection, project discovery or connections to the editor.
import { readFileSync, readdirSync } from 'node:fs';

const root = new URL('../../edge/', import.meta.url);
const file = (name) => readFileSync(new URL(name, root));
const json = (name) => JSON.parse(file(name).toString('utf8'));

export function evidence() {
  const references = Object.fromEntries(['GV', 'VG'].map((order) => [
    order,
    file('templates/' + order + '/pcb/EDGE-' + order + '-01.epcb2').toString('utf8'),
  ]));
  const out = { references };
  for (const id of ['GV', 'VG', 'layout']) {
    const folder = 'acceptance/' + id + '/';
    const names = readdirSync(new URL(folder, root)).filter((s) => s.endsWith('.zip'));
    if (names.length !== 1) throw Error('样例 ZIP 数量错误 ' + id);
    const base = id === 'layout' ? 'draft-evidence/GV/' : 'evidence/' + id + '/';
    const raw = json(base + 'readback.json');
    out[id] = {
      exported: {
        bom: Array.from(file(base + 'bom.tsv')), pnp: Array.from(file(base + 'pnp.tsv')),
        pads: raw.padInfo, ratlines: raw.rat.total, pcbDrcGroups: raw.pcbDrc.length,
      },
      id,
      name: names[0],
      zip: file(folder + names[0]).toString('base64'),
      report: json(folder + 'report.json'),
      reader: json(folder + 'inspector.json'),
      references,
    };
  }
  return out;
}
