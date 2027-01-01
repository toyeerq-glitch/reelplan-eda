// Acceptance harness ONLY. Its Python caller creates a new disposable headless CLI copy.
// The installed extension itself has no route, delete or auto-repair action.
const dc = eda.dmt_EditorControl,
  line = eda.pcb_PrimitiveLine,
  pour = eda.pcb_PrimitivePour;
const { pcb, pauseAtWrong, correction } = __CLI__.args;
// A live model trial may pause after the deliberately incorrect learner edit.
// Only resume the exact saved snapshot and the two lines that this trial added.

const must = (ok, msg) => {
  if (!ok) throw Error(msg);
};
must(
  (!pauseAtWrong && !correction) || (count === 6 && !(pauseAtWrong && correction)),
  'Invalid trial stage'
);
const docs = await eda.dmt_Pcb.getAllPcbsInfo();
must(docs.length === 1 && docs[0].uuid === pcb, 'Unexpected PCB');
const tab = await dc.openDocument(pcb);
must(
  tab &&
    (await dc.activateDocument(tab)) &&
    (await dc.waitForDocumentReady(tab, 30000)) &&
    (await eda.pcb_Document.zoomToBoardOutline()),
  'PCB not ready'
);
const active = async () =>
  must((await eda.dmt_SelectControl.getCurrentDocumentInfo())?.uuid === pcb, 'Switched board');
const read = async (state) => {
  await active();
  const r = await checkTask({ layers: String(count) });
  must(
    r.liveCheck &&
      r.exercise === count &&
      r.version === version &&
      r.designWritten === false &&
      r.releaseAuthorized === false,
    'Not a live exercise: ' + JSON.stringify(r).slice(0, 220)
  );
  must(await eda.pcb_Document.zoomToBoardOutline(), 'Cannot fit board');
  await active();
  const img = await dc.getCurrentRenderedAreaImage(tab);
  must(img?.size > 1000, 'Missing board image');
  const screenshot = await new Promise((ok, fail) => {
    const f = new FileReader();
    f.onload = () => ok(f.result.split(',')[1]);
    f.onerror = () => fail(Error('Screenshot error'));
    f.readAsDataURL(img);
  });
  return { state, summary: r, screenshot };
};
if (readOnly) return { steps: [await read('reopened')] };
const first = await read('before');
const before = first.summary;
must(
  (correction
    ? before.reason === 'LAYER_HOLD' &&
      before.snapshot === correction.snapshot &&
      !before.ratlines &&
      !before.pcbDrcGroups
    : before.reason === 'WORK_PENDING' && before.ratlines > 0) &&
    before.padsMatched === 58 &&
    !before.exercisePassed &&
    before.stack.rightCopy,
  'Not an unmodified task: ' +
    JSON.stringify([before.reason, before.headline, before.next, before.issues?.slice(-2)])
);
const steps = [first];
async function trace(net, layer, points) {
  const ids = [];
  for (let i = 1; i < points.length; i++) {
    await active();
    const item = await line.create(net, layer, ...points[i - 1], ...points[i], 14, false);
    must(
      item && item.getState_Net() === net && item.getState_Layer() === layer,
      'Cannot add a segment'
    );
    ids.push(item.getState_PrimitiveId());
  }
  return ids;
}
if (count === 2) {
  // Route the diagonal first, unlike the reference. Other legitimate paths are accepted too.
  await trace('SDA', 1, [
    [2190, 1810],
    [2290, 1910],
    [2290, 2010],
  ]);
} else if (count === 4) {
  const rect = eda.pcb_MathPolygon.createPolygon(['R', 30, 2170, 2940, 2140, 0, 0]);
  await active();
  const c = await pour.create('3V3', 16, rect, 'solid', false, 'L3 practice', 0, 10, false);
  const id = c?.getState_PrimitiveId();
  must(id && c.getState_Net() === '3V3' && c.getState_Layer() === 16, 'Wrong plane');
  const filled = await (await pour.get(id)).rebuildCopperRegion();
  must(filled?.getState_PourPrimitiveId() === id, 'No associated fill');
} else if (count === 6) {
  const key = [
    [930, 340],
    [1293, 340],
    [1472, 519],
  ];
  let ids;
  if (!correction) {
    ids = await trace('KEY_A', 1, key);
    must(await eda.pcb_Document.save(), 'Wrong-layer save failed');
    const wrong = await read('wrong-layer');
    steps.push(wrong);
    must(
      wrong.summary.reason === 'LAYER_HOLD' &&
        !wrong.summary.exercisePassed &&
        wrong.summary.ratlines === 0 &&
        wrong.summary.pcbDrcGroups === 0,
      'Unexpected wrong-layer result: ' +
        JSON.stringify([
          wrong.summary.reason,
          wrong.summary.ratlines,
          wrong.summary.pcbDrcGroups,
          wrong.summary.next,
        ])
    );
    if (pauseAtWrong) return { steps, correction: { snapshot: wrong.summary.snapshot, ids } };
  } else {
    ids = correction.ids;
    const extra = (await line.getAll()).filter(
      (l) => l.getState_Net() === 'KEY_A' && l.getState_Layer() === 1
    );
    must(
      Array.isArray(ids) &&
        ids.length === 2 &&
        new Set(ids).size === 2 &&
        extra.length === 2 &&
        extra.every((l) => ids.includes(l.getState_PrimitiveId())),
      'Only test-created KEY_A traces can be removed'
    );
  }
  await active();
  must(await line.delete(ids), 'Could not undo the test traces');
  // Three strokes instead of the two reference strokes.
  await trace('KEY_A', 16, [
    [930, 340],
    [1090, 340],
    [1269, 519],
    [1472, 519],
  ]);
} else throw Error('Unsupported exercise');
must(await eda.pcb_Document.save(), 'Save failed');
const last = await read('after');
steps.push(last);
must(
  last.summary.document === before.document && last.summary.snapshot !== before.snapshot,
  'No change or another PCB'
);
must(
  last.summary.reason === 'TASK_CHECKED' && last.summary.exercisePassed,
  'Correction failed: ' +
    JSON.stringify([
      last.summary.reason,
      last.summary.next,
      last.summary.issues?.slice(-3),
      last.summary.stack.layersUsed,
    ])
);
return { steps };
