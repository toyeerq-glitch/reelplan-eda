import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  initial,
  toggle,
  tick,
  hours,
  interval,
  due,
  acknowledge,
  nextAlarm,
  updateModel,
  balance,
  use,
  readBudget,
  budgetJSON,
  restore,
  omit,
  compact,
} from '../src/desk.js';
import { connectDesk } from '../ui/desk-usb.js';
const t = new Date(2026, 11, 31, 9, 45, 0).valueOf();
test('work time is explicit and excludes sleep, pause and reload', () => {
  const s = initial(t);
  tick(s, t + 3000);
  assert.equal(s.elapsed, 0);
  toggle(s, t + 3000);
  tick(s, t + 18000);
  toggle(s, t + 19100);
  assert.equal(s.elapsed, 16.1);
  tick(s, t + 28000);
  toggle(s, t + 39000);
  assert.equal(tick(s, t + 155000), 'interrupted');
  assert.equal(s.elapsed, 16.1);
  assert(!s.running);
  toggle(s, t + 156000);
  const reset = restore(JSON.parse(JSON.stringify(s)), t + 157000);
  assert(!reset.running);
  assert.equal(reset.elapsed, 16.1);
  assert.equal(tick(s, t + 140000), 'interrupted');
  assert.equal(hours(4771), '01:19');
});
test('midnight cuts a running interval at the local day boundary', () => {
  const midnight = new Date(2027, 0, 1, 0, 0, 0).valueOf();
  const s = initial(midnight - 10000);
  toggle(s, midnight - 10000);
  tick(s, midnight + 3000);
  assert.equal(s.elapsed, 3);
  assert(s.running);
  assert.equal(s.day, '2027-01-01');
});
test('each reminder is independent, snoozes by working minutes, zero disables', () => {
  const s = initial(t);
  interval(s, 0, 1);
  interval(s, 1, 1);
  interval(s, 2, 0);
  toggle(s, t);
  tick(s, t + 60000);
  assert.deepEqual(
    due(s).map((x) => x.id),
    ['eye', 'stand']
  );
  acknowledge(s, 0, true);
  acknowledge(s, 1);
  assert.deepEqual(
    s.timers.map((x, i) => nextAlarm(s, i)),
    [5, 1, null]
  );
  assert.equal(due(s).length, 0);
  assert.throws(() => interval(s, 0, -1));
  assert.throws(() => interval(s, 0, 0.1));
});
test('user budgets start unknown and count exactly in the chosen unit', () => {
  const s = initial(t);
  assert(s.models.every((m) => balance(m) === null));
  updateModel(s, 0, 'DeepSeek', '元', 120, 36.5, t);
  assert.equal(balance(s.models[0]).remaining, 83.5);
  use(s, 0, 0.25, t);
  assert.equal(s.models[0].used, 36.75);
  updateModel(s, 1, 'Qwen', 'tokens', 1e6, 323455, t);
  assert.equal(balance(s.models[1]).percent, 67);
  updateModel(s, 2, 'Codex', '次', 150, 149, t);
  assert.throws(() => use(s, 2, 0.1, t));
  use(s, 2, 4, t);
  assert.equal(balance(s.models[2]).over, 3);
  assert.equal(balance(s.models[2]).remaining, 0);
  assert.equal(balance(s.models[0]).remaining, 83.25);
  assert.equal(compact(1000000), '1M');
  assert.throws(() => updateModel(s, 2, 'QWEN', '次', 10, 3, t));
  assert.throws(() => updateModel(s, 1, '特别模型', '元', 100, 2.005, t));
  omit(s, 2);
  assert.equal(s.models.length, 2);
});
test('a budget import is a preview, rejects invalid or confidential fields, and is atomic', () => {
  const s = initial(t);
  updateModel(s, 0, '本机模型', '次', 20, 2, t);
  const source = budgetJSON(s),
    target = initial(t);
  const preview = readBudget(target, source, t + 1);
  assert.equal(preview.models[3].used, 2);
  assert.equal(target.models.length, 3);
  for (const invalid of [
    source.replace('"used": 2', '"used": -3'),
    source.replace('"models":', '"apiKey": "", "models":'),
    source.replace('本机模型', '<script>'),
    'x'.repeat(9000),
  ])
    assert.throws(() => readBudget(target, invalid));
  assert.equal(target.models.length, 3);
});
test('USB port requires a beacon, emits fixed pixels only and handles page controls', async () => {
  let feed,
    closed = false;
  const events = [],
    written = [];
  const enc = new TextEncoder();
  const port = {
    readable: new ReadableStream({
      start(c) {
        feed = c;
        feed.enqueue(enc.encode('GULL/1 0011ab22\n'));
      },
    }),
    writable: new WritableStream({
      write(data) {
        written.push(data);
        feed.enqueue(enc.encode('MODEL\nPAGE\nOK\n'));
      },
    }),
    open: async () => {},
    setSignals: async () => {},
    close: async () => {
      closed = true;
    },
  };
  const connection = await connectDesk(
    { requestPort: async () => port },
    (e) => events.push(e),
    () => {}
  );
  assert.equal(written.length, 0);
  const frame = new Uint8Array(1024);
  frame[7] = 77;
  assert(await connection.paint(frame));
  assert.equal(written[0].length, 1032);
  assert.equal(written[0][11], 77);
  assert.deepEqual(events, ['MODEL', 'PAGE']);
  await connection.close();
  assert(closed);
  assert.equal(await connection.paint(frame), false);
});
