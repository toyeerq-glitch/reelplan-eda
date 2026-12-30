// On a fresh copy only. Leave 24 mil from the edge of the 3000 x 2200 mil board.
const pcb = (await eda.dmt_Pcb.getAllPcbsInfo())[0];
if (pcb.uuid !== __CLI__.args.pcb) throw Error("Not the expected board");
const editor = eda.dmt_EditorControl;
const tab = await editor.openDocument(pcb.uuid);
if (!tab || !await editor.activateDocument(tab) || !await editor.waitForDocumentReady(tab,30000))
  throw Error("PCB unavailable");
const api = eda.pcb_PrimitivePour;
if ((await api.getAll()).length) throw Error("Already poured");
const region = eda.pcb_MathPolygon.createPolygon(["R",24,2176,2952,2152,0,0]);
const contour = await api.create("GND",2,region,"solid",false,"EdgeDesk GND",0,10,false);
const id = contour?.getState_PrimitiveId();
if (!id || contour.getState_Net()!=="GND" || contour.getState_Layer()!==2) throw Error("Invalid region");
const regionHandle = await api.get(id);
const filled = await regionHandle.rebuildCopperRegion();
if (!filled || filled.getState_PourPrimitiveId()!==id) throw Error("Ground fill failed");
if (!await eda.pcb_Document.save()) throw Error("Ground fill not saved");
return {id,fillId:filled.getState_PrimitiveId(),layer:contour.getState_Layer()};
