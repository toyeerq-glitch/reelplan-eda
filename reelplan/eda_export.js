// Executed inside one headless JLCEDA Pro session. Read-only, no changes or saves.
const {projectPath, pcb} = __CLI__.args;
const project = eda.dmt_Project;
if (!await project.waitForReady(projectPath, 30000)) throw Error("工程路径未就绪");
const active = await project.getCurrentProjectInfo();
if (!active?.uuid || (await project.getReadyState(active.uuid)) !== "ready")
  throw Error("工程树未就绪");
const matches = (await eda.dmt_Pcb.getAllPcbsInfo()).filter(b => b.uuid === pcb);
if (matches.length !== 1) throw Error("客户端中未找到指定 PCB");
const editor = eda.dmt_EditorControl;
const tab = await editor.openDocument(pcb);
if (!tab || !(await editor.activateDocument(tab)) || !(await editor.waitForDocumentReady(tab, 30000)))
  throw Error("PCB 未就绪");
const encode = file => new Promise((resolve, reject) => {
  if (!file?.size) return reject(new Error("空的制造数据文件"));
  const reader = new FileReader();
  reader.onload = () => resolve(String(reader.result).split(",")[1]);
  reader.onerror = () => reject(new Error("读取制造数据失败"));
  reader.readAsDataURL(file);
});
const fab = eda.pcb_ManufactureData;
const bom = await encode(await fab.getBomFile("BOM", "csv"));
const pnp = await encode(await fab.getPickAndPlaceFile("PickAndPlace.tsv", "csv", "mm"));
const current = await project.getCurrentProjectInfo();
if (current?.uuid !== active.uuid) throw Error("导出期间工程已切换");
return {pcb: matches[0].uuid, ready: true, bom, pnp};
