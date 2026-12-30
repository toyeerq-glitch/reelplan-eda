import { markSvg } from '../src/motif.js';
import { pins } from '../src/intent.js';
import { escape } from './board.js';
const more = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join('');
function pad(x, y, r, n = 0) {
  return `<g transform="translate(${x} ${y})"><${n === 1 ? 'rect x="-31" y="-31" width="62" height="62"' : 'circle r="31"'} fill="white" stroke="#073d43" stroke-width="4.4"/>
    <circle class="hole" cx="0" cy="0" r="${r}" fill="none" stroke="#477e7c" stroke-width="3"/>
    <path d="M-10 0H10 M0 -10V10" fill="none" stroke="#0e3933" stroke-width="4"/></g>`;
}
function board(order, tag, icon) {
  const t = pins[order];
  return `<svg width="76.2mm" height="55.88mm" viewBox="0 0 3000 2200" xmlns="http://www.w3.org/2000/svg" aria-label="76.20 毫米宽的元件面纸样">
  <rect x="3" y="3" width="2994" height="2194" stroke="#142b32" stroke-width="6" fill="white"/>
  <g stroke="#296b74" stroke-dasharray="23 10" stroke-width="4" fill="#f4f8f8">
    <rect x="167" y="6" width="826" height="2008" rx="34"/><rect x="1502.6" y="305" width="1074.8" height="1094.5" rx="32"/>
    <rect x="1482" y="1652" width="236" height="236"/><rect x="2422" y="1652" width="236" height="236"/>
  </g>
  <g fill="none" stroke="#073d43" stroke-width="5">
    <rect x="180" y="10" width="100" height="2000"/><rect x="880" y="10" width="100" height="2000"/>
    <rect x="1840" y="340" width="400" height="100"/><path d="M580 240V50L530 112M580 50L630 112"/>
    <rect x="1367" y="144" width="186" height="92"/><rect x="2347" y="144" width="186" height="92"/>
    <rect x="1260" y="412" width="120" height="198"/>
  </g>
  <g fill="#102e34" font-family="Consolas,monospace" font-size="68" text-anchor="middle">
    <text x="580" y="319">USB</text><text x="580" y="925" font-size="96">PICO H</text>
    <text x="580" y="1040">17.78 mm</text><text x="580" y="1160">2 x 20</text>
    <text x="149" y="87" text-anchor="end">1</text><text x="1015" y="87" text-anchor="start">40</text>
    <text x="1745" y="413">1 ▶</text><text x="2040" y="823" font-size="100">J1 · ${order}</text>
    <text x="2040" y="965">${t.join(' ')}</text>
    <text x="2040" y="1120">27.3 x 27.8</text><text x="2040" y="1230">3V3   I2C</text>
    <text x="1142" y="216">R1</text><text x="2743" y="216">R2</text><text x="1320" y="740">C1</text>
    <text x="1600" y="1580">A / TAP</text><text x="2540" y="1580">B / MODE</text>
    <text x="580" y="2145">${escape(tag)}</text><text x="2040" y="2118">EDGEDESK 01  /  ${order}</text>
  </g>
  ${more(20, (i) => pad(230, 60 + 100 * i, 21, i + 1) + pad(930, 60 + 100 * i, 21))}
  ${more(4, (i) => pad(1890 + i * 100, 390, 21, i + 1))}
  ${[1310, 1610, 2290, 2590].map((x) => pad(x, 190, 18)).join('')}
  ${[460, 560].map((y) => pad(1320, y, 18)).join('')}
  ${[1472, 1728, 2412, 2668].map((x) => pad(x, 1681, 20) + pad(x, 1859, 20)).join('')}
  ${markSvg(icon, '#18473c')}</svg>`;
}
export function paper(spec) {
  const { profile, order, id } = spec;
  return `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>EdgeDesk · 元件面试放纸样</title>
  <style>@page{size:A4 portrait;margin:17mm}*{box-sizing:border-box}body{margin:12mm auto;width:170mm;font:10pt/1.6 "Microsoft YaHei",sans-serif;color:#173138}
  p,h1,h2{margin:0 0 3mm}h1{font-size:19pt}h2{font-size:13pt}header{border-bottom:.6mm solid #236965;margin-bottom:5mm}b{color:#105a56}
  .stage{display:flex;align-items:center;gap:11mm;margin:12mm 0 9mm}svg{flex-shrink:0}section{border-top:.25mm solid #9dbdb5;padding:5mm 0}
  ul{padding-left:6mm}li{margin:1.5mm 0}code{font-size:10pt}button{cursor:pointer;float:right;background:#00655e;color:white;border:none;border-radius:1.7mm;padding:3mm 6mm}
  @media print{body{margin:0}button{display:none}}</style>
  <header><button onclick="print()">打印纸样</button><b>EDGEDESK　 /　ED–01A　　 ${order}　 /　${id}</b>
  <h1>${escape(profile.name)} · 元件面试放纸样</h1></header>
  <p>用 A4 纸单面打印，方向纵向，比例 100%，关闭适应页面和页眉页脚。先用直尺量下方两端竖线的中心距。不是 50 mm 则停止试放，重新检查打印缩放。屏幕显示尺寸不作数。</p>
  <svg width="56mm" height="10mm" viewBox="-3 0 56 10" xmlns="http://www.w3.org/2000/svg"><path d="M0 6H50M0 3V9M50 3V9" stroke="#163933" stroke-width=".28" fill="none"/>${more(49, (i) => `<path d="M${i + 1} 6v${(i + 1) % 10 ? 1 : 2.25}" stroke="#163933" stroke-width=".2"/>`)}
  <text x="25" y="4.2" text-anchor="middle" font-size="3.5">50 mm</text></svg>
  <div class="stage">${board(order, profile.tag, profile.icon)}<div><b>元件面朝自己，USB 朝上</b><p>板宽 76.20 mm<br>板高 55.88 mm</p>
  <p>屏幕发光面朝自己，排针在上。方孔标记为第 1 脚。</p><b>左起依次为</b><br>${pins[order].map((s, i) => i + 1 + '　' + s).join('<br>')}</div></div>
  <section><h2>断电试放，逐项打勾</h2><ul>
  <li>□　Pico H 的两排各有 20 个孔，排距 17.78 mm，USB 插头有空间。</li>
  <li>□　排针间距均为 2.54 mm，屏板约 27.3 × 27.8 mm，未压到电容、电阻和按键。</li>
  <li>□　复核模组背面和排母实际高度，导电件与载板间保留绝缘间隙。</li>
  <li>□　SW1、SW2 孔距横向 6.5、纵向 4.5 mm。万用表确认同一排常通，按下后两排导通。</li>
  <li>□　J1 电源和地没有交换。供应商明确允许 3.3 V 供电和逻辑电平。</li></ul></section>
  <section><b>试放用图，不能当作生产图纸。</b> 虚线为典型器件外形，实际模组可能不同。此图只核对平面占位和方向，无法检验孔公差、层高、焊锡、电气或固件。若有任一处不符，先停下核对。</section></html>`;
}
