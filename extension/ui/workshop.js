import { release } from '../src/intent.js';
import { describeChange } from '../src/task-history.js';
import { tasks, taskFor } from '../src/tasks.js';
import { makeTask, readTask } from '../agent/work.js';
import { fileText } from '../src/lesson-file.js';
import { escape as esc } from './board.js';
import { projectRoots, importNew } from './learn.js';

const $ = (id) => document.getElementById(id);
const bind = (id, f) => {
  if ($(id)) $(id).onclick = f;
};
const num = (n) => ['二', '四', '六'][n / 2 - 1] + '层';
const copper = { 2: [1, 2], 4: [1, 15, 16, 2], 6: [1, 15, 16, 17, 18, 2] };
const names = { 2: '连数据线', 4: '铺电源铜', 6: '走指定层' };
const options = Object.values(tasks);
const pins = ['J1.4', 'R2.1', 'J1.2', 'U1.36', 'U1.22', 'SW1.1'];
const shifts = [
  [427, -232],
  [322, 255],
  [25, -334],
  [-326, 32],
  [-348, 23],
  [0, 331],
];

// Everything in this detail section is taken from the current read, not the drawing.
export function measurementCard(r) {
  const s = r.stack;
  if (!s?.rightCopy || !s.rules || !Array.isArray(s.planeEvidence)) return '';
  const route = s.layersUsed.map((k) => 'L' + k).join(' + ') || '无导线';
  const routeText = {
    layer: '与指定层不符',
    chain: '三个焊盘形成一条路径',
    thin: '线宽不足',
    retained: '原有连接缺失',
    branch: '多余支线或回路',
    overlap: '交叠或相交',
    open: '路径未完成',
    unsupported: '需要人工核对',
  };
  const body = s.planeEvidence
    .map((p) => {
      const valid = Number.isInteger(p.count) && p.samples === 153;
      const result = valid
        ? '接入 ' + p.contacts.length + '/' + p.count + ' 孔，孔间采样 ' + p.copperHits + '/153'
        : '未取得完整填充证据';
      return `<li><b>L${p.layer} ${esc(p.net)}</b><span>${esc(result)}${p.missing.length ? '，待查 ' + esc(p.missing.join('、')) : ''}</span></li>`;
    })
    .join('');
  const note =
    r.exercise === 4
      ? '本题在五个电源孔围成的矩形范围内取 17 × 9 个样点，至少 60% 须在铜面上。采样只用于识别过窄的铺铜。'
      : r.exercise === 6
        ? '本题要求 KEY_A 单独走 L3。L3 离 L4 电源面更近，回流还要查平面是否连续、去耦及回流过孔。这里未仿真。'
        : 'SDA 要经过 U1.26、J1.4 和 R2.1，保留原来的主控连接。';
  const target = r.exercise === 4 ? '电源层禁止用线代替铜面' : routeText[s.route] || '请人工核对';
  const gap =
    r.exercise === 6 && s.validStack
      ? `<li><b>L3 两侧介质</b><span>到 L2 地 ${s.thicknessMm[3].toFixed(3)} mm，到 L4 电源 ${s.thicknessMm[5].toFixed(3)} mm</span></li>`
      : '';
  return `<details class="work-proof"><summary>查看工程依据 · ${s.rules.matched ? '规则一致' : '规则待查'}</summary><ul>
 <li><b>${esc(r.target)} · ${esc(route)}</b><span>${esc(target)}${s.widthMil !== null ? '，最小线宽 ' + Number(s.widthMil.toFixed(3)) + ' mil' : ''}</span></li>
 ${body}${gap}
 <li><b>本题基准</b><span>${s.validStack ? '物理层序及厚度一致' : '请复核物理层叠'}，${s.rules.matched ? '设计规则和网络规则匹配' : '规则不一致，暂缓判断'}</span></li>
 </ul><small>${note} 教学核对不含阻抗、工厂签核或上电结果。</small></details>`;
}

// Projection is from the checked geometry of the task itself. Copper plane diagrams
// show net membership, not a fabrication mask or the live contents of an open document.
export function taskDrawing(assets, t, index, answer) {
  const layer = copper[t.layers][index],
    selected = layer === t.target;
  const plane = t.titles[index].includes('地')
    ? 'GND'
    : t.titles[index] === '电源平面'
      ? '3V3'
      : '';
  const showPlane = plane && (!selected || answer);
  const pads = assets.projection.GV.pads;
  const paths = assets.atlas[t.base].filter(([id]) => id === layer);
  const markerIds = selected ? t.ends : [];
  const traces = paths
    .map(([, x, y, u, v, w, net]) => {
      const target = net === t.net;
      const hide =
        selected &&
        target &&
        (t.layers === 2 ? y >= 1810 && v >= 1810 : t.layers === 6 && Math.min(x, u) < 1472);
      if (hide && !answer) return '';
      return `<line x1="${x}" y1="${-y}" x2="${u}" y2="${-v}" stroke="${hide ? '#ffd58a' : target ? '#65f8d5' : '#319991'}" stroke-width="${Math.max(10, w * 1.23)}" stroke-linecap="round"/>`;
    })
    .join('');
  const holes = pads
    .map(([name, x, y, net, shape, w, h]) => {
      const on = markerIds.includes(name),
        match = showPlane ? net === plane : paths.some((v) => v[6] === net);
      const r = w * 0.59,
        color = on ? '#ffd88e' : match ? '#75e5c6' : '#75a9a3';
      const pad =
        shape === 'RECT'
          ? `<rect x="-${r}" y="-${r}" width="${r * 2}" height="${r * 2}" rx="5"/>`
          : `<circle r="${r}"/>`;
      return `<g transform="translate(${x},${-y})" fill="${color}"><title>${esc(name)} · ${esc(net || '独立焊盘')}</title>${showPlane && !match ? '<circle r="57" fill="#063938"/>' : ''}${pad}<circle r="${h / 2}" fill="#062e30"/>${on ? '<circle r="60" stroke="#ffe09e" stroke-width="7" fill="none"/>' : ''}</g>`;
    })
    .join('');
  const labels = markerIds
    .map((id) => {
      const p = pads.find((v) => v[0] === id),
        i = pins.indexOf(id);
      if (i < 0 || !p) return '';
      const [dx, dy] = shifts[i],
        x = p[1],
        y = -p[2];
      const tx = x + dx,
        ty = y - dy;
      return `<path d="M${x} ${y} L${tx} ${ty}" fill="none" stroke="#ffe09e" stroke-width="6" stroke-dasharray="17 12"/><rect x="${tx - 169}" y="${ty - 65}" width="338" height="130" rx="26" fill="#ffda92"/><text x="${tx}" y="${ty + 27}" font-size="87" font-weight="700" fill="#153537" text-anchor="middle">${id}</text>`;
    })
    .join('');
  const goal =
    selected && !answer && t.points
      ? `<path d="M${t.points[0][0]} ${-t.points[0][1]}L${t.points[1][0]} ${-t.points[1][1]}" stroke="#ffd284" stroke-width="12" stroke-dasharray="32 28"/>`
      : '';
  return `<svg viewBox="-155 -2390 3310 2510" role="img" aria-label="${t.layers} 层练习 L${index + 1} 焊盘与走线示意" font-family="Consolas,monospace">
  <rect width="3000" height="2200" y="-2200" rx="50" fill="#0c4243" stroke="#479a91" stroke-width="10"/>
  <rect x="46" y="-2154" width="2908" height="2108" rx="32" fill="${showPlane ? '#197a6b' : '#0a4143'}" stroke="${selected && plane && !answer ? '#ffcb74' : '#30706d'}" stroke-width="7" stroke-dasharray="25 25"/>
  <g fill="none" stroke="#568780" stroke-width="7" stroke-linejoin="round">
   <rect x="140" y="-2220" width="880" height="2090" rx="24"/>
   <rect x="1805" y="-1890" width="470" height="160" rx="14"/>
   <rect x="1230" y="-2078" width="460" height="136" rx="20"/><rect x="2210" y="-2078" width="460" height="136" rx="20"/>
   <rect x="1390" y="-620" width="420" height="380" rx="25"/><circle cx="1600" cy="-430" r="85"/>
   <rect x="2330" y="-620" width="420" height="380" rx="25"/><circle cx="2540" cy="-430" r="85"/>
  </g>
  <g fill="#87bcb1" font-size="78" text-anchor="middle"><text x="580" y="-1270">PICO H</text><text x="580" y="-1130">U1</text><text x="2540" y="-709">SW2</text><text x="1845" y="-1035" font-size="108" opacity=".7">${t.tag}</text><text x="1845" y="-912">L${index + 1} / ${t.layers}</text></g>
  ${traces}${goal}${holes}${labels}</svg>`;
}

export function mountWorkshop(root, { assets, native, rpc, popup, download, initial = 2 }) {
  let t = taskFor(initial),
    index = copper[initial].indexOf(t.target),
    answer = false,
    run = 0;
  const valid = (id) => id === run && !root.hidden && root.isConnected;
  const output = (msg, klass = '') => {
    const el = $('work-status');
    el.className = 'work-status ' + klass;
    el.innerHTML = msg;
  };
  const fail = (e) =>
    output(
      '<b>未完成复查</b><p>' + esc((e.message || '未读取到本题数据。').slice(0, 180)) + '</p>',
      'hold'
    );
  function diagram() {
    $('pcb-plot').innerHTML = taskDrawing(assets, t, index, answer);
    $('plot-title').textContent = 'L' + (index + 1) + '　' + t.titles[index];
    $('plot-help').textContent =
      index !== copper[t.layers].indexOf(t.target)
        ? '正在观察其他层，点高亮题目层返回。'
        : answer
          ? t.guide
          : t.hint;
    $('layer-list').innerHTML = t.titles
      .map(
        (name, i) =>
          `<button data-layer="${i}" aria-pressed="${i === index}" class="${copper[t.layers][i] === t.target ? 'target' : ''}" title="${name}">L${i + 1}</button>`
      )
      .join('');
    for (const el of root.querySelectorAll('[data-layer]'))
      el.onclick = () => {
        index = Number(el.dataset.layer);
        diagram();
        $('layer-list').children[index].focus();
      };
    $('work-see').textContent = answer ? '隐藏提示' : '看走法';
    $('work-see').setAttribute('aria-pressed', String(answer));
  }
  async function create() {
    const id = ++run;
    const b = $('work-make');
    b.disabled = true;
    try {
      const { file } = await makeTask(assets, t.layers);
      if (!valid(id)) return;
      popup(
        '领取 ' + num(t.layers) + '练习 · ' + t.tag,
        `<div class="learn-dialog">
    <div class="file-card"><b>${esc(file.filename)}</b><span>练习副本　/　刻意留有未完成的连接</span></div>
    <ol><li>保存本题。专业版中选<b>文件 → 导入 → 嘉立创 EDA（专业版）</b>，导入为新工程。</li>
    <li>切换到 PCB 页，确认板上左下角丝印 ${t.tag}。先在「EdgeDesk → PCB 实训」选择同一题，读取一次。</li>
    <li>${t.task}保存后回来再读，在同一工程里查看变化。</li></ol>
    <div class="doclinks"><button class="btn" id="work-save">保存 .epro2</button>${native ? '<button id="work-direct" class="ghost">直接新建本地副本…</button>' : ''}</div>
    <div id="work-dir" role="status"></div><p class="minor">实训只支持正片信号层与通孔练习。${t.layers === 4 ? '用实心覆铜，孔间采样覆盖至少 60%。' : '用直线段，吸附到焊盘中心。练习最小线宽 10 mil，示例 14 mil。'}这些是本题的检查条件，不能据此送厂或通电。</p></div>`
      );
      const note = $('work-dir');
      bind('work-save', async () => {
        try {
          await download(file.bytes, file.filename, 'application/zip');
        } catch (e) {
          note.textContent = e.message;
        }
      });
      bind('work-direct', async () => {
        const btn = $('work-direct');
        btn.disabled = true;
        try {
          const roots = await projectRoots(eda);
          if (!roots.length) throw Error('当前环境无本地工程目录，请用保存文件方式。');
          if (!note.isConnected || !valid(id)) return;
          note.innerHTML = `<label>新工程位置 <select id="work-root">${roots.map((p, i) => `<option value="${i}">${esc(p)}</option>`).join('')}</select></label><button class="btn" id="work-confirm">确认新建</button>`;
          bind('work-confirm', async () => {
            const c = $('work-confirm');
            c.disabled = true;
            try {
              const path = roots[Number($('work-root').value)];
              if (!valid(id)) throw Error('练习已切换，已取消新建。');
              await importNew(eda, file, path);
              note.textContent =
                '已创建新工程。请从本地工程列表打开 ' + file.title + '，切换到 PCB 页。';
            } catch (e) {
              note.textContent = e.message || '无法导入，请改用文件导入。';
            }
          });
        } catch (e) {
          note.textContent = e.message || '当前环境不支持直接新建。';
        }
      });
    } catch (e) {
      if (valid(id)) fail(e);
    } finally {
      b.disabled = false;
    }
  }
  async function check(file) {
    const id = ++run,
      btn = $('work-check');
    btn.disabled = true;
    output('<b>正在复查</b><p>读取本题的焊盘、叠层和目标网络…</p>');
    try {
      if (file) {
        if (file.size > 3000000) throw Error('请使用本题的单个 PCB 文件。');
        const raw = await fileText(file.name, new Uint8Array(await file.arrayBuffer()));
        if (!valid(id)) return;
        const r = await readTask(assets, raw, t.layers);
        if (!valid(id)) return;
        output(
          `<b>文件自查 · ${esc(r.headline)}</b><p>${esc(r.next)}</p><small>${esc(file.name)}　·　未读取飞线与 DRC</small>`,
          r.code === 'RECHECK_IN_EDA' ? '' : 'hold'
        );
      } else {
        if (!native) throw Error('请在嘉立创 EDA 专业版中读取当前 PCB。');
        const r = await rpc('edgedesk.exercise.v1', { layers: String(t.layers) });
        if (!valid(id)) return;
        if (!r?.liveCheck || r.exercise !== t.layers || r.version !== release)
          throw Error('未能从本版插件读回当前 PCB，请核对插件版本和文档。');
        const delta = describeChange(r.previous, r);
        output(
          `<div class="work-verdict"><b>${esc(r.headline)}</b>${r.stack.rightCopy ? `<button id="work-focus">定位 ${esc(r.focus)} ↗</button>` : ''}</div>
      <div class="work-numbers">飞线 ${r.ratlines}　DRC ${r.pcbDrcGroups} 组　焊盘 ${r.padsMatched}/58　${r.stack.copperLayers} 铜层</div>
      <p>${esc(r.next)}</p><small id="work-delta">${esc(delta)}</small>${r.stack.rightCopy ? '<button class="save-outcome" id="work-record">存读数</button>' : ''}${measurementCard(r)}`,
          r.exercisePassed ? 'passed' : 'hold'
        );
        bind('work-record', async () => {
          const button = $('work-record');
          button.disabled = true;
          try {
            await download(
              JSON.stringify(r, null, 2) + '\n',
              t.tag + '-' + r.snapshot.slice(0, 10) + '.json',
              'application/json'
            );
          } catch {
            if (valid(id)) $('work-delta').textContent = '未能保存。请在本机选择新的文件位置。';
          } finally {
            button.disabled = false;
          }
        });
        bind('work-focus', async () => {
          const b = $('work-focus');
          b.disabled = true;
          try {
            const out = await rpc('edgedesk.focus.v1', {
              layers: String(t.layers),
              snapshot: r.snapshot,
            });
            if (valid(id))
              $('work-delta').textContent = out?.selected
                ? '已在画布选中 ' + out.ref
                : '未定位，请再次读取。';
          } catch {
            if (valid(id)) output('板子有变化或焦点已移开，请重新读取。', 'hold');
          } finally {
            b.disabled = false;
          }
        });
      }
    } catch (e) {
      if (valid(id)) fail(e);
    } finally {
      btn.disabled = false;
    }
  }
  function show() {
    run++;
    index = copper[t.layers].indexOf(t.target);
    answer = false;
    root.innerHTML = `<div class="work-switch" aria-label="选择 PCB 实训题">
  ${options.map((s, i) => `<button type="button" data-task="${s.layers}" aria-pressed="${t === s}"><i>0${i + 1}</i><b>${num(s.layers)}</b><span>${names[s.layers]}</span></button>`).join('')}
  <button type="button" id="work-why">怎么选层数？</button></div>
  <div class="work-body">
  <section class="work-figure" aria-label="练习底板示意图">
    <div class="work-title"><b id="plot-title"></b><span>${t.tag} · 教学投影</span></div>
    <div id="pcb-plot"></div>
    <div id="plot-help"></div>
    <div class="work-tools"><div id="layer-list" role="group" aria-label="观察铜层"></div><button id="work-see">看走法</button></div>
  </section>
  <section class="work-info">
  <div class="work-meta"><span>${t.skill}</span><code>${t.net}</code></div>
  <h1>${t.name}</h1><p class="work-task">${t.task}</p>
  <ol class="work-steps">${t.steps.map((x, i) => `<li><b>${i + 1}</b>${x}</li>`).join('')}</ol>
  <div class="work-cta"><button class="btn" id="work-make">领取${num(t.layers)}练习</button><button id="work-check">${native ? '读取当前 PCB' : '选择作业文件'}</button></div>
  <input hidden id="work-file" type="file" accept=".epcb2,.epro2"/>
  <div id="work-status" class="work-status" role="status" aria-live="polite"><b>${native ? '先读一次，再动手' : '本地文件自查'}</b><p>${native ? '在本题 PCB 页读取，修改后再查。这里只核对教学板，未做实物验证。' : '可选已保存的 .epcb2 或练习 .epro2。飞线和 DRC 请在专业版插件里读。'}</p></div>
  <div class="work-links"><button id="work-agent">让 AI 助教跟我练 ↗</button>${native ? '<button id="work-local">选文件自查</button>' : ''}<button id="work-demo">应用案例 · 海鸥 ↗</button></div>
  </section></div>`;
    diagram();
    for (const b of root.querySelectorAll('[data-task]'))
      b.onclick = () => {
        t = taskFor(Number(b.dataset.task));
        show();
        root.querySelector('[data-task="' + t.layers + '"]').focus();
      };
    bind('work-why', () =>
      popup(
        '这次该用几层？',
        `<div class="learn-dialog"><p>同一块小屏底板，三个不同的学习目标。</p>${options.map((s) => `<h3>${num(s.layers)}　${s.skill}</h3><p>${s.why}</p>`).join('')}<h3>练习如何判定</h3><p>只检查本包的正片教学副本。保留原有器件和规则。用直线段连到焊盘中心，示例 14 mil，练习下限 10 mil。四层用实心覆铜覆盖五孔并重建，孔间抽样至少覆盖 60%。</p><p class="minor">这些数值是本题的约定。换板型时要重新评估空间、回流、工艺和成本，层数越多不代表性能更好。</p></div>`
      )
    );
    bind('work-see', () => {
      answer = !answer;
      index = copper[t.layers].indexOf(t.target);
      diagram();
    });
    bind('work-make', create);
    bind('work-check', () => (native ? check() : $('work-file').click()));
    bind('work-local', () => $('work-file').click());
    $('work-file').onchange = (e) => {
      const f = e.target.files[0];
      e.target.value = '';
      if (f) check(f);
    };
    bind('work-demo', () => $('dashboard').click());
    bind('work-agent', () => {
      popup(
        '让 AI 助教跟我练',
        `<div class="learn-dialog"><p>在支持 Skill 的 AI 助手里载入新手包中的 edgedesk 文件夹。把这段话发给它。</p>
  <textarea readonly id="work-prompt" aria-label="给 AI 助教的指令">请用 EdgeDesk Skill 陪我做${num(t.layers)}板的「${t.name}」。先核实我打开的是 ${t.tag} 教学副本。如果我已领题，请用 exercise 读取当前 PCB，不要再生成样板。根据实际读数，一次只提示一个动作。等我亲手改好，比较同一工程修改前后的飞线、DRC 和${t.layers === 4 ? '实际填充' : '走线层'}，说明我是否符合这道题。缺证据时请明确告诉我。</textarea>
  <div class="work-modes" aria-label="选择教学方式"><button type="button" aria-pressed="true" data-teach="NEXT">带我做一步</button><button type="button" aria-pressed="false" data-teach="HINT">只给提示</button><button type="button" aria-pressed="false" data-teach="WHY">解释原因</button></div>
  <button type="button" class="btn" id="work-copy">复制给 AI 助教</button><span role="status" id="work-copied"></span>
  <p>插件不内置大模型，也不读取账号。未连接模型时仍可领取练习、按步骤操作并只读复查。无法调用 EDA 时，请让助手明确标为文件自查。</p></div>`
      );
      const box = $('work-prompt'),
        initial = box.value;
      const styles = {
        NEXT: '',
        HINT: '\n我希望自己找答案。只给一个观察提示，不要说出完整走法或目标层。',
        WHY: '\n我想理解原因。先用这一轮的实测值解释为何这样判断，再留一个可以自己验证的问题。',
      };
      const buttons = [...document.querySelectorAll('[data-teach]')];
      for (const button of buttons)
        button.onclick = () => {
          for (const other of buttons) other.setAttribute('aria-pressed', String(other === button));
          box.value = (styles[button.dataset.teach].trim() + '\n' + initial).trim();
          box.scrollTop = 0;
          $('work-copied').textContent = '';
        };
      bind('work-copy', async () => {
        const box = $('work-prompt'),
          status = $('work-copied');
        box.focus();
        box.select();
        try {
          await navigator.clipboard.writeText(box.value);
          status.textContent = '已复制，可粘贴给你的 AI 助手。';
        } catch {
          status.textContent = '文字已选中，请按 Ctrl+C 复制。';
        }
      });
    });
  }
  show();
  return () => {
    run++;
    root.replaceChildren();
  };
}
