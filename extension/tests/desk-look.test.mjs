import { test } from 'node:test';
import assert from 'node:assert/strict';
import { lightPeriod, chosenLight, otherModels, percentText } from '../src/desk-look.js';
import {
  initial,
  updateModel,
  balance,
  use,
  omit,
  toggle,
  tick,
  budgetJSON,
  readBudget,
} from '../src/desk.js';

test('lighthouse phases use local hours and a fixed light cannot change the time', () => {
  const expected = [
    [0, 'dark'],
    [4, 'dark'],
    [5, 'dawn'],
    [7, 'dawn'],
    [8, 'day'],
    [16, 'day'],
    [17, 'sunset'],
    [19, 'sunset'],
    [20, 'dark'],
    [23, 'dark'],
  ];
  for (const [hour, period] of expected) {
    assert.equal(lightPeriod(hour), period);
    for (const invalid of ['auto', 'constructor', '__proto__', '', null]) {
      assert.equal(chosenLight(hour, invalid), period);
    }
    for (const key of ['day', 'dark', 'dawn', 'sunset']) {
      assert.equal(chosenLight(hour, key), key);
    }
  }
  for (const h of [NaN, -1, 24, 5.1, '5']) assert.throws(() => lightPeriod(h));
});
test('the two other model slots follow configured budgets only and wrap at the end', () => {
  const s = initial();
  assert.deepEqual(otherModels(s), []);
  updateModel(s, 2, 'Codex', '次', 50, 48);
  assert.deepEqual(otherModels(s), []);
  updateModel(s, 0, 'DeepSeek', '元', 100, 0);
  assert.deepEqual(otherModels(s), [2]);
  updateModel(s, 3, 'Local', 'tokens', 1000, 1111);
  assert.deepEqual(otherModels(s), [0, 2]);
  for (let i = 4; i < 8; i++) updateModel(s, i, '测试' + i, '次', 1, 1);
  assert.deepEqual(otherModels(s), [0, 2]);
  s.selected = 2;
  assert.deepEqual(otherModels(s), [3, 4]);
  omit(s, 2);
  assert.deepEqual(otherModels(s), [3, 4]);
  assert.equal(s.models[2].name, 'Local');
});
test('unset, almost empty, exhausted and over budget are four different states', () => {
  const s = initial();
  const pct = () => percentText(balance(s.models[0]));
  assert.equal(pct(), '未设');
  updateModel(s, 0, '本地模型', 'tokens', 1e12, 0);
  assert.equal(pct(), '100%');
  use(s, 0, 1e12 - 1);
  assert.equal(pct(), '<1%');
  use(s, 0, 1);
  assert.equal(pct(), '用完');
  assert.throws(() => use(s, 0, 1)); // Beyond the supported 1e12 count.
  updateModel(s, 0, '本地模型', 'tokens', 1e12 - 1, 1e12 - 1);
  use(s, 0, 1);
  assert.equal(pct(), '已超');
  updateModel(s, 0, '本地模型', '元', 1000, 999.99);
  assert.equal(pct(), '<1%');
  assert.throws(() => updateModel(s, 0, '本地模型', '元', 1e-8, 0));
  assert.throws(() => use(s, 0, 1.00000001));
  assert.equal(pct(), '<1%');
  updateModel(s, 0, '本地模型', 'tokens', 1e12, 1);
  assert.equal(pct(), '99%');
  updateModel(s, 0, '本地模型', '元', 1.03, 1.02);
  assert.equal(balance(s.models[0]).remaining, 0.01);
});

test('a pause click following sleep or a backward clock change never restarts the timer', () => {
  const now = new Date(2027, 0, 1, 12, 0).valueOf();
  for (const delta of [90001, -1000]) {
    const s = initial(now);
    assert.equal(toggle(s, now), 'running');
    tick(s, now + 2000);
    assert.equal(toggle(s, now + 2000 + delta), 'interrupted');
    assert.equal(s.running, false);
    assert.equal(s.elapsed, 2);
    assert.equal(toggle(s, now + 4000 + delta), 'running');
    assert.equal(toggle(s, now + 7000 + delta), 'idle');
    assert.equal(s.elapsed, 5);
  }
});

test('full budget exports round-trip on a new machine without displacing existing accounts', () => {
  const source = initial();
  for (let i = 0; i < 8; i++) updateModel(source, i, '新模型' + i, '次', 200, 10 + i);
  const raw = budgetJSON(source);
  const target = initial();
  const draft = readBudget(target, raw);
  assert.equal(draft.models.length, 8);
  assert.equal(budgetJSON(draft), raw);
  assert.equal(draft.selected, 7);
  assert.equal(target.models.length, 3);
  updateModel(target, 0, '原有', '次', 100, 19);
  const before = JSON.stringify(target);
  assert.throws(() => readBudget(target, raw), /超过八个/);
  assert.equal(JSON.stringify(target), before);
  omit(source, 4);
  const merged = readBudget(target, budgetJSON(source));
  assert.equal(merged.models[0].name, '原有');
  assert.equal(merged.models[0].used, 19);
  assert.equal(merged.models.length, 8);
  assert.equal(merged.models[merged.selected].name, '新模型7');
  // A matching reserved name is reclaimed by the import, never as an unused slot.
  updateModel(source, 1, 'qwen', 'tokens', 20000, 301);
  const overlap = readBudget(target, budgetJSON(source));
  assert.equal(overlap.models.length, 8);
  assert.equal(overlap.models[1].name, 'qwen');
  assert.equal(overlap.models[1].used, 301);
});
