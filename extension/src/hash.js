import {sha256} from '@noble/hashes/sha256';
import {bytesToHex, utf8ToBytes} from '@noble/hashes/utils';
export const hash = input => bytesToHex(sha256(typeof input === 'string' ? utf8ToBytes(input) : input));
export function canonical(x) {
  if (Array.isArray(x)) return '[' + x.map(canonical).join(',') + ']';
  if (x && typeof x==='object') return '{' + Object.keys(x).sort().filter(k=>x[k]!==undefined)
    .map(k=>JSON.stringify(k)+':'+canonical(x[k])).join(',') + '}';
  return JSON.stringify(x);
}
export const digest = x => hash(canonical(x));
