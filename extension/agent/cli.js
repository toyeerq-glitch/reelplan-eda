// Bundled by build.mjs for Node.js 20.17+. No network, agent shell or third-party API key.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { parseArgs } from 'node:util';
import { hash, digest } from '../src/hash.js';
import { release } from '../src/intent.js';
import { fileText } from '../src/lesson-file.js';
import { decide, actionSchema } from './decision.js';
import { makeLesson, inspect, propose, compareAgain } from './lesson.js';
import { report } from './report.js';
import { makeTask,readTask } from './work.js';
import { taskFor } from '../src/tasks.js';

const root = __dirname;
const help = `EdgeDesk ${release} · 使用单独的新目录，默认只在本机工作
  node bin/agent.cjs --task 2 --out lesson2
  node bin/agent.cjs --task 4 --out lesson4
  node bin/agent.cjs --task 6 --out lesson6
  node bin/agent.cjs --task 6 --pcb 修改后的.epcb2 --out homework
  node bin/agent.cjs --idea "我想定制桌牌" --out clarify
  node bin/agent.cjs --idea "我叫海鸥，板上印 LAB-06" --practice 6 --order GV --out lab6
  node bin/agent.cjs --from lab6 --markings "VCC GND SCL SDA" --out compare
  node bin/agent.cjs --from lab6 --markings "VCC GND SCL SDA" --propose 本人确认的对照码 --out twin
  node bin/agent.cjs --pcb 已保存.epcb2 --markings "GND VCC SCL SDA" --out check
  node bin/agent.cjs --practice 4 --order GV --out lab4
  node bin/agent.cjs --practice color --out ed02
  node bin/agent.cjs --desk --out desk
可选参数
  --practice 2|4|6|color      显式生成未布线双层、四层、六层或 ED-02 教学副本
  --action 建议.json          模型只给工具、引用和文字，与原始 --idea 一同使用
  --schema                    输出模型接口约定
  --verify                    生成后用 Python 和已安装的嘉立创 EDA 专业版复核副本
读取已有文件只有文件级核对。工程检查不代表实物验证，绝不自动下单。`;
const strings = [
  'out',
  'practice',
  'task',
  'action',
  'idea',
  'pcb',
  'markings',
  'from',
  'propose',
  'order',
];
const flags = ['help', 'schema', 'verify', 'desk'];
function guard(ok, reason) {
  if (!ok) throw Error(reason);
}
function parse() {
  const { values: o, tokens } = parseArgs({
    tokens: true,
    options: Object.fromEntries([
      ...strings.map((k) => [k, { type: 'string' }]),
      ...flags.map((k) => [k, { type: 'boolean' }]),
    ]),
  });
  guard(tokens.length === new Set(tokens.map((t) => t.name)).size, '同一参数只能传一次。');
  for (const flag of strings)
    if (o[flag] !== undefined) guard(o[flag].trim().length, '参数不能为空。');
  if (o.help || o.schema) return o;
  if (o.task) {
    guard(['2','4','6'].includes(o.task)&&o.out&&Object.keys(o).every(k=>['task','pcb','out','markings'].includes(k))&&(!o.markings||o.pcb),'实训仅支持 --task 2、4 或 6 和新 --out，可加 --pcb 与四针 --markings。');
    return o;
  }
  guard(
    o.out && (o.idea || o.pcb || o.from || o.practice || o.desk),
    '请指定工作目标与新 --out 目录。',
  );
  guard([o.pcb, o.from, o.practice, o.desk].filter(Boolean).length <= 1, '一次只做一种操作。');
  guard(
    !o.practice || ['2', '4', '6', 'color'].includes(o.practice),
    '练习选项为 2、4、6 或 color。',
  );
  guard(
    !o.order || (['GV', 'VG'].includes(o.order) && ['4', '6'].includes(o.practice)),
    '--order 仅适用于四层或六层教学版本。',
  );
  guard(
    !o.propose ||
      (o.from && o.markings && /^[a-f0-9]{12}$/.test(o.propose) && !o.action && !o.idea),
    '对照码只和 --from、--markings 一起使用。',
  );
  guard(!o.action || o.idea, '模型建议必须附原始 --idea。');
  guard(!o.markings || o.pcb || o.from, '实物抄录仅用于 --from 或 --pcb 的核查。');
  guard(
    !o.verify || !(o.pcb || o.desk || (o.from && !o.propose)),
    '--verify 只复验本次生成的新教学副本。',
  );
  return o;
}
function plain(file, max) {
  const info = fs.lstatSync(file);
  guard(
    info.isFile() && !info.isSymbolicLink() && info.size <= max,
    '只接受给定尺寸内的普通文件。',
  );
  return fs.readFileSync(file);
}
function readJSON(p, max = 65536) {
  return JSON.parse(
    plain(p, max)
      .toString('utf8')
      .replace(/^\uFEFF/, ''),
  );
}
function folder(dir) {
  const info = fs.lstatSync(dir);
  guard(info.isDirectory() && !info.isSymbolicLink(), '需要未链接的目录。');
}
function write(root, name, bytes) {
  const dest = path.resolve(root, name);
  guard(dest.startsWith(root + path.sep), '路径越界。');
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  fs.writeFileSync(dest, bytes, { flag: 'wx' });
}
function assertSource(dir, source) {
  folder(dir);
  const expected = source.meta;
  guard(
    hash(plain(path.join(dir, expected.filename), 480000)) === expected.archive,
    '原单文件已经变化，不能用于切换版本。',
  );
  const base = path.join(dir, 'EDA');
  folder(base);
  for (const [key, want] of Object.entries(expected.sources)) {
    let dir = base;
    for (const p of key.split('/').slice(0, -1)) {
      dir = path.join(dir, p);
      folder(dir);
    }
    guard(
      hash(plain(path.join(base, key), 3000000)) === want,
      '原始工程已变化。保留改动，请用 --pcb 检查另存的 PCB。',
    );
  }
}
async function readPrevious(dir, assets) {
  folder(dir);
  const prev = readJSON(path.join(dir, 'result.json'), 160000);
  guard(
    prev.version === release &&
      prev.schema === 'edgedesk.run/1' &&
      prev.lesson?.educational === true &&
      prev.lesson.stage && !prev.lesson.stage.startsWith('work') &&
      prev.releaseAuthorized === false &&
      prev.status !== 'VERIFY_FAILED',
    '仅支持用同一版本完成的教学副本。',
  );
  const m = prev.lesson;
  const original = await makeLesson(assets, m.stage, m.order, m.profile);
  guard(digest(m) === digest(original.meta), '教学记录不匹配，无法采用。');
  assertSource(dir, original);
  return original;
}
function live(rootOut, lesson) {
  const py = process.platform === 'win32' ? 'python' : 'python3';
  const eda = path.join(rootOut, 'EDA'),
    out = path.join(rootOut, 'evidence'),
    variant = lesson.stage;
  const [file, ...args] =
    variant === 'color'
      ? ['gull/board/verify_ed02.py', '--project', eda]
      : variant === 'four'
        ? ['six/inspect_six.py', '--project', eda, '--order', lesson.order, '--layers', '4']
        : variant === 'six'
          ? ['six/inspect_six.py', '--project', eda, '--order', lesson.order]
          : [
              'hardware/verify.py',
              '--project',
              path.join(eda, lesson.entry),
              '--order',
              lesson.order,
              '--layout',
            ];
  const cmd = spawnSync(
    py,
    ['-B', '-X', 'utf8', path.join(root, 'checks', file), ...args, '--out', out],
    {
      encoding: 'utf8',
      shell: false,
      windowsHide: true,
      maxBuffer: 2000000,
    },
  );
  if (cmd.error || cmd.status !== 0) {
    if (cmd.stderr) process.stderr.write(cmd.stderr.slice(-1200));
    return {
      ok: false,
      reason: '未取得有效的专业版复验。请检查 Python、匹配的 CLI 与离线会话，并查看本机错误。',
    };
  }
  const r = readJSON(path.join(out, 'report.json'));
  const expected = {
    practice: 'LAYOUT_ONLY',
    four: 'FOUR_LAYER_LAB_CHECKED',
    six: 'SIX_LAYER_LAB_CHECKED',
    color: 'CHECKED_IN_EDA',
  }[variant];
  guard(
    r.status === expected &&
      r.mode === 'OFFLINE' &&
      r.hardwareTested === false &&
      r.releaseAuthorized === false &&
      r.pads === 58 &&
      r.schDrc === 0 &&
      (variant === 'practice' ? r.ratlines > 0 : r.ratlines === 0 && r.pcbDrcGroups === 0) &&
      digest(r.sourceSHA256) === digest(lesson.sources),
    '专业版复验证据与本次交付不匹配。',
  );
  return {
    ok: true,
    version: r.version,
    mode: r.mode,
    status: r.status,
    ratlines: r.ratlines,
    pcbDrcGroups: r.pcbDrcGroups,
    schDrc: r.schDrc,
    pads: r.pads,
    reportSHA256: hash(plain(path.join(out, 'report.json'), 65536)),
  };
}
async function main() {
  const opts = parse();
  if (opts.help || opts.schema) {
    console.log(opts.help ? help : JSON.stringify(actionSchema, null, 2));
    return;
  }
  const system = readJSON(path.join(root, 'kit.json'), 16000000);
  guard(system.version === release, '请重新解压完整的同版 Skill。');
  const { assets } = system;
  const out = path.resolve(opts.out);
  guard(!fs.existsSync(out), '输出路径必须为新目录。请保留之前的文件。');
  if (opts.from) {
    const prior = fs.realpathSync(opts.from);
    const parent = fs.realpathSync(path.dirname(out));
    guard(prior !== parent && !parent.startsWith(prior + path.sep), '新目录不能在上一份结果里面。');
  }
  const action = opts.action ? readJSON(opts.action, 8192) : undefined;
  const decision = opts.task ? {tool:'WORK', model:'NONE',questions:[],reasons:taskFor(+opts.task).steps}:decide(opts, action);
  const events = [];
  const note = (step, value) => events.push({ n: events.length + 1, step, note: value });
  const r = {
    schema: 'edgedesk.run/1',
    version: release,
    status: decision.tool,
    decision,
    events,
    hardwareTested: false,
    orderConfirmed: false,
    releaseAuthorized: false,
  };
  note(
    '选择工具',
    decision.tool +
      ' · ' +
      (decision.model === 'NONE'
        ? '本地规则'
        : decision.model === 'QUOTED'
          ? '模型建议有原文依据'
          : '已拦截模型建议'),
  );
  let output, previous;
  if(opts.task){
    if(opts.pcb){
      const bytes=plain(opts.pcb,3000000);
      r.inputSHA256=hash(bytes);
      r.check=await readTask(assets,await fileText(path.basename(opts.pcb),bytes),+opts.task,opts.markings);
      note('文件自查','只对照本题的结构和连接。请在插件内读取当前 PCB 复查飞线与规则。');
    }else{
      output=await makeTask(assets,+opts.task);
      r.check=output.check;
      note('生成实训题',opts.task+' 层 · 已在独立教学副本中留出任务，需在编辑器完成。');
    }
  } else if (decision.tool === 'CHECK') {
    if (opts.pcb) {
      const bytes = plain(opts.pcb, 3000000);
      const text = await fileText(path.basename(opts.pcb), bytes);
      r.inputSHA256 = hash(bytes);
      note('读取文件', '只读检查已保存的工程文件。');
      r.check = await inspect(assets, text, opts.markings);
    } else if (opts.from) {
      previous = await readPrevious(opts.from, assets);
      r.inputSHA256 = previous.meta.archive;
      note('重建并核对来源', '教学副本、入口、原理图和 PCB 摘要均匹配。');
      if (opts.propose) {
        const { before, after, follow, diff } = await compareAgain(
          assets,
          previous,
          opts.markings,
          opts.propose,
        );
        r.before = before;
        r.diff = diff;
        r.check = follow;
        output = after;
        decision.tool = 'COMPARE';
        note('对照授权', '对照码与本次来源及抄录一致。只在新目录切换已复验的参考版本。');
        note(
          '复核差异',
          before.matched + ' → ' + follow.matched + ' 个匹配焊盘。网络变化只涉及 J1.1 和 J1.2。',
        );
      } else {
        const p = await propose(assets, previous, opts.markings);
        r.check = p.before;
        if (p.code) {
          r.approval = p.code;
          r.target = p.target;
          note('给出方案', '若抄录正确，可另建 ' + p.target + ' 参考副本，已保留原件。');
        }
      }
    } else {
      r.status = 'ASK';
      r.headline = '缺少工程文件';
      r.next = '请提供 .epro2 或保存后的 .epcb2。';
    }
  } else if (['LAB4', 'LAB6', 'LAYOUT', 'COLOR'].includes(decision.tool)) {
    output = await makeLesson(
      assets,
      decision.stage,
      decision.stage === 'color' ? 'SPI' : decision.order,
      decision.profile,
    );
    r.check = output.check;
    note('生成教学工程', output.meta.filename);
  } else if (decision.tool === 'DESK') {
    r.status = 'DESK_READY';
    r.headline = '海鸥桌面信息屏已准备好';
    r.next = '点下方链接。可先试用时钟、预算和三个提醒，彩屏工程在页面下方。';
  } else {
    r.headline = decision.tool === 'SPECS' ? '还需要硬件资料' : '先补齐关键信息';
    r.next =
      decision.reasons[0] || '先看实物标记。还没有屏幕时可以选择双层、四层、六层或彩屏练习。';
  }
  if (r.check) {
    r.status = r.check.code;
    r.headline = r.check.headline;
    r.next = r.check.next;
    if (r.approval)
      r.next =
        '先别接电。核对实物与资料。若四个标记准确，可以保留原板，另建 ' +
        r.target +
        ' 六层教学副本。';
    if (r.diff) r.headline = '对照副本已生成，58 个焊盘与目标一致';
    if (r.check.code === 'LAYOUT_ONLY')
      r.next = '刻意保留飞线的双层练习。打开专业版查看布局，不得拿去打样。';
    if (r.check.code === 'ASK_MARKINGS')
      decision.questions = ['按顺序抄录四个标记，如 GND VCC SCL SDA。示例不能当作你的实物记录。'];
    note(
      '文件核对',
      r.check.code +
        (typeof r.check.matched === 'number'
          ? ' · ' + r.check.matched + '/58 个焊盘匹配，' + r.check.traces + ' 段走线。'
          : ''),
    );
  }
  fs.mkdirSync(out, { recursive: false });
  if (output) {
    const l = output.meta;
    r.lesson = l;
    for (const [key, v] of Object.entries(output.entries)) write(out, 'EDA/' + key, v);
    write(out, l.filename, output.file.bytes);
    assertSource(out, output);
    if (opts.verify) {
      try {
        r.live = live(out, l);
        assertSource(out, output);
      } catch (err) {
        r.live = { ok: false, reason: err.message };
      }
      if (!r.live.ok) {
        r.status = 'VERIFY_FAILED';
        r.headline = '本次专业版复验未通过';
        r.next = r.live.reason;
        note('专业版复验', '未完成核验，请勿采用。');
        process.exitCode = 2;
      } else {
        note(
          '专业版复验',
          '重开副本，飞线 ' + r.live.ratlines + '，PCB DRC ' + r.live.pcbDrcGroups + ' 组。',
        );
        if (l.stage !== 'practice')
          r.next =
            '工程级复核完成。核对实物方向、电平、电流余量和安装空间后，再由工程师做首板验证。';
      }
    } else note('本次范围', '仅读取文件。未调用嘉立创 EDA，未检查本次飞线与 DRC。');
  }
  if (previous) {
    assertSource(opts.from, previous);
    note('原件保护', '结束时重新核实来源文件摘要，未变化。');
  }
  if (r.status === 'DESK_READY')
    write(out, 'Gull.html', plain(path.join(root, 'Gull.html'), 8000000));
  note('交付边界', '未上电，未写入用户原工程，未下单。');
  r.id = digest(r).slice(0, 12);
  write(out, 'events.jsonl', events.map((v) => JSON.stringify(v)).join('\n') + '\n');
  write(out, 'result.json', JSON.stringify(r, null, 2) + '\n');
  write(out, 'report.html', report(r));
  console.log(
    JSON.stringify({
      status: r.status,
      id: r.id,
      matched: r.check?.matched,
      approval: r.approval,
      live: r.live?.status,
      report: path.join(out, 'report.html'),
      releaseAuthorized: false,
    }),
  );
}
main().catch((err) => {
  console.error('已停止 · ' + (err instanceof SyntaxError ? '输入不是合法 JSON。' : err.message));
  process.exitCode = 1;
});
