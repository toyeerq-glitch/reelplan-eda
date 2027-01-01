// Verify the distributed archive including every declared menu binding.
// This is a structural check. Use the Pro CLI test for live PCB data.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import JSZip from 'jszip';
process.chdir(fileURLToPath(new URL('.', import.meta.url)));
const config = JSON.parse(fs.readFileSync('extension.json', 'utf8'));
const file = process.argv[2] || path.join('out', config.name + '-v' + config.version + '.eext');
const bin = fs.readFileSync(file),
  zip = await JSZip.loadAsync(bin, { checkCRC32: true });
const get = (name) => {
  const f = zip.file(name);
  assert(f, 'Missing ' + name);
  return f.async('string');
};
const m = JSON.parse(await get('extension.json'));
assert.deepEqual(m, config);
assert.equal(m.activationEvents?.onStartupFinished, true);
assert.match(m.uuid, /^[0-9a-f]{32}$/i);
assert.match(m.name, /^[\w-]+$/);
assert.match(m.version, /^\d+\.\d+\.\d+$/);
for (const k of ['displayName', 'publisher', 'description', 'license', 'entry'])
  assert(m[k]?.trim());
const cats = new Set([
  'Schematic',
  'Symbol',
  'PCB',
  'Footprint',
  'Panel',
  'Library',
  'Project',
  'Other',
]);
assert([m.categories].flat().length && [m.categories].flat().every((k) => cats.has(k)));
const icon = await zip.file(m.images.logo.replace(/^\.\//, '')).async('nodebuffer');
assert(icon.length <= 5 * 1024 ** 2);
assert.equal(icon.subarray(1, 4).toString(), 'PNG');
assert.equal(icon.readUInt32BE(16), icon.readUInt32BE(20));
assert(icon.readUInt32BE(16) >= 500);
const readme = await get('README.md');
assert.match(readme, /#嘉立创EDA AI生态热身赛/);
assert.match(readme, /新手自检/);
assert((await get('CHANGELOG.md')).includes(m.version));
const moduleText = await get(m.entry.replace(/^\.\//, '') + '.js');
const ctx = {
  TextEncoder,
  TextDecoder,
  console,
  Uint8Array,
  ArrayBuffer,
  DataView,
  URL,
  Blob,
  setTimeout,
  clearTimeout,
};
vm.runInNewContext(moduleText, ctx, { timeout: 4500 });
const api = ctx.edaEsbuildExportName,
  ids = new Set(),
  menus = [];
for (const [page, sections] of Object.entries(m.headerMenus)) {
  for (const section of sections) {
    for (const item of [section, ...section.menuItems]) {
      assert(item.id && !ids.has(item.id), 'missing or repeated id');
      ids.add(item.id);
      if (item !== section) {
        assert.equal(typeof api[item.registerFn], 'function', item.registerFn);
        menus.push(page + '.' + item.registerFn);
      }
    }
  }
}
assert(menus.includes('pcb.openInspector') && menus.includes('pcb.openDesigner'));
assert(!menus.includes('sch.openInspector') && !menus.includes('home.openInspector'));
for (const f of ['iframe/index.html', 'iframe/inspector.html']) {
  const html = await get(f);
  assert(moduleText.includes('/' + f));
  assert(
    !html.includes('/*INSPECTOR*/') && !html.includes('/*STYLE*/') && !html.includes('/*APP*/')
  );
  assert(!/<(?:script|link|img)[^>]+(?:src|href)=["']https?:\/\//i.test(html));
}
const actions = [],
  launches = [],
  rpc = new Map(),
  tools = new Map();
ctx.eda = {
  sys_IFrame: {
    openIFrame(...args) {
      actions.push(args);
      return true;
    },
  },
  sys_Help: { help: (_, ns, key) => tools.get(ns + '.' + key)?.help },
  sys_ExternalApi: { register: (ns, key, fn, help) => tools.set(ns + '.' + key, { fn, help }) },
  sys_MessageBus: {
    rpcService: (name, fn) => rpc.set(name, fn),
    push: (topic, data) => launches.push([topic, data]),
  },
  sys_Dialog: {
    showInformationMessage: (msg) => {
      throw Error(msg);
    },
  },
};
await api.activate();
assert(rpc.has('edgedesk.screen.v1') && rpc.has('edgedesk.pick.v1'));
assert(tools.has('edgedesk.checkScreen'));
assert(tools.has('edgedesk.exercise') && rpc.has('edgedesk.exercise.v1') && rpc.has('edgedesk.focus.v1'));
assert.equal(await api.openInspector(), true);
assert.equal(actions[0][0], '/iframe/inspector.html');
assert.equal(actions[0][4].grayscaleMask, false);
assert.equal(await api.openDesigner(), true);
assert.equal(actions[1][0], '/iframe/index.html');
assert.notEqual(actions[0][3], actions[1][3]);
assert.equal(await api.openDesk(), true);
assert.equal(actions[2][0], '/iframe/index.html');
assert.equal((await rpc.get('edgedesk.start.v1')()).page, 'desk');
assert.equal(launches[1][0], 'edgedesk.launch.v1');
assert.equal(launches[1][1].request.page, 'desk');
assert.equal(await api.openStarter(), true);
assert.equal(launches[2][1].request.page, 'learn');
assert(menus.includes('pcb.openWorkshop')&&menus.includes('home.openWorkshop'));
assert.equal(await api.openWorkshop(),true);
assert.equal(launches[3][1].request.page,'work');
ctx.eda.sys_IFrame.openIFrame = () => false;
await assert.rejects(() => api.openCheck(), /没能打开/);
assert.equal(launches.length, 4);
assert(menus.includes('pcb.openDesk') && menus.includes('home.openDesk'));
const noRead = await rpc.get('edgedesk.screen.v1')({ markings: 'GND VCC SDA SCL' });
assert(!noRead.liveCheck && noRead.outcome === 'HOLD');
console.log(
  JSON.stringify(
    {
      version: m.version,
      menus,
      logo: icon.readUInt32BE(16),
      toolNames: [...tools.keys()].filter((k) => k.startsWith('edgedesk.')),
      bytes: bin.length,
      sha256: createHash('sha256').update(bin).digest('hex'),
    },
    null,
    2
  )
);
