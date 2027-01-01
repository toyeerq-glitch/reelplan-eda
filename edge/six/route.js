// Applied to a disposable, hash-checked copy of the ED-01A unrouted teaching board.
const { pcb } = __CLI__.args;
const editor = eda.dmt_EditorControl;
const layer = eda.pcb_Layer,
  line = eda.pcb_PrimitiveLine,
  pour = eda.pcb_PrimitivePour;
const need = (ok, s) => {
  if (!ok) throw Error(s);
};
const boards = await eda.dmt_Pcb.getAllPcbsInfo();
need(boards.length === 1 && pcb === boards[0].uuid, 'Unexpected target');
const tab = await editor.openDocument(pcb);
need(
  tab && (await editor.activateDocument(tab)) && (await editor.waitForDocumentReady(tab, 30000)),
  'Not ready',
);
const live = async () =>
  (await layer.getAllLayers())
    .filter((x) => x.type === 'SIGNAL' && x.layerStatus === 1)
    .map((l) => l.id);
need(
  (await live()).length === 2 && !(await line.getAll()).length && !(await pour.getAll()).length,
  'Not a blank layout',
);
const four = layerCount === 4;
need(four || layerCount === 6, 'Unexpected number of layers');
need(await layer.setTheNumberOfCopperLayers(layerCount), 'Layer change failed');
const ids = await live();
need(
  ids.length === layerCount &&
    (four ? [1, 15, 16, 2] : [1, 15, 16, 17, 18, 2]).every((x) => ids.includes(x)),
  'bad layers ' + JSON.stringify(ids),
);
for (const [id, name] of four
  ? [
      [15, 'L2_GND'],
      [16, 'L3_3V3'],
    ]
  : [
      [15, 'L2_GND'],
      [16, 'L3_KEY_A'],
      [17, 'L4_3V3'],
      [18, 'L5_GND'],
    ]) {
  need(await layer.modifyLayer(id, { name }), 'Layer name failed ' + id);
}
const stack = await layer.getStackup();
for (const [net, ...args] of lines) {
  const target = { SCL: 1, SDA: 1, KEY_A: four ? 1 : 16, KEY_B: 2 }[net];
  need(target && (await line.create(net, target, ...args, false)), 'Trace ' + net);
}
for (const [id, net] of four
  ? [
      [15, 'GND'],
      [16, '3V3'],
    ]
  : [
      [15, 'GND'],
      [17, '3V3'],
      [18, 'GND'],
    ]) {
  const region = eda.pcb_MathPolygon.createPolygon(['R', 24, 2176, 2952, 2152, 0, 0]);
  const contour = await pour.create(
    net,
    id,
    region,
    'solid',
    false,
    'ED ' + net + ' ' + id,
    0,
    10,
    false,
  );
  const key = contour?.getState_PrimitiveId();
  need(key && contour.getState_Net() === net && contour.getState_Layer() === id, 'Bad plane ' + id);
  const fill = await (await pour.get(key)).rebuildCopperRegion();
  need(fill?.getState_PourPrimitiveId() === key, 'Missing copper ' + id);
}
need(await eda.pcb_Document.save(), 'Save failed');
const drc = await eda.pcb_Drc.check(true, false, true);
const rat = await eda.pcb_Document.getRatlines();
return {
  stack,
  rat: rat.total,
  errors: drc.length,
  details: drc.slice(0, 2),
  lines: (await line.getAll()).length,
};
