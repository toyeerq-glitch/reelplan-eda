import { layersSVG, layerBar, lessonNote, projectRoots, importNew } from './learn.js';
import { mountWorkshop } from './workshop.js';
import { portableProject } from './portable.js';
import { mountDesk } from './desk.js';
import { beginner } from './beginner.js';
import { inspectReport, pairFiles } from '../src/proof.js';
import { grid, encodeGrid, isInk } from '../src/motif.js';
import { boardSVG, escape as esc } from './board.js';
import {
  plan,
  defaults,
  validateProfile,
  pins,
  questionsFor,
  configuration,
} from '../src/intent.js';
import {
  classify,
  draw,
  feature,
  fit,
  exampleGaps,
  defaultsModel,
  pixelURL,
  renderNote,
  transmit,
} from './display.js';
import { createArchive, receipt, proof } from './export.js';
import { checklist } from './manual.js';
import { paper } from './paper.js';
import { packageReport } from '../src/tools.js';
const { assets, session } = EDGEDESK_BOOT;
const model = location.hostname === '127.0.0.1' ? EDGEDESK_MODEL : null;
async function local(kind, idea) {
  if (!model || !idea.trim()) throw Error('请先输入想法');
  const resp = await fetch('/' + kind, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ idea }),
    credentials: 'omit',
    redirect: 'error',
    signal: AbortSignal.timeout(73000),
  });
  const data = await resp.json();
  if (!resp.ok) throw Error(data.issue || '本机模型暂时不可用');
  return data;
}
function retryMessage(r, n) {
  const source =
    r.modelSuggestion === 'REJECTED'
      ? '未采用模型建议，按原文整理。'
      : r.modelSuggestion === 'QUOTED'
        ? '已将建议与原文交叉核对。'
        : '';
  message(
    source + (n ? '已预填 ' + n + ' 项，请确认文字和脚序。' : '没有识别到可填内容，请手动填写。')
  );
}
const $ = (id) => document.getElementById(id),
  all = (q) => Array.from(document.querySelectorAll(q));
const native = typeof eda !== 'undefined' && !!eda?.sys_MessageBus;
const rpc = (topic, p) => eda.sys_MessageBus.rpcCall(topic, p, 90000);
const state = {
  course: 'practice',
  example: 'GV',
  layer: 0,
  profile: { ...defaults },
  idea: '',
  appliedIdea: '',
  order: null,
  compatible: false,
  accept: false,
  reviewId: null,
  advanced: false,
  page: 'start',
  step: 1,
  view: 'front',
  display: 'home',
  note: '',
  currentCheck: null,
  issues: [],
  docNotes: {},
  voice: '',
  model: defaultsModel,
  personal: false,
  training: null,
};
const smallIcons = {
  orbit:
    '<ellipse cx="12" cy="12" rx="7" ry="7"/><path d="M5 11C-5 19 3 23 15 14S24 0 16 5"/><circle cx="18.1" cy="5.4" r="1.8" fill="currentColor"/>',
  chip: '<rect x="5" y="5" width="14" height="14" rx="2"/><path d="M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3"/><rect x="9" y="9" width="6" height="6" rx="1"/>',
  sprout:
    '<path d="M12 21v-7C12 7 15 4 22 4c0 7-4 10-10 10ZM12 16C5 16 2 13 2 8c6 0 10 3 10 8ZM6 21h12"/>',
  auto: '<path d="M10 2C9 9 8 10 2 11c6 1 7 2 8 9 1-7 3-8 9-9-6-1-8-2-9-9ZM19 2v5m-2.5-2.5h5M18 15v6m-3-3h6"/>',
  down: '<path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/>',
};
const icon = (k) =>
  `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${smallIcons[k]}</svg>`;
let timer,
  serialBusy = false;
function message(text, bad = false) {
  clearTimeout(timer);
  $('toast').textContent = text;
  $('toast').hidden = false;
  $('toast').classList.toggle('err', bad);
  timer = setTimeout(() => ($('toast').hidden = true), bad ? 6200 : 3400);
}
function failure(e) {
  console.warn(e);
  message(e?.message || String(e), true);
}
const safely = (f) => async (e) => {
  try {
    await f(e);
  } catch (ex) {
    failure(ex);
  }
};
function on(id, f) {
  $(id).onclick = safely(f);
}
function popup(title, html, large = false) {
  $('dlg-title').textContent = title;
  $('dlg-body').innerHTML = html;
  $('dialog').classList.toggle('large', large);
  $('dialog').showModal();
  $('dialog').scrollTop = 0;
}
function resetApproval() {
  state.reviewId = null;
  state.accept = false;
  state.currentCheck = null;
}
async function download(raw, name, type = 'application/octet-stream') {
  const blob = new Blob([raw], { type });
  if (native) await eda.sys_FileSystem.saveFile(blob, name);
  else {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = name;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 25000);
  }
}
function asInput() {
  return {
    profile: state.profile,
    order: state.order,
    compatible: state.compatible,
    reviewId: state.reviewId,
    accept: state.accept,
    advanced: state.advanced,
    rhythm: state.personal ? state.model : null,
  };
}
function button(id, title, classes = 'btn', enabled = true) {
  return `<button id="${id}" class="${classes}" ${enabled ? '' : 'disabled'}>${title}</button>`;
}
const nav = (prev, next, title, enabled = true) =>
  `<div class="actions">${prev ? button(prev, '上一步', 'ghost') : ''}${button(next, title, 'btn', enabled)}</div>`;
const heads = (title, s, extra = '') =>
  `<div><div class="titleline"><h1>${title}</h1>${extra}</div><p class="lead">${s}</p></div>`;
const pinos = (order) =>
  `<div class="pins">${pins[order].map((x) => `<span class="${x === 'GND' ? 'gnd' : x === '3V3' ? 'pwr' : ''}">${x === '3V3' ? 'VCC' : x}</span>`).join('')}</div>`;
const card = (
  ord
) => `<label class="pick ${state.order === ord ? 'sel' : ''}"><input type="radio" name="order" value="${ord}" ${state.order === ord ? 'checked' : ''}>
 <div><strong>${ord === 'GV' ? '地线在最左' : '电源在最左'}</strong>${pinos(ord)}</div><small>${ord}</small></label>`;
const field = (k, title, tip) => `<label><span class="row">${title}<small>${tip}</small></span>
 <input id="f-${k}" value="${esc(state.profile[k])}" maxlength="8" autocomplete="off" class="${k === 'tag' ? 'caps' : ''}"></label>`;
function display(key = 'home', dots = 0) {
  state.display = key;
  const image = $('screenImage');
  if (!image) return;
  let data;
  if (key === 'note' && state.note.trim()) data = renderNote(state.note);
  else data = draw(state.profile, key === 'note' ? 'home' : key);
  image.setAttribute('href', pixelURL(data, dots));
}
function board() {
  const view = state.view;
  const lesson = state.page === 'learn',
    six = lesson && state.course === 'six';
  const order = lesson ? (six ? state.example : 'GV') : state.order;
  const stack = view === 'stack' && six;
  $('revision').textContent = lesson
    ? (six ? '6L' : '2L') + ' · ' + order + ' 练习'
    : state.order || '脚序待选';
  $('scope').textContent = 'RP2040　/　SSD1306　/　' + (six ? '六层教学板' : '双层通孔板');
  $('stackView').hidden = !six;
  $('layer-controls').hidden = !stack;
  $('play-controls').hidden = stack;
  if (stack) {
    $('layer-controls').innerHTML = layerBar(state.layer);
    all('[data-plane]').forEach((b) => (b.onclick = () => revealLayer(+b.dataset.plane)));
  }
  const tracks = !lesson ? assets.tracks : { [order]: six ? assets.projection[order].paths : [] };
  $('board').innerHTML = stack
    ? layersSVG(assets.projection[order], state.layer)
    : boardSVG({
        tag: /^[A-Z0-9-]{1,8}$/.test(state.profile.tag) ? state.profile.tag : '—',
        order,
        icon: state.profile.icon,
        view,
        tracks,
        focus:
          (lesson && view === 'bare') ||
          (state.page === 'start' && state.step === 2) ||
          state.page === 'check',
      });
  $('caption').textContent = stack
    ? '分层示意 · 按下方 L1 至 L6 逐层查看'
    : view === 'back'
      ? '焊接面镜像 · 电源脚序请回正面核对'
      : view === 'bare'
        ? '元件面示意 · J1 方焊盘为第 1 脚'
        : '装配示意 · 屏幕正面朝你，USB 朝上';
  all('[data-view]').forEach((n) => {
    n.classList.toggle('sel', n.dataset.view === view);
    n.setAttribute('aria-pressed', n.dataset.view === view);
  });
  if (view === 'front') {
    display(state.display);
    $('board').insertAdjacentHTML(
      'beforeend',
      '<button class="spot key-a" id="spotA" title="A · 敲四下" aria-label="板上 A 键，敲击"></button><button class="spot key-b" id="spotB" title="B · 短按回到首页，长按学习" aria-label="板上 B 键，长按学习，短按返回"></button><button class="spot oled" id="spotOled" aria-label="放大屏幕" title="放大屏幕"></button>'
    );
    on('spotA', handTap);
    let hold = 0;
    $('spotB').onpointerdown = () => {
      hold = performance.now();
    };
    $('spotB').onkeydown = (e) => {
      if (!e.repeat) hold = performance.now();
    };
    on('spotB', () => {
      if (hold && performance.now() - hold > 1420) startTraining();
      else resetBeat();
      hold = 0;
    });
    on('spotOled', () =>
      popup(
        '屏幕预览 · 128 × 64',
        '<img class="lcd" alt="当前点阵" src="' +
          $('screenImage').getAttribute('href') +
          '"><p class="fine">这是写入皮肤文件的单色点阵显示方式。点阵颜色由实际 OLED 决定。</p>'
      )
    );
  }
}
function setView(view) {
  state.view = view;
  board();
}

let taps = [],
  beatTimeout,
  sampleTimer,
  returnTimer;
function resetBeat(clear = true) {
  clearTimeout(beatTimeout);
  clearTimeout(returnTimer);
  clearTimeout(sampleTimer);
  taps = [];
  $('patA').classList.remove('active');
  $('patB').classList.remove('active');
  if (clear) {
    state.training = null;
    display('home');
    $('beatTitle').textContent = '试试板上节奏';
    $('beats').textContent = '敲 4 下，或点一个节奏示例';
  }
}
function showBeat(key, title, hint) {
  if (state.view !== 'front') {
    state.view = 'front';
    board();
  }
  display(key);
  $('beatTitle').textContent = title;
  $('beats').textContent = hint;
}
function trainPrompt() {
  const n = state.training.length;
  showBeat(
    ['a1', 'a2', 'b1', 'b2'][n],
    '录制 ' + (n < 2 ? 'A' : 'B') + ' · ' + ((n % 2) + 1) + '/2',
    '敲 4 下，再按提示重复'
  );
}
function result(gaps) {
  resetBeat(false);
  const v = feature(gaps);
  if (state.training) {
    const samples = state.training,
      last = samples.at(-1);
    if (
      !v ||
      (samples.length % 2 === 1 && v.reduce((s, x, i) => s + (x - last[i]) ** 2, 0) > 220 ** 2)
    ) {
      showBeat('retry', '再敲一遍', '请保持相同的节奏');
      returnTimer = setTimeout(trainPrompt, 1500);
      return;
    }
    samples.push(v);
    if (samples.length < 4) {
      trainPrompt();
      return;
    }
    const model = fit(samples);
    if (model === null) {
      state.training = samples.slice(0, 2);
      showBeat('different', '两类太像了', '请换一种节奏录 B');
      returnTimer = setTimeout(trainPrompt, 1700);
      return;
    }
    state.model = model;
    state.training = null;
    state.personal = true;
    updatePatterns();
    showBeat('home', '已学会两种节奏', '导出时会写入固件，可重录');
    message('已记录两组节奏比例。请在布局页确认本次定制。');
    return;
  }
  const k = classify(v, state.model);
  showBeat(
    k,
    k === 'miss' ? '没认出，换个节奏' : (k === 'a' ? 'A · ' : 'B · ') + state.profile[k],
    gaps.length === 3 ? gaps.join(' / ') + ' ms · 本地模拟' : '四下完成一组，间隔 0.13 至 1.65 秒'
  );
  returnTimer = setTimeout(() => resetBeat(), 4700);
}
function tapAt(now) {
  clearTimeout(returnTimer);
  clearTimeout(beatTimeout);
  if (state.view !== 'front') setView('front');
  if (taps.length && now - taps.at(-1) > 1650) taps = [];
  if (taps.length && now - taps.at(-1) < 130) {
    result([]);
    return;
  }
  taps.push(now);
  $('tap').classList.add('active');
  setTimeout(() => $('tap').classList.remove('active'), 95);
  if (taps.length === 4) {
    result(taps.slice(1).map((x, i) => x - taps[i]));
    return;
  }
  display(state.display, taps.length);
  $('beatTitle').textContent = '已敲 ' + taps.length + ' / 4';
  $('beats').textContent = '继续敲，注意间隔';
  beatTimeout = setTimeout(() => result([]), 1690);
}
function updatePatterns() {
  resetApproval();
  for (const [i, key] of ['A', 'B'].entries()) {
    const btn = $('pat' + key);
    btn.textContent = state.personal ? '节奏 ' + key : i ? '短短长' : '长短短';
    btn.title = state.personal
      ? exampleGaps(state.model[i]).join(' / ') + ' ms'
      : i
        ? '短 · 短 · 长'
        : '长 · 短 · 短';
  }
  if (state.page === 'start' && !state.advanced) goTo('start', 1);
}
function manageTraining() {
  if (!state.personal) {
    startTraining();
    return;
  }
  popup(
    '我的节奏',
    `<p>导出后，这两组比例会成为该设计首次启动时的节奏。下方是根据比例合成的示例。</p>
 <p><b>A · ${esc(state.profile.a)}　</b>${exampleGaps(state.model[0]).join(' / ')} ms</p>
 <p><b>B · ${esc(state.profile.b)}　</b>${exampleGaps(state.model[1]).join(' / ')} ms</p>
 <p class="fine">只打包归一化后的两组中心值，原始敲击时间不会写入。重录完成后需要重新确认布局。刷新页面可恢复默认。</p>
 <div class="actions">${button('original-beat', '恢复默认', 'ghost')}${button('another-beat', '再教一遍')}</div>`
  );
  on('original-beat', () => {
    $('dialog').close();
    state.personal = false;
    state.model = defaultsModel;
    updatePatterns();
  });
  on('another-beat', () => {
    $('dialog').close();
    startTraining();
  });
}
function example(k) {
  resetBeat(false);
  const d = state.personal
      ? [0, ...exampleGaps(state.model[k === 'a' ? 0 : 1])]
      : k === 'a'
        ? [0, 815, 258, 257]
        : [0, 258, 254, 805],
    base = Math.round(performance.now());
  showBeat(
    'home',
    state.personal ? '个人节奏 ' + k.toUpperCase() : k === 'a' ? '长 · 短 · 短' : '短 · 短 · 长',
    '模拟按键输入'
  );
  $('pat' + k.toUpperCase()).classList.add('active');
  function step(i, now) {
    tapAt(now);
    if (i < 3) sampleTimer = setTimeout(() => step(i + 1, now + d[i + 1]), d[i + 1]);
  }
  step(0, base);
}
function handTap() {
  if (document.querySelector('.example.active')) resetBeat(false);
  tapAt(Math.round(performance.now()));
}
function guidePanel() {
  popup(
    '从第一眼看懂，到第一块板点亮',
    `<div class="note"><b>小白也可以拥有属于自己的 AI 端侧，从嘉立创 EDA 做起</b>EdgeDesk 把一块双层屏幕载板、离线学习和分步复核放在一起，适合第一次焊接模块的玩家。</div>
 <h3>先试，再买</h3><ol><li>用两组示例看屏幕变化，点“学节奏”体验训练。无需账号和 API Key。</li>
 <li>实物需要初代 Pico H、两条排母、四针 SSD1306 屏和两个按键，按导出包里的采购表核对。未买屏幕就先保留预览。</li>
 <li>正视屏幕，排针在上。确认电压、型号和脚序，再试放纸样。下载布局版，打开原理图和 PCB 复核，确认后才取布线版。</li>
 <li>完整解压，用专业版打开 EDA 文件夹里的 .eprj3。建议先在工程副本运行复核。请熟悉硬件的人确认后再决定是否打样。</li>
 <li>装配与测试顺序在包内的「先读我.md」。断电接线，先测电压，最后插屏。网页模拟不等于实物通过。</li></ol>
 <h3>各自在哪里运行</h3><p>板上学节奏，四下产生三段间隔，两种节奏各练两遍。电脑端的一句话整理默认用本地规则，可通过官方 CLI 交给 AI Agent 预填，也可与本机模型联动。AI 不会替你确认电源脚。</p>
 <p>工程基于 ED–01A 两个实测回读的参考版本。定制覆盖电源脚序、板上英文丝印、中文显示内容和个性节奏。其他板型先做资料核对。</p>
 <div class="doclinks">${button('otherProject', '其他板型', 'ghost')}${button('learn-now', '模拟训练', 'ghost')}</div>
 <p class="fine">EdgeDesk 1.5.0　·　#嘉立创EDA AI生态热身赛</p>`
  );
  on('otherProject', () => {
    $('dialog').close();
    startCustom();
  });
  on('learn-now', () => {
    $('dialog').close();
    startTraining();
  });
}
function startTraining() {
  resetBeat();
  state.training = [];
  trainPrompt();
  message('用 A 或空格敲 4 下，每种节奏各两遍。点 B 取消。');
}
function goTo(page = 'start', step = 1) {
  clearTimeout(timer);
  $('toast').hidden = true;
  if (page === 'start' && step >= 2) {
    if (state.advanced) {
      step = 1;
    } else validateProfile(state.profile);
  }
  if (page === 'start' && step === 3) {
    const req = asInput();
    state.reviewId = receipt(req, assets);
    state.accept = false;
  }
  resetBeat();
  state.step = step;
  state.page = page;
  if (page === 'learn'||page === 'work') {
    state.compatible = false;
    state.order = null;
    resetApproval();
  }
  state.view =
    page === 'learn' && state.course === 'six'
      ? 'stack'
      : page === 'check' || (page === 'start' && step > 1 && !state.advanced)
        ? 'bare'
        : 'front';
  board();
  render();
}
function startCustom() {
  resetApproval();
  state.advanced = true;
  state.order = null;
  state.compatible = false;
  goTo('start', 1);
}
function applyIdea(idea, advice) {
  state.idea = idea.trim();
  state.appliedIdea = state.idea;
  const request = advice || plan({ idea: state.idea });
  resetApproval();
  state.order = null;
  state.compatible = false;
  if (request.next === 'NEED_SPECS') {
    startCustom();
    return;
  }
  state.profile = { ...state.profile, ...request.suggested };
  state.advanced = false;
  goTo('start', 1);
  const seen = Object.keys(request.suggested).length;
  retryMessage(request, seen);
}
function first() {
  $('content').innerHTML =
    heads(
      '定制桌面名牌',
      '按四下，板子就能离线识别你的节奏。',
      button('learn', state.personal ? '我的节奏' : '学节奏', 'mini')
    ) +
    `<form id="ask" class="suggestion">${icon('auto')}<input id="idea" aria-label="一句话定制" placeholder="试试：叫小叶，丝印 LEAF，状态是专注和休息" maxlength="700" value="${esc(state.idea)}"><button>${model ? 'AI 填入' : '填入'}</button></form>
 <div class="fields">${field('name', '屏幕名字', '最多 8 字')}${field('tag', '板上丝印', '英文 / 数字')}
 ${field('a', '状态 A', state.personal ? '个人节奏 A' : '长 · 短 · 短')}${field('b', '状态 B', state.personal ? '个人节奏 B' : '短 · 短 · 长')}</div>
 <div><div class="row"><span class="label">屏幕与板上图案</span><button class="txt" id="home-view">看首页</button></div>
 <div class="choices">${['orbit', 'chip', 'sprout'].map((k, i) => `<button class="shape ${state.profile.icon === k ? 'sel' : ''}" data-icon="${k}" aria-pressed="${state.profile.icon === k}">${icon(k)}${['星轨', '芯片', '新芽'][i]}</button>`).join('')}<button class="shape ${isInk(state.profile.icon) ? 'sel' : ''}" id="custom-icon">手绘</button></div></div>
 <div class="row"><small>初代 Pico H　+　四针 OLED</small><button class="txt" id="other">想做其他板型？</button></div>
 ${nav('', 'next', '下一步，匹配屏幕 <span>→</span>')}`;
  $('ask').onsubmit = safely(async (e) => {
    e.preventDefault();
    const el = $('idea'),
      idea = el.value.trim(),
      btn = e.currentTarget.querySelector('button');
    const base = plan({ idea });
    if (!model || base.next === 'NEED_SPECS') {
      applyIdea(idea, base);
      return;
    }
    const profileBefore = JSON.stringify(state.profile);
    btn.disabled = true;
    btn.textContent = '提取中…';
    try {
      const resp = await local('plan', idea);
      if (
        el !== $('idea') ||
        el.value.trim() !== idea ||
        JSON.stringify(state.profile) !== profileBefore
      )
        return;
      const proposal = plan({ idea, candidate: resp.candidate });
      if (resp.discarded) proposal.modelSuggestion = 'REJECTED';
      applyIdea(idea, proposal);
    } catch {
      if (
        el !== $('idea') ||
        el.value.trim() !== idea ||
        JSON.stringify(state.profile) !== profileBefore
      )
        return;
      applyIdea(idea, base);
      message('本机模型无响应，先按原文规则填写。请检查结果。', true);
    } finally {
      btn.disabled = false;
      btn.textContent = 'AI 填入';
    }
  });
  $('idea').oninput = (e) => {
    state.idea = e.target.value;
    state.compatible = false;
    state.order = null;
    resetApproval();
    if (!state.idea.trim()) state.appliedIdea = '';
  };
  for (const k of ['name', 'tag', 'a', 'b']) {
    const el = $('f-' + k);
    el.onfocus = () => {
      if (state.view !== 'front') setView('front');
      display(k === 'a' || k === 'b' ? k : 'home');
    };
    el.oninput = (e) => {
      if (k === 'tag') el.value = el.value.toUpperCase();
      state.profile[k] = el.value;
      resetApproval();
      resetBeat();
      if (k === 'tag') board();
      display(k === 'a' || k === 'b' ? k : 'home');
    };
  }
  all('[data-icon]').forEach(
    (btn) =>
      (btn.onclick = () => {
        state.profile.icon = btn.dataset.icon;
        $('custom-icon').classList.remove('sel');
        resetApproval();
        all('[data-icon]').forEach((b) => {
          b.classList.toggle('sel', b === btn);
          b.setAttribute('aria-pressed', b === btn);
        });
        resetBeat();
        setView('front');
      })
  );
  on('custom-icon', editMotif);
  on('home-view', () => {
    resetBeat();
    setView('front');
  });
  on('other', startCustom);
  on('learn', manageTraining);
  on('next', () => nextScreen());
}
function nextScreen() {
  const idea = state.idea.trim();
  if (idea && idea !== state.appliedIdea) {
    if ($('ask').querySelector('button').disabled) {
      message('提取中，请稍等…');
      return;
    }
    if (model && plan({ idea }).next !== 'NEED_SPECS') {
      message('请点“AI 填入”核对建议，或清空描述再继续。');
      $('idea').focus();
      return;
    }
    applyIdea(idea);
    return;
  }
  if (idea && plan({ idea }).next === 'NEED_SPECS') {
    startCustom();
    return;
  }
  state.profile = validateProfile(state.profile);
  goTo('start', 2);
}
function second() {
  const hint = state.idea.trim() ? plan({ idea: state.idea }).screenHint : null;
  const conflict = !!(hint && state.order && hint !== state.order);
  if (conflict) {
    state.compatible = false;
    resetApproval();
  }
  $('content').innerHTML =
    heads('看清屏幕的第 1 脚', '正面朝向自己，四根针在上方。逐字对照最左侧标记。') +
    `<div>${card('GV')}${card('VG')}</div>
 <div class="warning">${conflict ? '原文是 ' + hint + '，选择是 ' + state.order + '。请重新看实物，返回更正描述或选择。' : state.order ? 'J1 左起为 ' + pins[state.order].join(' · ') + '。VCC 只接 3.3 V。' : '针脚没标清就先停下。两款长得一样，电源和地却可能相反。'}</div>
 <label class="check"><input id="agree" type="checkbox" ${state.compatible ? 'checked' : ''} ${state.order && !conflict ? '' : 'disabled'}><span>我已核对实物或原厂资料。屏幕是 0.96 英寸 SSD1306，128 × 64，支持 3.3 V 供电和逻辑，四针 I²C 间距 2.54 mm，脚序与所选一致。</span></label>
 <div class="row">${button('helpOrder', '看不清，先查什么？', 'txt')}${button('other', '屏幕不在这里', 'txt')}</div>
 ${nav('prev', 'next', '查看布局 <span>→</span>', state.order && state.compatible)}`;
  all('input[name=order]').forEach(
    (el) =>
      (el.onchange = () => {
        if (!el.checked) return;
        state.order = el.value;
        state.compatible = false;
        resetApproval();
        state.view = 'bare';
        board();
        second();
      })
  );
  $('agree').onchange = () => {
    state.compatible = $('agree').checked;
    resetApproval();
    $('next').disabled = !state.compatible || !state.order;
  };
  on('prev', () => goTo());
  on('next', () => goTo('start', 3));
  on('other', startCustom);
  on('helpOrder', () =>
    popup(
      '没有资料时先别插电',
      `<p>拍清屏幕正面、背面和排针丝印，找到完整型号。看原厂手册中的 Pin Definition、供电范围、I²C 地址、外形和排针尺寸。不要凭板子颜色或卖家标题推断。</p>
 <p>请向卖家确认“屏幕正面朝人、引脚朝上，从左到右是什么？供电和信号能否都用 3.3 V？是否带上拉？”</p><p>若写 SCK、D0、D1、CS 或多于四针，先确认接口协议。5 V、SPI、SH1106、触摸屏及 FPC 裸屏都不能直接套用本板。</p>`
    )
  );
}

async function deliver(stage) {
  const btn = $(stage),
    info = asInput();
  btn.disabled = true;
  const title = btn.innerHTML;
  btn.textContent = '打包并校验…';
  try {
    const pkg = await createArchive(info, assets, stage);
    if (
      configuration(asInput()).id !== pkg.id ||
      state.step !== 3 ||
      state.page !== 'start' ||
      (stage === 'routed' && !state.accept)
    )
      throw Error('确认内容已经改变，请重新预览');
    await download(pkg.bytes, pkg.filename, 'application/zip');
    $('download-result').textContent =
      (stage === 'layout' ? '布局包' : '布线包') + '已生成。请完整解压并先看「先读我.md」。';
    message(
      stage === 'layout'
        ? '这是未布线布局，请先核对尺寸。'
        : '已完成文件校验，请打开工程做实物前复核。'
    );
  } finally {
    btn.disabled = stage === 'routed' && !state.accept;
    btn.innerHTML = title;
  }
}
function proofButtons() {
  return `<div class="proofs">${['schematic', 'pcb', 'preview'].map((k, i) => `<button data-proof="${k}">${['原理图', 'PCB 走线', '2D 预览'][i]} ↗</button>`).join('')}</div>`;
}
function bindProof(order) {
  all('[data-proof]').forEach(
    (btn) =>
      (btn.onclick = safely(async () => {
        const k = btn.dataset.proof,
          img = await proof(assets, order, k);
        popup(
          '专业版回读 · ' + order + ' 原始参考板',
          `<img alt="EDA 导出图" src="${img}"><p class="fine">参考板中为 MY-LAB 默认丝印。你导出的个性化工程需独立复核。图片未进行实物验证。</p>`,
          true
        );
      }))
  );
}
function lessonInput() {
  return {
    profile: validateProfile(state.profile),
    lessonOrder: state.course === 'six' ? state.example : 'GV',
  };
}
function learn() {
  const six = state.course === 'six';
  const buttons = [
    ['practice', '双层入门', '未布线 · 练布局'],
    ['six', '六层拆解', '已布线 · 看分层'],
  ];
  $('content').innerHTML =
    heads('做第一块小屏名牌', '不用准备零件。先在嘉立创 EDA 里打开一块能改的板。') +
    `<div class="courses" role="group" aria-label="选择练习">${buttons
      .map(
        ([k, t, d], i) =>
          `<button data-course="${k}" aria-pressed="${state.course === k}"><svg viewBox="0 0 36 36" aria-hidden="true">${Array.from(
            { length: i ? 6 : 2 },
            (_, j) =>
              `<path d="m3 ${(i ? 8 : 13) + j * (i ? 4 : 7)} 15 -6 15 6 -15 6 Z" stroke-width="1.45" fill="${j === 0 ? 'currentColor' : 'none'}" stroke="currentColor"/>`
          )
            .reverse()
            .join('')}</svg><span>${t}<small>${d}</small></span></button>`
      )
      .join('')}</div>
 <div class="fields">${field('name', '屏幕名字', '仅预览')}${field('tag', '板上丝印', '英文 / 数字 / -')}</div>
 <div class="row"><span class="label">${six ? '示例脚序' : '板上图案'}</span>
 ${
   six
     ? `<div class="lesson-pins" aria-label="示例脚序">${['GV', 'VG'].map((id, i) => `<button data-example="${id}" aria-pressed="${id === state.example}">${i ? 'VCC 在左' : 'GND 在左'} · ${id}</button>`).join('')}</div>`
     : `<div class="choices">${['orbit', 'chip', 'sprout'].map((k, i) => `<button data-motif="${k}" class="shape ${state.profile.icon === k ? 'sel' : ''}" aria-pressed="${state.profile.icon === k}">${icon(k)}${['星轨', '芯片', '新芽'][i]}</button>`).join('')}</div>`
 }
 </div>
 <div id="study-note" class="study-note" aria-live="polite">${lessonNote(six, state.layer, state.example)}</div>
 <div class="row study-row"><button class="txt" id="wrong">模拟电源脚接反 ↗</button><button class="txt" id="physical">已有实物，去定制 →</button></div>
 <div class="study-save"><span class="minor">练习工程不含固件，不可直接送厂或通电。</span>
 ${button('lesson-save', icon('down') + '生成' + (six ? '六层' : '双层') + '练习工程　.epro2')}</div>`;
  for (const b of all('[data-course]'))
    b.onclick = () => {
      state.course = b.dataset.course;
      resetBeat();
      state.layer = 0;
      state.view = state.course === 'six' ? 'stack' : 'front';
      board();
      learn();
    };
  for (const k of ['name', 'tag']) {
    const el = $('f-' + k);
    el.oninput = () => {
      if (k === 'tag') el.value = el.value.toUpperCase();
      state.profile[k] = el.value;
      resetApproval();
      resetBeat();
      if (k === 'name' && state.view !== 'front') setView('front');
      else board();
    };
  }
  for (const b of all('[data-motif]'))
    b.onclick = () => {
      state.profile.icon = b.dataset.motif;
      resetApproval();
      resetBeat();
      setView('front');
      learn();
    };
  for (const b of all('[data-example]'))
    b.onclick = () => {
      state.example = b.dataset.example;
      state.layer = 3;
      setView('stack');
      learn();
    };
  on('wrong', () => beginner(assets, popup, download, () => goTo('check'), 'demo'));
  on('physical', () => {
    state.order = null;
    state.compatible = false;
    resetApproval();
    goTo('start');
  });
  on('lesson-save', () => makeSingle(state.course));
}
function revealLayer(i) {
  state.layer = i;
  board();
  if ($('study-note')) $('study-note').innerHTML = lessonNote(true, i, state.example);
  const btn = document.querySelector('[data-plane="' + i + '"]');
  btn?.focus({ preventScroll: true });
}
async function makeSingle(stage) {
  const training = stage === 'practice' || stage === 'six';
  const control = $(training ? 'lesson-save' : 'single');
  const info = training ? lessonInput() : asInput();
  const stamp = JSON.stringify(info);
  control.disabled = true;
  try {
    const pkg = await portableProject(info, assets, stage);
    if (!control.isConnected || stamp !== JSON.stringify(training ? lessonInput() : asInput()))
      throw Error('资料已变化，请重新生成。');
    const six = stage === 'six';
    const label = six ? '六层教学' : training ? '双层布局' : '双层布线候选';
    const note = training
      ? '教学参考 · 未确认实物。'
      : '仅含工程，固件与点亮记录请从布线版压缩包获取。';
    const hostInsert = native ? button('direct-dir', '新建到本地工程目录…', 'ghost') : '';
    popup(
      label + ' · 工程已生成',
      `<div class="learn-dialog">
    <div class="file-card"><b>${esc(pkg.filename)}</b><span>${pkg.order}　/　${pkg.matched} 个焊盘　/　${pkg.traces} 段走线</span></div>
    <ol><li>保存 <b>.epro2</b> 文件，保留原后缀。</li><li>在专业版选择<b>文件 → 导入 → 嘉立创 EDA（专业版）</b>，导入为新工程。</li>
    <li>打开 PCB，点击 <b>EdgeDesk → 新手自检</b>。${stage === 'practice' ? '这版刻意保留飞线，先练布局。' : six ? '先核对六层叠层，再找 J1 的第一脚。' : '请按实物标记逐脚检查。'}</li></ol>
    <p class="minor">${note}文件检查不能代替专业版回读或硬件实测。</p>
    <div class="doclinks">${button('save-single', icon('down') + '保存 .epro2')}${hostInsert}</div>
    <div id="direct-zone" aria-live="polite"></div>
    </div>`
    );
    on('save-single', async () => {
      await download(pkg.bytes, pkg.filename, 'application/zip');
    });
    if (native)
      on('direct-dir', async () => {
        const area = $('direct-zone');
        $('direct-dir').disabled = true;
        const fallback = '可保存 .epro2 再从文件菜单导入，无需更改权限。';
        try {
          const roots = await projectRoots(eda);
          if (!roots.length) throw Error();
          if (!area.isConnected) return;
          area.innerHTML = `<label>在以下本机目录新建 <b>${esc(pkg.title)}</b><select id="project-root">${roots.map((s, i) => `<option value="${i}">${esc(s)}</option>`).join('')}</select></label><p class="fine">保留当前工程。如果已有同名工程，将停止新建。</p>${button('create-local', '确认新建工程', 'ghost')}`;
          on('create-local', async () => {
            const target = roots[Number($('project-root').value)];
            $('create-local').disabled = true;
            $('project-root').disabled = true;
            try {
              await importNew(eda, pkg, target);
              area.textContent =
                '已在本地新建 ' + pkg.title + '。从本地工程列表打开 PCB 后再检查。';
            } catch (e) {
              area.textContent = String(e.message || '新建失败。') + ' ' + fallback;
            }
          });
        } catch {
          area.textContent = '当前环境无法访问本地工程目录。' + fallback;
        }
      });
  } finally {
    control.disabled = false;
  }
}

function third() {
  const spec = configuration(asInput()),
    d = assets.evidence[spec.order];
  $('content').innerHTML =
    heads(
      '确认布局，再拿工程',
      '版本 ' + spec.id + '　·　实物从左起 ' + pins[spec.order].join(' / ')
    ) +
    `<div class="note"><b>先用纸样试放元件</b>Pico H 在左，USB 朝上。OLED 在右上，排针在上。A、B 在屏幕下方。请确认 76.20 × 55.88 mm 能放下。</div>
 <div class="doclinks">${button('print-size', '1∶1 纸样', 'ghost')}${button('layout', icon('down') + '未布线布局', 'ghost')}${button('single', '布线 .epro2', 'ghost', state.accept)}</div>
 <div><div class="label">原版参考工程 · 专业版回读</div><p class="minor">${d.pads} 个焊盘，${d.traces} 段走线，0 飞线。定制后须重新复核。</p>
 ${proofButtons()}</div>
 <label class="check"><input type="checkbox" id="accepted" ${state.accept ? 'checked' : ''}><span>我已确认当前布局、USB 与屏幕插接方向，核对了尺寸和安装空间。生成布线版供复核。</span></label>
 <div class="hint" id="download-result">${state.personal ? '含个人节奏、工程、固件、接线表及点亮记录。' : '含工程、固件、58 脚接线表、采购表、复核脚本与点亮记录。'}</div>
 ${nav('prev', 'routed', icon('down') + '导出布线版和固件', state.accept)}`;
  bindProof(spec.order);
  on('print-size', () =>
    download(paper(spec), 'EdgeDesk-' + spec.order + '-1to1.html', 'text/html;charset=utf-8')
  );
  on('layout', () => deliver('layout'));
  on('prev', () => goTo('start', 2));
  $('accepted').onchange = () => {
    state.accept = $('accepted').checked;
    $('routed').disabled = !state.accept;
    $('single').disabled = !state.accept;
  };
  on('single', () => makeSingle('routed'));
  on('routed', () => deliver('routed'));
}
function custom() {
  const questions = questionsFor(state.idea);
  $('content').innerHTML =
    heads(
      '先核对专用板资料',
      '这份需求超出了四针名牌的设计范围。可以输出待核对清单，暂不生成工程。'
    ) +
    `<label class="field">我想做的板子<textarea id="custom-idea" maxlength="700" rows="2" placeholder="例如 46 mm 圆屏、31 针 FPC、ESP32-S3">${esc(state.idea)}</textarea></label>
 <div class="warning">不会用四针屏替代专用屏，不推测 FPC 引脚、电压或库存。</div>
 <div class="fields">${questions.map(([k, title]) => `<button data-query="${k}" class="ghost">${state.docNotes[k] ? '已记 · ' : ''}${title}</button>`).join('')}</div>
 <div class="hint">点选条目可补充型号、规格书页码和已知限制。记录仅在本页保留。</div>
 <div class="actions">${button('backDesk', '回名牌', 'ghost')}${button('download-spec', '导出核对清单')}</div>`;
  $('custom-idea').oninput = (e) => {
    state.idea = e.target.value;
    const q = questionsFor(state.idea);
    all('[data-query]').forEach((btn) => {
      const [k, title] = q.find((x) => x[0] === btn.dataset.query);
      btn.textContent = (state.docNotes[k] ? '已记 · ' : '') + title;
    });
  };
  all('[data-query]').forEach(
    (btn) =>
      (btn.onclick = () => {
        const [id, title, hint] = questionsFor(state.idea).find(
          (row) => row[0] === btn.dataset.query
        );
        popup(
          title,
          `<p>${hint}</p><textarea id="evidence" rows="6" maxlength="900" placeholder="已知信息与来源，缺少的地方可留空">${esc(state.docNotes[id] || '')}</textarea><p class="fine">记录内容不等于已核实。</p>${button('store-note', '记下', 'btn w100')}`
        );
        on('store-note', () => {
          state.docNotes[id] = $('evidence').value.trim();
          $('dialog').close();
          custom();
        });
      })
  );
  on('backDesk', () => {
    state.advanced = false;
    state.idea = '';
    state.appliedIdea = '';
    goTo();
  });
  on('download-spec', () =>
    download(
      checklist(state.idea || '待定义', state.docNotes),
      'EdgeDesk-专用板需求.md',
      'text/markdown;charset=utf-8'
    )
  );
}
function checkPanel() {
  const o = state.order;
  const proofInfo = o ? assets.evidence[o] : null;
  $('content').innerHTML =
    heads('复核工程', '选择实物的针脚顺序。开板前请同时核对实物、原理图与 PCB。') +
    `<div class="cues"><span class="label">第 1 脚</span>${['GV', 'VG'].map((v, i) => `<button class="chip ${v === o ? 'sel' : ''}" data-compare="${v}">${i ? 'VCC' : 'GND'} · ${v}</button>`).join('')}</div>
 <div id="audit-status">${
   !proofInfo
     ? '<div class="note">正面朝你，排针在上。请确认最左侧是 GND 还是 VCC。</div>'
     : `<div class="note"><b>仅参考底板 · ${o}</b>${pins[o].join(' / ')}　·　专业版 ${proofInfo.version.split('.').slice(0, 3).join('.')} 原始回读</div>`
 }</div>
 <div id="audit-actions">${proofInfo ? proofButtons() : ''}</div>
 ${
   native
     ? `<div class="hint">直接读取当前 PCB。检查放置、58 脚、底层铺铜、飞线和 PCB DRC。完整原理图回读请用生成包内的 verify.py。</div>
 ${button('run-check', '读取当前 PCB 并检查', 'btn w100', !!o)}`
     : `<div class="info"><b>独立版如何复核你导出的工程</b>完整解压，按实物脚序在包内运行 <code>python -B -X utf8 verify/verify.py --order ${o || 'GV或VG'}</code>。脚本会在专业版重开副本。再选报告，按提示核对解压包。仅在本机读取文件。</div>
 ${button('load-check', '打开复核报告 report.json', 'ghost w100', !!o)}<input id="upload-check" type="file" accept=".json" hidden>`
 }
 <div class="actions">${button('go-design', '回到定制', 'ghost')}${button('go-flash', '查看点亮步骤 <span>→</span>')}</div>`;
  all('[data-compare]').forEach(
    (btn) =>
      (btn.onclick = () => {
        if (btn.dataset.compare !== state.order) {
          state.order = btn.dataset.compare;
          state.compatible = false;
          resetApproval();
        }
        board();
        checkPanel();
      })
  );
  if (proofInfo) bindProof(o);
  if (native)
    on('run-check', async () => {
      $('run-check').disabled = true;
      $('audit-status').innerHTML = '<div class="note">读取当前 PCB 中，请不要切换文档…</div>';
      try {
        const r = await rpc('edgedesk.check.v1', { order: o });
        if (state.order !== o || state.page !== 'check') return;
        const pass = r.outcome === 'PCB_CHECKED';
        $('audit-status').innerHTML =
          `<div class="${pass ? 'ok' : 'warning'}"><b>${esc(r.board)} · ${pass ? '本次 PCB 检查通过' : '暂缓打样'}</b>引脚 ${r.padsMatched} / 58　·　飞线 ${r.ratlines}　·　DRC ${r.pcbDrcGroups} 组</div>`;
        if (!pass) {
          const reason = r.issues.some((x) => x.ref === 'J1' && /第 [12] 脚/.test(x.reason))
            ? '先别通电。核对 J1 供电和地。若实物确实与工程相反，请按实物重新选屏、导出，再复查。'
            : r.ratlines > 0
              ? '先确认打开的是布线版。若仍有飞线，检查断开的网络后再复查。'
              : '请按下方位号定位问题，修正、保存并重新检查。';
          $('audit-status').insertAdjacentHTML('beforeend', `<div class="hint">${reason}</div>`);
        }
        $('audit-actions').innerHTML =
          r.issues
            .slice(0, 7)
            .map((x) => `<div class="issue">${esc(x.ref)}　${esc(x.reason)}</div>`)
            .join('') +
          '<div class="cues linkbox">' +
          [...new Set(['J1', ...r.issues.map((x) => x.ref).filter(Boolean)])]
            .map(
              (ref) => `<button data-locate="${esc(ref)}" class="chip">定位 ${esc(ref)}</button>`
            )
            .join('') +
          '</div>';
        all('[data-locate]').forEach(
          (btn) =>
            (btn.onclick = safely(async () => {
              const v = await rpc('edgedesk.pick.v1', {
                order: o,
                snapshot: r.snapshot,
                ref: btn.dataset.locate,
              });
              message(v.selected ? '已在 PCB 上选中 ' + v.ref : '未能定位');
            }))
        );
      } catch (e) {
        if ($('audit-status'))
          $('audit-status').innerHTML = `<div class="issue">${esc(e.message || e)}</div>`;
      } finally {
        if ($('run-check')) $('run-check').disabled = false;
      }
    });
  else {
    on('load-check', () => $('upload-check').click());
    $('upload-check').onchange = safely(async (e) => {
      const f = e.target.files?.[0];
      if (!f) return;
      e.target.value = '';
      $('audit-status').innerHTML = '<div class="note">报告尚未匹配</div>';
      $('audit-actions').innerHTML = '';
      if (f.size > 2e6) throw Error('报告大小异常');
      const r = JSON.parse(await f.text());
      if (e.target !== $('upload-check') || o !== state.order || state.page !== 'check') return;
      const count = inspectReport(r, o).length;
      const full = count === 25;
      const pick = full
        ? '解压后的工程包根目录，包含 EDA 和 CIRCUITPY'
        : '解压包中的 EDA 文件夹。本报告仅能匹配工程，不包含固件核对';
      const scope = full ? '工程包' : 'EDA 文件夹';
      $('audit-status').innerHTML =
        '<div class="note"><b>已读 ' + o + ' 报告 · 文件待匹配</b>请选择' + pick + '。</div>';
      $('audit-actions').innerHTML =
        button('choose-project', '核对 ' + scope + '的 ' + count + ' 份文件', 'ghost w100') +
        '<input type="file" id="proof-files" webkitdirectory multiple hidden>';
      on('choose-project', () => $('proof-files').click());
      $('proof-files').onchange = safely(async (evt) => {
        $('audit-status').innerHTML = '<div class="note">正在核对 ' + count + ' 份文件…</div>';
        const input = evt.target;
        try {
          await pairFiles(r, o, input.files);
          if (input !== $('proof-files') || o !== state.order || state.page !== 'check') return;
          $('audit-status').innerHTML =
            '<div class="ok"><b>' +
            count +
            ' 份文件与 ' +
            o +
            ' 报告一致</b>记录为 58 个焊盘、0 条飞线。' +
            (full
              ? '已核对配置、固件、12 帧显示文件和节奏模型的摘要。'
              : '仅匹配 5 份 EDA 文件，未核对固件和定制内容。') +
            '无法证明报告来源及实物适配。</div>';
        } catch (err) {
          if (input === $('proof-files'))
            $('audit-status').innerHTML = '<div class="warning">' + esc(err.message) + '</div>';
        } finally {
          input.value = '';
        }
      });
    });
  }
  on('go-design', () => goTo());
  on('go-flash', () => goTo('flash'));
}

function flash() {
  $('content').innerHTML =
    heads('先点亮，再传屏', '只用 Pico H 自带的 Micro-USB。插拔屏幕、焊接或测通断前请断电。') +
    `<div class="note"><b>01　先核对 J1，再插屏</b>对照包内「逐脚接线.tsv」。空载测量 VCC 和 GND 之间的方向与电压，确认无误后断电装屏。</div>
 <div><div class="label">02　初次写入 CircuitPython</div><p class="lead">按住 BOOTSEL 接电脑，将<a href="https://circuitpython.org/board/raspberry_pi_pico/" target="_blank" rel="noreferrer">初代 Pico 的 UF2 文件 ↗</a>复制到 RPI-RP2。再把固件文件复制到 CIRCUITPY 根目录，最后复制 code.py。重新插拔 USB。</p></div>
 <div class="row"><span class="label">03　离线训练和排障</span>${button('light-faq', '看灯号说明', 'txt')}</div><div class="hint">长按 B 约 1.5 秒，跟随屏幕用 A 给两种状态各敲两遍，每遍 4 下。短按 B 返回。</div>
 <label class="field"><span class="row">电脑短句传屏 · 可选${model ? button('ask-note', '本机 AI 写一句', 'txt') : ''}</span><textarea id="pc-note" maxlength="32" rows="2" placeholder="粘贴电脑端 AI 回复，最多 32 字">${esc(state.note)}</textarea></label>
 <div class="hint">桌面 Chrome 或 Edge 的独立版支持 USB 传屏。请选择数据串口，只有握手成功才发送屏幕像素。语言模型运行在电脑上。</div>
 <div class="actions">${button('preview-usb', '预览短句', 'ghost')}${button('send-usb', '连接数据口并发送', 'btn', !!navigator.serial && !native)}</div>`;
  function previewNote() {
    const note = $('pc-note').value;
    const pixels = renderNote(note);
    resetBeat();
    state.note = note;
    setView('front');
    display('note');
    return pixels;
  }
  if (model)
    on('ask-note', async () => {
      const note = $('pc-note'),
        old = note.value,
        btn = $('ask-note');
      btn.disabled = true;
      btn.textContent = '生成中…';
      try {
        const ans = await local('note', old.trim() || '给正在做第一块板的朋友一句鼓励');
        if (note !== $('pc-note') || old !== note.value) return;
        note.value = ans.note;
        previewNote();
        message('已在本机生成。确认内容后再发送。');
      } finally {
        btn.disabled = false;
        btn.textContent = '本机 AI 写一句';
      }
    });
  on('preview-usb', previewNote);
  on('send-usb', async () => {
    if (serialBusy) return;
    const data = previewNote();
    serialBusy = true;
    $('send-usb').disabled = true;
    try {
      const id = await transmit(data, (text) => message(text));
      message('设备 ' + id + ' 已接收');
    } finally {
      serialBusy = false;
      if ($('send-usb')) $('send-usb').disabled = false;
    }
  });
  on('light-faq', () =>
    popup(
      '板载指示灯循环闪烁',
      `<ol><li>每组 2 次。屏幕地址或总线异常。先断电，查脚序、模块型号和两条线的上拉。仅支持 0x3C 或 0x3D。</li><li>每组 3 次。显示文件或节奏模型没有通过检查。把同一份工程包的 skin.bin、rhythm.bin 和固件一起复制到 CIRCUITPY 根目录。</li><li>每组 4 次。运行中显示或外设异常，检查焊点和串口报错。</li></ol><p>无灯请先检查电源和数据线。所有装配及排查步骤见布线版「先读我.md」。</p>`
    )
  );
}
function assembly() {
  $('content').innerHTML =
    heads(
      '换线尺 · 装配核对',
      native
        ? '在目标 PCB 上按当前批次复核贴装 BOM 和坐标。'
        : '独立版使用另一块小板的真实导出样本。不会读取当前桌面文件。'
    ) +
    `<div class="note">本工具服务机贴工单。桌面名牌是通孔手焊板，制作名牌请选择“做一块板”。</div>
 ${native ? '' : '<label class="field">已导出样本<select id="board-sample"><option value="indicator">指示灯板</option><option value="alt">替代料改版</option><option value="sensor">传感小板</option></select></label>'}
 <label class="field">本批工单<textarea rows="2" id="order-text">${esc(state.request?.source || '本批 17 块，R2 不贴，J1 后焊')}</textarea></label>
 ${button('assembly-run', '核对工单与清单', 'btn w100')}<div id="asm-out"></div><div class="actions">${button('back-home', '回到名牌定制', 'ghost')}</div>`;
  on('back-home', () => goTo());
  on('assembly-run', async () => {
    const { record } = native
      ? await rpc('reelplan.read.v1', {})
      : { record: assets.records[$('board-sample').value] };
    const pkt = packageReport(record, { snapshot: record.snapshot, source: $('order-text').value });
    const r = pkt.result;
    $('asm-out').innerHTML =
      `<div class="${r.outcome === 'HOLD' ? 'warning' : 'ok'}"><b>${esc(r.title)}　·　${r.outcome === 'HOLD' ? '请核实' : '待人工复核'}</b>
     ${
       r.outcome === 'HOLD'
         ? r.issues
             .slice(0, 4)
             .map((t) => esc(t.reason))
             .join('<br>')
         : esc(
             '计划 ' +
               r.qty +
               ' 块　·　' +
               r.corrections.length +
               ' 处用量调整　·　' +
               (r.originalBomUsable ? '未发现工单差异' : '请勿直接使用原始 BOM')
           )
     }</div>
     ${button('asm-save', '保存本次核对 JSON', 'ghost w100')}`;
    on('asm-save', async () => {
      if (native && (await rpc('reelplan.state.v1', {})).snapshot !== record.snapshot)
        throw Error('板子已变，请重新核对');
      if ($('order-text').value !== pkt.request.source) throw Error('已编辑工单，请重新核对');
      await download(
        JSON.stringify(pkt, null, 2),
        'ReelPlan-' + pkt.digest.slice(0, 8) + '.json',
        'application/json'
      );
    });
  });
}
let disposeWorkshop;
function render() {
  all('[data-page]').forEach((el) => el.classList.toggle('sel', el.dataset.page === state.page));
  $('studio').hidden=state.page==='work';
  $('workshop').hidden=state.page!=='work';
  disposeWorkshop?.();
  disposeWorkshop=null;
  if(state.page==='work'){
    const initial=Number(location.hash.match(/^#task([246])$/)?.[1]||2);
    $('scope').textContent='ED-01A　/　教学副本　/　未上电';
    disposeWorkshop=mountWorkshop($('workshop'),{assets,native,rpc,popup,download,initial});
    return;
  }
  $('steps').hidden = state.page !== 'start' || state.advanced;
  all('[data-step]').forEach((btn) => {
    const n = +btn.dataset.step;
    btn.className = n === state.step ? 'now' : n < state.step ? 'done' : '';
    btn.disabled = n >= state.step + 1;
  });
  if (state.page === 'start') {
    if (state.advanced) custom();
    else [null, first, second, third][state.step]();
  } else ({ learn, check: checkPanel, flash, assembly })[state.page]();
}
async function launchRequest() {
  const bus = eda.sys_MessageBus;
  if (typeof bus.pullAsync === 'function') {
    let timer;
    try {
      const expired = new Promise((resolve) => { timer = setTimeout(() => resolve(null), 2200); });
      // A panel that was closed before its script loaded can leave a stale request.
      for (let n = 0; n < 8; n++) {
        const msg = await Promise.race([bus.pullAsync('edgedesk.launch.v1'), expired]);
        if (!msg) break;
        if (msg.request && msg.sent >= performance.timeOrigin - 500 &&
            Math.abs(Date.now() - msg.sent) < 15000) return msg.request;
      }
    } catch {
      // Older releases may only expose the private RPC API to an iframe.
    } finally {
      clearTimeout(timer);
    }
  }
  return rpc('edgedesk.start.v1', {});
}

async function boot() {
  $('connection').textContent = native
    ? '嘉立创 EDA 专业版 · 扩展'
    : model
      ? '本机模型 · ' + model.name
      : '独立版 · 文件在本机生成';
  on('dismiss', () => $('dialog').close());
  on('guide', guidePanel);
  on('dashboard', () => {
    popup('海鸥 · 桌面信息屏', '<div id="infoDesk"></div>', true);
    mountDesk($('infoDesk'), {
      carrier:assets.carrier,
      name: state.profile.name.trim() || '海鸥',
      save: download,
      closeOn: $('dialog'),
    });
  });
  on('beginner', () => beginner(assets, popup, download, () => goTo('check')));
  on('zoom', () => {
    const title =
      state.view === 'stack'
        ? '六层教学投影'
        : state.view === 'back'
          ? '焊接面 · 左右镜像'
          : state.view === 'bare'
            ? '裸板 · 元件面'
            : '装配示意 · 元件面';
    popup(
      title,
      '<div class="stage">' +
        $('board').firstElementChild.outerHTML.replace('id="screenImage"', 'id="screenLarge"') +
        '</div><p class="fine">尺寸单位为毫米。装配外观为示意，屏幕像素由程序生成。请以 EDA 工程、厂商资料和实物为准。</p>',
      true
    );
  });
  on('tap', handTap);
  on('patA', () => example('a'));
  on('patB', () => example('b'));
  on('secondary', () => goTo('assembly'));
  all('[data-view]').forEach((b) => (b.onclick = () => setView(b.dataset.view)));
  all('[data-page]').forEach((b) => (b.onclick = safely(() => goTo(b.dataset.page))));
  all('[data-step]').forEach(
    (b) =>
      (b.onclick = safely(() => {
        if (+b.dataset.step < state.step) goTo('start', +b.dataset.step);
      }))
  );
  document.addEventListener('keydown', (e) => {
    if (
      e.code === 'Space' && state.page!=='work' &&
      state.view !== 'stack' &&
      !e.repeat &&
      !$('dialog').open &&
      (!/^(BUTTON|TEXTAREA|INPUT|SELECT|A)$/.test(e.target.tagName) || e.target.id === 'tap')
    ) {
      e.preventDefault();
      handTap();
    }
  });
  let start = session;
  if (native)
    try {
      start = await launchRequest();
    } catch (e) {
      message('未能读取启动参数，可以手动定制。', true);
    }
  if (!native && EDGEDESK_REQUEST?.idea) {
    const { idea, candidate } = EDGEDESK_REQUEST;
    start = { idea, advice: plan({ idea, candidate: candidate || undefined }) };
  }
  if (start?.request) state.request = start.request;
  if (start?.idea) applyIdea(start.idea, start.advice);
  else
    goTo(
      ['work','learn', 'start', 'check', 'assembly', 'flash'].includes(start?.page)
        ? start.page
        : location.hash === '#custom'
          ? 'start'
          : ['#six','#two','#learn'].includes(location.hash)?'learn':'work'
    );
  if (!native && location.hash === '#six' && $('lesson-save'))
    document.querySelector('[data-course="six"]').click();
  document.body.dataset.ready = 'true';
  if (start?.page === 'desk' || (!native && location.hash === '#desk')) $('dashboard').click();
  if (!native && location.hash === '#self-check') $('beginner').click();
}
boot().catch(failure);

function editMotif() {
  resetBeat();
  setView('front');
  let data = grid(state.profile.icon),
    previous = data.slice(),
    down = false,
    mode = 1;
  popup(
    '把你的图案印在板上',
    `<div class="ink-area">
 <p>在 16 × 16 格子上点击或拖动。深色格会变成 OLED 的亮点，也会印在 A、B 两个按键之间。</p>
 <canvas id="ink" width="384" height="384" aria-label="16 乘 16 像素画板"></canvas>
 <div class="row ink-tools"><div class="cues">${button('undo', '撤销', 'mini')}${button('erase', '清空', 'mini')}${button('reverse', '反色', 'mini')}</div><small id="ink-count"></small></div>
 <div class="actions">${button('discard', '取消', 'ghost')}${button('apply-ink', '应用到小屏和 PCB')}</div></div>`
  );
  const c = $('ink'),
    ctx = c.getContext('2d');
  function paint() {
    ctx.fillStyle = '#d4e0db';
    ctx.fillRect(0, 0, 384, 384);
    data.forEach((v, i) => {
      ctx.fillStyle = v ? '#125e56' : '#fff';
      ctx.fillRect((i % 16) * 24 + 1, (i >> 4) * 24 + 1, 23, 23);
    });
    $('ink-count').textContent = data.reduce((a, b) => a + b, 0) + ' / 256';
    $('apply-ink').disabled = !data.includes(1);
  }
  function pos(e) {
    const r = c.getBoundingClientRect(),
      x = Math.floor(((e.clientX - r.left) * 16) / r.width),
      y = Math.floor(((e.clientY - r.top) * 16) / r.height);
    return x < 0 || y < 0 || x > 15 || y > 15 ? -1 : y * 16 + x;
  }
  let last = -1;
  function dab(i) {
    if (i < 0) return;
    if (last >= 0) {
      const dx = (i % 16) - (last % 16),
        dy = (i >> 4) - (last >> 4),
        count = Math.max(Math.abs(dx), Math.abs(dy));
      for (let j = 1; j < count; j++)
        data[last + Math.round((dx * j) / count) + 16 * Math.round((dy * j) / count)] = mode;
    }
    data[i] = mode;
    last = i;
    paint();
  }
  c.onpointerdown = (e) => {
    const i = pos(e);
    if (i < 0 || down || e.button !== 0) return;
    previous = data.slice();
    mode = 1 - data[i];
    down = true;
    last = -1;
    c.setPointerCapture(e.pointerId);
    dab(i);
  };
  c.onpointermove = (e) => {
    if (down) dab(pos(e));
  };
  c.onpointerup =
    c.onpointercancel =
    c.onlostpointercapture =
      () => {
        down = false;
        last = -1;
      };
  on('undo', () => {
    [previous, data] = [data, previous];
    paint();
  });
  on('erase', () => {
    previous = data.slice();
    data.fill(0);
    paint();
  });
  on('reverse', () => {
    previous = data.slice();
    data = data.map((n) => 1 - n);
    paint();
  });
  on('discard', () => $('dialog').close());
  on('apply-ink', () => {
    state.profile.icon = encodeGrid(data);
    $('dialog').close();
    resetApproval();
    board();
    first();
    message('图案已同步到板上丝印和小屏，未改变电路。');
  });
  paint();
}
