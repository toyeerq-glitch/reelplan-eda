import { carrierProject, carrierSources } from './portable.js';
import { fileText } from '../src/lesson-file.js';
import { compareCarrier, header, pinLegend } from '../src/carrier.js';

export function carrierDialog({ carrier, menu, save, modal, q }) {
  if (!carrier) throw Error('请使用包含 ED-02 的完整版本。');
  menu(
    '彩屏工程 · ED-02',
    `<div class="desk-help">
    <p>双层转接板，适配指定 2.8 英寸 SPI 模组。用专业版导入单文件副本。<strong>不要插到四针 J1 上。厂商 13 针线束需逐线转接，禁止按顺序直插。</strong></p>
    <div class="pin-list">${header.map((k, i) => `<div><span>J2.${i + 1}</span><b>${k}</b><span>${pinLegend[i]}</span></div>`).join('')}</div>
    <p>J2 方焊盘为 1 脚。3.3 V 供电与逻辑，BL 仅作控制。未上电验证，勿直接投产。</p>
    <div class="spi-buttons"><button type="button" class="desk-primary" id="spi-get">保存 .epro2</button><button type="button" id="spi-read">自检彩屏工程</button>
    <input id="spi-file" type="file" accept=".epcb2,.epro2" hidden></div>
    <p id="spi-status" role="status">自检时选刚导出的文件，或专业版保存后的 .epcb2。</p></div>`
  );
  const status = q('#spi-status'),
    choose = q('#spi-file');
  q('#spi-get').onclick = async () => {
    try {
      const p = await carrierProject(carrier);
      await save(p.bytes, p.filename, 'application/octet-stream');
      status.textContent = '已生成 ' + p.filename + '。在专业版导入为新工程。';
    } catch (e) {
      status.textContent = e.message;
    }
  };
  q('#spi-read').onclick = () => {
    choose.value = '';
    choose.click();
  };
  choose.onchange = async () => {
    const f = choose.files[0];
    if (!f) return;
    const pins = [...modal.querySelectorAll('.pin-list > div')];
    pins.forEach((el) => delete el.dataset.mismatch);
    status.textContent = '正在读取 PCB…';
    try {
      if (f.size > 3000000) throw Error('文件过大，请只选 ED-02 工程。');
      const text = await fileText(f.name, new Uint8Array(await f.arrayBuffer()));
      const r = compareCarrier(text, (await carrierSources(carrier)).pcb);
      if (choose.files[0] !== f) return;
      status.textContent = [
        r.headline + ' · ' + r.matched + '/58 个焊盘。',
        ...r.misses.slice(0, 4).map((m) => m.key + ' ' + m.reason + '。'),
        ...r.issues,
        r.next,
      ].join(' ');
      pins.forEach((el, i) => {
        el.dataset.mismatch = String(!r.j2[i].exact);
      });
    } catch (e) {
      status.textContent = e.message;
    }
  };
}
