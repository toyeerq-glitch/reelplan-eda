// Build local review assets. No credentials, network, push or deployment.
import { build } from 'esbuild';
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { evidence } from './sources.mjs';
import { inspectPack } from './check.js';
import { hash } from '../src/hash.js';
import { release } from '../src/intent.js';

const folder = new URL('./', import.meta.url);
const read = (name) => readFileSync(new URL(name, folder));
const dir = new URL('../../docs/edgedesk/', folder);
const check = process.argv.includes('--check');
const sums = [];
function output(name, value) {
  const bytes = typeof value === 'string' ? Buffer.from(value, 'utf8') : value;
  const url = new URL(name, dir);
  if (check) {
    if (!readFileSync(url).equals(bytes)) throw Error('页面或构建产物已变化 ' + name);
  } else writeFileSync(url, bytes);
  sums.push(hash(bytes) + '  ' + name);
}
if (!check) mkdirSync(dir, { recursive: true });
const data = evidence();
for (const id of ['GV', 'VG', 'layout']) {
  const record = data[id];
  await inspectPack(record);
  delete record.references;
  record.image = read('../../edge/acceptance/' + id + '/pcb.png').toString('base64');
}

const pkg = 'EdgeDesk-' + release + '.eext';
const bundle = await build({
  absWorkingDir: fileURLToPath(folder), entryPoints: ['page.js'], bundle: true,
  format: 'iife', minify: true, write: false, charset: 'utf8', platform: 'browser',
  target: 'es2021', legalComments: 'inline',
});
const html = read('page.html').toString('utf8')
  .replaceAll('LOGO_HERE', read('../images/logo.png').toString('base64'))
  .replace('DATA_HERE', () => JSON.stringify(data).replaceAll('<', '\\u003c'))
  .replace('JS_HERE', () => bundle.outputFiles[0].text.replace(/<\/script/gi, '<\\/script'));
if (!html.includes('href="' + pkg + '"')) throw Error('请同步更新页面上的插件版本');
output('index.html', html);
output(pkg, read('../out/reelplan-edgedesk-v' + release + '.eext'));
output('EdgeDesk.html', read('../out/demo.html'));
output('Gull.html', read('../out/Gull.html'));
output('edgedesk-skill-' + release + '.zip', read('../out/edgedesk-skill-' + release + '.zip'));
output('EdgeDesk-Gull-' + release + '.zip', read('../out/EdgeDesk-Gull-' + release + '.zip'));
output('LICENSE.txt', read('../out/LICENSE.txt'));
output('SHA256SUMS.txt', sums.join('\n') + '\n');
console.log(check ? '逐字节复算一致' : '本地复核页已生成', release, sums.length);
