import test from 'node:test';
import assert from 'node:assert/strict';
import JSZip from 'jszip';
import { collect } from '../assets.mjs';
import { portableProject } from '../ui/portable.js';
import { receipt, boardSource } from '../ui/export.js';
import { defaults } from '../src/intent.js';
import { checkSavedBoard } from '../src/self-check.js';

const assets = await collect();
const profile = { ...defaults, tag: 'LAB-01', icon: 'sprout' };
const labels = { GV: 'GND VCC SCL SDA', VG: 'VCC GND SCL SDA' };
function choose(order, stage) {
  const r = { profile, order, compatible: true };
  if (stage === 'routed') Object.assign(r, { accept: true, reviewId: receipt(r, assets) });
  return r;
}
async function opened(p) {
  const z = await JSZip.loadAsync(p.bytes, { checkCRC32: true });
  const stream = p.title + '.epru';
  assert.deepEqual(Object.keys(z.files).sort(), [stream, 'project2.json'].sort());
  const project = JSON.parse(await z.file('project2.json').async('string'));
  assert.equal(p.title, project.title);
  assert.equal(p.filename, project.title + '.epro2');
  const raw = await z.file(stream).async('string');
  assert.doesNotMatch(raw, /ownerUuid|ownerUUID|[a-z]:\\|@gmail|profilePath|CIRCUITPY/i);
  assert.match(raw, /"text":"LAB-01"/);
  const rows = raw.trim().split('\n').map(x => x.slice(0,-1).split('||').map(v=>v?JSON.parse(v):null));
  const docs = rows.filter(([h]) => h.type === 'DOCHEAD').map(([,b])=>b);
  for (const kind of ['SCH','SCH_PAGE','PCB','BOARD','CONFIG']) {
    assert.equal(docs.filter(d=>d.docType===kind).length, 1);
  }
  assert.equal(docs.filter(d=>d.docType==='FOOTPRINT').length,5);
  assert.ok(docs.every(d => Object.keys(d.user).length===0));
  // Regression from 4.1.140 desktop ImportDocument. C1 must remain pin 1 = 3V3.
  const part = rows.find(([h,b])=>h.type==='COMPONENT' && b.x===930 && b.rotation===270 && b.y===-630);
  assert.ok(part);
  assert.equal(part[1].yAxisDirection,undefined);
  return raw;
}
for (const stage of ['practice','routed','layout']) {
  for (const order of stage==='practice'?['GV']:['GV','VG']) {
    test('Pro portable, ' + stage + ', ' + order, async () => {
      const input = stage === 'practice' ? {profile} : choose(order,stage);
      const p=await portableProject(input,assets,stage);
      const raw=await opened(p);
      assert.equal(p.traces, stage==='routed'?(order==='GV'?53:54):0);
      assert.equal(p.hardwareTested,false);
      assert.equal(p.releaseAuthorized,false);
      const check=checkSavedBoard(raw,await boardSource(assets,order),labels[order]);
      assert.equal(check.matched,58);
      assert.equal(check.code,stage==='routed'?'FILE_MATCH':'LAYOUT_ONLY');
      const other=order==='GV'?'VG':'GV';
      const wrong=checkSavedBoard(raw,await boardSource(assets,other),labels[other]);
      assert.equal(wrong.matched,56);
      assert.equal(wrong.code,'POWER_HOLD');
    });
  }
}
test('Unconfirmed inputs cannot become a routed board or an unauthorized profile',async()=>{
  for(const input of [{order:'GV'},{accept:true},{advanced:true},{compatible:true}]){
    await assert.rejects(portableProject({profile,...input},assets,'practice'),/不继承/);
  }
  await assert.rejects(portableProject({profile:{...profile,tag:'../name'}},assets,'practice'),/丝印/);
  await assert.rejects(portableProject({profile},assets,'routed'),/确认/);
  const request=choose('GV','routed');
  for(const changed of [{accept:false},{profile:{...profile,name:'替换'}},{order:'VG'}]){
    await assert.rejects(portableProject({...request,...changed},assets,'routed'),/本人核对/);
  }
  const local = { ...assets, layouts:{...assets.layouts,GV:{}} };
  await assert.rejects(portableProject({profile},local,'practice'),/不符/);
});
