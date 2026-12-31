import { test } from 'node:test';
import assert from 'node:assert/strict';
import JSZip from 'jszip';
import { collect } from '../assets.mjs';
import { defaults } from '../src/intent.js';
import { checkSavedBoard } from '../src/self-check.js';
import { fileText } from '../src/lesson-file.js';
import { portableProject } from '../ui/portable.js';
import { boardSource } from '../ui/export.js';
import { layersSVG, projectRoots, importNew } from '../ui/learn.js';

const assets = await collect();
const pkg = await portableProject({ profile: defaults, lessonOrder: 'GV' }, assets, 'six');

test('reopen a portable lesson and point out the two actual mismatches', async () => {
  const data = await fileText('我的工程.epro2', pkg.bytes);
  const res = checkSavedBoard(data, await boardSource(assets, 'VG', 'six'), 'VCC GND SCL SDA');
  assert.equal(res.matched, 56);
  assert.deepEqual(
    res.misses.map((d) => d.key),
    ['J1.1', 'J1.2']
  );
  assert.equal(res.code, 'POWER_HOLD');
  assert.equal(res.liveCheck, false);
});
test('do not unpack extra files, paths, oversized streams or damaged projects', async () => {
  for (const k of ['extra', 'path', 'large', 'damaged']) {
    const z = await JSZip.loadAsync(pkg.bytes);
    const entry = pkg.title + '.epru';
    if (k === 'extra') z.file('extra', 'a');
    if (k === 'path') {
      z.remove(entry);
      z.file('other/../' + entry, 'x', { createFolders: false });
    }
    if (k === 'large') z.file(entry, 'a'.repeat(1500000));
    const b = await z.generateAsync({ type: 'uint8array', compression: 'DEFLATE' });
    if (k === 'damaged') b[80] ^= 127;
    await assert.rejects(fileText('lab.epro2', b), /只支持/);
  }
});
test('teaching illustration draws six sets of 58 pad references and the actual 19 lines', () => {
  for (const geom of Object.values(assets.projection)) {
    const svg = layersSVG(geom, 2);
    assert.equal(svg.match(/<title>/g).length, 6 * 58);
    assert.equal(svg.match(/stroke-linecap=/g).length, 19);
  }
});
test('desktop import stops on collision, stale roots or an unknown result', async () => {
  const root = 'D:/workspace/projects';
  let saved = false;
  const api = {
    sys_FileSystem: {
      async getProjectsPaths() {
        return [root, 'bad', '../temp', root];
      },
      async existsPathInFileSystem() {
        return true;
      },
    },
    sys_FileManager: {
      async extractProjectInfo() {
        return { title: pkg.title };
      },
      async importProjectByProjectFile(f, type, options, target) {
        assert.equal(f.name, pkg.filename);
        assert.equal(type, 'JLCEDA Pro');
        assert.equal(target.folderPath, root);
        assert.equal(target.operation, 'Offline Client Local Path');
        saved = true;
        return { uuid: 'local' };
      },
    },
  };
  assert.deepEqual(await projectRoots(api), [root]);
  await assert.rejects(importNew(api, pkg, 'C:/elsewhere'), /目录/);
  await assert.rejects(importNew(api, pkg, root), /已存在/);
  assert.equal(saved, false);
  api.sys_FileSystem.existsPathInFileSystem = async (path) => path === root;
  assert.equal(await importNew(api, pkg, root), true);
  assert.equal(saved, true);
});
