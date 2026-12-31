import { packFrame, checksum } from './display.js';

// CDC DATA only. Wait for a recognized beacon before writing even one byte.
export function stripe(frame, id, band) {
  if (
    !(frame instanceof Uint8Array) ||
    frame.length !== 153600 ||
    !Number.isInteger(band) ||
    band < 0 ||
    band >= 24
  )
    throw Error('彩屏帧尺寸错误。');
  const data = new Uint8Array(6412);
  data.set([69, 68, 67, 50, id & 255, (id >> 8) & 255, band, 255 - band]);
  data.set(frame.subarray(band * 6400, (band + 1) * 6400), 8);
  new DataView(data.buffer).setUint32(6408, checksum(data.subarray(4, 6408)), true);
  return data;
}
export async function connectDesk(serial, controls, disconnected) {
  if (!serial) throw Error('此环境无法直连串口，请用 Edge 或 Chrome 打开独立信息屏。');
  const port = await serial.requestPort();
  await port.open({ baudRate: 115200 });
  let reader,
    writer,
    closed = false,
    waiter = null,
    readLoop,
    closing;
  function wait(regex, ms) {
    if (waiter || closed) throw Error('专用串口未就绪。');
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        waiter = null;
        reject(Error('没有收到板端响应，请选择专用 DATA 口。'));
      }, ms);
      waiter = {
        regex,
        finish: (line) => {
          clearTimeout(timer);
          waiter = null;
          line ? resolve(line) : reject(Error('信息屏连接已断开。'));
        },
      };
    });
  }
  function close() {
    if (closing) return closing;
    closed = true;
    waiter?.finish(null);
    closing = (async () => {
      try {
        await reader?.cancel();
      } catch {}
      try {
        await readLoop;
      } catch {}
      try {
        reader?.releaseLock();
      } catch {}
      try {
        if (writer) await writer.abort();
      } catch {}
      try {
        writer?.releaseLock();
      } catch {}
      try {
        await port.close();
      } catch {}
    })();
    return closing;
  }
  try {
    await port.setSignals({ dataTerminalReady: true });
    reader = port.readable.getReader();
    const ready = wait(/^(?:EDGEDESK\/1|GULL\/[12]) [a-f0-9]{8}$/, 5500);
    readLoop = (async () => {
      let pending = '',
        decoder = new TextDecoder();
      try {
        while (!closed) {
          const { done, value } = await reader.read();
          if (done) break;
          pending = (pending + decoder.decode(value)).slice(-600);
          const lines = pending.split('\n');
          pending = lines.pop();
          for (const raw of lines) {
            const line = raw.trim();
            if (waiter?.regex.test(line)) {
              waiter.finish(line);
              continue;
            }
            if (writer && /^(PAGE|MODEL|ACK|TOGGLE)$/.test(line)) controls(line);
          }
        }
      } catch {
      } finally {
        if (!closed) {
          waiter?.finish(null);
          queueMicrotask(() => {
            close();
            disconnected();
          });
        }
      }
    })();
    const hello = await ready;
    writer = port.writable.getWriter();
    let busy = false,
      sequence = 0;
    const color = hello.startsWith('GULL/2 ');
    return {
      hello,
      color,
      close,
      async paint(frame) {
        if (busy || closed) return false;
        busy = true;
        try {
          if (color) {
            const id = (sequence = (sequence + 1) & 65535);
            for (let n = 0; n < 24; n++) {
              if (closed) return false;
              const data = stripe(frame, id, n);
              const ack = wait(new RegExp('^(?:PIX ' + id + ' ' + n + '|ERR)$'), 4100);
              const [message] = await Promise.all([ack, writer.write(data)]);
              if (message === 'ERR') throw Error('板端分段校验未通过。');
            }
            return true;
          }
          const packet = new Uint8Array(1032);
          packet.set(new TextEncoder().encode('EDP1'));
          packet.set(packFrame(frame), 4);
          const ack = wait(/^(OK|BUSY|ERR)$/, 4100);
          const [response] = await Promise.all([ack, writer.write(packet)]);
          if (response === 'ERR') throw Error('板端校验未通过。');
          return response === 'OK';
        } finally {
          busy = false;
        }
      },
    };
  } catch (e) {
    await close();
    throw e;
  }
}
