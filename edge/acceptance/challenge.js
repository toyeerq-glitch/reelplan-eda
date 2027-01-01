// Validation only. The caller supplies a generated, isolated project, never a user's board.
const { pcb } = __CLI__.args;
const control = eda.dmt_EditorControl,
  lines = eda.pcb_PrimitiveLine;
function ensure(ok, why) {
  if (!ok) throw Error(why);
}
const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
ensure(pcbs.length === 1 && pcbs[0].uuid === pcb, 'Unexpected PCB');
const tab = await control.openDocument(pcb);
ensure(
  tab && (await control.activateDocument(tab)) && (await control.waitForDocumentReady(tab, 30000)),
  'Not ready'
);
async function active() {
  ensure((await eda.dmt_SelectControl.getCurrentDocumentInfo())?.uuid === pcb, 'Board switched');
}
await active();
const first = await check({ layers: String(count) });
ensure(
  first.liveCheck &&
    first.version === version &&
    first.exercise === count &&
    first.stack.rightCopy &&
    first.padsMatched === 58 &&
    !first.exercisePassed &&
    first.ratlines === (count === 4 ? 4 : 1) &&
    first.reason === (mode === 'profile' ? 'PROFILE_HOLD' : 'WORK_PENDING'),
  'Unexpected starting state ' + JSON.stringify([first.reason, first.next, first.stack.unsupported])
);
async function segment(net, layer, x, y, u, v, w = 14) {
  await active();
  const part = await lines.create(net, layer, x, y, u, v, w, false);
  ensure(part && part.getState_Layer() === layer && part.getState_Net() === net, 'Could not draw');
}
if (count === 6 && mode === 'spur') {
  await segment('KEY_A', 16, 930, 340, 1293, 340);
  await segment('KEY_A', 16, 1293, 340, 1472, 519);
  await segment('KEY_A', 16, 1293, 340, 1293, 455);
} else if (count === 2 && ['thin', 'profile'].includes(mode)) {
  const width = mode === 'thin' ? 8 : 14;
  await segment('SDA', 1, 2190, 1810, 2290, 1910, width);
  await segment('SDA', 1, 2290, 1910, 2290, 2010, width);
} else if (count === 4 && ['partial', 'narrow', 'clean'].includes(mode)) {
  const points =
    mode === 'partial'
      ? ['R', 40, 2160, 2100, 2100, 0, 0]
      : mode === 'clean'
        ? ['R', 40, 2160, 2920, 2100, 0, 0]
        : [
            850,
            1670,
            'L',
            2660,
            1670,
            2660,
            2080,
            2520,
            2080,
            2520,
            1800,
            2055,
            1800,
            2055,
            1870,
            1925,
            1870,
            1925,
            1800,
            1380,
            1800,
            1380,
            2080,
            1240,
            2080,
            1240,
            1800,
            850,
            1800,
            850,
            1670,
          ];
  await active();
  const area = eda.pcb_MathPolygon.createPolygon(points);
  const layer = eda.pcb_PrimitivePour;
  const c = await layer.create('3V3', 16, area, 'solid', false, 'EDU-04 validation', 0, 10, false);
  const id = c?.getState_PrimitiveId();
  ensure(id && c.getState_Layer() === 16 && c.getState_Net() === '3V3', 'Cannot draw test plane');
  await active();
  ensure(
    (await (await layer.get(id)).rebuildCopperRegion())?.getState_PourPrimitiveId() === id,
    'No pour'
  );
} else throw Error('Unknown experiment');
await active();
ensure(await eda.pcb_Document.save(), 'Not saved');
const result = await check({ layers: String(count) });
ensure(
  first.document === result.document && first.snapshot !== result.snapshot,
  'Same measurement or changed PCB'
);
await active();
ensure(await eda.pcb_Document.zoomToBoardOutline(), 'Fit failed');
const image = await control.getCurrentRenderedAreaImage(tab);
const screenshot = await new Promise((ok, fail) => {
  const f = new FileReader();
  f.onload = () => ok(f.result.split(',')[1]);
  f.onerror = () => fail(Error('read image failed'));
  f.readAsDataURL(image);
});
return { first: first.snapshot, result, screenshot };
