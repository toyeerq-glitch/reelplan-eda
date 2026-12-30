// Read-only design adapter. The locate operation changes selection and viewport only.
import { decode, sortRef, designator } from './table.js';
import { digest, hash } from './hash.js';
const mm = (n) => (Number.isFinite(n) ? +(n * 0.0254).toFixed(6) : null);
const angle = (n) => (Number.isFinite(n) ? +(((n % 360) + 360) % 360).toFixed(5) % 360 : null);
const field = (s) => (s == null ? '' : String(s).trim());
async function active(api) {
  const doc = await api.dmt_SelectControl.getCurrentDocumentInfo();
  if (doc?.documentType !== 3 || !doc.uuid) throw Error('请先在专业版打开目标 PCB，切换到 PCB 页再试');
  const project = await api.dmt_Project.getCurrentProjectInfo();
  const pcb = await api.dmt_Pcb.getCurrentPcbInfo();
  if (
    !project?.uuid ||
    pcb?.uuid !== doc.uuid ||
    doc.parentProjectUuid !== project.uuid ||
    pcb.parentProjectUuid !== project.uuid ||
    (await api.dmt_Project.getReadyState(project.uuid)) !== 'ready'
  )
    throw Error('工程或 PCB 尚未就绪，请等待加载后重试');
  return {
    key: digest([project.uuid, pcb.uuid]),
    pcbKey: digest([pcb.uuid]),
    title: field(pcb.name),
    tab: doc.tabId,
  };
}
function readPart(p) {
  const fp = p.getState_Footprint(),
    x = p.getState_X(),
    y = p.getState_Y();
  const props = p.getState_OtherProperty() || {};
  return {
    id: field(p.getState_PrimitiveId()),
    uid: field(p.getState_UniqueId()),
    ref: designator(p.getState_Designator()),
    fp: field(fp?.name || props.Footprint),
    value: field(props.Value || p.getState_Name()),
    sku: field(p.getState_SupplierId()),
    vendor: field(p.getState_Supplier()),
    mpn: field(p.getState_ManufacturerId()),
    inBom: p.getState_AddIntoBom(),
    side: { 1: 'T', 2: 'B' }[p.getState_Layer()] || '?',
    x: mm(x),
    y: mm(y),
    rot: angle(p.getState_Rotation()),
    padNos: p.getState_Pads().map((k) => field(k.padNumber)),
  };
}
function readPad(p) {
  const sh = p.getState_Pad(),
    hole = p.getState_Hole();
  return {
    n: field(p.getState_PadNumber()),
    x: mm(p.getState_X()),
    y: mm(p.getState_Y()),
    rot: angle(p.getState_Rotation()),
    w: mm(sh?.[1]),
    h: mm(sh?.[2]),
    shape: field(sh?.[0]),
    hole: mm(hole?.[1]),
    net: p.getState_Net(),
    layer: p.getState_Layer(),
    drill: field(hole?.[0]),
  };
}
async function readOutline(api) {
  try {
    const polys = await api.pcb_PrimitivePolyline.getAll(undefined, 11);
    const loops = [];
    for (const shell of polys) {
      // Client 4.1.140 can pair a layer-filtered object with the wrong polygon.
      // Re-read by primitive ID and check the layer before trusting the shape.
      const p = await api.pcb_PrimitivePolyline.get(shell.getState_PrimitiveId());
      if (!p || p.getState_Layer() !== 11) continue;
      const figure = p.getState_Polygon(),
        source = figure.getSource();
      let path;
      if (source[0] === 'R' && source[5] === 0 && source[6] === 0) {
        const [, x, y, w, h] = source;
        path = [
          [x, y],
          [x + w, y],
          [x + w, y - h],
          [x, y - h],
          [x, y],
        ];
      } else {
        try {
          const pts = await figure.discretize({ step: 16 });
          path = pts.map((o) => [o.x, o.y]);
        } catch {
          continue;
        }
      }
      if (
        path.length >= 4 &&
        path.length <= 12000 &&
        path.flat().every(Number.isFinite) &&
        Math.hypot(path[0][0] - path.at(-1)[0], path[0][1] - path.at(-1)[1]) < 0.001
      )
        loops.push(path.map(([x, y]) => [mm(x), mm(y)]));
    }
    return loops;
  } catch {
    return [];
  } // Never invent a physical board outline when the API cannot read it.
}
async function getFile(f) {
  if (!f?.size || f.size > 16 * 1024 * 1024) throw Error('未取得有效的制造文件，单表上限 16 MiB');
  const b = new Uint8Array(await f.arrayBuffer());
  return { text: decode(b), rawSha256: hash(b) };
}
async function list(api) {
  const parts = (await api.pcb_PrimitiveComponent.getAll())
    .map((node) => ({ node, part: readPart(node) }))
    .sort((a, b) => sortRef(a.part.ref, b.part.ref));
  if (!parts.length) throw Error('当前 PCB 没有器件');
  const seen = new Set();
  for (const { part } of parts) {
    if (!part.id || seen.has(part.ref)) throw Error('PCB 图元缺少标识或位号重复 ' + part.ref);
    seen.add(part.ref);
  }
  return parts;
}
export async function capture(api, { geometry = true } = {}) {
  const before = await active(api);
  const objects = await list(api),
    parts = objects.map((o) => o.part);
  const signature = digest(parts),
    fab = api.pcb_ManufactureData;
  const bom = await getFile(await fab.getBomFile('ReelPlan', 'csv'));
  const pnp = await getFile(await fab.getPickAndPlaceFile('ReelPlan.tsv', 'csv', 'mm'));
  const outlines = geometry ? await readOutline(api) : [];
  const origin = await api.pcb_Document.getCanvasOrigin();
  if (geometry) {
    // Bound calls to the editor bridge on larger designs.
    for (let i = 0; i < objects.length; i += 12) {
      await Promise.all(
        objects.slice(i, i + 12).map(async ({ node, part }) => {
          try {
            part.pads = (await node.getAllPins()).map(readPad);
          } catch {
            part.pads = [];
          }
        })
      );
    }
  }
  const checked = await list(api),
    after = await active(api);
  if (
    before.key !== after.key ||
    before.tab !== after.tab ||
    signature !== digest(checked.map((o) => o.part))
  )
    throw Error('读取期间工程或装配属性已改变，请重新读取');
  const sources = { bom: bom.rawSha256, pnp: pnp.rawSha256 };
  return {
    format: 'reelplan.assembly.pcb/1',
    client: await api.sys_Environment.getEditorCurrentVersion(),
    title: before.title,
    pcbKey: before.pcbKey,
    documentKey: before.key,
    sources,
    snapshot: digest([before.key, signature, sources]),
    origin: [mm(origin?.offsetX), mm(origin?.offsetY)],
    parts,
    outlines,
    bom: bom.text,
    pnp: pnp.text,
  };
}
export async function locate(api, { snapshot, ref }) {
  const goal = designator(ref),
    state = await capture(api, { geometry: false });
  if (state.snapshot !== snapshot) throw Error('原核对结果已过期或已切板，停止定位，请重新检查');
  const part = state.parts.find((p) => p.ref === goal);
  if (!part || (await active(api)).key !== state.documentKey)
    throw Error('当前 PCB 无此位号或焦点已变动');
  const s = api.pcb_SelectControl,
    e = api.dmt_EditorControl;
  if (!(await s.doSelectPrimitives([part.id]))) throw Error('EDA 未能选中 ' + goal);
  const selected = await s.getAllSelectedPrimitives_PrimitiveId();
  if (!selected.includes(part.id) || (await active(api)).key !== state.documentKey)
    throw Error('选中状态回读不一致，请重新检查');
  const zoomed = !!(await e.zoomToSelectedPrimitives());
  return {
    ref: goal,
    selected: true,
    selectedCount: selected.length,
    zoomed,
    snapshot,
    designWritten: false,
  };
}
