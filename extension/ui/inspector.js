(() => {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const report = $('report'),
    marks = $('marks'),
    read = $('read'),
    status = $('status');
  const esc = (value) =>
    String(value ?? '缺失').replace(
      /[&<>"']/g,
      (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]
    );
  let turn = 0;
  function call(name, data) {
    if (typeof eda === 'undefined' || !eda.sys_MessageBus?.rpcCall)
      throw Error('请通过嘉立创 EDA 专业版的 EdgeDesk 菜单打开新手自检。');
    return eda.sys_MessageBus.rpcCall('edgedesk.' + name + '.v1', data, 90000);
  }
  function busy(lock) {
    marks.disabled = lock;
    read.disabled = lock;
  }
  function reset() {
    turn++;
    status.textContent = '';
    read.textContent = '检查当前 PCB';
    report.innerHTML = `<section class="sheet idle"><h1>这块板做对了吗？</h1><ol>
    <li>保持要检查的 PCB 处于活动页。请先确认屏幕适配 3.3 V 供电和逻辑电平。</li>
    <li>读取 7 个器件和 58 个焊盘，单独比对 J1 的电源、地、时钟与数据。</li>
    <li>查看飞线和 DRC。出现差异时按位号定位，修正后重新检查。</li>
    </ol></section>`;
  }
  function failed(reason) {
    report.innerHTML = `<section class="sheet amber"><h1>本次检查未完成</h1><p class="advice">${esc(reason)}</p></section>`;
    status.textContent = '';
  }
  function show(r, k) {
    if (!r || r.outcome === 'ERROR') throw Error(r?.issue || '未收到有效的专业版响应。');
    if (!r.liveCheck) {
      failed(r.next || '请核实屏幕引脚后再检查。');
      return;
    }
    const ok = r.outcome === 'PCB_CHECKED' && r.reason === 'PCB_MATCH';
    const issues = r.issues || [];
    const refs = [...new Set([...(r.J1 ? ['J1'] : []), ...issues.map((x) => x.ref)])].filter(
      (ref) => /^(?:J1|U1|R1|R2|C1|SW1|SW2)$/.test(ref)
    );
    const first = refs.find((ref) => issues.some((i) => i.ref === ref)) || refs[0];
    const tb =
      r.links?.length === 4
        ? `<table><thead><tr><th>插座</th><th>屏幕标记</th><th>工程网络</th><th>核对</th></tr></thead><tbody>${r.links.map((v) => `<tr class="${v.exact ? '' : 'mismatch'}"><td>J1.${esc(v.pin)}</td><td>${esc(v.mark)}</td><td>${esc(v.actual || '未连接')}</td><td>${v.exact ? '一致' : '有差异'}</td></tr>`).join('')}</tbody></table>`
        : '';
    report.innerHTML = `<section class="sheet ${ok ? 'good' : 'amber'}">
   <div class="tagline">${esc(r.board)}　·　屏幕 ${esc(r.order)}　·　${new Date().toLocaleTimeString('zh-CN', { hour12: false })} 读取</div>
   <h1>${esc(r.headline)}</h1>
   <div class="meter"><div><span>焊盘匹配</span><b>${esc(r.padsMatched)} / 58</b></div><div><span>飞线</span><b>${esc(r.ratlines)}</b></div><div><span>PCB DRC 组</span><b>${esc(r.pcbDrcGroups)}</b></div></div>
   ${r.stack ? `<div class="tagline">铜层 ${esc(r.stack.copperLayers)}　·　物理铜层 ${esc(r.stack.physicalLayers)}　·　${r.stack.lab ? '多层练习，未核验阻抗' : '双层参考'}</div>` : ''}
   ${tb}<p class="advice">${esc(r.next)}</p>
   ${issues.length ? `<details><summary>查看 ${issues.length} 项差异</summary>${issues.map((i) => `<p>${esc(i.ref)}　${esc(i.reason)}</p>`).join('')}${refs.length > 1 ? refs.map((n) => `<button data-focus="${n}">定位 ${n}</button>`).join('') : ''}</details>` : ''}
   <div class="tools">${first ? `<button id="pick" data-focus="${first}">定位 ${first}</button>` : ''}<button id="save">保存记录</button></div></section>`;
    const original = {
      ...r,
      checkedAt: new Date().toISOString(),
      source: 'active-pcb',
      scope: '只读 PCB 检查，未做实物验证。',
    };
    read.textContent = '重新检查';
    $('save').onclick = async () => {
      if (turn !== k) return;
      try {
        const blob = new Blob([JSON.stringify(original, null, 2) + '\n'], {
          type: 'application/json',
        });
        const saved = await eda.sys_FileSystem.saveFile(
          blob,
          'EdgeDesk-PCB-' + r.order + '-' + r.snapshot.slice(0, 10) + '.json'
        );
        if (turn === k)
          status.textContent =
            saved === false ? '未保存记录。' : '已请求专业版保存记录，请核对目标文件。';
      } catch (e) {
        if (turn === k) status.textContent = '无法保存记录，请检查文件权限。';
      }
    };
    report.querySelectorAll('[data-focus]').forEach((btn) => {
      btn.onclick = async () => {
        if (turn !== k) return;
        const ref = btn.dataset.focus;
        busy(true);
        report.querySelectorAll('button').forEach((x) => (x.disabled = true));
        status.textContent = '正在确认当前工程没有切换…';
        try {
          const val = await call('pick', { order: r.order, snapshot: r.snapshot, ref });
          if (turn !== k) return;
          if (!val?.selected || val.ref !== ref) throw Error('未能在当前 PCB 选中目标器件。');
          status.textContent = '已在 PCB 画布选中 ' + ref + '。请核对元件面和针脚方向。';
        } catch (e) {
          if (turn === k) failed((e?.message || String(e)) + ' 请回到目标 PCB 并重新检查。');
        } finally {
          busy(false);
          report.querySelectorAll('button').forEach((x) => (x.disabled = false));
        }
      };
    });
  }
  marks.oninput = reset;
  $('form').onsubmit = async (e) => {
    e.preventDefault();
    if (read.disabled) return;
    const markings = marks.value.trim(),
      k = ++turn;
    status.textContent = '';
    if (!markings) {
      failed('请先抄下屏幕正面的四个标记。');
      return;
    }
    busy(true);
    report.innerHTML =
      '<section class="sheet wait">正在读取活动 PCB、检查 DRC 与飞线，请勿切换工程…</section>';
    try {
      const value = await call('screen', { markings });
      if (turn === k) show(value, k);
    } catch (e) {
      if (turn === k) failed(e?.message || String(e));
    } finally {
      busy(false);
    }
  };
  reset();
})();
