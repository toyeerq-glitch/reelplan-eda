import { test } from 'node:test';
import assert from 'node:assert/strict';
import { collect } from '../assets.mjs';
import { defaults } from '../src/intent.js';
import { makeLesson, inspect, propose } from '../agent/lesson.js';
import { decide } from '../agent/decision.js';
import { readSavedBoard } from '../src/self-check.js';
import { createArchive } from '../ui/export.js';
const assets = await collect();
for (const order of ['GV', 'VG']) {
  test('4L · ' + order + ' rearms no permissions and reads actual plane stack', async () => {
    const lesson = await makeLesson(assets, 'four', order, { ...defaults, tag: 'LAB-04' });
    assert.equal(lesson.file.copperLayers, 4);
    assert.equal(lesson.check.matched, 58);
    assert.equal(lesson.check.code, 'FILE_MATCH');
    assert.equal(lesson.check.releaseAuthorized, false);
    assert.equal(lesson.check.liveCheck, false);
    assert.equal(readSavedBoard(lesson.text).traces, 19);
    assert.deepEqual(assets.four[order].physicalIds, [1, 361, 15, 362, 16, 363, 2]);
    assert.deepEqual(assets.four[order].fills, [
      [15, 'GND'],
      [16, '3V3'],
    ]);
    const wrong = order === 'GV' ? 'VCC GND SCL SDA' : 'GND VCC SCL SDA';
    const p = await propose(assets, lesson, wrong);
    assert.equal(p.before.code, 'POWER_HOLD');
    assert.equal(p.before.matched, 56);
    assert.equal(p.code, undefined);
    assert.equal((await inspect(assets, lesson.text)).code, 'ASK_MARKINGS');
    await assert.rejects(
      createArchive({ profile: defaults, order, compatible: true }, assets, 'four'),
      /未知/,
    );
  });
}
test('Agent · four layers must be explicit and cannot silently replace a different job', () => {
  for (const quote of ['帮我生成一块四层练习板', '请做一份4层教学板']) {
    const r = decide({ idea: quote }, { tool: 'LAB4', quote });
    assert.equal(r.tool, 'LAB4');
    assert.equal(r.stage, 'four');
    assert.equal(r.profile.tag, 'LAB-04');
  }
  assert.equal(decide({ practice: '4', order: 'VG' }).order, 'VG');
  for (const idea of [
    '帮我做两层练习',
    '做一份六层',
    '做十四层练习',
    '做14层练习',
    '四层和六层都要练习',
    '不要生成四层板',
  ]) {
    assert.equal(decide({ practice: '4', idea }).tool, 'ASK', idea);
  }
  assert.equal(decide({ practice: '4', idea: '四层练习板加电池充电' }).tool, 'SPECS');
  assert.equal(decide({ practice: 'color', idea: '做一份四层 ED-02 彩屏练习' }).tool, 'SPECS');
});
