import {
  installAll,
  boardCheck,
  pick,
  checkScreen,
  assessExercise,
  pickTask,
} from './edge-tools.js';
import { capture, locate } from './eda.js';
import { followPractice } from './task-history.js';
let pending, registrations;
async function showPanel(request = { page: 'start' }) {
  pending = request;
  const ok = await eda.sys_IFrame.openIFrame('/iframe/index.html', 1080, 696, 'edgeDeskStart', {
    title: 'EdgeDesk · 新手 PCB 设计助教',
    grayscaleMask: false,
    maximizeButton: true,
    minimizeButton: true,
  });
  if (!ok) throw Error('没能打开，若已有 EdgeDesk 窗口，请先关闭再试。');
  // The startup handler and a menu handler may be evaluated in separate contexts.
  // Queue one request only when the editor actually opens the window.
  eda.sys_MessageBus.push?.('edgedesk.launch.v1', { sent: Date.now(), request });
  return true;
}
function startup() {
  if (!registrations)
    registrations = (async () => {
      const rpc = eda.sys_MessageBus;
      rpc.rpcService('edgedesk.start.v1', () => pending || { page: 'start' });
      rpc.rpcService('edgedesk.check.v1', async (p) => (await boardCheck(eda, p)).summary);
      rpc.rpcService('edgedesk.pick.v1', (p) => pick(eda, p));
      const remember = followPractice();
      rpc.rpcService('edgedesk.exercise.v1', async (p) => remember(await assessExercise(eda, p)));
      rpc.rpcService('edgedesk.focus.v1', (p) => pickTask(eda, p));
      rpc.rpcService('edgedesk.screen.v1', (p) => checkScreen(eda, p));
      rpc.rpcService('reelplan.read.v1', async () => ({
        record: await capture(eda),
        request: pending?.request,
      }));
      rpc.rpcService('reelplan.locate.v1', (p) => locate(eda, p));
      rpc.rpcService('reelplan.state.v1', async () => ({
        snapshot: (await capture(eda, { geometry: false })).snapshot,
      }));
      return installAll(eda, showPanel);
    })().catch((e) => {
      registrations = null;
      throw e;
    });
  return registrations;
}
export async function activate() {
  return startup();
}
async function launch(page) {
  try {
    await startup();
    return await showPanel({ page });
  } catch (e) {
    await eda.sys_Dialog.showInformationMessage(String(e.message || e), 'EdgeDesk');
    return false;
  }
}
export async function openInspector() {
  try {
    await startup();
    const ok = await eda.sys_IFrame.openIFrame(
      '/iframe/inspector.html',
      438,
      656,
      'edgeDeskInspector',
      {
        title: 'EdgeDesk · 新手自检',
        grayscaleMask: false,
        maximizeButton: true,
        minimizeButton: true,
      }
    );
    if (!ok) throw Error('自检窗口未能打开。若已打开，请回到已有窗口。');
    return true;
  } catch (e) {
    await eda.sys_Dialog.showInformationMessage(String(e.message || e), 'EdgeDesk');
    return false;
  }
}
export const openDesk = () => launch('desk');
export const openWorkshop = () => launch('work');
export const openStarter = () => launch('learn');
export const openDesigner = () => launch('start');
export const openReview = () => launch('assembly');
export const openCheck = () => launch('check');
export async function about() {
  const r = await startup();
  return eda.sys_Dialog.showInformationMessage(
    'EdgeDesk · 新手 PCB 设计助教\n\n' +
      'external.edgedesk  ·  ' +
      r.tools.join('   ') +
      '\nexternal.reelplan  ·  ' +
      r.assembly.tools.join('   ') +
      '\n\n先确定实物针脚和布局，再导出工程。不会修改当前板，也不会下单。',
    'EdgeDesk ' + r.version
  );
}
