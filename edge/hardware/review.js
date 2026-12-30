// Read-only review of one freshly reopened copy. No file paths or owner data leave the client.
const { page, pcb, sch } = __CLI__.args;
const editor = eda.dmt_EditorControl;
const [schematic] = await eda.dmt_Schematic.getAllSchematicsInfo();
const [board] = await eda.dmt_Pcb.getAllPcbsInfo();
if (sch !== schematic?.uuid || page !== schematic.page?.[0]?.uuid || pcb !== board?.uuid) {
  throw Error('The open project does not match the requested example');
}

async function activate(id) {
  const tab = await editor.openDocument(id);
  if (
    !tab ||
    !(await editor.activateDocument(tab)) ||
    !(await editor.waitForDocumentReady(tab, 30000))
  ) {
    throw Error('Cannot open the expected document');
  }
  return tab;
}

async function netlist(api) {
  const file = await api.getNetlistFile('EdgeDesk', 'JLCEDA');
  const data = JSON.parse((await file.text()).replace(/^\uFEFF/, ''));
  const components = {};
  for (const { props, pinInfoMap } of Object.values(data.components)) {
    const ref = props.Designator;
    if (!ref || Object.hasOwn(components, ref)) throw Error('Missing or duplicate designator');
    components[ref] = {
      footprint: props.FootprintName,
      value: props.Value,
      sku: props['Supplier Part'],
      intoBom: props['Add into BOM'],
      supplier: props.Supplier,
      pins: Object.fromEntries(Object.entries(pinInfoMap).map(([n, pin]) => [n, pin.net])),
    };
  }
  return components;
}

function encode(blob) {
  if (!blob?.size) throw Error('No file returned');
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(Error('Cannot read export'));
    reader.onload = () => resolve(reader.result.split(',')[1]);
    reader.readAsDataURL(blob);
  });
}

await activate(page);
const state = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 30000 });
if (!state.ok) throw Error('Schematic not ready');
const schDrc = await eda.sch_Drc.check(true, false, true);
const schNet = await netlist(eda.sch_ManufactureData);
const schPrint = await encode(await eda.sch_ManufactureData.getPngFile('EdgeDesk', { width: 2100 }));

const tab = await activate(pcb);
if (!(await eda.pcb_Document.zoomToBoardOutline())) throw Error('No board outline');
const pcbDrc = await eda.pcb_Drc.check(true, false, true);
const pcbNet = await netlist(eda.pcb_ManufactureData);
const rat = await eda.pcb_Document.getRatlines();
const pours = (await eda.pcb_PrimitivePour.getAll()).map((p) => [
  p.getState_PrimitiveId(),
  p.getState_Net(),
  p.getState_Layer(),
]);
const copper = (await eda.pcb_PrimitivePoured.getAll()).map((c) => c.getState_PourPrimitiveId());
async function readArtwork() {
  async function refresh(api, listed) {
    const items = [];
    for (let i = 0; i < listed.length; i += 20) {
      const group = await Promise.all(
        listed.slice(i, i + 20).map((p) => api.get(p.getState_PrimitiveId()))
      );
      items.push(...group.filter((p) => p && p.getState_Layer() === 3));
    }
    return items;
  }
  const ink = eda.pcb_PrimitivePolyline,
    letters = eda.pcb_PrimitiveString;
  const tags = (await refresh(letters, await letters.getAll(3))).map((p) => [
    p.getState_X(),
    p.getState_Y(),
    p.getState_Text(),
    p.getState_Rotation(),
    p.getState_Mirror(),
  ]);
  const marks = (await refresh(ink, await ink.getAll(undefined, 3))).map((p) => [
    p.getState_LineWidth(),
    p.getState_Polygon().getSource(),
  ]);
  return { tags, marks };
}
const padInfo = {};
for (const part of await eda.pcb_PrimitiveComponent.getAll()) {
  const ref = part.getState_Designator();
  if (!ref || Object.hasOwn(padInfo, ref)) throw Error('Duplicate designator in PCB geometry');
  padInfo[ref] = (await part.getAllPins()).map((p) => [
    String(p.getState_PadNumber()),
    p.getState_X(),
    p.getState_Y(),
    p.getState_Net(),
    p.getState_Pad(),
    p.getState_Hole(),
    p.getState_Layer(),
    p.getState_Rotation(),
  ]);
}
const graphics = await readArtwork();
const artwork = {
  tags: graphics.tags.filter(([x, y]) => x === 230 && y === 60),
  marks: graphics.marks.filter(([w]) => w === 14).map(([, path]) => path),
};
const bom = await encode(await eda.pcb_ManufactureData.getBomFile('EdgeDesk', 'csv'));
const pnp = await encode(await eda.pcb_ManufactureData.getPickAndPlaceFile('EdgeDesk.tsv', 'csv', 'mm'));
const pcbImage = await encode(await editor.getCurrentRenderedAreaImage(tab));

const previewTab = await editor.openPcb2DPreview(tab);
if (!previewTab || !(await editor.waitForDocumentReady(previewTab, 30000))) throw Error('No 2D preview');
const preview = await encode(await editor.getCurrentRenderedAreaImage(previewTab));
return {
  padInfo,
  artwork,
  schNet,
  pcbNet,
  schDrc,
  pcbDrc,
  rat,
  pours,
  copper,
  bom,
  pnp,
  pcbImage,
  schPrint,
  preview,
};
