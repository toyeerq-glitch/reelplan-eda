import test from 'node:test';
import assert from 'node:assert/strict';
import { evidence } from './sources.mjs';
import { inspectPack, compare } from './check.js';

const source = evidence();
const markGV = 'GND VCC SCL SDA';
const markVG = 'VCC GND SCL SDA';

test('同一块名牌的 BOM 和坐标逐字节相同，仍能拦截只有布局的工程', async () => {
  const a = await inspectPack(source.GV);
  const b = await inspectPack(source.layout);
  const one = compare(a, markGV);
  const two = compare(b, markGV);
  assert.equal(one.tag, two.tag);
  assert.equal(one.bom, two.bom);
  assert.equal(one.pnp, two.pnp);
  assert.notEqual(one.pcb, two.pcb);
  assert.deepEqual([one.matched, one.ratlines, one.traces, one.code], [58, 0, 53, 'FILE_MATCH']);
  assert.deepEqual([two.matched, two.ratlines, two.traces, two.code], [58, 24, 0, 'LAYOUT_ONLY']);
  assert.equal(two.liveCheck, false);
  assert.equal(one.releaseAuthorized, false);
});

test('保留原始编号与两张表的来源行，追到同一坐标却脚序相反的 J1', async () => {
  const yu = await inspectPack(source.GV);
  const sun = await inspectPack(source.VG);
  const wrong = compare(yu, markVG);
  const right = compare(sun, markVG);
  assert.deepEqual([wrong.code, wrong.matched], ['POWER_HOLD', 56]);
  assert.deepEqual(wrong.pins.filter((p) => !p.exact).map((p) => p.pin), [1, 2]);
  assert.deepEqual([wrong.j1.sku, right.j1.sku], ['ED-OLED-GV', 'ED-OLED-VG']);
  assert.deepEqual([wrong.j1.x, wrong.j1.y], [right.j1.x, right.j1.y]);
  assert.deepEqual([wrong.j1.bomLine, wrong.j1.pnpLine], [3, 3]);
  assert.equal(right.code, 'FILE_MATCH');
  assert.deepEqual([wrong.j1.smd, right.j1.smd], [false, false]);
  assert.equal(right.hardwareTested, false);
  assert.throws(() => compare(sun, 'GND VCC SDA SCL'), /时钟/);
});

test('布局版和布线版共用板号，混用历史读数、原件或删去摘要时停止', async () => {
  const stale = structuredClone(source.layout);
  stale.reader = source.GV.reader;
  await assert.rejects(inspectPack(stale), /回读/);
  const omitted = structuredClone(source.GV);
  delete omitted.report.packageSHA256['参考底板-BOM.tsv'];
  await assert.rejects(inspectPack(omitted), /清单/);
  const swapped = { ...source.GV, zip: source.layout.zip };
  await assert.rejects(inspectPack(swapped), /交付/);
  const mixed = structuredClone(source.VG);
  mixed.report.sourceSHA256['pcb/EDGE-VG-01.epcb2'] = 'a'.repeat(64);
  await assert.rejects(inspectPack(mixed), /双份摘要/);
  const replaced = structuredClone(source.GV);
  replaced.reader.mismatch.links[0].padNet = 'SDA';
  await assert.rejects(inspectPack(replaced), /回读/);
});

test('按批核对 J1，单独记录错料与错脚，未给编号不能凭脚序推断', async () => {
  const { trace } = await import('./check.js');
  const pack = await inspectPack(source.GV);
  const job = { count: 17, markings: markGV, sku: 'ED-OLED-VG' };
  const wrongPart = trace(pack, job);
  assert.equal(wrongPart.file.code, 'FILE_MATCH');
  assert.deepEqual(wrongPart.holds, ['PART_HOLD']);
  assert.equal(wrongPart.affectedJ1, 17);
  assert.equal(wrongPart.demand.find((d) => d.sku === 'ED-R4K7-P762').quantity, 34);
  const wrongPins = trace(pack, { ...job, sku: 'ED-OLED-GV', markings: markVG });
  assert.deepEqual(wrongPins.holds, ['POWER_HOLD']);
  const unknown = trace(pack, { ...job, sku: '' });
  assert.deepEqual(unknown.holds, ['NEED_PART']);
  const good = trace(pack, { ...job, sku: 'ED-OLED-GV' });
  assert.equal(good.affectedJ1, 0);
  assert.equal(good.file.releaseAuthorized, false);
  assert.equal(good.state, 'REVIEW_ONLY');
  assert.throws(() => trace(pack, { ...job, count: 0.5 }), /板数/);
  assert.throws(() => trace(pack, { ...job, count: 1000001 }), /板数/);
});

test('命令行保留工单文件，离线重算会拒绝被改过的受影响数量', async () => {
  const { spawnSync } = await import('node:child_process');
  const { fileURLToPath } = await import('node:url');
  const command = fileURLToPath(new URL('order.mjs', import.meta.url));
  const run = (args, input) => spawnSync(process.execPath, [command, ...args],
    { encoding: 'utf8', input, timeout: 12000 });
  const original = run(['GV', '17', 'ED-OLED-VG', markVG]);
  assert.equal(original.status, 3);
  const output = JSON.parse(original.stdout);
  assert.deepEqual(output.holds, ['POWER_HOLD', 'PART_HOLD']);
  assert.equal(run(['--verify'], original.stdout).status, 0);
  output.affectedJ1 = 0;
  assert.equal(run(['--verify'], JSON.stringify(output)).status, 2);
  assert.equal(run(['VG', '17', 'ED-OLED-VG', markVG]).status, 0);
  assert.equal(run(['layout', '17', 'ED-OLED-GV', markGV]).status, 3);
  assert.equal(run(['GV', '0', 'ED-OLED-GV', markGV]).status, 2);
});

test('逐项比对独立导出的两表和 58 个焊盘，错误的基板证据不能套用', async () => {
  const other = { ...source.GV, exported: source.VG.exported };
  await assert.rejects(inspectPack(other), /独立导出/);
  const foreign = structuredClone(source.GV);
  foreign.exported.pads.J1[0][3] = '3V3';
  await assert.rejects(inspectPack(foreign), /独立导出/);
  const notOurs = structuredClone(source.GV);
  notOurs.reader.sample = 'VG';
  await assert.rejects(inspectPack(notOurs), /回读/);
});
