import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { collect } from '../assets.mjs';
import { compareBoard, registerEdge, guidance, checkScreen } from '../src/edge-tools.js';
import { configuration, defaults, plan, questionsFor, pins, validateProfile } from '../src/intent.js';
import { grid, encodeGrid, strokes, personalize } from '../src/motif.js';
import { inspectReport, pairFiles } from '../src/proof.js';
import { hash } from '../src/hash.js';
import { createArchive, receipt, permit } from '../ui/export.js';
import {
  encodeModel,
  defaultsModel,
  feature,
  classify,
  fit,
  exampleGaps,
  checksum,
  packFrame,
} from '../ui/display.js';
import { padSheet, inspections, bringup } from '../ui/bringup.js';
import JSZip from 'jszip';

const read = (s) => readFileSync(new URL('../../edge/' + s, import.meta.url));
const json = (s) => JSON.parse(read(s));
const order = 'GV';
const base = () => ({ profile: { ...defaults, tag: 'LAB-08' }, order, compatible: true });
const report = (key) => json('evidence/' + key + '/report.json');
const assets = () => ({ evidence: { GV: report('GV'), VG: report('VG') } });
function measured(key, layout = false) {
  const folder = (layout ? 'draft-evidence' : 'evidence') + '/' + key + '/';
  const raw = json(folder + 'readback.json');
  const meta = json(folder + 'report.json');
  const net = Object.fromEntries(
    Object.entries(raw.pcbNet).map(([k, v]) => [k, { fp: v.footprint, value: v.value, pins: v.pins }])
  );
  const mm = (v) => Math.round(v * 0.0254 * 1e6) / 1e6;
  const positions = read(folder + 'pnp.tsv')
    .toString('utf16le')
    .replace(/^\uFEFF/, '')
    .trim()
    .split(/\r?\n/);
  const keys = positions.shift().split('\t');
  const parts = positions.map((row) => {
    const x = Object.fromEntries(row.split('\t').map((val, i) => [keys[i], val.replace(/^"|"$/g, '')]));
    return {
      ref: x.Designator,
      side: x.Layer,
      x: parseFloat(x['Mid X']),
      y: parseFloat(x['Mid Y']),
      rot: (Number(x.Rotation) + 360) % 360,
      pads: raw.padInfo[x.Designator].map(([n, x, y, net, sh, h, layer, angle]) => ({
        n,
        x: mm(x),
        y: mm(y),
        net,
        shape: sh[0],
        w: mm(sh[1]),
        h: mm(sh[2]),
        drill: h[0],
        hole: mm(h[1]),
        layer,
        rot: Math.round(((angle % 360) + 360) % 360),
      })),
    };
  });
  return {
    record: {
      title: 'test',
      snapshot: 'unchanged',
      parts,
      outlines: [
        [
          [0, 0],
          [76.2, 0],
          [76.2, 55.88],
          [0, 55.88],
          [0, 0],
        ],
      ],
    },
    net,
    ratlines: raw.rat.total,
    groups: raw.pcbDrc.length,
    ground: meta.bottomGndFills === 1,
  };
}
test('one-line nameplate never chooses electrical options', () => {
  const t = plan({ idea: '做一块名字是小叶，板号 LEAF-07，状态是专注和休息。GND VCC SCL SDA' });
  assert.deepEqual(t.suggested, { name: '小叶', tag: 'LEAF-07', a: '专注', b: '休息', icon: 'sprout' });
  assert.equal(t.screenHint, 'GV');
  assert.equal(t.orderConfirmed || t.designWritten || t.releaseAuthorized, false);
  assert.equal(plan({ idea: 'VCC GND SCL SDA' }).screenHint, 'VG');
});
test('repeated matching pin order remains a constraint and conflicting orders stop generation', () => {
  for (const [line, code] of [
    ['GND VCC SCL SDA', 'GV'],
    ['VCC GND SCL SDA', 'VG'],
  ]) {
    const t = plan({ idea: '脚序 ' + line + '，再确认 ' + line });
    assert.equal(t.screenHint, code);
    assert.equal(t.orderConfirmed, false);
    assert.deepEqual(t.reasons, []);
  }
  const conflict = plan({ idea: 'GND VCC SCL SDA 或 VCC GND SCL SDA' });
  assert.equal(conflict.screenHint, null);
  assert.ok(conflict.reasons.length);
  for (const noun of ['工位名牌', '桌面电子名牌', '桌牌', '小屏']) {
    assert.equal(plan({ idea: '做一个叫小叶的' + noun }).suggested.name, '小叶');
  }
});
test('live screen comparison catches a turned or flipped J1 even with unchanged net names', async () => {
  for (const patch of [{ side: 'B' }, { rot: 180 }, { x: 0 }]) {
    const active = measured('GV');
    Object.assign(
      active.record.parts.find((p) => p.ref === 'J1'),
      patch
    );
    const result = guidance(compareBoard(active, 'GV'), ['GND', 'VCC', 'SCL', 'SDA']);
    assert.equal(result.reason, 'PLACEMENT_HOLD');
    assert.equal(result.padsMatched, 54);
    assert.equal(result.links.filter((p) => p.exact).length, 0);
  }
  const early = await checkScreen({}, { markings: 'GND VCC SDA SCL' });
  assert.equal(early.reason, 'NEED_MARKINGS');
  assert.equal(early.liveCheck, false);
});
test('foreign hardware specifications enter the evidence form', () => {
  const requests = [
    '五伏',
    '3V3 SDA GND SCL',
    'VCC GND SDA SCL',
    'GND VCC SCL SDA 或 VCC GND SCL SDA',
    '第一脚不清楚，七针 SPI',
    'SSD1315',
    'SH1106',
    '31 针 FPC',
    '5V',
    '128×32',
    '针距 1.27mm',
    '十四针屏幕',
    '1.3 英寸 OLED',
    'ESP32-S3',
    '触摸屏',
    '带电池的桌牌',
    '蓝牙',
    '排线',
    'USB Type-C',
    'Pico W',
    '带摄像头',
  ];
  for (const idea of requests) {
    const r = plan({ idea, candidate: { name: '小白' } });
    assert.equal(r.next, 'NEED_SPECS', idea);
    assert.deepEqual(r.suggested, {});
    assert.equal(r.orderConfirmed, false);
  }
  for (const idea of [
    '不需要触摸和电池，Pico H',
    '第一针是地，四针',
    '第 1 针在左',
    '0.96 英寸，128x64，3.3V',
    '不要语音、蓝牙和传感器',
  ])
    assert.equal(plan({ idea }).next, 'CONFIRM_SCREEN', idea);
  assert.match(questionsFor('31 针 FPC')[0][2], /31 个引脚/);
  assert.doesNotMatch(questionsFor('7针带DC的屏幕')[0][2], /31/);
});
test('reject unauthorized, misleading, copied or stale suggestions', () => {
  const idea = '丝印 TX-2，称呼叫小禾，状态是空闲和工作。';
  for (const candidate of [
    { name: '不存在' },
    { order: 'GV' },
    { name: '工作' },
    { a: '小禾' },
    { name: 'TX-2' },
    { compatible: 'true' },
    { icon: 'chip' },
    { tag: 'TX-2', accept: true },
    ['TX-2'],
  ]) {
    const r = plan({ idea, candidate });
    assert.equal(r.modelSuggestion, 'REJECTED');
    assert.equal(r.orderConfirmed, false);
  }
  const r = plan({ idea: '给桌面牌署名“阿良”，忙时显示开会。', candidate: { name: '阿良', a: '开会' } });
  assert.equal(r.modelSuggestion, 'QUOTED');
  assert.equal(r.suggested.name, '阿良');
});
test('manual confirmation must be true and specific to the active project', () => {
  for (const wrong of [
    { order: 'auto' },
    { compatible: 'yes' },
    { compatible: false },
    { advanced: true },
    {
      rhythm: [
        [1, 2, 3],
        [1, 2, 3],
      ],
    },
  ])
    assert.throws(() => configuration({ ...base(), ...wrong }));
  for (const bad of [
    { tag: '../path' },
    { name: '<img>' },
    { tag: '---' },
    { a: defaults.b },
    { icon: 'pix:' + '0'.repeat(64) },
    { order: 'VG' },
  ])
    assert.throws(() => validateProfile({ ...defaults, ...bad }));
  const data = assets();
  const approved = { ...base(), accept: true, reviewId: receipt(base(), data) };
  assert.equal(permit(approved, data, 'routed').order, order);
  for (const bad of [
    { order: 'VG' },
    { accept: false },
    { profile: defaults },
    { rhythm: defaultsModel },
    { reviewId: null },
  ])
    assert.throws(() => permit({ ...approved, ...bad }, data, 'routed'));
  data.evidence.GV.sourceSHA256.z = 'changed';
  assert.throws(() => permit(approved, data, 'routed'));
});
for (const key of ['GV', 'VG']) {
  test('actual evidence ' + key + ' detects swapped power despite zero DRC', () => {
    const data = measured(key),
      r = compareBoard(data, key);
    assert.deepEqual(r.issues, []);
    assert.equal(r.padsMatched, 58);
    assert.equal(r.releaseAuthorized, false);
    const wrong = compareBoard(data, key === 'GV' ? 'VG' : 'GV');
    assert.equal(wrong.padsMatched, 56);
    assert.equal(wrong.outcome, 'HOLD');
    assert.ok(wrong.issues.every((x) => x.ref === 'J1'));
    assert.equal(compareBoard(measured(key, true), key).outcome, 'HOLD');
  });
  test('derived net names do not override measured ' + key + ' geometry', () => {
    for (const change of [
      { n: '0' },
      { x: 0 },
      { y: 0 },
      { w: 0 },
      { net: '' },
      { rot: 180 },
      { hole: 0 },
      { layer: 1 },
      { shape: 'ELLIPSE' },
    ]) {
      const data = measured(key);
      Object.assign(
        data.record.parts.find((p) => p.ref === 'J1').pads.find((p) => p.n === '1'),
        change
      );
      assert.equal(compareBoard(data, key).outcome, 'HOLD');
    }
    for (const damage of [{ ratlines: 1 }, { groups: 1 }, { ground: false }])
      assert.equal(compareBoard({ ...measured(key), ...damage }, key).outcome, 'HOLD');
  });
  test('personalization ' + key + ' changes silk only, even for 128 separate dots', () => {
    const path = Object.keys(report(key).sourceSHA256).find((f) => f.endsWith('.epcb2'));
    const src = read('templates/' + key + '/' + path).toString();
    const icon = encodeGrid(Array.from({ length: 256 }, (_, i) => (i + (i >> 4)) % 2));
    const edited = personalize(src, { tag: 'MOON-1', icon }, '000011112222');
    assert.equal(strokes(icon).length, 128);
    function other(t) {
      return t
        .trim()
        .split('\n')
        .filter((row) => {
          const [h, b] = row.split('||');
          if (!['STRING', 'POLY'].includes(JSON.parse(h).type)) return true;
          return JSON.parse(b.slice(0, -1))?.layerId !== 3;
        });
    }
    assert.deepEqual(other(edited), other(src));
    assert.match(edited, /MOON-1/);
    assert.throws(() => personalize(edited, { tag: 'B', icon }, 'x'));
    assert.throws(() => personalize('oops', { tag: 'B', icon }, 'x'));
  });
  test('verify all 5 file hashes, not only report fields ' + key, async () => {
    const r = report(key);
    const docs = inspectReport(r, key).map((path) => ({
      name: path.split('/').at(-1),
      webkitRelativePath: 'EDA/' + path,
      size: read('templates/' + key + '/' + path).length,
      arrayBuffer: () => read('templates/' + key + '/' + path),
    }));
    assert.equal(await pairFiles(r, key, docs), 5);
    assert.throws(() => inspectReport({ ...r, physicalPads: null }, key));
    assert.throws(() => inspectReport({ ...r, pin1To4: pins[key].slice().reverse() }, key));
    assert.throws(() => inspectReport({ status: 'CHECKED_IN_EDA' }, key));
    await assert.rejects(pairFiles(r, key, docs.slice(1)));
    docs[1].arrayBuffer = () => new Uint8Array([10]);
    await assert.rejects(pairFiles(r, key, docs));
  });
  test('reference ' + key + ' all physical pins and blank first-article sheet', () => {
    const spec = configuration({ ...base(), order: key });
    const table = padSheet(json('evidence/' + key + '/readback.json'));
    assert.equal(table.trim().split('\n').length, 59);
    assert.equal(table.split('\tNC\t').length - 1, 28);
    const steps = inspections(spec);
    assert.equal(steps.length, 12);
    assert.ok(steps[4][4].includes((key === 'GV' ? 'J1.2' : 'J1.1') + ' ↔ U1.36'));
    assert.doesNotMatch(bringup(spec), /<option[^>]*selected/);
  });
}
test('one-pixel orientation and invalid ink', () => {
  const bits = Array(256).fill(0);
  bits[0] = bits[1] = bits[255] = 1;
  const icon = encodeGrid(bits);
  assert.deepEqual(grid(icon), bits);
  assert.deepEqual(strokes(icon), [
    [1904, 595, 'L', 1928, 595],
    [2234, 265, 'L', 2236, 265],
  ]);
  assert.throws(() => encodeGrid(Array(256).fill(0)));
});
test('report pairing validates all 25 declared files, including edited firmware and profile', async () => {
  const r = report('GV');
  for (const patch of [{ traces: 0 }, { version: '' }, { version: null }, { traces: -1 }])
    assert.throws(() => inspectReport({ ...r, ...patch }, 'GV'));
  const packet = {
    ...r,
    checkedFiles: 25,
    artwork: {
      matched: true,
      designId: 'abcdef012345',
      tag: 'LAB-01',
      skinFrames: 12,
      pixels: 24,
      silkRuns: 12,
      rhythm: 'default',
    },
  };
  const bytes = new Map(Object.keys(r.sourceSHA256).map((k) => ['EDA/' + k, read('templates/GV/' + k)]));
  for (const path of [
    '先读我.md',
    '采购和装配.csv',
    '逐脚接线.tsv',
    '参考底板-BOM.tsv',
    '参考底板-坐标.tsv',
    '实物对照-原尺寸.html',
    '首板点亮记录.html',
    'LICENSE.txt',
    'verify/verify.py',
    'verify/review.js',
    'verify/docio.py',
    ...[
      'boot.py',
      'code.py',
      'device.py',
      'oled.py',
      'packets.py',
      'rhythm.py',
      'skin.bin',
      'rhythm.bin',
    ].map((n) => 'CIRCUITPY/' + n),
  ])
    bytes.set(path, Buffer.from('fixture ' + path));
  bytes.set(
    'profile.json',
    Buffer.from(
      JSON.stringify({
        schema: 'edgedesk.design/1',
        id: packet.artwork.designId,
        order: 'GV',
        stage: 'routed',
        profile: { tag: packet.artwork.tag },
      })
    )
  );
  packet.packageSHA256 = Object.fromEntries([...bytes].map(([path, body]) => [path, hash(body)]));
  const files = [...bytes].map(([path, body]) => ({
    name: path.split('/').at(-1),
    size: body.length,
    webkitRelativePath: 'project/' + path,
    arrayBuffer: () => bytes.get(path),
  }));
  assert.equal(await pairFiles(packet, 'GV', files), 25);
  for (const change of [
    { checkedFiles: 24 },
    { artwork: null },
    { artwork: { ...packet.artwork, skinFrames: 11 } },
    { packageSHA256: {} },
    { artwork: { ...packet.artwork, designId: '884411004488' } },
  ])
    await assert.rejects(pairFiles({ ...packet, ...change }, 'GV', files));
  for (const path of [
    'CIRCUITPY/boot.py',
    'CIRCUITPY/skin.bin',
    'CIRCUITPY/rhythm.bin',
    'profile.json',
    'verify/verify.py',
  ]) {
    const before = bytes.get(path);
    bytes.set(path, Buffer.from('changed'));
    await assert.rejects(pairFiles(packet, 'GV', files), /与复核记录不一致/);
    bytes.set(path, before);
  }
  await assert.rejects(pairFiles(packet, 'GV', files.slice(1)));
  await assert.rejects(pairFiles(packet, 'GV', [...files, files[5]]));
  await assert.rejects(
    pairFiles(packet, 'GV', [
      ...files,
      { webkitRelativePath: 'project/CIRCUITPY/main.py', name: 'main.py' },
    ])
  );
});
test('real offline archive with no routing has no firmware or copper', async () => {
  const bundle = await collect();
  const result = await createArchive(base(), bundle, 'layout');
  const zip = await JSZip.loadAsync(result.bytes, { checkCRC32: true });
  const names = Object.keys(zip.files);
  assert.ok(!names.some((k) => k.startsWith('CIRCUITPY/') || k.includes('点亮记录')));
  const txt = await zip.file(names.find((n) => n.endsWith('.epcb2'))).async('string');
  assert.doesNotMatch(
    txt.slice(txt.lastIndexOf('{"type":"DOCHEAD"')),
    /"type":"(?:LINE|VIA|POUR|POURED)"/
  );
  const cfg = JSON.parse(await zip.file('profile.json').async('string'));
  assert.equal(cfg.layoutConfirmed, false);
  assert.match(await zip.file('先读我.md').async('string'), /verify\.py --order GV --layout/);
  assert.equal(cfg.customProjectReopened, false);
  assert.equal(cfg.hardwareTested, false);
  await assert.rejects(createArchive(base(), bundle, 'routed'));
});
test('fitted models can be replayed, packed and matched with a board ID', () => {
  assert.equal(classify(feature([815, 258, 257])), 'a');
  assert.equal(classify(feature([220, 260, 790])), 'b');
  for (const gaps of [[250, 250, 250], [130, 129, 750], [1651, 780, 220], [100, 200], []])
    assert.equal(classify(feature(gaps)), 'miss');
  const x = feature([260, 800, 260]),
    y = feature([800, 260, 260]);
  const model = fit([x, x, y, y]);
  assert.ok(model);
  assert.equal(fit([x, x, x, x]), null);
  for (const [i, v] of model.entries())
    assert.equal(classify(feature(exampleGaps(v)), model), i ? 'b' : 'a');
  const spec = configuration({ ...base(), rhythm: model });
  const blob = Buffer.from(encodeModel(spec));
  assert.equal(blob.length, 28);
  assert.equal(blob.subarray(0, 12).toString(), 'EDR2' + spec.id.slice(0, 8));
  assert.equal(blob.readUInt32LE(24), checksum(blob.subarray(0, 24)));
  assert.equal(blob.readUInt16LE(12), x[0]);
  assert.throws(() => packFrame(new Uint8Array(64)));
});
test('CLI tool registration is idempotent and does not promote user input', async () => {
  const map = new Map();
  const fake = {
    sys_ExternalApi: { register: (namespace, key, action, meta) => map.set(key, { action, meta }) },
    sys_Help: { help: async (_, namespace, key) => map.get(key)?.meta },
  };
  const initial = await registerEdge(fake);
  assert.deepEqual(initial.added, ['plan', 'check', 'locate', 'checkScreen','exercise']);
  assert.deepEqual((await registerEdge(fake)).added, []);
  assert.equal((await map.get('check').action({ order: 'auto' })).outcome, 'ERROR');
  assert.equal((await map.get('plan').action({ idea: '桌牌', accept: true })).outcome, 'ERROR');
  assert.equal(
    (await map.get('plan').action({ idea: '桌牌', candidate: { order: 'GV' } })).orderConfirmed,
    false
  );
});
