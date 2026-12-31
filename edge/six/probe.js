// Include after the editor has activated the PCB in hardware/review.js.
const stack = await eda.pcb_Layer.getStackup();
const activeLayers = (await eda.pcb_Layer.getAllLayers())
  .filter((i) => i.type === 'SIGNAL' && i.layerStatus === 1)
  .map((i) => i.id);
const lines = (await eda.pcb_PrimitiveLine.getAll()).map((x) => [
  x.getState_Layer(),
  x.getState_Net(),
]);
const gerber = await encode(
  await eda.pcb_ManufactureData.getGerberFile('EdgeDesk-Six', false, 'mm')
);
