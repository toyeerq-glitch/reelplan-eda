import { exampleGaps } from './display.js';
import { pins } from '../src/intent.js';
import { escape } from './board.js';

export function padSheet(readback) {
  const table = [
    ['位号', '物理脚号', '网络', '中心 X (mm)', '中心 Y (mm)', '孔径 (mm)', '焊盘', '用途或接入提示'],
  ];
  const reason = {
    GND: '地',
    '3V3': '由 U1.36 输出，禁止接 5 V',
    SCL: 'GP21 · 时钟',
    SDA: 'GP20 · 数据',
    KEY_A: 'GP17 · 敲击',
    KEY_B: 'GP16 · 模式',
    '': '载板不连接，不等于器件内部悬空',
  };
  const mm = (n) => Number((n * 0.0254).toFixed(5));
  for (const ref of ['U1', 'J1', 'R1', 'R2', 'C1', 'SW1', 'SW2']) {
    for (const [n, x, y, net, shape, hole] of readback.padInfo[ref]
      .slice()
      .sort((a, b) => Number(a[0]) - Number(b[0]))) {
      if (
        readback.pcbNet[ref]?.pins[n] !== net ||
        readback.schNet[ref]?.pins[n] !== net ||
        !Object.hasOwn(reason, net)
      )
        throw Error('焊盘和网表不一致 ' + ref + '.' + n);
      table.push([
        ref,
        n,
        net || 'NC',
        mm(x),
        mm(y),
        mm(hole[1]),
        shape[0] === 'RECT' ? '方' : '圆',
        reason[net],
      ]);
    }
  }
  if (table.length !== 59) throw Error('逐脚表数量异常');
  return '\uFEFF' + table.map((r) => r.join('\t')).join('\r\n') + '\r\n';
}

export function inspections(spec) {
  const { profile, order } = spec;
  const a = spec.rhythm ? exampleGaps(spec.rhythm[0]).join(' / ') + ' ms' : '长短短';
  const b = spec.rhythm ? exampleGaps(spec.rhythm[1]).join(' / ') + ' ms' : '短短长';
  const g = order === 'GV' ? 'J1.1' : 'J1.2',
    v = order === 'GV' ? 'J1.2' : 'J1.1';
  return [
    [
      '资料',
      '确认显示模块',
      '原厂图纸、卡尺',
      '断开供电，正视屏幕，排针向上',
      '脚序 ' +
        pins[order].join(' / ') +
        '，排针间距 2.54 mm，SSD1306，I²C 供电和逻辑都兼容 3.3 V。以该批实物手册为准。',
      '标记不全、电压存疑或脚序不同就停。记录型号、批次和证据页。',
    ],
    [
      '资料',
      '核对电流预算',
      '器件手册、工程记录',
      '统计 Pico H、亮屏峰值、上拉及启动余量',
      '对照供电能力、导线与限流设备规格写下允许范围和依据。这里没有默认实测值。',
      '尚未核算就不要上电。请有经验的同伴复核预算和保护设置。',
    ],
    [
      '断电',
      '机械与焊接',
      '纸样、卡尺、放大镜',
      '模块均未插，排母已焊',
      '实物与孔位匹配。U1 排距 17.78 mm。USB 向上，J1 方焊盘在左。无错焊、连锡或器件挤压。',
      '检查排母方向、C1 净空和开孔。纸样需先核准 50 mm 标尺。',
    ],
    [
      '断电',
      '电源绝缘',
      '万用表电阻档',
      '不插模块，电容已放电',
      v + ' 对 ' + g + ' 不应持续低阻短接。U1.39、40 不接载板电源网。',
      '异常停下。重点检查 J1、U1 插座和 C1，排查锡桥。',
    ],
    [
      '断电',
      '逐脚导通',
      '万用表通断档',
      '仍不插模块，按元件面位号测量',
      v + ' ↔ U1.36，' + g + ' ↔ U1.38，J1.3 ↔ U1.27，J1.4 ↔ U1.26。与逐脚表一致。',
      '电源和地对调或时钟数据不符就停，核对 J1 视角和板型。',
    ],
    [
      '断电',
      '按键与上拉',
      '万用表、原理图',
      '检查 SW1、SW2、R1 和 R2',
      '按下 A 时 U1.22 接地，按下 B 时 U1.21 接地，释放时断开。上拉接 3V3，核对模块是否自带上拉。',
      '检查按键相通脚方向。按实物核算等效阻值、电流与上升时间，不能只凭阻值判断。',
    ],
    [
      '上电',
      '空载与极性',
      '带保护的 USB 电源及电流表、万用表直流电压档',
      '只插初代 Pico H，不插屏。仅用板载 Micro-USB，按已核定预算限流',
      '黑笔接 ' + g + '，红笔接 ' + v + '，标称 +3.3 V。实测值应同时符合主控与屏幕手册范围。',
      '反向、超出范围、触发限流、异常发热或气味时立即断电，检查电源路径。',
    ],
    [
      '上电',
      '模块与总线',
      '万用表、USB 数据线、串口监视器',
      '先断电再插屏。已核对供电和方向，按先读我写入固件',
      '电流未超预算。初始化只发现一个 0x3C 或 0x3D。地址不能证明控制器型号。',
      '异常立刻断电。两闪优先查方向和上拉，三闪查同一设计的 skin.bin 和 rhythm.bin，四闪查运行错误。',
    ],
    [
      '功能',
      '点亮与方向',
      '肉眼、图案记录',
      '屏幕上电正常，确认首页',
      '首页显示「' + profile.name + '」，板号 ' + profile.tag + ' 与图案方向一致。',
      '乱码或偏移先断电，查型号、分辨率、显示方向和程序版本。',
    ],
    [
      '功能',
      '离线节奏',
      '秒表或按键记录',
      '按本包预设，未在板上重新学习',
      'A 键敲四下，' +
        a +
        ' 显示「' +
        profile.a +
        '」，' +
        b +
        ' 显示「' +
        profile.b +
        '」。另试一组远离两类的节奏应提示重试。',
      '重试 0.13 至 1.65 秒间隔。查键抖动、焊接和是否已写入自定义节奏。',
    ],
    [
      '功能',
      '训练与恢复',
      '测试记录',
      '按住 B 约 1.5 秒，每种节奏各录两遍',
      '相近类别要被拒绝。新节奏生效。如屏幕显示已保存，再验证断电重启后是否还记得。',
      '只在内存生效时先查 NVM 和已有数据，不清除其他程序内容。',
    ],
    [
      '功能',
      '持续运行',
      'USB 电流表、温度记录',
      '按实际使用场景记录环境温度、负载与时长',
      '电流、温度在各器件及模块规定范围内，闲置约 60 秒后息屏，按键可唤醒。',
      '超限、反复重启、局部过热立即断电。保留测量与故障记录。',
    ],
  ];
}

// Serialized into the offline, printable inspection sheet. Never writes to a server.
function enableInspection() {
  const rows = Array.from(document.querySelectorAll('tbody tr'));
  const status = document.querySelector('#summary');
  function setState() {
    let failed = false,
      filled = 0;
    for (const row of rows) {
      const [d, v] = row.querySelectorAll('select,input');
      row.dataset.state = d.value;
      if (d.value === 'stop') failed = true;
      if (d.value !== 'pending' && v.value.trim()) filled++;
    }
    status.textContent =
      filled +
      ' / ' +
      rows.length +
      ' 项已有记录　' +
      (failed
        ? '存在异常，停止后续上电操作。'
        : filled < rows.length
          ? '待逐项实测。'
          : '记录已填写，需人工确认。');
    status.classList.toggle('stop', failed);
  }
  function save() {
    const safe = (value) => {
      const s = value.replace(/[\u0000-\u001f]/g, ' ').trim();
      return /^[=+\-@]/.test(s) ? "'" + s : s;
    };
    const body = rows.map((row) =>
      [
        document.body.dataset.design,
        ...Array.from(row.querySelectorAll('.fixed'), (cell) => cell.innerText),
        row.querySelector('select').selectedOptions[0].textContent,
        row.querySelector('input').value,
      ]
        .map(safe)
        .join('\t')
    );
    body.unshift('设计编号\t检查项\t仪器与前提\t检查依据与预期\t停止条件与排查\t结果\t实测记录');
    const file = new Blob(['\uFEFF' + body.join('\r\n') + '\r\n'], {
      type: 'text/tab-separated-values;charset=utf-8',
    });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(file);
    a.download = 'EdgeDesk-' + document.body.dataset.design + '-首板实测.tsv';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  }
  document.addEventListener('input', setState);
  document.querySelector('#save').onclick = save;
  document.querySelector('#print').onclick = () => window.print();
  setState();
}
export function bringup(spec) {
  const rows = inspections(spec);
  return `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
 <meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';script-src 'unsafe-inline';base-uri 'none';form-action 'none'">
 <title>EdgeDesk · 首板点亮记录</title>
 <style>*{box-sizing:border-box}body{max-width:1300px;margin:auto;padding:32px 4vw 64px;color:#193835;font:15px/1.6 'Microsoft YaHei',sans-serif}header,footer{display:flex;gap:14px;align-items:center;flex-wrap:wrap}h1{font-size:25px;margin:6px 0}strong,small{color:#12675a}small{display:block;font-size:13px}p{color:#52655f}header div{margin-right:auto}button{background:#076453;color:white;border:0;border-radius:8px;padding:13px 19px;font-weight:bold;cursor:pointer}#print{background:#e7f0ed;color:#075447}#summary{margin:18px 0;padding:13px;background:#e9f4f1;border-left:4px solid #0d7c6c;position:sticky;top:0;z-index:1}.stop,tr[data-state=stop]{background:#fdf0e5!important;color:#a73e00}table{width:100%;border-collapse:collapse;text-align:left}th{background:#153f3c;color:white;padding:12px}td{padding:13px 9px;vertical-align:top;border-bottom:1px solid #d5e1dc}td:first-child{width:14%;font-weight:bold}td:nth-child(2){width:20%}td:last-child{width:19%}input,select{font:inherit;padding:7px;border-radius:5px;border:1px solid #b4c9c3;width:100%;margin-bottom:5px;background:white}tr[data-state=pass] td:first-child{color:#06685a}
 @media(max-width:850px){thead{display:none}tr,td{display:block;width:100%!important}tr{margin:16px 0;border:1px solid #abc;border-radius:8px;padding:12px}td{border:none;padding:4px 0}td:nth-child(4)::before{content:"异常时　";color:#af4f21}}
 @page{size:A4 landscape;margin:11mm}@media print{body{padding:0;font-size:10pt}button{display:none}#summary{position:static}tr{break-inside:avoid}th{color:#173e38;border-bottom:2px solid}input,select{padding:3px}small{font-size:9pt}}
 </style>
 <body data-design="${spec.id}"><header><div><strong>EdgeDesk　/　ED-01A　·　${spec.order}　/　${escape(spec.profile.tag)}　·　${spec.id}</strong>
 <h1>首板点亮与排障记录</h1></div><button id="print">打印空表或当前页</button><button id="save">导出实测记录</button></header>
 <p>先查资料和断电项目，再请有经验的同伴复核后上电。实测值、允许范围、仪器与日期请据实填写，未测就留空。任何异常先断电。此页离线运行，刷新前请导出 TSV。结果仅为个人记录。</p>
 <div id="summary" role="status">尚未实测</div><table><thead><tr><th>项目</th><th>仪器与前提</th><th>检查依据与预期</th><th>停止条件与排查</th><th>实测记录</th></tr></thead><tbody>
 ${rows
   .map(
     (
       [phase, title, tool, prep, expect, stop],
       i
     ) => `<tr><td class="fixed"><small>${String(i + 1).padStart(2, '0')}　${phase}</small>${title}</td><td class="fixed">${tool}<small>${prep}</small></td><td class="fixed">${escape(expect)}</td><td class="fixed">${escape(stop)}</td><td>
 <select aria-label="${title}结果"><option value="pending">未测</option><option value="pass">实测符合</option><option value="stop">异常停机</option></select>
 <input aria-label="${title}记录" maxlength="256" placeholder="请填实测值或现象"></td></tr>`
   )
   .join('')}
 </tbody></table><p>请参见同包《先读我》和逐脚接线表。本记录不代表量产或下单许可。</p><script>(${enableInspection.toString()})()</script></body></html>`;
}
