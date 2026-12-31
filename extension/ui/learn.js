// ED-01A. Project actual mil coordinates onto a deliberately exaggerated separation.
// The ground and power layers are diagrams of net membership, never CAM artwork.
import { LAYER_IDS, ROLES } from '../src/stack.js';
import { escape as esc } from './board.js';

const tint = ['#f5bd70', '#62ead5', '#f6c178', '#ffba94', '#62ead5', '#f5bd70'];
export function layersSVG(geometry, selected) {
  const { pads, paths } = geometry;
  const plates = LAYER_IDS.map((id, i) => {
    const on = i === selected,
      y = 70 + i * 53,
      kind = ROLES[i][1];
    const edges = paths.filter((row) => row[0] === id);
    const plane = !edges.length;
    const accent = tint[i],
      face = on ? (plane ? '#10675c' : '#0c504c') : '#b6cec5';
    const pins = pads
      .map(([name, x, y, net, shape, w, drill]) => {
        const relevant = net && kind.split(' + ').includes(net);
        const r = w * 0.61;
        const fill = relevant ? accent : on ? '#6d9990' : '#d3e2da';
        const outline =
          on && plane && !relevant ? `<circle cx="${x}" cy="${y}" r="57" fill="#0a453f"/>` : '';
        const body =
          shape === 'RECT'
            ? `<rect x="${x - r}" y="${y - r}" width="${2 * r}" height="${2 * r}" fill="${fill}"/>`
            : `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}"/>`;
        return `<g><title>${esc(name)} · ${esc(net || '未连接')}</title>${outline}${body}<circle cx="${x}" cy="${y}" r="${drill / 2}" fill="${on ? '#082f29' : '#80a69d'}"/></g>`;
      })
      .join('');
    const traces = edges
      .map(
        ([, x, y, X, Y, w, net]) =>
          `<path d="M${x},${y}L${X},${Y}" stroke="${net === 'SDA' ? '#bdf3ea' : accent}" stroke-width="${w * 2.4}" stroke-linecap="round"/>`
      )
      .join('');
    return `<g opacity="${on ? '1' : '.78'}">
    <path d="M95 ${y}l318 32 77 -74v6l-77 74 -318 -32z" fill="${on ? '#ad7639' : '#93afa4'}"/>
    <g transform="matrix(.106 .01067 .035 -.03364 95 ${y})">
     <rect x="0" y="0" width="3000" height="2200" rx="18" stroke="${on ? '#0e443b' : '#80aba0'}" stroke-width="9" fill="${face}"/>
     ${traces}${pins}
    </g>
    <path d="M52 ${y}H95" fill="none" stroke="${on ? '#086052' : '#789f95'}" stroke-width="1.2"/>
    <circle cx="95" cy="${y}" r="2.8" fill="${on ? '#fbba79' : '#789f95'}"/>
    <text x="18" y="${y + 6}" font-size="19" font-weight="700" fill="${on ? '#064e42' : '#497266'}">L${i + 1}</text>
    <text x="544" y="${y + 10}" text-anchor="end" font-size="15" font-weight="700" fill="${on ? '#065b4d' : '#496e64'}">${esc(kind)}</text>
   </g>`;
  });
  // The selected plate floats over adjacent muted layers for readability.
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 560 386" role="img" aria-label="六个铜层的教学投影，当前 L${selected + 1} ${ROLES[selected][0]}" font-family="Consolas,monospace">${plates
    .slice()
    .reverse()
    .filter((_, i) => 5 - i !== selected)
    .join('')}${plates[selected]}</svg>`;
}

export function layerBar(select) {
  return `<div><b>${ROLES[select][0]}</b><small>${esc(ROLES[select][1])}</small></div><div class="layer-keys" aria-label="聚焦铜层">${ROLES.map(
    ([name], i) =>
      `<button type="button" aria-pressed="${i === select}" title="${name}" data-plane="${i}">L${i + 1}</button>`
  ).join('')}</div>`;
}
export function lessonNote(six, index, order) {
  if (!six)
    return '<b>第一步，找到 J1 的方形焊盘</b><p>选择「裸板」看高亮框。方形是屏幕插座第 1 脚。导入后会看到 24 条飞线，提示还没有布线。</p>';
  const [name, net, task] = ROLES[index];
  return `<b>L${index + 1}　${name} · ${esc(net)}</b><p>${task}${index === 3 ? ' 这版电源接 J1.' + (order === 'VG' ? 1 : 2) + '。' : ''}</p>`;
}

// Host file access is optional and only requested after an explicit action.
// Paths must come from the current offline desktop, never from a project or text model.
export async function projectRoots(api) {
  const roots = await api.sys_FileSystem.getProjectsPaths();
  if (!Array.isArray(roots)) return [];
  return [
    ...new Set(
      roots
        .filter(
          (r) =>
            typeof r === 'string' &&
            /^(?:[A-Za-z]:[\\/]|\/)/.test(r) &&
            !/(?:^|[\\/])\.\.?(?:[\\/]|$)|[\u0000-\u001f]/.test(r)
        )
        .map((r) => r.replace(/[\\/]+$/, ''))
    ),
  ].filter((r) => r.length > 2 && !/[\\/]example-projects$/i.test(r));
}
export async function importNew(api, pkg, root) {
  if (
    !/^EdgeDesk-[A-Za-z0-9-]+$/.test(pkg.title) ||
    pkg.filename !== pkg.title + '.epro2' ||
    !(await projectRoots(api)).includes(root)
  )
    throw Error('无法确认当前本地工程目录。');
  const sys = api.sys_FileSystem;
  const full = root + '/' + pkg.title;
  if ((await sys.existsPathInFileSystem(root)) !== true) throw Error('目录不可用。');
  for (const path of [full, full + '.eprj3']) {
    if ((await sys.existsPathInFileSystem(path)) !== false)
      throw Error('目标已存在或无法判断，已停止新建。请换个板号。');
  }
  const file = new File([pkg.bytes], pkg.filename, { type: 'zip' });
  const mgr = api.sys_FileManager;
  const header = await mgr.extractProjectInfo(file);
  if (header?.title !== pkg.title) throw Error('本机未识别出工程名，请用菜单导入。');
  const result = await mgr.importProjectByProjectFile(
    file,
    'JLCEDA Pro',
    { importOption: 'ImportDocument' },
    { operation: 'Offline Client Local Path', folderPath: root, fileFormat: 'eprj3' }
  );
  if (!result?.uuid) throw Error('未收到新工程标识，请先检查本地工程列表。');
  return true;
}
