"use strict";
(() => {
  if (typeof exerciseSix === "undefined") return;

  const stageMeta = {
    before: {
      finding: "主控 U1.22 到按键 SW1.1 还差一段。先选中 SW1.1 到 SW1.2 的短线，看看它在哪一层。",
      alt: "补线前的六层练习画布",
      cue: "按键还有 1 条飞线"
    },
    "wrong-layer": {
      finding: "U1.22 到 SW1.1 的新线在顶层，按键原有的短线在第三层。本题要求整条 KEY_A 都走 L3。",
      alt: "接到顶层后的专业版画布",
      cue: "红线落在 L1 顶层"
    },
    after: {
      finding: "新增长线与原有短线都在 L3。现在保存作业，关闭练习窗口，再打开同一份工程。",
      alt: "改回第三层后的专业版画布",
      cue: "顶层红线已移至 L3"
    },
    reopened: {
      finding: "新会话的文档标识与工程快照均和修改后相同。读数一致，这次修改保留下来了。",
      alt: "保存重开后的专业版画布",
      cue: "重开复查与改后一致"
    }
  };

  const buttons = [...document.querySelectorAll("button[data-stage]")];
  const proofCopy = document.querySelector(".proof-copy");
  const stackup = document.getElementById("stackup");
  const layerRows = stackup ? [...stackup.querySelectorAll(".layer-row[data-layer]")] : [];
  const board = document.getElementById("board");
  const boardCue = document.getElementById("board-cue");
  const stageFile = document.getElementById("stage-file");
  const source = document.getElementById("source");
  const finding = document.getElementById("finding");

  function updateStackup(stage, record) {
    if (!stackup) return;
    const activeLayers = String(record.layers || "")
      .split("+")
      .map((item) => item.trim())
      .filter(Boolean);
    const hasL1 = activeLayers.includes("L1");
    const hasL3 = activeLayers.includes("L3");
    stackup.dataset.split = String(!record.ok && hasL1 && hasL3);

    for (const row of layerRows) {
      const layer = row.dataset.layer;
      const status = row.querySelector(".layer-status");
      let state = "idle";
      let note = "—";

      if (layer === "L1" && hasL1 && !record.ok) {
        state = "fault";
        note = "错层 · 需改";
      } else if (layer === "L3" && hasL3) {
        if (record.ok) {
          state = "ok";
          note = stage === "reopened" ? "重开一致" : "全程在 L3";
        } else if (Number(record.wire) > 0) {
          state = "partial-open";
          note = "短线 · 缺段";
        } else {
          state = "partial-split";
          note = "原有短线";
        }
      } else if (activeLayers.includes(layer) && !record.ok) {
        state = "fault";
        note = "错层 · 需改";
      }

      row.dataset.state = state;
      if (status) status.textContent = note;
    }
  }

  function choose(stage) {
    const record = exerciseSix[stage];
    if (!record || !Object.hasOwn(stageMeta, stage)) return;
    const meta = stageMeta[stage];

    for (const button of buttons) {
      button.setAttribute("aria-pressed", String(button.dataset.stage === stage));
    }

    for (const key of ["wire", "drc", "layers", "pads", "reason"]) {
      const node = document.getElementById(key);
      if (node) node.textContent = record[key];
    }

    if (proofCopy) {
      proofCopy.dataset.stage = stage;
      proofCopy.dataset.ok = String(Boolean(record.ok));
    }

    if (finding) finding.textContent = meta.finding;
    if (board) {
      board.alt = meta.alt;
      board.src = "media/edgedesk/" + stage + ".png";
      document.getElementById("board-full").href = board.getAttribute("src");
    }
    if (boardCue) {
      boardCue.textContent = meta.cue;
      boardCue.dataset.ok = String(Boolean(record.ok));
    }
    if (stageFile) stageFile.textContent = stage + ".json";
    if (source) {
      source.href = "https://github.com/toyeerq-glitch/reelplan-eda/blob/main/edge/acceptance/hands_on/6/" + stage + ".json";
    }

    updateStackup(stage, record);
  }

  for (const [index, button] of buttons.entries()) {
    button.addEventListener("click", () => choose(button.dataset.stage));
    button.addEventListener("keydown", (event) => {
      let next = -1;
      if (event.key === "ArrowRight") next = (index + 1) % buttons.length;
      if (event.key === "ArrowLeft") next = (index - 1 + buttons.length) % buttons.length;
      if (event.key === "Home") next = 0;
      if (event.key === "End") next = buttons.length - 1;
      if (next === -1) return;
      event.preventDefault();
      buttons[next].focus();
      choose(buttons[next].dataset.stage);
    });
  }

  choose("wrong-layer");
  document.querySelector(".console-bar").hidden = false;
})();
