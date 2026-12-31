import { hours, hm, stamp, nextAlarm, due, balance, compact, reminders } from '../src/desk.js';
import { pixelData } from './display.js';

// Pixel aligned 12 px type. An independent monochrome layout, never a thresholded TFT screenshot.
export function renderDesk(s, page, now, title = '海鸥') {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 64;
  const g = c.getContext('2d', { willReadFrequently: true });
  g.fillStyle = '#fff';
  g.imageSmoothingEnabled = false;
  function label(text, x, y, max = 128, align = 'left', size = 12) {
    g.font = size + 'px "FusionPixel12","Microsoft YaHei UI",sans-serif';
    g.textBaseline = 'middle';
    g.textAlign = align;
    let val = String(text);
    while (g.measureText(val).width > max && val.length > 1)
      val = Array.from(val).slice(0, -1).join('');
    g.fillText(val, x, y);
  }
  const middle = (t, y, size = 12) => label(t, 64, y, 128, 'center', size);
  const line = (x, y, w, h = 1) => g.fillRect(x, y, w, h);
  function number(text, x, y, width, height) {
    g.textBaseline = 'middle';
    g.textAlign = 'center';
    g.font = '500 ' + height + 'px "Segoe UI",Arial,sans-serif';
    g.fillText(text, x, y, width);
  }
  const d = new Date(now);
  const warnings = due(s);
  if (warnings.length && page === 'alert') {
    label('休息提醒', 1, 6);
    label(hm(now), 127, 6, 48, 'right');
    line(0, 14, 128);
    middle(warnings[0].action, 32, 24);
    middle('今日工作 ' + hours(s.elapsed), 56);
  } else if (page === 'models') {
    const m = s.models[s.selected],
      b = balance(m);
    label(m.name, 1, 6, 95);
    label(s.selected + 1 + '/' + s.models.length, 127, 6, 32, 'right');
    if (!b) {
      line(1, 15, 126);
      middle('未设预算', 31, 24);
      middle('在电脑上填写', 55);
    } else {
      const tooMuch = b.over > 0;
      label(tooMuch ? '超出' : '剩余', 1, 28, 25);
      number(compact(tooMuch ? b.over : b.remaining), 61, 26, 62, 25);
      label(m.unit === 'tokens' ? 'tokens' : m.unit, 127, 28, 36, 'right');
      for (let i = 0; i < 21; i++)
        line(2 + i * 6, 42, 4, i < Math.ceil(21 * (1 - b.consumed)) ? 4 : 1);
      label('自设', 1, 56, 26);
      label(stamp(m.updated), 127, 56, 90, 'right');
    }
  } else if (page === 'wellness') {
    label('今日工作', 1, 6, 66);
    label(hours(s.elapsed), 127, 6, 48, 'right');
    line(0, 14, 128);
    for (const [i, item] of reminders.entries()) {
      const t = nextAlarm(s, i),
        x = 21 + i * 43;
      label(item.label, x, 23, 40, 'center');
      if (t === null || !t) label(t === null ? '关' : '到点', x, 40, 38, 'center');
      else number(String(t), x, 39, 38, 18);
    }
    middle(s.running ? '倒计时 / 分钟' : '已暂停 / 分钟', 57);
  } else {
    label(title, 1, 6, 60);
    label(
      d.getMonth() + 1 + '/' + d.getDate() + ' 周' + '日一二三四五六'[d.getDay()],
      127,
      6,
      66,
      'right'
    );
    // Fixed digit centres keep the colon still as time changes.
    const digits = hm(now);
    for (const [i, x] of [27, 48, 64, 80, 101].entries()) {
      if (i === 2) {
        line(62, 23, 4, 4);
        line(62, 36, 4, 4);
      } else number(digits[i], x, 30, 20, 35);
    }
    line(1, 48, 126);
    label(s.running ? '工作中' : '已暂停', 1, 56, 40);
    label('今日 ' + hours(s.elapsed), 127, 56, 80, 'right');
  }
  return pixelData(c);
}
