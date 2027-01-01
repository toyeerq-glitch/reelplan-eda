"use strict";
(() => {
  const labels = {
    before: ["从主控到按键还差一段。原有短线在第三层，先看看它的属性。","补线前的六层练习画布"],
    "wrong-layer": ["新增长线走在顶层，原有短线仍在第三层。接通了，还需要改层。","接到顶层后的专业版画布"],
    after: ["新增长线与原有短线都在 L3。现在保存作业，关闭练习窗口，再打开同一份工程。","改回第三层后的专业版画布"],
    reopened: ["新会话的文档标识与工程快照均和修改后相同。读数一致，这次修改保留下来了。","保存重开后的专业版画布"]
  };
  const buttons = [...document.querySelectorAll("button[data-stage]")];
  function choose(stage) {
    const record = exerciseSix[stage];
    if (!record || !Object.hasOwn(labels,stage)) return;
    for (const button of buttons) {
      button.setAttribute("aria-pressed", String(button.dataset.stage === stage));
    }
    for (const key of ["wire", "drc", "layers", "pads", "reason"]) {
      document.getElementById(key).textContent = record[key];
    }
    document.querySelector(".proof-copy").dataset.ok = String(record.ok);
    document.getElementById("finding").textContent = labels[stage][0];
    const image = document.getElementById("board");
    image.alt = labels[stage][1];
    image.src = "media/edgedesk/" + stage + ".png";
    document.getElementById("source").href = "https://github.com/toyeerq-glitch/reelplan-eda/blob/main/edge/acceptance/hands_on/6/" + stage + ".json";
  }
  for (const button of buttons) button.addEventListener("click", () => choose(button.dataset.stage));
  choose("wrong-layer");
})();
