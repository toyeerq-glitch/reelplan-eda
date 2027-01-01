(() => {
  "use strict";

  const reducedMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  const finePointerQuery = window.matchMedia("(pointer: fine)");
  const isReducedMotion = () => reducedMotionQuery.matches;

  /* ------------------------------------------------------------------------
     1. Hero Time-of-Day Lighting Swatches (dawn / day / dusk / night)
     ------------------------------------------------------------------------ */
  function initHeroScenes() {
    const hero = document.getElementById("hero");
    if (!hero) return;

    const swatches = Array.from(hero.querySelectorAll("[data-scene-target]"));
    const images = new Map(
      Array.from(hero.querySelectorAll("[data-scene-img]")).map((img) => [
        img.dataset.sceneImg,
        img,
      ])
    );
    const statusEl = document.getElementById("scene-status");

    function activateScene(scene, moveFocus = false) {
      if (!images.has(scene)) return;

      hero.dataset.scene = scene;

      images.forEach((img, key) => {
        img.classList.toggle("is-active", key === scene);
        img.setAttribute("aria-hidden", String(key !== scene));
      });

      swatches.forEach((btn) => {
        const active = btn.dataset.sceneTarget === scene;
        btn.classList.toggle("is-active", active);
        btn.setAttribute("aria-checked", active ? "true" : "false");
        btn.tabIndex = active ? 0 : -1;
        if (active) {
          if (statusEl && btn.dataset.label) {
            statusEl.textContent = btn.dataset.label;
          }
          if (moveFocus) {
            btn.focus();
          }
        }
      });
    }

    activateScene(hero.dataset.scene);
    swatches.forEach((btn, index) => {
      btn.title = btn.dataset.label;
      btn.addEventListener("click", () => {
        activateScene(btn.dataset.sceneTarget, false);
      });

      btn.addEventListener("keydown", (event) => {
        let nextIndex = null;
        if (event.key === "ArrowRight" || event.key === "ArrowDown") {
          nextIndex = (index + 1) % swatches.length;
        } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
          nextIndex = (index - 1 + swatches.length) % swatches.length;
        } else if (event.key === "Home") {
          nextIndex = 0;
        } else if (event.key === "End") {
          nextIndex = swatches.length - 1;
        }

        if (nextIndex !== null) {
          event.preventDefault();
          activateScene(swatches[nextIndex].dataset.sceneTarget, true);
        }
      });
    });

    // Warm up inactive transparent scene renders during browser idle time for zero-latency crossfade.
    const preloadScenes = () => {
      images.forEach((img, key) => {
        if (key === "dusk") return;
        if (img.loading === "lazy") {
          img.loading = "eager";
        }
      });
    };

    if ("requestIdleCallback" in window) {
      window.requestIdleCallback(preloadScenes, { timeout: 2400 });
    } else {
      window.setTimeout(preloadScenes, 1200);
    }

    // Restrained pointer-reactive volumetric glow on desktop fine pointers.
    if (finePointerQuery.matches && !isReducedMotion()) {
      let targetX = 50;
      let targetY = 48;
      let currentX = 50;
      let currentY = 48;
      let rafId = 0;

      const step = () => {
        currentX += (targetX - currentX) * 0.08;
        currentY += (targetY - currentY) * 0.08;
        hero.style.setProperty("--spot-x", `${currentX.toFixed(2)}%`);
        hero.style.setProperty("--spot-y", `${currentY.toFixed(2)}%`);

        if (Math.abs(targetX - currentX) > 0.05 || Math.abs(targetY - currentY) > 0.05) {
          rafId = window.requestAnimationFrame(step);
        } else {
          rafId = 0;
        }
      };

      const schedule = () => {
        if (!rafId && !isReducedMotion()) {
          rafId = window.requestAnimationFrame(step);
        }
      };

      hero.addEventListener("pointermove", (event) => {
        const rect = hero.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        const nx = (event.clientX - rect.left) / rect.width;
        const ny = (event.clientY - rect.top) / rect.height;
        targetX = 50 + (nx - 0.5) * 8;
        targetY = 48 + (ny - 0.5) * 6;
        schedule();
      });

      hero.addEventListener("pointerleave", () => {
        targetX = 50;
        targetY = 48;
        schedule();
      });
    }
  }

  /* ------------------------------------------------------------------------
     2. Film Modal Dialog (lazy video, stop on close, Esc + backdrop support)
     ------------------------------------------------------------------------ */
  function initFilmDialog() {
    const trigger = document.getElementById("open-film");
    const dialog = document.getElementById("film-dialog");
    const closeBtn = document.getElementById("close-film");
    const video = document.getElementById("film-video");

    if (!trigger || !dialog || !video) return;

    function stopPlayback() {
      if (!video.paused) {
        video.pause();
      }
      try {
        video.currentTime = 0;
      } catch {
        // Ignore if metadata has not been loaded yet.
      }
    }

    function openDialog(event) {
      if (typeof dialog.showModal !== "function") return;
      event.preventDefault();
      if (!dialog.open) {
        dialog.showModal();
      }
      if (closeBtn) {
        closeBtn.focus();
      }
      // This click is an explicit request to watch the film.
      video.play().catch(() => {});
    }

    function closeDialog() {
      stopPlayback();
      if (dialog.open) {
        dialog.close();
      }
    }

    trigger.addEventListener("click", openDialog);

    if (closeBtn) {
      closeBtn.addEventListener("click", closeDialog);
    }

    // Close when clicking the darkened backdrop outside the panel.
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) {
        closeDialog();
      }
    });

    // Guarantee playback halts on Esc key or any close path.
    dialog.addEventListener("cancel", () => {
      stopPlayback();
    });

    dialog.addEventListener("close", () => {
      stopPlayback();
      trigger.focus();
    });
  }

  /* ------------------------------------------------------------------------
     3. Move the Blender camera along the 96-frame turn. No autoplay or scroll locks.
     ------------------------------------------------------------------------ */
  function initShowcaseOrbit() {
    const still = document.getElementById("orbit-still");
    const stage = document.querySelector("[data-orbit-track]");
    if (!still || !stage || !window.IntersectionObserver) return;
    const motion = matchMedia("(min-width: 961px) and (min-height: 560px) and (prefers-reduced-motion: no-preference)");
    const canAnimate = () => motion.matches && !(navigator.connection && navigator.connection.saveData);
    let video, inRange = false, frame = -1, desired = 0, task = 0;
    const sync = () => {
      if (!video || !inRange || !canAnimate() || video.readyState < 1 || video.seeking || frame === desired) return;
      frame = desired;
      video.currentTime = frame / 30;
    };
    const update = () => {
      task = 0;
      if (!inRange || !canAnimate()) return;
      const bounds = stage.getBoundingClientRect();
      const stickyTop = parseFloat(getComputedStyle(stage.firstElementChild).top) || 0;
      const distance = Math.max(1, bounds.height - innerHeight + stickyTop);
      const progress = Math.max(0, Math.min(1, (stickyTop - bounds.top) / distance));
      const rail = stage.querySelector("#showcase-rail-fill");
      if (rail) rail.style.transform = "scaleY(" + (0.12 + 0.88 * progress) + ")";
      desired = Math.round(95 * progress * progress * (3 - 2 * progress));
      sync();
    };
    const schedule = () => {
      if (inRange && !video && window.scrollY > 0) attach();
      if (inRange && !task) task = requestAnimationFrame(update);
    };
    const attach = () => {
      if (!inRange || !canAnimate() || video) return;
      const el = document.createElement("video");
      if (!el.canPlayType("video/mp4")) return;
      video = el;
      el.className = "orbit-movie";
      el.muted = el.playsInline = true;
      el.setAttribute("aria-hidden", "true");
      el.tabIndex = -1;
      el.preload = "auto";
      el.addEventListener("loadedmetadata", update);
      el.addEventListener("loadeddata", () => {
        if (el === video) el.parentElement.classList.add("has-orbit");
      });
      el.addEventListener("seeked", sync);
      el.addEventListener("error", () => {
        if (el === video) el.parentElement.classList.remove("has-orbit");
      });
      still.after(el);
      el.src = "media/harbor/orbit.mp4";
    };
    const observer = new IntersectionObserver(entries => {
      inRange = entries[entries.length - 1].isIntersecting;
      if (inRange && (window.scrollY > 0 || stage.getBoundingClientRect().top < innerHeight - 2)) {
        attach();
        schedule();
      }
    }, {rootMargin: "0px"});
    observer.observe(stage);
    motion.addEventListener("change", () => {
      if (canAnimate()) {
        attach();
        schedule();
      } else if (video) {
        const el = video;
        video = null;
        frame = -1;
        el.parentElement.classList.remove("has-orbit");
        el.removeAttribute("src");
        el.load();
        el.remove();
      }
    });
    window.addEventListener("scroll", schedule, {passive: true});
    window.addEventListener("resize", schedule);
  }

  /* ------------------------------------------------------------------------
     4. Same-Camera Screen Switcher (budget / reminder / dusk)
     ------------------------------------------------------------------------ */
  function initScreenSwitcher() {
    const section = document.getElementById("screens");
    if (!section) return;

    const tabs = Array.from(section.querySelectorAll("[data-screen-target]"));
    const frames = new Map(
      Array.from(section.querySelectorAll("[data-screen-item]")).map((el) => [
        el.dataset.screenItem,
        el,
      ])
    );
    const captionEl = document.getElementById("screen-caption");

    function activateScreen(target, moveFocus = false) {
      if (!frames.has(target)) return;

      section.dataset.screen = target;

      frames.forEach((frame, key) => {
        frame.classList.toggle("is-active", key === target);
        frame.setAttribute("aria-hidden", String(key !== target));
      });

      tabs.forEach((tab) => {
        const active = tab.dataset.screenTarget === target;
        tab.classList.toggle("is-active", active);
        tab.setAttribute("aria-selected", active ? "true" : "false");
        tab.tabIndex = active ? 0 : -1;
        if (active) {
          if (captionEl && tab.dataset.caption) {
            captionEl.textContent = tab.dataset.caption;
          }
          if (moveFocus) {
            tab.focus();
          }
        }
      });
    }

    activateScreen(section.dataset.screen);
    tabs.forEach((tab, index) => {
      tab.addEventListener("click", () => {
        activateScreen(tab.dataset.screenTarget, false);
      });

      tab.addEventListener("keydown", (event) => {
        let nextIndex = null;
        if (event.key === "ArrowRight" || event.key === "ArrowDown") {
          nextIndex = (index + 1) % tabs.length;
        } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
          nextIndex = (index - 1 + tabs.length) % tabs.length;
        } else if (event.key === "Home") {
          nextIndex = 0;
        } else if (event.key === "End") {
          nextIndex = tabs.length - 1;
        }

        if (nextIndex !== null) {
          event.preventDefault();
          activateScreen(tabs[nextIndex].dataset.screenTarget, true);
        }
      });
    });
  }

  /* ------------------------------------------------------------------------
     5. Adaptive Floating Navigation & Active Anchor Tracking
     ------------------------------------------------------------------------ */
  function initHeaderAdaptation() {
    const header = document.getElementById("site-header");
    if (!header) return;

    const themedSections = Array.from(document.querySelectorAll("[data-theme]"));
    const navAnchors = Array.from(header.querySelectorAll('.nav-links a[href^="#"]'));
    const anchorTargets = navAnchors
      .map((a) => ({ link: a, section: document.querySelector(a.getAttribute("href")) }))
      .filter((item) => item.section);

    let rafId = 0;

    const syncHeader = () => {
      rafId = 0;
      const scrollY = window.scrollY;
      header.classList.toggle("is-scrolled", scrollY > 18);

      const probeY = header.offsetHeight * 0.6;
      let activeTheme = "dark";

      for (const section of themedSections) {
        const rect = section.getBoundingClientRect();
        if (rect.top <= probeY && rect.bottom > probeY) {
          activeTheme = section.dataset.theme || "dark";
          break;
        }
      }
      header.classList.toggle("is-light-nav", activeTheme === "light");

      const markerY = window.innerHeight * 0.36;
      let currentLink = null;
      for (const item of anchorTargets) {
        const rect = item.section.getBoundingClientRect();
        if (rect.top <= markerY && rect.bottom > markerY) {
          currentLink = item.link;
          break;
        }
      }

      navAnchors.forEach((link) => {
        if (link === currentLink) {
          link.setAttribute("aria-current", "location");
        } else {
          link.removeAttribute("aria-current");
        }
      });
    };

    const requestSync = () => {
      if (!rafId) {
        rafId = window.requestAnimationFrame(syncHeader);
      }
    };

    window.addEventListener("scroll", requestSync, { passive: true });
    window.addEventListener("resize", requestSync, { passive: true });
    syncHeader();
  }

  /* ------------------------------------------------------------------------
     6. Gentle Scroll Reveals (non-blocking, reduced-motion safe)
     ------------------------------------------------------------------------ */
  function initReveals() {
    const items = Array.from(document.querySelectorAll("[data-reveal]"));
    if (!items.length) return;

    if (isReducedMotion() || !("IntersectionObserver" in window)) {
      items.forEach((el) => el.classList.add("is-revealed"));
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-revealed");
            observer.unobserve(entry.target);
          }
        });
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.08 }
    );

    items.forEach((el) => observer.observe(el));
  }

  document.addEventListener("DOMContentLoaded", () => {
    initHeroScenes();
    initFilmDialog();
    initShowcaseOrbit();
    initScreenSwitcher();
    initHeaderAdaptation();
    initReveals();
    const revealProof = () => {
      const target = document.getElementById(location.hash.slice(1));
      if (target && target.matches("details.proof")) {
        target.open = true;
        requestAnimationFrame(() => target.scrollIntoView({behavior: "instant", block: "start"}));
      }
    };
    revealProof();
    window.addEventListener("hashchange", revealProof);
    if (typeof HTMLDialogElement !== "undefined" && HTMLDialogElement.prototype.showModal) {
      const link = document.querySelector(".inspect-launch");
      const stage = document.querySelector(".pcb-stage");
      if (link && stage) {
        link.hidden = false;
        stage.addEventListener("click", () => link.click());
        stage.classList.add("can-inspect");
      }
    }
  });
})();
