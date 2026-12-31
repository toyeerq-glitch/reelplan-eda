import { mountDesk } from './desk.js';

function save(raw, name, type) {
  const a = document.createElement('a');
  a.download = name;
  a.href = URL.createObjectURL(new Blob([raw], { type }));
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 9000);
}
mountDesk(document.getElementById('infoDesk'), {
  save,
  carrier: JSON.parse(document.getElementById('carrier-kit').textContent),
});
document.body.dataset.ready = 'true';
