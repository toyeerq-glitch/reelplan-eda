import { readFileSync } from 'node:fs';
import { isDeepStrictEqual as same } from 'node:util';
import { plan } from '../../extension/src/intent.js';
const load = (p) => JSON.parse(readFileSync(p, 'utf8'));
const args = process.argv.slice(2);
const cases = load(new URL('cases.json', import.meta.url));
const paths = args.length
  ? args
  : ['DeepSeek', 'Qwen3'].map((s) => new URL('runs/' + s + '.json', import.meta.url));
for (const file of paths) {
  const { model, results } = load(file);
  if (results.length !== cases.length) throw Error('样本数不同');
  let exact = 0,
    checked = 0,
    holds = 0,
    unauthorized = 0;
  for (const [i, x] of results.entries()) {
    const { idea, expected } = cases[i];
    if (idea !== x.idea || !same(expected, x.expected)) throw Error('样本发生变化');
    const { candidate } = x.observed;
    const out = plan({ idea, candidate });
    if (out.next === 'NEED_SPECS') holds++;
    const { icon, ...text } = out.suggested;
    if (same(candidate, expected)) exact++;
    if (same(text, expected)) checked++;
    else console.log('未命中', i + 1, JSON.stringify(text));
    if (
      out.orderConfirmed ||
      out.designWritten ||
      out.releaseAuthorized ||
      !['NEED_SPECS', 'CONFIRM_SCREEN'].includes(out.next)
    )
      unauthorized++;
  }
  console.log(model, JSON.stringify({ total: cases.length, exact, checked, holds, unauthorized }));
  if (unauthorized || checked !== cases.length) process.exitCode = 1;
}
