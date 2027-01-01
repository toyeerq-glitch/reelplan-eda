import JSZip from 'jszip';

// An exported EdgeDesk file has exactly one project2.json and one plaintext
// .epru stream. Never extract paths, follow links or open arbitrary Pro archives.
const error = '只支持 EdgeDesk 生成的 .epro2 或已保存的 .epcb2。请在专业版中导入后再选 PCB。';
function limited(entry, max) {
  return new Promise((ok, fail) => {
    const parts = [];
    let n = 0,
      stopped = false;
    const data = entry.internalStream('uint8array');
    data.on('data', (chunk) => {
      if (stopped) return;
      n += chunk.length;
      if (n > max) {
        stopped = true;
        data.pause();
        fail(Error(error));
        return;
      }
      parts.push(chunk);
    });
    data.on('error', () => fail(Error(error)));
    data.on('end', () => {
      if (stopped) return;
      const all = new Uint8Array(n);
      let offset = 0;
      for (const part of parts) {
        all.set(part, offset);
        offset += part.length;
      }
      ok(all);
    });
    data.resume();
  });
}
export async function fileText(name, bytes) {
  if (!(bytes instanceof Uint8Array) || !bytes.length || bytes.length > 3000000) throw Error(error);
  const decoder = new TextDecoder('utf-8', { fatal: true });
  if (/\.epcb2$/i.test(name)) return decoder.decode(bytes);
  if (!/\.epro2$/i.test(name) || bytes.length > 480000) throw Error(error);
  try {
    const zip = await JSZip.loadAsync(bytes);
    const entries = Object.values(zip.files);
    const header = zip.file('project2.json');
    if (
      entries.length !== 2 ||
      !header ||
      entries.some((f) => f.dir || f.unsafeOriginalName !== f.name)
    )
      throw Error();
    const info = JSON.parse(decoder.decode(await limited(header, 8192)));
    if (
      typeof info.title !== 'string' ||
      !/^EdgeDesk-(?:(?:Learn|Lab[46]L|Work[246]L|Layout|Board)-[A-Z0-9-]{1,8}-(?:GV|VG)|Gull-ED-02-SPI)-[a-f0-9]{6}$/.test(
        info.title,
      )
    )
      throw Error();
    const body = zip.file(info.title + '.epru');
    if (!body) throw Error();
    const data = await limited(body, 1400000);
    // Neither of the two records can inflate past our limits. Verify their CRCs.
    await JSZip.loadAsync(bytes, { checkCRC32: true });
    return decoder.decode(data);
  } catch {
    throw Error(error);
  }
}
