"use strict";

const film = document.querySelector("#film");
const chapters = Array.from(document.querySelectorAll("#chapters button"));
const playback = document.querySelector("#playback");

function highlight(t) {
  const selected = chapters.filter(b => Number(b.dataset.time) <= t).pop();
  chapters.forEach(b => {
    if (b === selected) b.setAttribute("aria-current", "time");
    else b.removeAttribute("aria-current");
  });
}

function seekTo(seconds, play) {
  if (film.error) {
    playback.hidden = false;
    return;
  }
  const seek = () => {
    film.currentTime = seconds;
    highlight(seconds);
  };
  if (film.readyState) seek();
  else {
    film.addEventListener("loadedmetadata", seek, {once:true});
    if (!play) film.load();
  }
  if (play) {
    const rect = film.getBoundingClientRect();
    if (rect.top < 0 || rect.bottom > window.innerHeight) film.scrollIntoView({block:"center"});
    film.play().catch(() => { if (film.error) playback.hidden = false; });
  }
}

film.addEventListener("error", () => { playback.hidden = false; });
film.addEventListener("timeupdate", () => highlight(film.currentTime));
chapters.forEach(btn => btn.addEventListener("click", () => seekTo(Number(btn.dataset.time), true)));
const at = Number(new URLSearchParams(location.search).get("t"));
highlight(0);
if (Number.isFinite(at) && at > 0 && at < 202.5) seekTo(at, false);

// 从 gap/comparison.json 原样选取两种策略的总装入数与前两步。tools/check_demo.py 逐项核对。
const plans = {"multistart":{"loads":6,"steps":[{"job":"P","keep":[],"unload":[],"load":[{"slot":1,"part":"B"},{"slot":2,"part":"D"}],"after":[{"slot":1,"part":"B"},{"slot":2,"part":"D"}]},{"job":"S","keep":[],"unload":[{"slot":1,"part":"B"},{"slot":2,"part":"D"}],"load":[{"slot":1,"part":"D"},{"slot":2,"part":"W"}],"after":[{"slot":1,"part":"D"},{"slot":2,"part":"W"}]}]},"joint":{"loads":5,"steps":[{"job":"P","keep":[],"unload":[],"load":[{"slot":1,"part":"B"},{"slot":3,"part":"D"}],"after":[{"slot":1,"part":"B"},{"slot":3,"part":"D"}]},{"job":"S","keep":[{"slot":3,"part":"D"}],"unload":[{"slot":1,"part":"B"}],"load":[{"slot":1,"part":"W"}],"after":[{"slot":1,"part":"W"},{"slot":3,"part":"D"}]}]}};

const banks = document.querySelector("#banks");
const steps = document.querySelectorAll("#switch button");

function element(tag, name, content) {
  const el = document.createElement(tag);
  if (name) el.className = name;
  if (content !== undefined) el.textContent = content;
  return el;
}

function comparison(n) {
  steps.forEach(b => b.setAttribute("aria-pressed", String(Number(b.dataset.step) === n)));
  banks.replaceChildren();
  for (const [key, plan] of Object.entries(plans)) {
    const joint = key === "joint";
    const step = plan.steps[n];
    const sheet = element("div", "sheet");
    const title = element("div", "sheet-title");
    title.append(element("strong", "", joint ? "联合排程" : "多起点贪心"),
      element("span", "", "四单共装入 " + plan.loads + " 次"));
    const rack = element("div", "feeder");
    for (let i=1; i<=3; i++) {
      const record = step.after.find(a => a.slot === i);
      const part = record ? record.part : "";
      const wide = part === "W";
      const name = wide ? "wide" : part === "D" ? "focus" : part ? "" : "blank";
      const slot = element("div", "slot " + name);
      slot.append(element("span", "", part || "–"),
        element("small", "", "槽 " + i + (wide ? "、" + (i+1) : "") + (part ? "" : " · 空")));
      rack.append(slot);
      if (wide) i++;
    }
    const actions = [
      ["卸", step.unload], ["保留", step.keep], ["装", step.load]
    ].filter(entry => entry[1].length).map(([name, items]) =>
      name + " " + items.map(e => e.part + "（槽 " + e.slot + "）").join("、"));
    sheet.append(title, rack, element("p", "", step.job + " 单　" + actions.join("，")));
    banks.append(sheet);
  }
}
steps.forEach(b => b.addEventListener("click", () => comparison(Number(b.dataset.step))));
comparison(0);

const copy = document.querySelector("#copy");
const command = document.querySelector("#cmd");
copy.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(command.textContent);
    copy.textContent = "已复制";
  } catch {
    const range = document.createRange();
    range.selectNodeContents(command);
    window.getSelection().removeAllRanges();
    window.getSelection().addRange(range);
    copy.textContent = "已选中，请手动复制";
  }
  setTimeout(() => { copy.textContent = "复制命令"; }, 2200);
});
