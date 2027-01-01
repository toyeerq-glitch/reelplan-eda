import { build } from 'esbuild';
import JSZip from 'jszip';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { release } from '../src/intent.js';

export async function packageSkill(assets, version) {
  if (version !== release) throw Error('Skill and manifest versions differ');
  const { packed, four, six, layouts, evidence, carrier } = assets;
  const root = 'out/skill';
  const content = JSON.stringify({
    version,
    assets: { packed, four, six, layouts, evidence, carrier },
  });
  fs.writeFileSync(root + '/bin/kit.json', content);
  await build({
    entryPoints: ['agent/cli.js'],
    bundle: true,
    platform: 'node',
    format: 'cjs',
    target: 'node20',
    charset: 'utf8',
    legalComments: 'inline',
    outfile: root + '/bin/agent.cjs',
  });
  const entries = [
    'bin/agent.cjs',
    'bin/kit.json',
    'bin/panel.html',
    'bin/Gull.html',
    'LICENSE.txt',
    'agents/openai.yaml',
    'SKILL.md',
    'scripts/edgedesk.py',
    ...[
      'register',
      'edge-help',
      'edge-plan',
      'edge-check',
      'edge-locate',
      'edge-checkScreen',
      'edge-exercise',
      'edge-open',
    ].map((k) => 'bin/' + k + '.js'),
  ];
  for (const name of [
    'hardware/review.js',
    'hardware/docio.py',
    'hardware/verify.py',
    'six/inspect_six.py',
    'six/probe.js',
    'gull/board/verify_ed02.py',
  ]) {
    const dest = 'bin/checks/' + name;
    fs.mkdirSync(path.dirname(root + '/' + dest), { recursive: true });
    fs.copyFileSync('../edge/' + name, root + '/' + dest);
    entries.push(dest);
  }
  for (const [src, dest] of [
    ['agent/advise.py', 'scripts/advise.py'],
    ['agent/coaching.py', 'scripts/coaching.py'],
    ['agent/tutor.py', 'scripts/tutor.py'],
    ['agent/lesson_checks.py', 'scripts/lesson_checks.py'],
    ['agent/teaching.py', 'scripts/teaching.py'],
    ['agent/classroom.py', 'scripts/classroom.py'],
    ['agent/classroom.html', 'scripts/classroom.html'],
    ['assistant/local_ai.py', 'scripts/local_ai.py'],
  ]) {
    fs.copyFileSync('../edge/' + src, root + '/' + dest);
    entries.push(dest);
  }
  const zip = new JSZip(),
    sums = [];
  for (const name of entries.sort()) {
    const file = fs.readFileSync(root + '/' + name);
    sums.push(createHash('sha256').update(file).digest('hex') + '  ' + name);
    zip.file('edgedesk/' + name, file, {
      createFolders: false,
      date: new Date('2026-01-01T00:00:00Z'),
    });
  }
  zip.file('edgedesk/SHA256SUMS.txt', sums.join('\n') + '\n', {
    createFolders: false,
    date: new Date('2026-01-01T00:00:00Z'),
  });
  const bytes = await zip.generateAsync({
    type: 'nodebuffer',
    compression: 'DEFLATE',
    compressionOptions: { level: 8 },
  });
  const check = await JSZip.loadAsync(bytes, { checkCRC32: true });
  if (Object.keys(check.files).length !== entries.length + 1) throw Error('Skill pack mismatch');
  fs.writeFileSync('out/edgedesk-skill-' + version + '.zip', bytes);
  console.log('skill', bytes.length, createHash('sha256').update(bytes).digest('hex'));
}
