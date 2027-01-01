(() => {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";
  const DIALOG_ID = "ed02-inspector";
  const BOARD_IMAGE_SRC = "media/harbor/ed-02.png";
  const DEFAULT_NET = "SCLK";

  const NET_META = {
    "3V3": {
      shortRole: "电源",
      title: "3.3 V 电源",
      layer: "top",
      layerLabel: "顶层走线",
      color: "#ff5559",
      trace: "#f2484c",
      ring: "#ffadb0",
      border: "rgba(255, 85, 89, 0.5)",
      soft: "rgba(255, 85, 89, 0.16)",
      desc: "J2.1 与 U1.36 在同一条 3.3 V 电源线上。去耦电容 C1 跨接在这条线和地之间。"
    },
    "GND": {
      shortRole: "底层地",
      title: "参考地（底层）",
      layer: "bottom",
      layerLabel: "底层走线 · 顶视",
      color: "#5cc8ff",
      trace: "#38b6ff",
      ring: "#b8e7ff",
      border: "rgba(92, 200, 255, 0.52)",
      soft: "rgba(92, 200, 255, 0.15)",
      desc: "这里从顶面看底层的地线。图中只高亮走线和焊盘，未展开整片接地铺铜。"
    },
    "SCLK": {
      shortRole: "时钟",
      title: "SPI 时钟",
      layer: "top",
      layerLabel: "顶层走线",
      color: "#00b8ff",
      trace: "#00a6eb",
      ring: "#a8eaff",
      border: "rgba(0, 184, 255, 0.52)",
      soft: "rgba(0, 184, 255, 0.15)",
      desc: "J2.3 连到 U1.14。屏幕按这根时钟线的节拍接收主控发来的数据。"
    },
    "MOSI": {
      shortRole: "数据",
      title: "SPI 数据",
      layer: "top",
      layerLabel: "顶层走线",
      color: "#18d493",
      trace: "#10bd80",
      ring: "#a6f4d8",
      border: "rgba(24, 212, 147, 0.5)",
      soft: "rgba(24, 212, 147, 0.15)",
      desc: "主控从 U1.15 向 J2.4 发送指令和显示数据。这份工程只驱动显示。"
    },
    "LCD_CS": {
      shortRole: "片选",
      title: "屏幕片选",
      layer: "top",
      layerLabel: "顶层走线",
      color: "#a78bfa",
      trace: "#906ef2",
      ring: "#ddd0ff",
      border: "rgba(167, 139, 250, 0.5)",
      soft: "rgba(167, 139, 250, 0.15)",
      desc: "J2.5 连到 U1.16。主控用这根片选线选中屏幕，开始一次 SPI 通信。"
    },
    "LCD_DC": {
      shortRole: "命令/数据",
      title: "命令 / 数据切换",
      layer: "top",
      layerLabel: "顶层走线",
      color: "#f59e0b",
      trace: "#e59000",
      ring: "#fde0a1",
      border: "rgba(245, 158, 11, 0.5)",
      soft: "rgba(245, 158, 11, 0.15)",
      desc: "J2.6 连到 U1.17。这根线告诉屏幕接下来传的是命令还是数据。"
    },
    "LCD_RST": {
      shortRole: "复位",
      title: "屏幕复位",
      layer: "top",
      layerLabel: "顶层走线",
      color: "#fb5a75",
      trace: "#e84864",
      ring: "#ffc2cd",
      border: "rgba(251, 90, 117, 0.5)",
      soft: "rgba(251, 90, 117, 0.15)",
      desc: "J2.7 连到 U1.19。屏幕初始化时，主控用这根线复位显示驱动。"
    },
    "LCD_BL": {
      shortRole: "背光",
      title: "背光控制",
      layer: "top",
      layerLabel: "顶层走线",
      color: "#eab308",
      trace: "#d9a200",
      ring: "#fef08a",
      border: "rgba(234, 179, 8, 0.5)",
      soft: "rgba(234, 179, 8, 0.15)",
      desc: "J2.8 连到 U1.20，用于控制背光。接线前请核对外屏模组的背光接口。"
    },
    "KEY_A": {
      shortRole: "按键 A",
      title: "按键 A（切页 / 确认）",
      layer: "top",
      layerLabel: "顶层走线",
      color: "#34d36a",
      trace: "#22bd58",
      ring: "#b2f5c8",
      border: "rgba(52, 211, 106, 0.5)",
      soft: "rgba(52, 211, 106, 0.15)",
      desc: "按键 SW1 连到 U1.22。彩屏固件把短按设为翻页，长按设为确认提醒。"
    },
    "KEY_B": {
      shortRole: "按键 B",
      title: "按键 B（模型 / 计时）",
      layer: "top",
      layerLabel: "顶层走线",
      color: "#4f9cff",
      trace: "#3b88f5",
      ring: "#bddaff",
      border: "rgba(79, 156, 255, 0.52)",
      soft: "rgba(79, 156, 255, 0.16)",
      desc: "按键 SW2 连到 U1.21。短按切换模型，长按开始或暂停工作计时。"
    }
  };

  let dialogEl = null;
  let boardImgEl = null;
  let svgActiveGroup = null;
  let stageLayerPillEl = null;
  let stageLayerTextEl = null;
  let detailCodeEl = null;
  let detailNameEl = null;
  let detailDescEl = null;
  let pinsCountEl = null;
  let pinsListEl = null;
  let netButtons = [];
  let activeNet = DEFAULT_NET;
  let imageLoadedOnce = false;
  let lastTriggerEl = null;

  function getNetsData() {
    if (typeof ed02Nets !== "undefined" && ed02Nets && typeof ed02Nets === "object") {
      return ed02Nets;
    }
    if (typeof window !== "undefined" && window.ed02Nets && typeof window.ed02Nets === "object") {
      return window.ed02Nets;
    }
    return null;
  }

  function svgEl(tag, attrs) {
    const el = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        el.setAttribute(k, String(v));
      }
    }
    return el;
  }

  function createCloseIcon() {
    const icon = svgEl("svg", {
      class: "inspect-close-icon",
      viewBox: "0 0 16 16",
      "aria-hidden": "true",
      focusable: "false"
    });
    icon.appendChild(
      svgEl("path", {
        d: "M3.5 3.5L12.5 12.5M12.5 3.5L3.5 12.5",
        stroke: "currentColor",
        "stroke-width": "1.6",
        "stroke-linecap": "round"
      })
    );
    return icon;
  }

  function buildBoardSvg() {
    const svg = svgEl("svg", {
      class: "inspect-board-svg",
      viewBox: "0 0 3000 2200",
      preserveAspectRatio: "xMidYMid meet",
      "aria-hidden": "true"
    });

    const defs = svgEl("defs");

    /* userSpaceOnUse prevents horizontal/vertical 0-height lines from disappearing */
    const traceFilter = svgEl("filter", {
      id: "inspect-trace-glow",
      filterUnits: "userSpaceOnUse",
      x: "-120",
      y: "-120",
      width: "3240",
      height: "2440"
    });
    traceFilter.appendChild(
      svgEl("feGaussianBlur", { in: "SourceGraphic", stdDeviation: "6.5", result: "softHalo" })
    );
    const traceMerge = svgEl("feMerge");
    traceMerge.appendChild(svgEl("feMergeNode", { in: "softHalo" }));
    traceMerge.appendChild(svgEl("feMergeNode", { in: "SourceGraphic" }));
    traceFilter.appendChild(traceMerge);

    const padFilter = svgEl("filter", {
      id: "inspect-pad-glow",
      filterUnits: "userSpaceOnUse",
      x: "-120",
      y: "-120",
      width: "3240",
      height: "2440"
    });
    padFilter.appendChild(
      svgEl("feGaussianBlur", { in: "SourceGraphic", stdDeviation: "5.5", result: "padBlur" })
    );
    const padMerge = svgEl("feMerge");
    padMerge.appendChild(svgEl("feMergeNode", { in: "padBlur" }));
    padMerge.appendChild(svgEl("feMergeNode", { in: "SourceGraphic" }));
    padFilter.appendChild(padMerge);

    defs.appendChild(traceFilter);
    defs.appendChild(padFilter);
    svg.appendChild(defs);

    svgActiveGroup = svgEl("g", { class: "inspect-svg-active" });
    svg.appendChild(svgActiveGroup);
    return svg;
  }

  function renderNetOverlay(netKey, netData, meta) {
    if (!svgActiveGroup) return;

    const nextGroup = svgEl("g", { class: "inspect-svg-active" });
    const isBottom = meta.layer === "bottom";
    const lines = Array.isArray(netData.lines) ? netData.lines : [];
    const pads = netData.pads && typeof netData.pads === "object" ? netData.pads : {};

    const haloGroup = svgEl("g", {
      class: "inspect-svg-halo",
      filter: "url(#inspect-trace-glow)"
    });
    const coreGroup = svgEl("g", { class: "inspect-svg-core" });
    const padsGroup = svgEl("g", { class: "inspect-svg-pads" });

    for (let i = 0; i < lines.length; i += 1) {
      const seg = lines[i];
      if (!Array.isArray(seg) || seg.length < 5) continue;
      const [x1, y1, x2, y2, w] = seg;
      const traceW = Number(w) > 0 ? Number(w) : 14;

      /* Subtle optical micro-glow preserves white silkscreen contrast */
      haloGroup.appendChild(
        svgEl("line", {
          x1,
          y1,
          x2,
          y2,
          stroke: meta.trace,
          "stroke-width": traceW + 4,
          "stroke-linecap": "round",
          "stroke-opacity": isBottom ? "0.34" : "0.42"
        })
      );

      /* True-width illuminated copper path; dashed core cues bottom-layer GND */
      const coreAttrs = {
        x1,
        y1,
        x2,
        y2,
        stroke: meta.color,
        "stroke-width": traceW,
        "stroke-linecap": "round",
        "stroke-opacity": isBottom ? "0.78" : "0.86"
      };
      if (isBottom) {
        coreAttrs["stroke-dasharray"] = "28 18";
      }
      coreGroup.appendChild(svgEl("line", coreAttrs));
    }

    const padEntries = Object.entries(pads);
    for (let i = 0; i < padEntries.length; i += 1) {
      const [padId, coords] = padEntries[i];
      if (!Array.isArray(coords) || coords.length < 2) continue;
      const [cx, cy] = coords;

      const padG = svgEl("g", {
        class: "inspect-pad-group",
        "data-pad": padId
      });
      const title = svgEl("title");
      title.textContent = padId + " · " + netKey;
      padG.appendChild(title);

      /* Open-center reticle frames the real ENIG gold pad and drill hole */
      padG.appendChild(
        svgEl("circle", {
          class: "inspect-pad-outer",
          cx,
          cy,
          r: "43",
          fill: "none",
          stroke: meta.color,
          "stroke-width": "4.5",
          "stroke-opacity": isBottom ? "0.52" : "0.62",
          filter: "url(#inspect-pad-glow)"
        })
      );
      padG.appendChild(
        svgEl("circle", {
          class: "inspect-pad-inner",
          cx,
          cy,
          r: "35",
          fill: "none",
          stroke: meta.ring,
          "stroke-width": "4",
          "stroke-opacity": "0.94"
        })
      );

      padsGroup.appendChild(padG);
    }

    nextGroup.appendChild(haloGroup);
    nextGroup.appendChild(coreGroup);
    nextGroup.appendChild(padsGroup);

    svgActiveGroup.replaceWith(nextGroup);
    svgActiveGroup = nextGroup;
  }

  function emphasizePad(padId, on) {
    if (!svgActiveGroup) return;
    const escaped =
      typeof CSS !== "undefined" && typeof CSS.escape === "function"
        ? CSS.escape(padId)
        : padId.replace(/"/g, '\\"');
    const target = svgActiveGroup.querySelector('[data-pad="' + escaped + '"]');
    if (target) {
      target.classList.toggle("inspect-pad-emphasized", on);
    }
  }

  function selectNet(netKey) {
    const netsData = getNetsData();
    if (!netsData || !Object.prototype.hasOwnProperty.call(netsData, netKey)) {
      return;
    }

    activeNet = netKey;
    const netData = netsData[netKey];
    const meta = NET_META[netKey] || {
      shortRole: netKey,
      title: netKey,
      layer: "top",
      layerLabel: "顶层走线",
      color: "#00b8ff",
      trace: "#00a6eb",
      ring: "#a8eaff",
      border: "rgba(0, 184, 255, 0.5)",
      soft: "rgba(0, 184, 255, 0.15)",
      desc: "真实 PCB 走线与焊盘连接。"
    };

    if (dialogEl) {
      dialogEl.style.setProperty("--inspect-accent", meta.color);
      dialogEl.style.setProperty("--inspect-accent-core", meta.ring);
      dialogEl.style.setProperty("--inspect-accent-soft", meta.soft);
    }

    for (let i = 0; i < netButtons.length; i += 1) {
      const btn = netButtons[i];
      const isSelected = btn.dataset.net === netKey;
      btn.setAttribute("aria-pressed", isSelected ? "true" : "false");
    }

    if (stageLayerPillEl && stageLayerTextEl) {
      stageLayerPillEl.dataset.layer = meta.layer;
      stageLayerTextEl.textContent = meta.layerLabel;
    }

    if (detailCodeEl) detailCodeEl.textContent = netKey;
    if (detailNameEl) detailNameEl.textContent = meta.title;
    if (detailDescEl) detailDescEl.textContent = meta.desc;

    const padIds = netData.pads && typeof netData.pads === "object" ? Object.keys(netData.pads) : [];
    if (pinsCountEl) {
      pinsCountEl.textContent = padIds.length + " 焊盘";
    }
    if (pinsListEl) {
      const frag = document.createDocumentFragment();
      for (let i = 0; i < padIds.length; i += 1) {
        const padId = padIds[i];
        const chip = document.createElement("span");
        chip.className = "inspect-pin";
        chip.textContent = padId;
        chip.dataset.padRef = padId;
        chip.addEventListener("mouseenter", () => emphasizePad(padId, true));
        chip.addEventListener("mouseleave", () => emphasizePad(padId, false));
        frag.appendChild(chip);
      }
      pinsListEl.replaceChildren(frag);
    }

    renderNetOverlay(netKey, netData, meta);
  }

  function handleNetListKeydown(event) {
    if (!netButtons.length) return;
    const currentIndex = netButtons.indexOf(document.activeElement);
    if (currentIndex === -1) return;

    const isTwoCol =
      typeof window !== "undefined" &&
      window.matchMedia &&
      window.matchMedia("(max-width: 959px)").matches;
    const total = netButtons.length;
    let nextIndex = -1;

    switch (event.key) {
      case "ArrowRight":
        nextIndex = (currentIndex + 1) % total;
        break;
      case "ArrowLeft":
        nextIndex = (currentIndex - 1 + total) % total;
        break;
      case "ArrowDown":
        nextIndex = (currentIndex + (isTwoCol ? 2 : 1)) % total;
        break;
      case "ArrowUp":
        nextIndex = (currentIndex - (isTwoCol ? 2 : 1) + total) % total;
        break;
      case "Home":
        nextIndex = 0;
        break;
      case "End":
        nextIndex = total - 1;
        break;
      default:
        return;
    }

    event.preventDefault();
    const targetBtn = netButtons[nextIndex];
    if (targetBtn) {
      targetBtn.focus();
      if (targetBtn.dataset.net) {
        selectNet(targetBtn.dataset.net);
      }
    }
  }

  function buildDialog() {
    if (dialogEl) return dialogEl;

    const netsData = getNetsData();
    const netKeys = netsData ? Object.keys(netsData) : Object.keys(NET_META);

    const dialog = document.createElement("dialog");
    dialog.id = DIALOG_ID;
    dialog.className = "inspect-dialog";
    dialog.setAttribute("aria-labelledby", "inspect-dialog-title");
    dialog.setAttribute("aria-describedby", "inspect-detail-desc");

    const shell = document.createElement("div");
    shell.className = "inspect-shell";

    /* Header */
    const header = document.createElement("header");
    header.className = "inspect-header";

    const heading = document.createElement("div");
    heading.className = "inspect-heading";

    const eyebrow = document.createElement("span");
    eyebrow.className = "inspect-eyebrow";
    eyebrow.textContent = "EDGEDESK · ED-02";

    const title = document.createElement("h2");
    title.id = "inspect-dialog-title";
    title.className = "inspect-title";
    title.textContent = "走线与引脚";

    heading.append(eyebrow, title);

    const headerActions = document.createElement("div");
    headerActions.className = "inspect-header-actions";

    const boardSpec = document.createElement("span");
    boardSpec.className = "inspect-board-spec";
    boardSpec.textContent = "76.2 × 55.88 mm · 双层板";

    const escHint = document.createElement("span");
    escHint.className = "inspect-esc-hint";
    const escKey = document.createElement("kbd");
    escKey.className = "inspect-kbd";
    escKey.textContent = "Esc";
    const escText = document.createElement("span");
    escText.textContent = "关闭";
    escHint.append(escKey, escText);

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "inspect-close";
    closeBtn.setAttribute("aria-label", "关闭走线查看器");
    closeBtn.appendChild(createCloseIcon());
    closeBtn.addEventListener("click", () => dialog.close());

    headerActions.append(boardSpec, escHint, closeBtn);
    header.append(heading, headerActions);

    /* Body */
    const body = document.createElement("div");
    body.className = "inspect-body";

    /* Stage */
    const stage = document.createElement("div");
    stage.className = "inspect-stage";

    const stageMeta = document.createElement("div");
    stageMeta.className = "inspect-stage-meta";

    const viewTag = document.createElement("span");
    viewTag.className = "inspect-view-tag";
    viewTag.textContent = "顶视图 · EDA 工程";

    stageLayerPillEl = document.createElement("span");
    stageLayerPillEl.className = "inspect-layer-pill";
    const layerDot = document.createElement("span");
    layerDot.className = "inspect-layer-dot";
    layerDot.setAttribute("aria-hidden", "true");
    stageLayerTextEl = document.createElement("span");
    stageLayerPillEl.append(layerDot, stageLayerTextEl);

    stageMeta.append(viewTag, stageLayerPillEl);

    const boardFrame = document.createElement("div");
    boardFrame.className = "inspect-board-frame";

    boardImgEl = document.createElement("img");
    boardImgEl.className = "inspect-board-img";
    boardImgEl.alt = "EdgeDesk ED-02 蓝金电路板顶视图";
    boardImgEl.width = 2160;
    boardImgEl.height = 1781;
    boardImgEl.decoding = "async";

    const boardSvg = buildBoardSvg();
    boardFrame.append(boardImgEl, boardSvg);
    stage.append(stageMeta, boardFrame);

    /* Rail */
    const rail = document.createElement("aside");
    rail.className = "inspect-rail";
    rail.setAttribute("aria-label", "信号网络列表");

    const railHead = document.createElement("div");
    railHead.className = "inspect-rail-head";

    const railLabel = document.createElement("span");
    railLabel.className = "inspect-rail-label";
    railLabel.textContent = "信号网络 · " + netKeys.length;

    const railHint = document.createElement("span");
    railHint.className = "inspect-rail-hint";
    railHint.textContent = "↑↓ 方向键切换";

    railHead.append(railLabel, railHint);

    const netList = document.createElement("div");
    netList.className = "inspect-net-list";
    netList.setAttribute("role", "group");
    netList.setAttribute("aria-label", "选择高亮电路网络");
    netList.addEventListener("keydown", handleNetListKeydown);

    netButtons = [];
    for (let i = 0; i < netKeys.length; i += 1) {
      const key = netKeys[i];
      const meta = NET_META[key] || {
        shortRole: key,
        color: "#00b8ff",
        border: "rgba(0, 184, 255, 0.5)"
      };

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "inspect-net-btn";
      btn.dataset.net = key;
      btn.setAttribute("aria-pressed", "false");
      btn.style.setProperty("--inspect-net-color", meta.color);
      btn.style.setProperty("--inspect-net-border", meta.border);

      const mainSpan = document.createElement("span");
      mainSpan.className = "inspect-net-main";

      const dot = document.createElement("span");
      dot.className = "inspect-net-dot";
      dot.setAttribute("aria-hidden", "true");

      const code = document.createElement("span");
      code.className = "inspect-net-code";
      code.textContent = key;

      mainSpan.append(dot, code);

      const role = document.createElement("span");
      role.className = "inspect-net-role";
      role.textContent = meta.shortRole;

      btn.append(mainSpan, role);
      btn.addEventListener("click", () => selectNet(key));

      netList.appendChild(btn);
      netButtons.push(btn);
    }

    rail.append(railHead, netList);
    body.append(stage, rail);

    /* Footer */
    const footer = document.createElement("footer");
    footer.className = "inspect-footer";
    footer.setAttribute("aria-live", "polite");

    const detailCopy = document.createElement("div");
    detailCopy.className = "inspect-detail-copy";

    const detailHead = document.createElement("div");
    detailHead.className = "inspect-detail-head";

    detailCodeEl = document.createElement("span");
    detailCodeEl.className = "inspect-detail-code";

    const sep = document.createElement("span");
    sep.className = "inspect-detail-sep";
    sep.setAttribute("aria-hidden", "true");
    sep.textContent = "·";

    detailNameEl = document.createElement("span");
    detailNameEl.className = "inspect-detail-name";

    detailHead.append(detailCodeEl, sep, detailNameEl);

    detailDescEl = document.createElement("p");
    detailDescEl.id = "inspect-detail-desc";
    detailDescEl.className = "inspect-desc";

    detailCopy.append(detailHead, detailDescEl);

    const pinsBlock = document.createElement("div");
    pinsBlock.className = "inspect-pins-block";

    const pinsLabel = document.createElement("div");
    pinsLabel.className = "inspect-pins-label";

    const pinsText = document.createElement("span");
    pinsText.textContent = "相连的焊盘";

    pinsCountEl = document.createElement("span");
    pinsCountEl.className = "inspect-pins-count";

    pinsLabel.append(pinsText, pinsCountEl);

    pinsListEl = document.createElement("div");
    pinsListEl.className = "inspect-pins-list";

    pinsBlock.append(pinsLabel, pinsListEl);
    footer.append(detailCopy, pinsBlock);

    shell.append(header, body, footer);
    dialog.appendChild(shell);

    /* Backdrop click closes dialog */
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) {
        dialog.close();
      }
    });

    /* Restore trigger focus on close (Esc, close button, or backdrop) */
    dialog.addEventListener("close", () => {
      const target = lastTriggerEl;
      lastTriggerEl = null;
      if (target && target.isConnected && typeof target.focus === "function") {
        try {
          target.focus({ preventScroll: true });
        } catch (_err) {
          target.focus();
        }
      }
    });

    document.body.appendChild(dialog);
    dialogEl = dialog;
    return dialog;
  }

  function openInspector(trigger) {
    lastTriggerEl = trigger || document.activeElement;

    const firstInit = !dialogEl;
    const dialog = buildDialog();

    if (!imageLoadedOnce && boardImgEl) {
      boardImgEl.src = BOARD_IMAGE_SRC;
      imageLoadedOnce = true;
    }

    const netsData = getNetsData();
    const initialNet =
      firstInit || !netsData || !Object.prototype.hasOwnProperty.call(netsData, activeNet)
        ? DEFAULT_NET
        : activeNet;
    selectNet(initialNet);

    if (!dialog.open) {
      dialog.showModal();
    }

    const activeBtn = netButtons.find((btn) => btn.dataset.net === activeNet);
    if (activeBtn) {
      try {
        activeBtn.focus({ preventScroll: true });
      } catch (_err) {
        activeBtn.focus();
      }
    }
  }

  function onDocumentClick(event) {
    const trigger =
      event.target && typeof event.target.closest === "function"
        ? event.target.closest("[data-inspect-board]")
        : null;
    if (!trigger) return;
    if (dialogEl && dialogEl.contains(trigger)) return;
    event.preventDefault();
    openInspector(trigger);
  }

  document.addEventListener("click", onDocumentClick);
})();
