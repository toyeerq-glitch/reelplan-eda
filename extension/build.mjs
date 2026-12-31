import fs from 'node:fs';
import { collect } from './assets.mjs';
import { build } from 'esbuild';
import JSZip from 'jszip';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
process.chdir(fileURLToPath(new URL('.', import.meta.url)));
const manifest = JSON.parse(fs.readFileSync('extension.json', 'utf8'));
if (!/^[a-z0-9]{32}$/.test(manifest.uuid)) throw Error('invalid extension UUID');
fs.mkdirSync('out/skill/bin', { recursive: true });
const write = (path, x) => fs.writeFileSync('out/' + path, x);
const read = (x) => fs.readFileSync(x, 'utf8');
const bundled = {
  '@noble/hashes': 'LICENSE',
  jszip: 'LICENSE.markdown',
  pako: 'LICENSE',
  'core-util-is': 'LICENSE',
  immediate: 'LICENSE.txt',
  inherits: 'LICENSE',
  isarray: 'README.md',
  lie: 'license.md',
  'process-nextick-args': 'license.md',
  'readable-stream': 'LICENSE',
  'safe-buffer': 'LICENSE',
  setimmediate: 'LICENSE.txt',
  string_decoder: 'LICENSE',
  'util-deprecate': 'LICENSE',
};
const notices = Object.entries(bundled).map(([name, file]) => {
  const pkg = 'node_modules/' + name + '/';
  let text = read(pkg + file).trim();
  if (name === 'jszip') text = text.split('GPL version 3')[0].trim();
  if (name === 'isarray')
    text = text.split('## License').at(-1).replaceAll('&lt;', '<').replaceAll('&gt;', '>').trim();
  return name + ' ' + JSON.parse(read(pkg + 'package.json')).version + '\n' + text;
});
const notice = [read('../LICENSE').trim(), ...notices].join('\n\n') + '\n';
write('LICENSE.txt', notice);
async function compile(file, globalName) {
  const r = await build({
    absWorkingDir: process.cwd(),
    entryPoints: [file],
    bundle: true,
    write: false,
    minify: false,
    platform: 'browser',
    format: 'iife',
    globalName,
    target: 'es2021',
    treeShaking: true,
    ignoreAnnotations: true,
    legalComments: 'inline',
    charset: 'utf8',
  });
  return r.outputFiles[0].text;
}
const install = await compile('./src/register.js', 'reelplanSessionEntry');
const entry = await compile('./src/index.js', 'edaEsbuildExportName');
write('skill/bin/register.js', install + '\nreturn await reelplanSessionEntry.register();\n');
for (const name of ['inspect', 'review', 'checkBom', 'locate', 'report', 'open'])
  write(
    'skill/bin/' + name + '.js',
    'return await external.reelplan.' + name + '(__CLI__.args || {});\n'
  );
write(
  'skill/bin/help.js',
  "return await eda.sys_Help.help('external','reelplan',__CLI__.args.name);\n"
);
for (const name of ['plan', 'check', 'locate', 'checkScreen', 'open'])
  write(
    'skill/bin/edge-' + name + '.js',
    'return await external.edgedesk.' + name + '(__CLI__.args || {});\n'
  );
write(
  'skill/bin/edge-help.js',
  "return await eda.sys_Help.help('external','edgedesk',__CLI__.args.name);\n"
);
write('skill/LICENSE.txt', notice);
if (fs.existsSync('skill')) fs.cpSync('skill', 'out/skill', { recursive: true });
if (process.argv.includes('--cli')) {
  console.log('CLI tools built');
  process.exit(0);
}
const assets = await collect();
const app = await compile('ui/app.js', 'ReelPlanApp');
const template = read('ui/index.html')
  .replace('/*STYLE*/', () => read('ui/app.css') + '\n' + read('ui/learn.css'))
  .replace(
    '</body>',
    () =>
      '<pre hidden id="licenses">' +
      notice.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;') +
      '</pre></body>'
  )
  .replace('/*APP*/', () => app.replaceAll(/<\/script/gi, '<\\/script'));
function panel(payload) {
  return template.replace('/*INPUT*/null', () =>
    JSON.stringify({ assets, session: payload })
      .replaceAll('<', '\\u003c')
      .replaceAll('>', '\\u003e')
      .replaceAll('&', '\\u0026')
  );
}
write('skill/bin/panel.html', panel(null));
const inspector = read('ui/inspector.html').replace('/*INSPECTOR*/', () =>
  read('ui/inspector.js').replaceAll(/<\/script/gi, '<\\/script')
);
const files = {
  'README.md': read('README.md'),
  'CHANGELOG.md': read('CHANGELOG.md'),
  'iframe/inspector.html': inspector,
  'extension.json': read('extension.json'),
  'dist/index.js': entry,
  'iframe/index.html': panel(null),
  'images/logo.png': fs.readFileSync('images/logo.png'),
  'LICENSE.txt': notice,
};
const zip = new JSZip();
for (const [name, bytes] of Object.entries(files))
  zip.file(name, bytes, { createFolders: false, date: new Date('2026-01-01T00:00:00Z') });
const product = await zip.generateAsync({
  type: 'nodebuffer',
  compression: 'DEFLATE',
  compressionOptions: { level: 9 },
});
const actual = await JSZip.loadAsync(product, { checkCRC32: true });
for (const [name, bytes] of Object.entries(files)) {
  if (!Buffer.from(bytes).equals(await actual.file(name).async('nodebuffer')))
    throw Error('Package mismatch ' + name);
}
write(manifest.name + '-v' + manifest.version + '.eext', product);
console.log('eext', product.length, createHash('sha256').update(product).digest('hex'));
write('demo.html', panel({ kind: 'local' }));
