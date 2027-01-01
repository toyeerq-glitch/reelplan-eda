import {
  initial,
  hm,
  stamp,
  hours,
  toggle,
  tick,
  ymd,
  interval,
  due,
  acknowledge,
  nextAlarm,
  updateModel,
  use,
  omit,
  units,
  reminders,
  maxModels,
  readBudget,
  budgetJSON,
  balance,
  restore,
} from '../src/desk.js';
import { lightLabels, chosenLight, percentText } from '../src/desk-look.js';
import { escape as escapeText } from './board.js';
import { pixelURL } from './display.js';
import { colorDesk, rgb565, panel565 } from './desk-color.js';
import { renderDesk } from './desk-frame.js';
import { connectDesk } from './desk-usb.js';

import { carrierDialog } from './carrier-dialog.js';

const storageKey = 'edgedesk.gull.v1';
const modes = [
  ['clock', '时钟'],
  ['models', '模型预算'],
  ['wellness', '休息提醒'],
];
const glyph = {
  eye: '<path d="M2 12Q12 -3 22 12Q12 27 2 12Z"/><circle cx="12" cy="12" r="3.3"/>',
  stand: '<circle cx="12" cy="4" r="2"/><path d="M3 7l9 3 9-3M12 10v5M8 22l4-7 4 7"/>',
  water: '<path d="M5 5h14l-2 16H7ZM6 11q3-2 6 0t6 0"/>',
  more: '<path d="M3 12h18M12 3v18"/>',
};
const symbol = (id) =>
  `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${glyph[id]}</svg>`;
const btn = (id, txt, style = '') =>
  `<button type="button" class="${style}" id="desk-${id}">${txt}</button>`;
const format = (value) => value.toLocaleString('zh-CN', { maximumFractionDigits: 2 });
const number = (element) => {
  if (!element.value.trim()) throw Error('请填写数值。');
  return Number(element.value);
};
let volatileState = null,
  volatileTheme = null,
  volatileLight = null;
const styles = ['harbor', 'coast', 'dawn', 'porcelain', 'night', 'mono'];
const lookKey = storageKey + '.look';
const lightKey = storageKey + '.light';
const lightOptions = Object.entries(lightLabels)
  .map(([key, label]) => `<option value="${key}">${label}</option>`)
  .join('');

export function mountDesk(root, { name = '海鸥', save, carrier, closeOn = null } = {}) {
  const start = Date.now();
  let theme = volatileTheme || 'harbor';
  let light = volatileLight || 'auto';
  let state = initial(start),
    remember = false,
    notice = '';
  let saved = null;
  try {
    saved = localStorage.getItem(storageKey);
  } catch {
    notice = '此环境无法访问本机存档，设置仅在本页保留。';
  }
  if (saved) {
    try {
      const restored = restore(JSON.parse(saved), start);
      const savedTheme = localStorage.getItem(lookKey);
      const savedLight = localStorage.getItem(lightKey);
      if (!volatileLight && Object.hasOwn(lightLabels, savedLight)) light = savedLight;
      if (!volatileTheme && styles.includes(savedTheme)) theme = savedTheme;
      state = restored;
      remember = true;
    } catch {
      notice = '之前的本机存档无效。重新勾选「仅在本机记住」可以覆盖它。';
    }
  }
  if (volatileState) state = restore(volatileState, start);
  root.innerHTML = `<div class="gull">
  <div class="desk-top">
   <section class="display-card">
    <div class="desk-row desk-lead">
    <div class="gull-looks" aria-label="选择主题与屏幕分辨率"><button id="desk-harbor" aria-pressed="true" title="随电脑当地时间切换晨曦、白昼、晚霞和星夜">灯塔</button><button id="desk-coast" aria-pressed="false">海湾</button><button id="desk-dawn" aria-pressed="false">日落</button><button id="desk-porcelain" aria-pressed="false">瓷白</button><button id="desk-night" aria-pressed="false">夜航</button><button id="desk-mono" aria-pressed="false">单色</button></div></div>
    <div class="desk-row glass-data"><span id="desk-kind">2.8″ · 320 × 240 SPI</span><label for="desk-light" class="desk-light">灯塔光线<select id="desk-light" aria-label="灯塔光线">${lightOptions}</select></label><span id="desk-dim-hint" hidden>点屏幕放大</span></div>
    <button type="button" class="bezel" id="desk-glass" aria-haspopup="dialog" aria-label="放大查看海鸥屏幕"><span class="display-well"><img id="desk-frame" width="960" height="720" alt="屏幕预览"></span></button>
    <div id="desk-modes" class="gull-tabs">${modes.map(([k, t]) => btn(k, t)).join('')}</div>
    <div class="desk-row display-tools"><label><input id="desk-cycle" type="checkbox"> 每 12 秒轮播</label>${btn('pixels', '原屏像素', 'pixel-view')}${btn('connect', '连接信息屏', 'usb-connect')}</div>
   </section>
   <div class="desk-col">
    <section class="gull-card work-card">
     <div class="desk-row"><span class="desk-eyebrow" id="desk-date"></span>${btn('periods', '设置间隔', 'desk-link')}</div>
     <div class="desk-row time-row"><div class="work-clock" id="desk-work"></div>${btn('timer', '开始工作', 'desk-primary')}</div>
     <div id="desk-reminders">${reminders.map((r, i) => `<button type="button" title="调整${r.label}间隔" id="desk-reminder${i}">${symbol(r.id)}<span>${r.label}</span><b id="desk-r${i}"></b><i><span id="desk-line${i}"></span></i></button>`).join('')}</div>
    </section>
    <section class="gull-card budget-card">
     <div class="desk-row"><b>我的模型预算</b>${btn('manage', '管理模型', 'desk-link')}</div>
     <div id="desk-chooser" class="desk-chooser"></div>
     <div id="desk-budget"></div>
    </section>
   </div>
  </div>
  <div id="desk-alert" role="status" hidden></div>
  <div class="desk-row desk-bottom">
   <div class="desk-setting"><span id="desk-source">本机预览</span><label><input type="checkbox" id="desk-store" ${remember ? 'checked' : ''}> 仅在本机记住</label><span id="desk-notice" role="status"></span></div>
   <div class="desk-row">${btn('expand', '大屏查看', 'desk-link')}${btn('spi', '彩屏工程', 'desk-link')}${btn('load', '导入预算', 'desk-link')}<input id="desk-file" hidden type="file" accept=".json,application/json">${btn('export', '导出', 'desk-link')}${btn('tips', '使用说明', 'desk-link')}</div>
  </div></div>`;
  const $ = (key) => root.querySelector('#desk-' + key);
  $('light').value = light;
  $('light').onchange = () => {
    light = $('light').value;
    changed();
  };
  const speak = (text) => {
    $('notice').textContent = text;
  };
  const on = (id, f) => {
    $(id).onclick = async () => {
      try {
        await f();
      } catch (e) {
        speak(e.message);
      }
    };
  };
  let mode = 'clock',
    link = null,
    ended = false,
    epoch = 0,
    lastAuto = start,
    lastWrite = 0,
    lastSave = 0,
    lastPixels = '',
    lastAlert = '',
    muting = false;
  const modal = document.createElement('dialog');
  const theater = document.createElement('dialog');
  theater.className = 'gull-theater';
  theater.setAttribute('aria-label', '海鸥大屏预览');
  theater.innerHTML =
    '<img alt="海鸥桌面屏"><nav aria-label="大屏操作">' +
    '<button data-action="prev" title="上一页（←）">上一页</button>' +
    '<button data-action="next" title="下一页（→）">下一页</button>' +
    '<button data-action="model" title="切换模型（M）">切换模型</button>' +
    '<button data-action="work">开始工作</button>' +
    '<button data-action="ack" hidden>已完成</button>' +
    '<button data-action="later" hidden>再等 5 分钟</button>' +
    '<button data-action="close" title="返回（Esc）" autofocus>返回</button></nav>';
  document.body.appendChild(theater);
  const theaterScreen = theater.querySelector('img');
  let touchStart = null,
    swiped = false;
  theaterScreen.addEventListener(
    'touchstart',
    (e) => {
      touchStart = e.touches.length === 1 ? e.touches[0] : null;
      swiped = false;
    },
    { passive: true }
  );
  theaterScreen.addEventListener(
    'touchend',
    (e) => {
      if (!touchStart || e.touches.length) return;
      const p = e.changedTouches[0],
        dx = p.clientX - touchStart.clientX,
        dy = p.clientY - touchStart.clientY;
      touchStart = null;
      if (Math.abs(dx) > 42 && Math.abs(dx) > Math.abs(dy) * 1.6) {
        swiped = true;
        theaterKey(dx > 0 ? 'prev' : 'next');
        setTimeout(() => {
          swiped = false;
        }, 430);
      }
    },
    { passive: true }
  );
  theaterScreen.addEventListener('touchcancel', () => {
    touchStart = null;
  });
  const theaterButton = (key) => theater.querySelector('[data-action="' + key + '"]');
  function showFrame() {
    if (!theater.open) return;
    const pic = theater.querySelector('img');
    if (pic.src !== $('frame').src) pic.src = $('frame').src;
    theater.classList.toggle('mono', theme === 'mono');
    pic.alt = $('frame').alt;
    theaterButton('work').textContent = $('timer').textContent;
    theaterButton('ack').hidden = theaterButton('later').hidden = !due(state).length;
    theaterButton('ack').textContent = due(state).length
      ? due(state)[0].label + '已完成'
      : '已完成';
  }
  function openTheater() {
    if (ended || theater.open || modal.open) return;
    theater.showModal();
    showFrame();
  }
  on('expand', openTheater);
  $('glass').onclick = openTheater;
  $('glass').title = '点按放大屏幕';
  $('glass').style.cursor = 'zoom-in';
  function theaterKey(command) {
    if (command === 'close') theater.close();
    else if (command === 'model') controls('MODEL');
    else if (command === 'work') controls('TOGGLE');
    else if (command === 'ack') controls('ACK');
    else if (command === 'later' && due(state).length) {
      acknowledge(state, due(state)[0].i, true);
      changed();
    } else if (command === 'prev' || command === 'next') {
      const pos = modes.findIndex((item) => item[0] === mode);
      choose(modes[(pos + (command === 'prev' ? -1 : 1) + modes.length) % modes.length][0]);
    }
    showFrame();
  }
  theater.addEventListener('click', (e) => {
    const command = e.target.closest('button')?.dataset.action;
    if (command) theaterKey(command);
    else if (e.target.tagName === 'IMG' && !swiped) theaterKey('next');
  });
  theater.addEventListener('keydown', (e) => {
    if (e.ctrlKey || e.altKey || e.metaKey) return;
    const key = { ArrowRight: 'next', ArrowLeft: 'prev', m: 'model', M: 'model' }[e.key];
    if (key) {
      e.preventDefault();
      if (!e.repeat) theaterKey(key);
    }
  });
  theater.addEventListener('close', () => {
    if (!ended) $('expand').focus();
  });

  modal.className = 'gull-form';
  document.body.appendChild(modal);
  const q = (sel) => modal.querySelector(sel);
  function menu(title, form, submit, action = '保存') {
    modal.innerHTML = `<form><div class="desk-row"><h2>${title}</h2><button type="button" aria-label="关闭设置" id="close-desk-form">×</button></div>${form}<div class="desk-error" role="alert"></div>${submit ? `<button class="desk-primary" type="submit">${action}</button>` : ''}</form>`;
    q('#close-desk-form').onclick = () => modal.close();
    q('form').onsubmit = (e) => {
      e.preventDefault();
      if (!submit) return;
      try {
        submit();
        modal.close();
        changed();
      } catch (ex) {
        q('.desk-error').textContent = ex.message;
      }
    };
    if (!modal.open) modal.showModal();
  }
  function write() {
    volatileState = { ...state, running: false };
    volatileTheme = theme;
    volatileLight = light;
    if (!remember) return;
    try {
      localStorage.setItem(storageKey, JSON.stringify(volatileState));
      localStorage.setItem(lookKey, theme);
      localStorage.setItem(lightKey, light);
    } catch {
      remember = false;
      $('store').checked = false;
      speak('环境不支持保存，请用导出。');
    }
  }
  function changed() {
    write();
    drawBudget();
    lastPixels = '';
    lastWrite = 0;
    refresh();
  }
  function selectPage(p) {
    mode = p;
    lastAuto = Date.now();
    muting = true;
  }
  function choose(p) {
    selectPage(p);
    lastPixels = '';
    lastWrite = 0;
    refresh();
  }
  function edit(i) {
    const m = state.models[i];
    const label = m?.name || '';
    menu(
      m ? '设置模型预算' : '添加模型',
      `<div class="desk-help">预算周期由你决定。填写本周期总预算和累计用量，换周期时将用量调回零。这里只记个人账，不读取平台账户。</div>
   <label>模型名称<input id="budget-name" autocomplete="off" required maxlength="18" placeholder="例如 Qwen" value="${escapeText(label)}"></label>
   <label>计量单位<select id="budget-unit">${units.map((unit) => `<option ${m?.unit === unit ? 'selected' : ''}>${unit}</option>`).join('')}</select></label>
   <div class="desk-row"><label>自设总预算<input id="budget-limit" required type="number" step="any" min="0.01" value="${m?.limit ?? ''}"></label><label>累计已用<input id="budget-used" required type="number" step="any" min="0" value="${m?.used ?? 0}"></label></div>
   ${m && state.models.length > 1 ? btn('remove', '移除此模型', 'desk-link danger') : ''}`,
      () => {
        updateModel(
          state,
          i,
          q('#budget-name').value.trim(),
          q('#budget-unit').value,
          number(q('#budget-limit')),
          number(q('#budget-used'))
        );
        selectPage('models');
        speak('已按你的记录更新。');
      }
    );
    q('#budget-unit').onchange = () => {
      q('#budget-limit').value = '';
      q('#budget-used').value = '0';
    };
    if (q('#desk-remove'))
      q('#desk-remove').onclick = () =>
        menu(
          '移除模型',
          `<p>移除 ${escapeText(label)} 的预算和本次用量记录？</p>`,
          () => omit(state, i),
          '确认移除'
        );
  }
  function drawBudget() {
    $('chooser').innerHTML =
      state.models
        .map((m, i) => {
          const b = balance(m);
          const tip = b
            ? b.remaining
              ? '剩余 ' + percentText(b)
              : b.over
                ? '已超支'
                : '已用完'
            : '未设预算';
          const percent = b ? Math.max(0, 100 * (1 - b.consumed)) : 0;
          return `<button title="${escapeText(m.name + ' · ' + tip)}" aria-label="${escapeText(m.name + '，' + tip)}" aria-pressed="${i === state.selected}" data-midx="${i}"><span>${escapeText(m.name)}</span><small aria-hidden="true" class="${b && b.consumed >= 0.85 ? 'near-limit' : ''}"><i style="--pct:${percent}%"></i>${escapeText(tip)}</small></button>`;
        })
        .join('') +
      (state.models.length < maxModels ? btn('add', symbol('more') + '<span>添加</span>') : '');
    if ($('add')) on('add', () => edit(state.models.length));
    for (const el of $('chooser').querySelectorAll('[data-midx]')) {
      el.onclick = () => {
        state.selected = Number(el.dataset.midx);
        selectPage('models');
        changed();
      };
    }
    const m = state.models[state.selected],
      b = balance(m);
    const amount = b?.over || b?.remaining || 0;
    $('budget').innerHTML = b
      ? `<div class="desk-row quota-number ${b.over ? 'exceeded' : ''}"><span>${b.label} <b>${format(amount)}</b> ${m.unit}</span>${btn('add-use', '＋ 记用量', 'desk-outline')}</div>
   <div class="budget-bar" role="meter" aria-label="预算剩余比例" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${b.percent}" aria-valuetext="${b.over ? '已超出预算' : b.remaining ? '剩余 ' + escapeText(percentText(b)) : '已用完'}"><span style="width:${100 * (1 - b.consumed)}%"></span></div>
   <div class="desk-row numbers"><span>已用 ${format(m.used)} / ${format(m.limit)} ${m.unit}　·　${b.remaining ? '剩余 ' : ''}${escapeText(percentText(b))}</span><span>${stamp(m.updated)} 录入</span></div>`
      : `<div class="blank-quota"><b>还没有预算</b><span>按次、金额或 tokens 记录用量。</span>${btn('set', '设置预算', 'desk-outline')}</div>`;
    on('manage', () => edit(state.selected));
    if (b)
      on('add-use', () => {
        menu(
          '记录用量',
          `<div class="desk-help">${escapeText(m.name)}　已用 ${format(m.used)} / ${format(m.limit)} ${m.unit}</div><label>本次新增（${m.unit}）<input type="number" step="any" min="0.01" required id="amount" value="${m.unit === '次' ? 1 : ''}"></label>`,
          () => {
            use(state, state.models.indexOf(m), number(q('#amount')));
            selectPage('models');
          },
          '计入本次用量'
        );
      });
    else on('set', () => edit(state.selected));
  }
  function changeTimers() {
    menu(
      '设置提醒间隔',
      `<div class="desk-help">只累计你主动开始的工作时间。单位为分钟，0 为关闭，最长 480 分钟。修改某一项后，该项会重新计时。</div>${reminders.map((r, i) => `<label>${r.label}<input id="period-${i}" type="number" min="0" max="480" step="1" required value="${state.timers[i].minutes}"></label>`).join('')}`,
      () => {
        const values = reminders.map((r, i) => number(q('#period-' + i)));
        if (!values.every((x) => Number.isInteger(x) && x >= 0 && x <= 480))
          throw Error('需要 0 到 480 的整数。');
        values.forEach((t, i) => {
          if (state.timers[i].minutes !== t) interval(state, i, t);
        });
      }
    );
  }
  let lastPage = '';
  let lastNative = null;
  for (const style of styles)
    on(style, () => {
      if (link && link.color === (style === 'mono')) {
        speak('请先停止传屏，再切换屏幕硬件。');
        return;
      }
      theme = style;
      write();
      lastPixels = '';
      lastWrite = 0;
      refresh();
    });
  const keyState = () =>
    due(state)
      .map((item) => item.id)
      .join(',');
  function alerts() {
    const warning = due(state);
    if (keyState() === lastAlert) return;
    lastAlert = keyState();
    muting = false;
    $('alert').hidden = !warning.length;
    $('alert').innerHTML = warning
      .map(
        ({ i, label, action }) =>
          `<div class="desk-row"><b>${label}提醒 · ${action}</b><div>${btn('later' + i, '再等 5 分钟', 'desk-link')}${btn('done' + i, '已完成', 'desk-outline')}</div></div>`
      )
      .join('');
    for (const x of warning) {
      on('done' + x.i, () => {
        acknowledge(state, x.i);
        changed();
      });
      on('later' + x.i, () => {
        acknowledge(state, x.i, true);
        changed();
      });
    }
  }
  const interruptedNotice = '时钟变化或长时间休眠，已暂停计时。';
  function switchWork() {
    if (toggle(state, Date.now()) === 'interrupted') speak(interruptedNotice);
    changed();
  }
  function controls(control) {
    if (ended || modal.open) return;
    if (control === 'PAGE')
      choose(modes[(modes.findIndex((x) => x[0] === mode) + 1) % modes.length][0]);
    if (control === 'MODEL') {
      state.selected = (state.selected + 1) % state.models.length;
      selectPage('models');
      changed();
    }
    if (control === 'ACK' && due(state).length) {
      acknowledge(state, due(state)[0].i);
      changed();
    }
    if (control === 'TOGGLE') switchWork();
  }
  async function unplug(msg) {
    epoch++;
    const old = link;
    link = null;
    if (!ended) {
      $('connect').textContent = '连接信息屏';
      $('connect').disabled = false;
      $('source').textContent = '本机预览';
      speak(msg);
    }
    await old?.close();
  }
  on('connect', async () => {
    if (link) {
      await unplug('已停止传屏。');
      return;
    }
    const id = ++epoch;
    $('connect').disabled = true;
    try {
      const conn = await connectDesk(navigator.serial, controls, () => {
        if (id === epoch) unplug('连接已断开。');
      });
      if (ended || epoch !== id) {
        await conn.close();
        return;
      }
      if (conn.color === (theme === 'mono')) {
        await conn.close();
        speak(
          '板端与预览屏幕类型不同，请切换到' + (conn.color ? '任一彩色主题' : '单色') + '后再连接。'
        );
        return;
      }
      link = conn;
      $('connect').textContent = '停止传屏';
      $('source').textContent = '已连接 · ' + conn.hello.slice(-8);
      speak('仅向板端发送当前画面的点阵。');
      lastWrite = 0;
      refresh();
    } catch (e) {
      if (!ended) speak(e.name === 'NotFoundError' ? '已取消选择串口。' : e.message);
    } finally {
      if (!ended) $('connect').disabled = false;
    }
  });
  function refresh() {
    if (ended) return;
    const t = Date.now();
    const oldDay = state.day;
    const interrupted = tick(state, t) === 'interrupted';
    if (interrupted) speak(interruptedNotice);
    if (oldDay !== state.day || interrupted) write();
    if (lastAuto > t) lastAuto = t;
    if (lastSave > t) lastSave = t;
    if (lastWrite > t) lastWrite = 0;
    if (t - lastSave > 12000 && state.running) {
      write();
      lastSave = t;
    }
    if ($('cycle').checked && t - lastAuto >= 12000) {
      mode = modes[(modes.findIndex((x) => x[0] === mode) + 1) % modes.length][0];
      lastAuto = t;
      if (mode === 'clock') {
        state.selected = (state.selected + 1) % state.models.length;
        drawBudget();
      }
    }
    $('date').textContent = ymd(t) + '　今日工作';
    $('timer').textContent = state.running
      ? '暂停工作'
      : state.elapsed > 0
        ? '继续工作'
        : '开始工作';
    $('work').innerHTML =
      hours(state.elapsed) +
      `<small>· ${String(Math.floor(state.elapsed) % 60).padStart(2, '0')} 秒</small>`;
    for (const [i] of reminders.entries()) {
      const v = nextAlarm(state, i),
        el = $('r' + i);
      el.textContent = v === null ? '已关闭' : v === 0 ? '到时间' : v + ' 分钟';
      el.classList.toggle('alarm', v === 0);
      const span = state.timers[i];
      $('line' + i).style.width =
        100 * (v ? Math.min(1, (span.at - state.elapsed) / (60 * span.minutes)) : 0) + '%';
    }
    alerts();
    if (theater.open && !lastPixels) showFrame();
    for (const [k] of modes) $(k).setAttribute('aria-pressed', String(mode === k));
    const page = lastAlert && !muting ? 'alert' : mode;
    const id = JSON.stringify([
      page,
      theme,
      Math.floor(t / 60000),
      state.running,
      state.selected,
      state.models,
      light,
      state.timers.map((_, i) => nextAlarm(state, i)),
      hours(state.elapsed),
    ]);
    const redraw = id !== lastPixels;
    if (!redraw && (!link || t - lastWrite < 8000)) return;
    const color = theme !== 'mono';
    if (redraw) {
      const skin = color ? colorDesk(state, page, t, name, theme, light) : null;
      const bytes = color ? rgb565(skin) : renderDesk(state, page, t, name);
      lastNative = { bytes, color, page };
      $('light').parentElement.hidden = theme !== 'harbor';
      $('dim-hint').hidden = theme === 'harbor';
      const phase = chosenLight(new Date(t).getHours(), light);
      $('light').options[0].textContent =
        '自动 · ' + lightLabels[chosenLight(new Date(t).getHours(), 'auto')];
      root.querySelector('.gull').dataset.look = theme === 'harbor' ? phase : theme;
      const changedPage = lastPage && lastPage !== theme + page;
      $('glass').classList.toggle('mono', !color);
      for (const v of styles) $(v).setAttribute('aria-pressed', String(v === theme));
      $('kind').textContent = color ? '2.8″ · 320 × 240 SPI' : '2.42″ · 128 × 64 I²C';
      $('frame').src = color ? skin.toDataURL('image/png') : pixelURL(bytes);
      if (changedPage && !matchMedia('(prefers-reduced-motion: reduce)').matches)
        $('frame').animate?.(
          [
            { opacity: 0.52, transform: 'translateY(4px)' },
            { opacity: 1, transform: 'none' },
          ],
          { duration: 260, easing: 'cubic-bezier(.22,.78,.26,1)' }
        );
      lastPage = theme + page;
      $('frame').alt =
        '海鸥信息屏 · ' +
        (page === 'alert' ? '提醒' : modes.find((m) => m[0] === mode)[1]) +
        ' · ' +
        hm(t) +
        ' · ' +
        (page === 'alert'
          ? due(state)[0].action
          : page === 'models'
            ? state.models[state.selected].name + ' ' + $('budget').innerText.replace(/\s+/g, ' ')
            : '今日工作 ' + hours(state.elapsed));
      lastPixels = id;
      showFrame();
    }
    if (link) {
      const handle = link;
      lastWrite = t;
      handle
        .paint(lastNative.bytes)
        .then((ok) => {
          if (!ok && handle === link) lastWrite = t - 6500;
        })
        .catch(() => {
          if (handle === link) unplug('传屏失败，请重新连接专用数据口。');
        });
    }
  }
  on('timer', switchWork);
  on('pixels', () => {
    const { bytes, color, page } = lastNative;
    let buffer;
    if (color) buffer = panel565(bytes);
    else {
      buffer = document.createElement('canvas');
      buffer.width = 128;
      buffer.height = 64;
      const g = buffer.getContext('2d');
      g.fillStyle = '#061425';
      g.fillRect(0, 0, 128, 64);
      g.fillStyle = '#a1f2ff';
      for (let y = 0; y < 64; y++)
        for (let x = 0; x < 128; x++)
          if (bytes[x + 128 * (y >> 3)] & (1 << y % 8)) g.fillRect(x, y, 1, 1);
    }
    const size = buffer.width + ' × ' + buffer.height;
    const url = buffer.toDataURL('image/png');
    menu(
      '原屏像素',
      `<div class="desk-help"><p>${size}　·　${color ? 'RGB565' : '单色 1 bit'}　·　${bytes.length.toLocaleString('zh-CN')} 字节</p>
     <div class="native-pixel"><img width="${color ? 320 : 256}" alt="按发送格式还原的像素" src="${url}"></div>
     <p>按传输格式还原的当前画面。${color ? '小于 320 像素的窗口会缩小显示。' : '预览放大两倍，保存时使用原尺寸。'}实际亮度和色彩要看面板。</p>
    </div>`,
      () => {
        const data = Uint8Array.from(atob(url.split(',')[1]), (a) => a.charCodeAt(0));
        Promise.resolve(
          save(
            data,
            'Gull-' + theme + '-' + page + '-' + buffer.width + 'x' + buffer.height + '.png',
            'image/png'
          )
        ).catch((e) => speak(e.message));
      },
      '保存原尺寸 PNG'
    );
  });
  on('periods', changeTimers);
  for (const [i] of reminders.entries())
    on('reminder' + i, () => {
      changeTimers();
      q('#period-' + i).focus();
      q('#period-' + i).select();
    });
  on('tips', () =>
    menu(
      '海鸥信息屏',
      `<div class="desk-help">
 <p><b>灯塔</b>　画面按本地时钟变化。05 点晨曦，08 点白昼，17 点晚霞，20 点星夜。也可在「灯塔光线」选择固定配色。切换配色不改时间，不需定位，日月为插画。</p>
 <p><b>时钟与提醒</b>　使用电脑的当地时间。主动开始后累计工作时长，当地零点归零，休眠超过 90 秒将暂停。保持此页面运行。只提供个人计时提醒。</p>
 <p><b>模型用量</b>　剩余量按个人预算减去已录入用量计算。可以切换模型、手动记账或导入同格式 JSON。仅代表个人记录，不代表平台余额。不要输入密钥。</p>
 <p><b>连接显示器</b>　独立网页用桌面 Chrome 或 Edge 选择专用 CDC DATA 口。先核对板型、接口和固件。灯塔、海湾、日落、瓷白、夜航按 2.8 英寸 ST7789 彩屏横向设计，使用专用 SPI 接口和固件。单色按 2.42 英寸 SSD1309 外置屏设计。彩屏不能插入原四针座。未接设备可看电脑渲染预览，实物颜色以面板为准。</p>
 <p><b>数据</b>　仅在本地运算。勾选记住时保存在当前浏览器，取消会删除本信息屏保存的记录。请只打开一个计时窗口。</p>
 </div>`
    )
  );
  on('spi', () => carrierDialog({ carrier, menu, save, modal, q }));
  on('load', () => {
    $('file').value = '';
    $('file').click();
  });
  $('file').onchange = async () => {
    try {
      const f = $('file').files[0];
      if (!f) return;
      if (f.size > 8192) throw Error();
      const raw = await f.text();
      const draft = readBudget(state, raw);
      if (ended) return;
      const names = draft.models
        .filter((x) => !state.models.includes(x))
        .map((m) => escapeText(m.name))
        .join('、');
      menu(
        '导入个人预算',
        `<div class="desk-help">将更新 ${names}。同名记录会被替换，其他已设预算保留。空间不足时会移除空白占位。时间标注为本次录入时刻。</div>`,
        () => {
          Object.assign(state, readBudget(state, raw));
          selectPage('models');
          speak('已按文件更新。');
        },
        '确认导入'
      );
    } catch (e) {
      speak(
        e.message?.startsWith('合并后超过')
          ? e.message
          : '文件未导入。请选 8 KB 内的合规预算 JSON。'
      );
    }
  };
  on('export', async () => {
    if (state.models.every((m) => m.limit === null)) {
      speak('请先设置至少一个模型的预算。');
      return;
    }
    await save(budgetJSON(state) + '\n', '海鸥-个人预算.json', 'application/json');
  });
  $('store').onchange = () => {
    remember = $('store').checked;
    if (remember) {
      speak('此浏览器仅在本机保存设置和计时。');
      write();
    } else {
      try {
        localStorage.removeItem(storageKey);
        localStorage.removeItem(lookKey);
        localStorage.removeItem(lightKey);
        speak('已清除本机存档。本次设置保留至页面关闭。');
      } catch {
        speak('无法操作存储，请检查浏览器站点设置。');
      }
    }
  };
  $('cycle').onchange = () => {
    lastAuto = Date.now();
  };
  for (const [k] of modes) on(k, () => choose(k));
  speak(notice || '自设预算 · 用量手动录入');
  drawBudget();
  refresh();
  document.fonts
    ?.load('12px FusionPixel12', '海鸥')
    .then(() => {
      if (!ended && theme === 'mono') {
        lastPixels = '';
        refresh();
      }
    })
    .catch(() => speak('简体字库未就绪，暂用系统字体。'));
  const timer = setInterval(refresh, 1000);
  function dispose() {
    if (ended) return;
    tick(state, Date.now());
    state.running = false;
    write();
    ended = true;
    clearInterval(timer);
    unplug('');
    modal.remove();
    if (theater.open) theater.close();
    theater.remove();
    window.removeEventListener('pagehide', dispose);
    closeOn?.removeEventListener('close', dispose);
  }
  window.addEventListener('pagehide', dispose);
  closeOn?.addEventListener('close', dispose);
  return dispose;
}
