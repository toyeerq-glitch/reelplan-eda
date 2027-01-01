// Standalone report, no JavaScript or remote resources.
const escape = (s) =>
  String(s ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
const title = {
  WORK: 'PCB 分层实训',
  ASK: '先确认需求',
  SPECS: '需要专用资料',
  DESK: '海鸥信息屏',
  CHECK: '核对工程',
  LAYOUT: '双层布局练习',
  LAB4: '四层地与电源练习',
  LAB6: '六层读板练习',
  COLOR: '八针彩屏转接板',
  COMPARE: '改版前后对照',
};
export function report(r) {
  const { decision: d, check: c, live, lesson: l } = r;
  const pass = ['FILE_MATCH', 'PRACTICE_READY', 'DESK_READY'].includes(r.status);
  const items = (arr) => '<ul>' + arr.map((s) => '<li>' + escape(s) + '</li>').join('') + '</ul>';
  const row = (a, b) => `<div><small>${escape(a)}</small><b>${escape(b)}</b></div>`;
  const chain = r.events
    .map((e) => `<li><strong>${escape(e.step)}</strong>　${escape(e.note)}</li>`)
    .join('');
  const pins = c?.j1 || c?.j2;
  const strip = pins
    ? `<h2>${c.j1 ? 'J1 · 四针' : 'J2 · 转接板八针'}</h2>
 <table><thead><tr><th>脚号</th><th>目标网络</th><th>工程文件</th><th>核对</th></tr></thead><tbody>
 ${pins.map((i) => `<tr class="${i.exact ? '' : 'hold'}"><td>${i.pin}</td><td>${escape(i.want)}</td><td>${escape(i.net || '缺记录')}</td><td>${i.exact ? '一致' : '需复查'}</td></tr>`).join('')}</tbody></table>`
    : '';
  return `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';base-uri 'none';form-action 'none'">
 <title>EdgeDesk · ${escape(title[d.tool])}</title>
 <style>*{box-sizing:border-box}body{font:15px/1.75 "Segoe UI","Microsoft YaHei",sans-serif;background:#f4f6f3;color:#142d30;margin:0}main{max-width:824px;margin:5vh auto;padding:0 5%;overflow-wrap:anywhere}header,footer{color:#476263;display:flex;justify-content:space-between;gap:1em}header{font-weight:650;letter-spacing:1px}h1{font-size:clamp(1.6rem,6vw,2.5rem);line-height:1.25;letter-spacing:-1px;margin:28px 0 16px}h2{margin:1.7em 0 .4em;font-size:18px}small{display:block;color:#536668}b{font-size:21px}section{background:white;border:1px solid #d9e3df;border-radius:18px;padding:20px 24px;margin:18px 0}aside{display:flex;flex-wrap:wrap;gap:14px 36px;margin:1em 0}.hold{color:#9e371c;background:#fff1df}.status{display:inline-block;border-radius:7px;padding:4px 9px;font:bold 14px/1.6 Consolas,monospace}.ok{color:#006452;background:#dff6eb}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}td,th{padding:.45em;text-align:left;border-bottom:1px solid #dbe5e1}th{font-weight:500;color:#476263}ul,ol{padding-left:1.35em}li{margin:.4em 0}footer{font-size:12px;margin:24px 0}a,strong{color:#006a59}code{font:14px/1.6 Consolas,monospace}@media print{main{margin:0;padding:0}section,table{break-inside:avoid}}</style><main>
 <header><span>◆　EDGEDESK　/　${escape(r.version)}</span><span>${escape(title[d.tool])}</span></header>
 <h1>${escape(r.headline)}</h1><span class="status ${pass ? 'ok' : 'hold'}">${escape(r.status)}</span>
 <section><strong>下一步</strong><p>${escape(r.next)}</p>
 ${r.approval ? `<p>仅可生成另一份教学副本。保留原件，先确认标记抄录无误，再由本人确认改版。此次对照码为 <code>${escape(r.approval)}</code>。</p>` : ''}
 ${l ? `<p><a href="./${escape(l.filename)}">打开或保存练习文件</a>　<small>${escape(l.filename)}　·　${l.order === 'SPI' ? 'ED-02 教学板' : 'ED-01A 教学板 ' + escape(l.order)}</small></p>` : ''}
 ${r.status === 'DESK_READY' ? '<a href="Gull.html">打开本地信息屏</a>' : ''}
 ${d.reasons.length ? items(d.reasons) : ''}${['ASK', 'SPECS', 'ASK_MARKINGS'].includes(r.status) ? items(d.questions) : ''}
 </section>
 ${
   c && typeof c.matched === 'number'
     ? `<aside>${row('焊盘一致', c.matched + ' / 58')}${row('铜层', c.copperLayers)}${row('走线段', c.traces)}${row('本次专业版', live?.ok ? '已重开' : live ? '未通过' : '未运行')}</aside>
 ${strip}
 ${c.j2 ? '<h2>屏幕端需要逐线核对</h2><p>J2 的 8 个焊盘对应转接板。屏幕端为 13 针线束，请按厂商信号名转接，逐一确认 3.3 V 逻辑、峰值电流、背光控制和方向。文件检查未验证实物。</p>' : ''}
 ${c.misses.length ? items(c.misses.map((m) => m.key + '　' + m.reason)) : ''}${c.issues.length ? items(c.issues) : ''}
 ${r.diff ? `<h2>本次改变</h2><p>匹配焊盘从 ${r.before.matched} 到 ${c.matched}。元件位置和焊盘几何保持不变，铜层走线随参考板切换。</p>${items(r.diff.changedNets.map((n) => n.slot + '　' + n.from + ' → ' + n.to))}` : ''}`
     : ''
 }
 ${live?.ok ? `<h2>本次专业版读回</h2><section>${escape(live.version)}　·　${escape(live.mode)}<aside>${row('飞线', live.ratlines)}${row('原理图 DRC', live.schDrc)}${row('PCB DRC 组', live.pcbDrcGroups)}</aside><a href="evidence/report.json">本次报告</a></section>` : ''}
 <h2>执行记录</h2><ol>${chain}</ol>
 <p>文件比对不包含实物方向、屏幕电气性能或量产工艺。教学文件未获打样放行。</p>
 <footer><span>${escape(r.id)}　·　仅供教学和复核</span><a href="result.json">JSON 记录</a></footer>
 </main></html>`;
}
