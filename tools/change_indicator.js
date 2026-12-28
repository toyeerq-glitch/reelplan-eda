// One change to R1 on a fresh copy of the Indicator sample.
const {page, pcb, sch} = __CLI__.args;
const editor = eda.dmt_EditorControl;
const project = await eda.dmt_Project.getCurrentProjectInfo();
if (!project?.uuid || !await eda.dmt_Project.waitForReady(project.uuid,30000)) throw Error("Project unavailable");
const [s] = await eda.dmt_Schematic.getAllSchematicsInfo();
const [p] = await eda.dmt_Pcb.getAllPcbsInfo();
if (s.uuid!==sch || s.page[0].uuid!==page || p.uuid!==pcb) throw Error("Wrong project");
async function openDoc(id) {
  const tab = await editor.openDocument(id);
  if (!tab || !await editor.activateDocument(tab) || !await editor.waitForDocumentReady(tab,30000))
    throw Error("Document unavailable");
}
async function settle() {
  if (!(await eda.sch_Document.waitForAllDocsConsistent({timeoutMs:30000})).ok)
    throw Error("Inconsistent schematic");
}
async function read(api) {
  const f = await api.getNetlistFile("ReelPlan","JLCEDA");
  const c = Object.values(JSON.parse((await f.text()).replace(/^\uFEFF/, "")).components);
  const refs = c.map(c=>c.props.Designator).sort();
  if (refs.join(",")!=="C1,D1,D2,J1,R1,R2") throw Error("Not the Indicator demo");
  const parts=Object.fromEntries(c.map(c=>[c.props.Designator,c.props["Supplier Part"]]));
  if (parts.R2!=="RP-R0603-1K") throw Error("Unexpected R2");
  return parts.R1;
}
await openDoc(page);
await settle();
const before = await read(eda.sch_ManufactureData), after = "RP-R0603-1K-ALT";
if (before!=="RP-R0603-1K") throw Error("Unexpected R1 identity");
const identity={projectId:project.uuid, schematicName:s.name, pageName:s.page[0].name};
const part = await eda.sch_SourcePrimitiveComponent.get({...identity,designator:"R1"});
if(!part.ok || !part.value?.primitiveId) throw Error("Missing R1 or Source read failed");
await eda.sch_PrimitiveComponent.modify(part.value.primitiveId,{supplierId:after});
if(!await eda.sch_Document.save()) throw Error("Schematic save failed");
const disk=await eda.sch_SourceDocument.waitForPersistReady({projectId:project.uuid,timeoutMs:30000});
if (!disk.ok) throw Error("Schematic persistence failed");
await settle();
if (await read(eda.sch_ManufactureData)!==after) throw Error("Schematic R1 unchanged");
await openDoc(pcb);
if(!await eda.pcb_Document.importChanges(sch,true)) throw Error("PCB synchronization failed");
if(!await eda.pcb_Document.save()) throw Error("PCB save failed");
if (await read(eda.pcb_ManufactureData)!==after) throw Error("PCB R1 unchanged");
return {before,after};
