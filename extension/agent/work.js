import { defaults } from '../src/intent.js';
import { hash } from '../src/hash.js';
import { checkSavedBoard, readSavedBoard, readLegends } from '../src/self-check.js';
import { taskFor, stepState } from '../src/tasks.js';
import { fileText } from '../src/lesson-file.js';
import { projectSources, boardSource } from '../ui/export.js';
import { workPackage } from '../ui/portable.js';

const gv = 'GND VCC SCL SDA';
function need(ok) {
  if (!ok) throw Error('练习文件未通过完整性检查。请重新下载原版。');
}
// In Pro 4.1.148 the bundled two- and multi-layer system profiles differ
// in these three physical limits. RULE stores widths and radii in mil, not
// diameters in mm. Update only the new EDU-04/06 copies on creation.
// Existing documents, including the archived teaching references, stay untouched.
function multiRules(rows) {
  const required = new Set(['name', 'track', 'via']);
  const mil = (mm) => Number((mm / 0.0254).toFixed(4));
  for (const row of rows) {
    const { head: h, b } = row;
    if (h.type === 'RULE_TEMPLATE') {
      need(b.name === 'JLCPCB Capability(Two Layers Board)' && required.delete('name'));
      b.name = 'JLCPCB Capability(Multiple Layers Board)';
    } else if (
      h.type === 'RULE' &&
      b.ruleState === 'DEFAULT' &&
      h.id === JSON.stringify(['RULE', 'TRACK', 'copperThickness1oz'])
    ) {
      const tracks = b.ruleContext.track.content;
      need(tracks.length === 1 && tracks[0].stroMin === 5 && required.delete('track'));
      tracks[0].stroMin = mil(0.102);
    } else if (
      h.type === 'RULE' &&
      b.ruleState === 'DEFAULT' &&
      h.id === JSON.stringify(['RULE', 'RADIUS', 'viaSize'])
    ) {
      const rule = b.ruleContext;
      need(rule.minRadius === 9.8425 && rule.minInner === 5.9055 && required.delete('via'));
      rule.minRadius = mil(0.3 / 2);
      rule.minInner = mil(0.2 / 2);
    } else continue;
    row.raw = JSON.stringify(h) + '||' + JSON.stringify(b) + '|';
  }
  need(!required.size);
}
// Only derived from a checked, bundled reference. Existing user files are never edited.
function omitTask(text, t) {
  const offset = text.lastIndexOf('{"type":"DOCHEAD"');
  need(offset > 0);
  const rows = text
    .slice(offset)
    .trimEnd()
    .split(/\r?\n/)
    .map((raw) => {
      const sep = raw.indexOf('||');
      return {
        raw,
        head: JSON.parse(raw.slice(0, sep)),
        b: JSON.parse(raw.slice(sep + 2, -1) || 'null'),
      };
    });
  if (t.layers > 2) multiRules(rows);
  const plane = rows.find(
    (x) => x.head.type === 'POUR' && x.b.layerId === 16 && x.b.netName === '3V3'
  );
  const rest = rows.filter(({ head: h, b }) => {
    if (t.layers === 4)
      return !(
        (h.type === 'POUR' && h.id === plane?.head.id) ||
        (h.type === 'POURED' && JSON.parse(h.id)[1] === plane?.head.id)
      );
    if (h.type !== 'LINE' || b.layerId !== t.target || b.netName !== t.net) return true;
    if (t.layers === 2) return !(b.startY >= 1810 && b.endY >= 1810);
    return b.startX >= 1472 && b.endX >= 1472;
  });
  need(rest.length === rows.length - 2);
  return text.slice(0, offset) + rest.map((x) => x.raw).join('\n') + '\n';
}

// Pro 4.1.148 writes the final complete object without a trailing separator.
// A line removed during the exercise can survive as a standalone empty record.
// Only the educational file check handles this form. Conflicting live/deleted
// IDs, deleted pads, malformed records and ambiguous documents remain errors.
export function taskStream(raw) {
  if (typeof raw !== 'string' || raw.length > 3000000) throw Error('请选本题的单个练习文件。');
  const body = raw.trimEnd();
  const rows = (body.endsWith('}') ? body + '|' : body).split(/\r?\n/);
  if (rows.length >= 12000) throw Error('练习记录过多。请在专业版复核。');
  const deleted = new Set(),
    live = new Set(),
    kept = [];
  let pcb = false;
  for (const line of rows) {
    if (!line.trim()) continue;
    const i = line.indexOf('||');
    if (i <= 0 || !line.endsWith('|')) throw Error('练习文件不完整。请在专业版保存后再试。');
    const header = JSON.parse(line.slice(0, i));
    if (header.type === 'DOCHEAD') pcb = JSON.parse(line.slice(i + 2, -1)).docType === 'PCB';
    if (pcb && header.type === 'LINE') {
      if (line.endsWith('|||')) {
        if (
          !/^[a-f0-9]{16}$/.test(header.id) ||
          deleted.has(header.id) ||
          !Number.isSafeInteger(header.ticket)
        )
          throw Error('无法识别删除的线段。请在专业版复核。');
        deleted.add(header.id);
        continue;
      }
      live.add(header.id);
    }
    kept.push(line);
  }
  for (const id of deleted)
    if (live.has(id)) throw Error('一根线同时出现新增和删除记录。请在专业版复核。');
  return kept.join('\n') + '\n';
}

export async function readTask(assets, raw, n, markings = gv) {
  raw = taskStream(raw);
  const t = taskFor(n),
    board = readSavedBoard(raw);
  const ref = await boardSource(assets, 'GV', t.base);
  const fixed = readSavedBoard(ref);
  const check = checkSavedBoard(raw, ref, gv);
  const { order } = readLegends(markings);
  const markCheck =
    order === 'GV'
      ? check
      : checkSavedBoard(raw, await boardSource(assets, order, t.base), markings);
  const status = (code, headline, next) => ({
    ...check,
    code,
    headline,
    next,
    exercise: n,
    liveCheck: false,
    exercisePassed: false,
    releaseAuthorized: false,
  });
  if (markCheck.code === 'POWER_HOLD' || markCheck.code === 'SIGNAL_HOLD')
    return { ...markCheck, exercise: n, exercisePassed: false };
  if (board.copperLayers !== n || board.stackPattern !== fixed.stackPattern)
    return status(
      'LAYER_HOLD',
      '请核对练习的叠层',
      '当前选择 ' + n + ' 层，文件启用 ' + board.copperLayers + ' 层。请核对物理层序与厚度。'
    );
  if (board.training.length !== 1 || board.training[0] !== t.tag)
    return status(
      'WRONG_COPY',
      '这不是本题的练习副本',
      '请用带 ' + t.tag + ' 丝印的练习。完整参考板不能代替本题。'
    );
  if (!['WIRING_CHANGED', 'FILE_MATCH'].includes(check.code) || check.matched !== 58)
    return status(check.code, check.headline, check.next);
  const issue = stepState(t, board.lines, board.pours, board.fills);
  if (issue) return status('WORK_PENDING', t.name, issue);
  return status(
    'RECHECK_IN_EDA',
    '已在文件里找到目标连接',
    '打开同一 PCB，选「EdgeDesk → PCB 实训」，点击「读取当前 PCB」。文件检查不判断飞线、DRC 或整板连通。'
  );
}
export async function makeTask(assets, n) {
  const t = taskFor(n),
    profile = { ...defaults, tag: t.tag };
  const data = await projectSources({ profile, lessonOrder: 'GV' }, assets, t.variant);
  const path = Object.keys(data.entries).find((k) => k.endsWith('.epcb2'));
  const pcb = omitTask(data.entries[path], t);
  data.entries[path] = pcb;
  const file = await workPackage(data, t);
  const text = await fileText(file.filename, file.bytes);
  const check = await readTask(assets, text, n);
  need(
    check.code === 'WORK_PENDING' &&
      check.matched === 58 &&
      readSavedBoard(text).pattern === readSavedBoard(pcb).pattern
  );
  const sources = Object.fromEntries(Object.entries(data.entries).map(([k, v]) => [k, hash(v)]));
  const meta = {
    stage: 'work' + n,
    order: 'GV',
    profile,
    id: file.id,
    entry: data.entry,
    filename: file.filename,
    archive: hash(file.bytes),
    sources,
    educational: true,
    hardwareTested: false,
  };
  return { entries: data.entries, file, text, check, meta };
}
