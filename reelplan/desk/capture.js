// Async body for lceda-pro invoke. Work exclusively in the private copy.
const { projectPath, schematic, pages, pcb } = __CLI__.args;
const env = eda.sys_Environment, project = eda.dmt_Project, editor = eda.dmt_EditorControl;
if (!env.isClient() || env.isHalfOfflineMode()) throw Error("需要独立的离线客户端会话");
const runtime = env.getEditorCurrentVersion();
if (!await project.waitForReady(projectPath, 30000)) throw Error("工程副本未就绪");
const active = await project.getCurrentProjectInfo();
if (!active?.uuid || await project.getReadyState(active.uuid) !== "ready")
  throw Error("工程树未就绪");
const drawings = await eda.dmt_Schematic.getAllSchematicsInfo();
const layouts = await eda.dmt_Pcb.getAllPcbsInfo();
if (drawings.length !== 1 || layouts.length !== 1 ||
    drawings[0].uuid !== schematic || layouts[0].uuid !== pcb ||
    drawings[0].parentProjectUuid !== active.uuid || layouts[0].parentProjectUuid !== active.uuid ||
    drawings[0].parentBoardName !== layouts[0].parentBoardName)
  throw Error("客户端中的原理图与 PCB 归属不唯一或与工程清单不符");
const loaded = drawings[0].page.map(page => page.uuid).sort();
if (pages.length !== loaded.length || pages.some((id, i) => id !== loaded[i]))
  throw Error("原理图图页与工程清单不符");

async function focus(id) {
  const tab = await editor.openDocument(id);
  if (!tab || !await editor.activateDocument(tab) || !await editor.waitForDocumentReady(tab, 25000))
    throw Error("文档未成功加载");
}

function encode(file) {
  if (!file?.size) throw Error("客户端返回空文件");
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(Error("读取客户端文件失败"));
    reader.onload = () => resolve(String(reader.result).split(",")[1]);
    reader.readAsDataURL(file);
  });
}

// getRatlines is paginated. Missing data or a repeated cursor must never read as zero.
async function countRatlines() {
  let cursor, total, count = 0;
  const seen = new Set();
  do {
    const page = await eda.pcb_Document.getRatlines(cursor ? { cursor } : {});
    if (!Array.isArray(page?.items) || typeof page.hasMore !== "boolean")
      throw Error("飞线查询返回格式无效");
    count += page.items.length;
    if (page.total !== undefined) {
      if (!Number.isSafeInteger(page.total) || page.total < count ||
          (total !== undefined && page.total !== total)) throw Error("飞线总数不一致");
      total = page.total;
    }
    if (!page.hasMore) break;
    cursor = page.nextCursor;
    if (typeof cursor !== "string" || !cursor || seen.has(cursor) || !page.items.length)
      throw Error("飞线分页未完成");
    seen.add(cursor);
  } while (true);
  if (total !== undefined && count !== total) throw Error("飞线分页数量不一致");
  return count;
}

for (const page of pages) await focus(page);
const barrier = () => eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 20000 });
let state = await barrier();
if (!state?.ok && state?.timeout === false) {
  await focus(pages[0]);
  state = await barrier();
}
if (state?.ok !== true) throw Error("原理图一致性检查未通过");
const schDrc = await eda.sch_Drc.check(true, false, true);
const schNet = await encode(await eda.sch_ManufactureData.getNetlistFile("Schematic", "JLCEDA"));
await focus(pcb);
const fab = eda.pcb_ManufactureData;
const pcbDrc = await eda.pcb_Drc.check(true, false, true);
const ratlines = await countRatlines();
const pcbNet = await encode(await fab.getNetlistFile("PCB", "JLCEDA"));
const bom = await encode(await fab.getBomFile("BOM", "csv"));
const pnp = await encode(await fab.getPickAndPlaceFile("PickAndPlace.tsv", "csv", "mm"));
const ipc = await encode(await fab.getIpcD356AFile("IPC"));
if ((await project.getCurrentProjectInfo())?.uuid !== active.uuid)
  throw Error("导出期间工程已切换");
return { runtime, ready: true, schematic, pages: loaded, pcb, schNet, pcbNet,
         schDrc, pcbDrc, ratlines, bom, pnp, ipc };
