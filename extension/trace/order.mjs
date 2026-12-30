import { readFileSync, writeFileSync } from 'node:fs';
import { isDeepStrictEqual } from 'node:util';
import { evidence } from './sources.mjs';
import { inspectPack, trace } from './check.js';

const usage = [
  'node extension/trace/order.mjs GV 17 ED-OLED-VG "VCC GND SCL SDA" [--out 新文件.json]',
  'node extension/trace/order.mjs --verify [记录.json]  （省略文件时读取标准输入）',
  '样例为 GV、VG 或 layout。收料编号写 - 表示未核实。退出值 0 完成，3 暂停，2 输入或复核失败。',
].join('\n');

async function run(sample, count, sku, markings) {
  if (!['GV', 'VG', 'layout'].includes(sample) || typeof sku !== 'string' ||
      !/^[\w.-]{0,72}$/.test(sku) || typeof markings !== 'string') throw Error(usage);
  const pack = await inspectPack(evidence()[sample]);
  return trace(pack, { count, sku, markings });
}

async function main(args) {
  if (args[0] === '--help') return console.log(usage);
  if (args[0] === '--verify' && args.length <= 2) {
    const text = readFileSync(args[1] ?? 0, 'utf8').replace(/^\uFEFF/, '');
    if (text.length > 200000) throw Error('复核记录过大');
    const old = JSON.parse(text);
    const fresh = await run(old.sample, old.count, old.received, old.file?.markings);
    if (!isDeepStrictEqual(old, fresh)) throw Error('与工程和工单重新计算的结果不同');
    return console.log('复算一致 · ' + fresh.state + ' · 记录一致不代表实物通过');
  }
  if (![4, 6].includes(args.length) || !/^[1-9]\d{0,6}$/.test(args[1]) ||
      (args.length === 6 && args[4] !== '--out')) throw Error(usage);
  const [sample, n, sku, markings, , dest] = args;
  const result = await run(sample, Number(n), sku === '-' ? '' : sku, markings);
  const text = JSON.stringify(result, null, 2);
  if (dest !== undefined) writeFileSync(dest, text + '\n', { encoding: 'utf8', flag: 'wx' });
  console.log(text);
  process.exitCode = result.state === 'HOLD' ? 3 : 0;
}

main(process.argv.slice(2)).catch((err) => {
  console.error('未通过 · ' + err.message);
  process.exitCode = 2;
});
