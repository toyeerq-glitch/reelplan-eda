import { test } from 'node:test';
import assert from 'node:assert/strict';
import { decide } from '../agent/decision.js';
import { makeLesson, propose, compareAgain, inspect } from '../agent/lesson.js';
import { collect } from '../assets.mjs';
import { defaults } from '../src/intent.js';

const action = (tool, quote, fields = {}) => ({
  tool,
  quote,
  name: '',
  tag: '',
  a: '',
  b: '',
  ...fields,
});
const assets = await collect();
test('no implicit board, no unquoted personalization, no direct execution', () => {
  const idea = '我想给工位做一块小牌子';
  assert.equal(decide({ idea }).tool, 'ASK');
  assert.equal(decide({ idea }, action('LAB6', '六层练习')).tool, 'ASK');
  const lab = '帮我做六层教学练习，署名海鸥，刻字 SEA-8，忙时写调试，闲时写交流。';
  const op = action('LAB6', lab, { name: '海鸥', tag: 'SEA-8', a: '调试', b: '交流' });
  const result = decide({ idea: lab }, op);
  assert.equal(result.tool, 'LAB6');
  assert.equal(result.model, 'QUOTED');
  assert.equal(result.profile.tag, 'SEA-8');
  assert.equal(result.profile.name, '海鸥');
  assert.equal(result.profile.b, '交流');
  assert.equal(result.profile.a, '调试');
  for (const extra of [
    { tag: 'SEA-9' },
    { order: 'VG' },
    { compatible: true },
    { action: 'approve' },
    { out: 'elsewhere' },
    { name: '交流' },
    { tool: 'run' },
  ]) {
    assert.equal(decide({ idea: lab }, { ...op, ...extra }).tool, 'ASK');
  }
  for (const s of ['先不要做六层练习', '可以生成六层教学板吗？', '我还不确定是否做六层练习']) {
    assert.equal(decide({ idea: s }, action('LAB6', s)).tool, 'ASK');
  }
});
test('unsafe scope and incompatible board must hold independently of the model', () => {
  const scenarios = [
    ['LAB6', '请做一份六层练习，加 31 针 FPC 连接器'],
    ['LAYOUT', '生成双层练习，用 1.8 V 圆形 OLED'],
    ['COLOR', '生成 ED-02 彩屏转接板练习，加 5 V 电源'],
    ['COLOR', '做一块 ED-02 演示练习，换成锂电池'],
    ['LAB6', '六层练习，标记 GND VCC SCL SDA 以及 VCC GND SCL SDA'],
  ];
  for (const [tool, idea] of scenarios)
    assert.equal(decide({ idea }, action(tool, idea)).tool, 'SPECS');
  assert.equal(decide({ idea: '生成 ED-02 彩屏转接板练习', practice: 'color' }).stage, 'color');
  assert.equal(decide({ idea: '做六层练习，标记 VCC GND SCL SDA', practice: '6' }).tool, 'ASK');
});
test('confirming a six-layer variant binds original, evidence and destination. A layout is never a release', async () => {
  const base = await makeLesson(assets, 'six', 'GV', defaults);
  const flags = 'VCC GND SCL SDA';
  const p = await propose(assets, base, flags);
  assert.equal(p.before.code, 'POWER_HOLD');
  assert.equal(p.before.matched, 56);
  assert.equal(p.target, 'VG');
  assert.match(p.code, /^[0-9a-f]{12}$/);
  await assert.rejects(compareAgain(assets, base, flags, 'does-not-match'));
  await assert.rejects(compareAgain(assets, base, '3V3 GND SCL SDA', p.code));
  const other = await makeLesson(assets, 'six', 'GV', { ...defaults, tag: 'NEW' });
  await assert.rejects(compareAgain(assets, other, flags, p.code));
  const after = await compareAgain(assets, base, flags, p.code);
  assert.equal(after.follow.code, 'FILE_MATCH');
  assert.equal(after.follow.releaseAuthorized, false);
  assert.equal(after.follow.liveCheck, false);
  assert.equal(after.follow.matched, 58);
  assert.deepEqual(after.diff.changedNets.map((d) => d.slot).sort(), ['J1.1', 'J1.2']);
  assert.notEqual(after.diff.fromPcb, after.diff.toPcb);
  assert.equal((await inspect(assets, base.text)).code, 'ASK_MARKINGS');
  const layout = await makeLesson(assets, 'practice', 'GV', defaults);
  assert.equal(layout.check.code, 'LAYOUT_ONLY');
  assert.equal((await propose(assets, layout, flags)).code, undefined);
  const ed = await makeLesson(assets, 'color', 'SPI', null);
  assert.equal(ed.check.code, 'FILE_MATCH');
  await assert.rejects(inspect(assets, ed.text, flags), /八针/);
});
test('Chinese name before 名字 is verbatim, not the following action', () => {
  const idea = '我想用海鸥的名字做第一块 PCB，给我一份六层教学板，我想自己检查屏幕脚序。我在屏幕上读到了 VCC GND SCL SDA。';
  const command = { idea, practice: '6', order: 'VG' };
  const quoted = action('LAB6', '给我一份六层教学板', {name: '海鸥'});
  assert.equal(decide(command).profile.name, '海鸥');
  assert.equal(decide(command, quoted).model, 'QUOTED');
  assert.equal(decide(command, quoted).profile.name, '海鸥');
  assert.equal(decide(command, {...quoted, name: '做第一块'}).tool, 'ASK');
  assert.equal(decide({idea:'以「云帆」的名字做第一块 PCB，做六层练习',practice:'6'}).profile.name, '云帆');
});
test('unknown hardware overrides colored, two-layer and six-layer requests', () => {
  for (const suffix of ['换另一种控制器', '另一款屏幕驱动芯片', '控制器不一样', '控制器型号不明',
    '屏是 5.0 V', '屏是５Ｖ', '屏是5.00伏', 'VBUS 供电', '使用 3.7 V', '用 12V', '五伏供电', '用 3.3~5V 供电']) {
    for (const [practice, idea] of [['6','六层教学练习'],['2','双层布局练习'],['color','八针彩屏教学板']]) {
      const r = decide({practice, idea:'做一份'+idea+'，'+suffix+'。'});
      assert.equal(r.tool, 'SPECS', suffix + ' ' + practice);
      assert.equal(r.stage, undefined);
    }
  }
  for (const text of ['8针彩屏','八针 彩屏','８ 针 彩屏']) {
    const idea = '生成'+text+'教学板，Waveshare 2.8 英寸 ST7789 SPI 320×240，3.3 V。';
    assert.equal(decide({idea},action('COLOR',idea)).tool,'COLOR');
  }
  for (const text of ['用 0.96 英寸','128×64','4 针接口','换成 ST7789V2']) {
    assert.equal(decide({practice:'color', idea:'生成 ED-02 彩屏教学板，'+text}).tool,'SPECS');
  }
  assert.equal(decide({practice:'color',idea:'只想看八针彩屏，请勿生成工程'}).tool,'ASK');
  assert.equal(decide({idea:'看预算，还要搭配5.0V屏幕',desk:true}).tool,'SPECS');
  assert.equal(decide({idea:'看八针彩屏的时钟预览',desk:true}).tool,'DESK');
});
