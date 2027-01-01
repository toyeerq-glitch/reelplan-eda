// Desktop-side state only. A model's self-set budget is never a provider balance.
export const schema = 'edgedesk.desk/1';
export const reminders = [
  { id: 'eye', label: '用眼', action: '看看远处', minutes: 20 },
  { id: 'stand', label: '久坐', action: '起身活动', minutes: 45 },
  { id: 'water', label: '喝水', action: '喝口水', minutes: 60 },
];
export const units = ['次', '元', 'tokens'];
export const maxModels = 8;
const pad = (n) => String(n).padStart(2, '0');
export const ymd = (t) => {
  const d = new Date(t);
  return [d.getFullYear(), pad(d.getMonth() + 1), pad(d.getDate())].join('-');
};
export const hm = (t) => {
  const d = new Date(t);
  return pad(d.getHours()) + ':' + pad(d.getMinutes());
};
export const hours = (seconds) =>
  pad(Math.floor(seconds / 3600)) + ':' + pad(Math.floor(seconds / 60) % 60);
export const stamp = (t) => ymd(t).slice(5) + ' ' + hm(t);
export const freshModel = (name, unit = '次') => ({
  name,
  unit,
  limit: null,
  used: null,
  updated: 0,
});
function need(v, s = '信息屏资料格式错误') {
  if (!v) throw Error(s);
}
function fields(o, keys) {
  need(
    o &&
      typeof o === 'object' &&
      !Array.isArray(o) &&
      Object.keys(o).length === keys.length &&
      keys.every((k) => Object.hasOwn(o, k)),
    '只接受指定字段，不能导入令牌、密钥或原始日志。'
  );
}
function whole(n, max) {
  return Number.isSafeInteger(n) && n >= 0 && n <= max;
}
function money(n, unit) {
  if (unit !== '元') return whole(n, 1e12);
  return typeof n === 'number' && n >= 0 && n <= 1e9 && n === Math.round(n * 100) / 100;
}
function labelOkay(name) {
  return (
    typeof name === 'string' &&
    /^[\p{Script=Han}A-Za-z0-9._+ -]{1,18}$/u.test(name) &&
    name.trim() === name &&
    !/^(sk-|gh[pousr]_|Bearer )/i.test(name)
  );
}
function modelOkay(m) {
  fields(m, ['name', 'unit', 'limit', 'used', 'updated']);
  need(labelOkay(m.name), '模型名用 1 至 18 个中英文字母、数字或常见短横线。');
  need(units.includes(m.unit), '计量单位应为次、元或 tokens。');
  need(whole(m.updated, 8640000000000000));
  if (m.limit === null && m.used === null) {
    need(!m.updated);
    return;
  }
  need(
    money(m.limit, m.unit) && m.limit > 0 && money(m.used, m.unit) && m.updated > 0,
    '预算须大于零，用量须为非负数。元可保留两位小数，次数和 tokens 要用整数。'
  );
}
export function initial(now = Date.now()) {
  return {
    schema,
    day: ymd(now),
    elapsed: 0,
    running: false,
    last: now,
    models: [freshModel('DeepSeek', '元'), freshModel('Qwen', 'tokens'), freshModel('Codex')],
    selected: 0,
    timers: reminders.map((x) => ({ minutes: x.minutes, at: x.minutes * 60 })),
  };
}
export function restore(data, now = Date.now()) {
  const state = initial(now);
  fields(data, Object.keys(state));
  need(
    data.schema === schema && typeof data.day === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(data.day)
  );
  need(Number.isFinite(data.elapsed) && data.elapsed >= 0 && data.elapsed <= 26 * 3600);
  need(Array.isArray(data.models) && data.models.length > 0 && data.models.length <= maxModels);
  data.models.forEach(modelOkay);
  const unique = new Set(data.models.map((m) => m.name.toLowerCase()));
  need(unique.size === data.models.length && whole(data.selected, data.models.length - 1));
  need(Array.isArray(data.timers) && data.timers.length === reminders.length);
  data.timers.forEach((t) => {
    fields(t, ['minutes', 'at']);
    need(whole(t.minutes, 480) && Number.isFinite(t.at) && t.at >= 0 && t.at <= 35 * 3600);
  });
  // Never reconstruct activity from time spent with the app closed.
  state.models = data.models.map((m) => ({ ...m }));
  state.selected = data.selected;
  if (data.day === state.day) state.elapsed = data.elapsed;
  state.timers = data.timers.map((t) => ({
    minutes: t.minutes,
    at: data.day === state.day ? t.at : t.minutes * 60,
  }));
  return state;
}
export function tick(s, now) {
  need(whole(now, 8640000000000000));
  const today = ymd(now);
  const diff = now - s.last;
  if (s.day !== today) {
    s.elapsed = 0;
    s.day = today;
    for (const t of s.timers) t.at = t.minutes * 60;
    const midnight = new Date(now);
    midnight.setHours(0, 0, 0, 0);
    s.last = Math.max(s.last, midnight.valueOf());
  }
  if (!s.running) {
    s.last = now;
    return 'idle';
  }
  if (diff < 0 || diff > 90000 || s.elapsed > 25 * 3600) {
    s.running = false;
    s.last = now;
    return 'interrupted';
  }
  s.elapsed += (now - s.last) / 1000;
  s.last = now;
  return 'running';
}
export function toggle(s, now) {
  if (tick(s, now) === 'interrupted') return 'interrupted';
  s.running = !s.running;
  return s.running ? 'running' : 'idle';
}
export function interval(s, i, value) {
  need(whole(i, reminders.length - 1) && whole(value, 480), '间隔填 0 到 480 的整数分钟，0 关闭。');
  s.timers[i] = { minutes: value, at: s.elapsed + value * 60 };
}
export function nextAlarm(s, i) {
  const t = s.timers[i];
  return t.minutes ? Math.max(0, Math.ceil((t.at - s.elapsed) / 60)) : null;
}
export function due(s) {
  return s.timers
    .map((t, i) => ({ i, ...reminders[i], after: nextAlarm(s, i) }))
    .filter((x) => x.after === 0);
}
export function acknowledge(s, i, snooze = false) {
  const t = s.timers[i];
  need(t?.minutes && nextAlarm(s, i) === 0, '还没有到提醒时间。');
  t.at = s.elapsed + 60 * (snooze ? 5 : t.minutes);
}
export function updateModel(s, i, name, unit, limit, used, now = Date.now()) {
  need(whole(i, Math.min(maxModels - 1, s.models.length)), '最多保留八个模型。');
  const row = { name, unit, limit, used, updated: now };
  modelOkay(row);
  need(
    !s.models.some((v, k) => k !== i && v.name.toLowerCase() === name.toLowerCase()),
    '该模型名已存在。'
  );
  s.models[i] = row;
  s.selected = i;
  return row;
}
export function omit(s, i) {
  need(s.models.length > 1 && whole(i, s.models.length - 1), '请至少保留一个模型。');
  s.models.splice(i, 1);
  s.selected = Math.min(i, s.models.length - 1);
}
export function use(s, i, value, now = Date.now()) {
  const m = s.models[i];
  need(m && m.used !== null, '请先为此模型设置预算和当前用量。');
  need(value > 0 && money(value, m.unit), '本次新增值应大于零并符合当前单位精度。');
  return updateModel(
    s,
    i,
    m.name,
    m.unit,
    m.limit,
    m.unit === '元' ? Math.round((m.used + value) * 100) / 100 : m.used + value,
    now
  );
}
export function balance(m) {
  modelOkay(m);
  if (m.limit === null) return null;
  const scale = m.unit === '元' ? 100 : 1;
  const maximum = Math.round(m.limit * scale);
  const available = maximum - Math.round(m.used * scale);
  const diff = available / scale;
  return {
    remaining: Math.max(0, diff),
    over: Math.max(0, -diff),
    percent: Math.floor((100 * Math.max(0, available)) / maximum),
    consumed: Math.min(1, m.used / m.limit),
    label: diff < 0 ? '超出' : diff === 0 ? '用完' : '剩余',
  };
}
export function readBudget(s, raw, now = Date.now()) {
  // This schema intentionally contains no provider URL, API key, prompt, user ID or raw chat record.
  need(typeof raw === 'string' && raw.length <= 8192, '只接受 8 KB 以内的预算表。');
  const data = JSON.parse(raw);
  fields(data, ['schema', 'models']);
  need(
    data.schema === 'edgedesk.budget/1' &&
      Array.isArray(data.models) &&
      data.models.length &&
      data.models.length <= maxModels
  );
  const seen = new Set();
  for (const model of data.models) {
    fields(model, ['name', 'unit', 'limit', 'used']);
    const { name } = model;
    need(labelOkay(name) && !seen.has(name.toLowerCase()), '模型名无效或重复。');
    seen.add(name.toLowerCase());
  }
  // Reclaim only as many unused placeholders as needed. Never discard a real budget.
  const names = new Set([...seen, ...s.models.map((m) => m.name.toLowerCase())]);
  let extra = names.size - maxModels;
  const copy = { models: s.models.slice(), selected: s.selected };
  for (let i = copy.models.length - 1; i >= 0 && extra > 0; i--) {
    const m = copy.models[i];
    if (m.limit === null && !seen.has(m.name.toLowerCase())) {
      copy.models.splice(i, 1);
      extra--;
    }
  }
  need(extra <= 0, '合并后超过八个已设预算的模型，请先导出备份并整理已有记录。');
  for (const { name, unit, limit, used } of data.models) {
    const idx = copy.models.findIndex((m) => m.name.toLowerCase() === name.toLowerCase());
    updateModel(copy, idx === -1 ? copy.models.length : idx, name, unit, limit, used, now);
  }
  return copy;
}
export function budgetJSON(s) {
  return JSON.stringify(
    {
      schema: 'edgedesk.budget/1',
      models: s.models
        .filter((m) => m.limit !== null)
        .map(({ name, unit, limit, used }) => ({ name, unit, limit, used })),
    },
    null,
    2
  );
}
export function compact(n) {
  if (n < 10000) return String(n);
  for (const [m, k] of [
    [1e12, 'T'],
    [1e9, 'B'],
    [1e6, 'M'],
    [1e3, 'k'],
  ]) {
    if (n >= m) return Math.floor((n / m) * 10) / 10 + k;
  }
  return String(n);
}
