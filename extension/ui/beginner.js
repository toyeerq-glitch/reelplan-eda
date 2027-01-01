import { fileText } from '../src/lesson-file.js';
import { escape as esc } from './board.js';
import { boardSource } from './export.js';
import { checkSavedBoard, readLegends, readSavedBoard } from '../src/self-check.js';

const $ = (id) => document.getElementById(id);
const disclaimer =
  '只检查保存文件中可读的焊盘、网络、器件放置与参考布线。未测实物，也未在这里运行 DRC。';
const demos = [
  { name: '练习 1 · 四针供电', marks: 'VCC GND SCL SDA', stage: 'routed' },
  { name: '练习 2 · 布局', marks: 'GND VCC SCL SDA', stage: 'layout' },
  { name: '练习 3 · 布线', marks: 'GND VCC SCL SDA', stage: 'routed' },
];

function report(x, origin) {
  const ok = x.code === 'FILE_MATCH';
  const items = [...x.misses.map((m) => m.key + ' ' + m.reason), ...x.issues];
  return `<div class="coach-summary ${ok ? 'ok' : 'warning'}"><b>${esc(x.headline)}</b>${esc(origin)}　·　焊盘 ${x.matched} / 58　·　走线 ${x.traces} 段</div>
 <div class="coach-grid" aria-label="J1 插座四个焊盘的逐脚比较"><span>插座</span><span>屏幕标记</span><span>工程网络</span><span>核对</span>
 ${x.j1.map((r) => `<div class="coach-row ${r.exact ? '' : 'coach-bad'}"><b>J1.${r.pin}</b><code>${esc(r.label)}</code><code>${esc(r.net)}</code><b>${r.exact ? '一致' : '有差异'}</b></div>`).join('')}</div>
 <div class="coach-next"><strong>下一步</strong><p>${esc(x.next)}</p></div>
 ${items.length ? `<details><summary>展开全部 ${items.length} 处差异</summary>${items.map((s) => `<p>${esc(s)}</p>`).join('')}</details>` : ''}
 <div class="row"><button class="txt" id="save-coach">保存本次记录</button><button class="mini" id="to-verify">去复核工程 →</button></div>`;
}

export function beginner(assets, popup, download, goCheck, initial = 'own') {
  popup(
    '新手自检 · 我做对了吗？',
    `
 <div class="coach">
  <div class="coach-input">
    <div class="tabs" aria-label="检查来源"><button class="sel" aria-pressed="true" id="coach-own">检查我的板</button><button aria-pressed="false" id="coach-demo">先练一次</button></div>
    <div id="coach-pick">
    <label class="coach-step" for="coach-file">1　选已保存的 PCB 文件</label>
    <button id="choose-pcb" class="ghost w100">选择 .epro2 或 .epcb2</button><input type="file" id="coach-file" accept=".epro2,.epcb2" hidden>
    <p class="fine">可直接选生成的练习工程。改过板子请选已保存的 pcb 目录内文件。全程在本机读取。</p>
    </div>
    <div id="coach-exercises" hidden>
     <div class="coach-step">1　选一份练习</div>
     <div class="coach-demos">${demos.map((d, i) => `<button class="chip" data-exercise="${i}">${d.name}</button>`).join('')}</div>
     <p class="fine">练习取自项目内置的 GV 工程。下方标记来自练习题，与你的实物无关。</p>
    </div>
    <label class="field" for="legend-input"><span class="coach-step">2　从屏幕正面抄下四个标记</span>
      <input id="legend-input" type="text" autocomplete="off" spellcheck="false" maxlength="90" placeholder="排针朝上，从左到右，用空格隔开">
    </label>
    <p class="fine">按屏幕或原厂资料抄写，不照抄板上的字。仅适用于已确认 3.3 V 供电与逻辑兼容的四针 SSD1306。VCC、VDD 均需另查额定电压。</p>
    <button id="coach-run" class="btn w100">逐脚检查</button>
    <p class="fine">${disclaimer}</p>
  </div>
  <div id="coach-answer" role="status" aria-live="polite"></div>
 </div>`,
    true,
  );
  const form = $('legend-input'),
    file = $('coach-file'),
    answer = $('coach-answer'),
    run = $('coach-run');
  let mode = 'own',
    sample = 0,
    serial = 0;
  function clear() {
    serial++;
    run.disabled = false;
    answer.innerHTML = `<div class="coach-idle"><div class="coach-sketch" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
    <strong>${mode === 'own' ? '先核对方向，再看网络' : '先想一下，这块板能装这块屏吗？'}</strong>
    <p>${mode === 'own' ? '选取文件并填写屏幕标记。没有板子也可以用内置参考工程练一次。' : '按下「逐脚检查」，对比屏幕标记与参考工程里的真实引脚分配。'}</p></div>`;
  }
  function chooseDemo(i) {
    sample = i;
    form.value = demos[i].marks;
    for (const btn of document.querySelectorAll('[data-exercise]')) {
      const yes = Number(btn.dataset.exercise) === i;
      btn.classList.toggle('sel', yes);
      btn.setAttribute('aria-pressed', String(yes));
    }
    clear();
  }
  function switchMode(key) {
    mode = key;
    for (const value of ['own', 'demo']) {
      const btn = $('coach-' + value);
      btn.classList.toggle('sel', key === value);
      btn.setAttribute('aria-pressed', String(key === value));
    }
    $('coach-pick').hidden = key !== 'own';
    $('coach-exercises').hidden = key === 'own';
    form.value = '';
    file.value = '';
    $('choose-pcb').textContent = '选择 .epro2 或 .epcb2';
    run.textContent = key === 'own' ? '逐脚检查' : '逐脚检查练习板';
    if (key === 'demo') chooseDemo(0);
    else clear();
  }
  $('coach-own').onclick = () => switchMode('own');
  $('coach-demo').onclick = () => switchMode('demo');
  for (const btn of document.querySelectorAll('[data-exercise]'))
    btn.onclick = () => chooseDemo(+btn.dataset.exercise);
  $('choose-pcb').onclick = () => {
    file.value = '';
    $('choose-pcb').textContent = '选择 .epro2 或 .epcb2';
    clear();
    file.click();
  };
  file.onchange = () => {
    $('choose-pcb').textContent = file.files[0]?.name || '选择 .epro2 或 .epcb2';
    clear();
  };
  form.oninput = clear;
  form.onkeydown = (e) => {
    if (e.key === 'Enter' && !e.isComposing) run.click();
  };
  run.onclick = async () => {
    const token = ++serial;
    const live = () => token === serial && run.isConnected && $('dialog').open;
    run.disabled = true;
    answer.innerHTML = '<div class="note">正在读取 PCB 文件…</div>';
    try {
      const text = form.value;
      const marks = readLegends(text);
      const demo = mode === 'demo';
      const f = file.files[0];
      if (!demo && (!f || !/[.](?:epcb2|epro2)$/i.test(f.name) || f.size > 3000000))
        throw Error('请选择 EdgeDesk .epro2 或小于 3 MB 的 .epcb2 文件。');
      const origin = demo
        ? '教学练习 · ' + (demos[sample].stage === 'routed' ? '布线版' : '布局版')
        : f.name;
      const pcb = demo
        ? await boardSource(assets, 'GV', demos[sample].stage)
        : await fileText(f.name, new Uint8Array(await f.arrayBuffer()));
      const ref = await boardSource(
        assets,
        marks.order,
        { 2: 'routed', 4: 'four', 6: 'six' }[readSavedBoard(pcb).copperLayers] || 'unknown',
      );
      if (!live()) return;
      const result = checkSavedBoard(pcb, ref, text);
      answer.innerHTML = report(result, origin);
      const record = {
        mode: demo ? 'PRACTICE' : 'SAVED_PCB',
        sourceName: origin,
        recordedAt: new Date().toISOString(),
        marks: marks.labels,
        ...result,
        scope: disclaimer,
      };
      $('save-coach').onclick = async () => {
        try {
          await download(
            JSON.stringify(record, null, 2) + '\n',
            'EdgeDesk-' + (demo ? '练习' : '文件自检') + '-' + result.source + '.json',
            'application/json',
          );
        } catch (e) {
          if (live()) $('save-coach').textContent = '保存未完成，请重试';
        }
      };
      $('to-verify').onclick = () => {
        $('dialog').close();
        goCheck();
      };
    } catch (e) {
      if (live())
        answer.innerHTML = `<div class="warning"><b>未完成检查</b>${esc(e.message || e)}</div>`;
    } finally {
      if (live()) run.disabled = false;
    }
  };
  if (initial === 'demo') switchMode('demo');
  else clear();
}
