(function () {
  const manifestEl = document.getElementById("manifest");
  const stage = document.getElementById("stage");
  const svg = stage.querySelector("svg");
  const back = document.getElementById("back");
  const overlay = document.getElementById("overlay");
  const panel = overlay.querySelector(".panel");
  const titleEl = overlay.querySelector("h1");
  const leadEl = overlay.querySelector("h2");
  const bodyEl = overlay.querySelector(".body");

  const data = JSON.parse(manifestEl.textContent);
  const fans = data.fans;
  const byHash = new Map();
  const byId = new Map();
  for (const fan of fans) {
    byId.set(fan.id, fan);
    for (const aspect of fan.aspects) {
      byHash.set(aspect.hash, { fan, aspect });
    }
  }

  const overviewBox = data.viewBox.slice();
  const CAMERA_MS = 850;
  let overlayOpen = false;
  let currentHash = "";
  let cameraRaf = 0;
  let overlayCloseTimer = 0;

  // SVG als Kamera: füllt die Stage, viewBox ist der Ausschnitt.
  svg.removeAttribute("width");
  svg.removeAttribute("height");
  svg.setAttribute("preserveAspectRatio", "xMidYMid meet");

  function setViewBox(box) {
    svg.setAttribute("viewBox", box.map((n) => Number(n).toFixed(2)).join(" "));
  }

  function parseViewBox() {
    return svg.getAttribute("viewBox").trim().split(/[\s,]+/).map(Number);
  }

  function easeInOutCubic(t) {
    return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  }

  function lerp(a, b, t) {
    return a + (b - a) * t;
  }

  function lerpBox(a, b, t) {
    return a.map((v, i) => lerp(v, b[i], t));
  }

  function reduceMotion() {
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function stageSize() {
    const r = stage.getBoundingClientRect();
    return {
      w: Math.max(1, r.width || window.innerWidth),
      h: Math.max(1, r.height || window.innerHeight),
    };
  }

  function cameraBoxForAspect(fan, aspect) {
    const a = aspect.bbox || fan.bbox;
    // Schlagwort über der bbox + kurzer Rand; dann auf Viewport-Format
    // aufweiten (meet) — voller Text sichtbar und geometrisch mittig.
    const label = Math.max(48, a.h * 0.45);
    const padX = Math.max(56, a.w * 0.14);
    const padY = Math.max(48, a.h * 0.22);
    let w = Math.max(a.w, 1) + 2 * padX;
    let h = Math.max(a.h, 1) + label + 2 * padY;
    const cx = a.x + a.w / 2;
    const cy = a.y - label / 2 + a.h / 2;
    const { w: sw, h: sh } = stageSize();
    const stageAspect = sw / sh;
    if (w / h < stageAspect) w = h * stageAspect;
    else h = w / stageAspect;
    return [cx - w / 2, cy - h / 2, w, h];
  }

  function animateCamera(endBox, onDone) {
    const startBox = parseViewBox();
    if (cameraRaf) cancelAnimationFrame(cameraRaf);
    const duration = reduceMotion() ? 0 : CAMERA_MS;
    if (duration <= 0) {
      setViewBox(endBox);
      if (onDone) onDone();
      return;
    }
    const t0 = performance.now();
    function tick(now) {
      const u = Math.min(1, (now - t0) / duration);
      const e = easeInOutCubic(u);
      setViewBox(lerpBox(startBox, endBox, e));
      if (u < 1) {
        cameraRaf = requestAnimationFrame(tick);
      } else {
        cameraRaf = 0;
        if (onDone) onDone();
      }
    }
    cameraRaf = requestAnimationFrame(tick);
  }

  function panelBackground(color) {
    const raw = String(color || "").trim();
    const hex = raw.match(/^#([0-9a-f]{6})$/i);
    if (hex) {
      const n = parseInt(hex[1], 16);
      const r = (n >> 16) & 255;
      const g = (n >> 8) & 255;
      const b = n & 255;
      return `rgba(${r}, ${g}, ${b}, 0.94)`;
    }
    return raw || "rgba(244, 241, 234, 0.94)";
  }

  function closeOverlay() {
    if (!overlayOpen && overlay.hidden) return;
    overlayOpen = false;
    overlay.classList.remove("is-open");
    if (overlayCloseTimer) clearTimeout(overlayCloseTimer);
    const finish = () => {
      overlay.hidden = true;
      overlayCloseTimer = 0;
    };
    if (reduceMotion()) {
      finish();
      return;
    }
    overlayCloseTimer = setTimeout(finish, 240);
  }

  function openOverlay(fan, aspect) {
    titleEl.textContent = aspect.schlagwort || "";
    leadEl.textContent = aspect.schlagsatz || "";
    bodyEl.textContent = aspect.text || "";
    panel.style.background = panelBackground(fan.overlay);
    if (overlayCloseTimer) {
      clearTimeout(overlayCloseTimer);
      overlayCloseTimer = 0;
    }
    overlay.hidden = false;
    overlayOpen = true;
    overlay.classList.remove("is-open");
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        if (overlayOpen) overlay.classList.add("is-open");
      });
    });
  }

  function showOverview() {
    closeOverlay();
    back.hidden = true;
    animateCamera(overviewBox);
  }

  function showFan(fan, aspect) {
    closeOverlay();
    back.hidden = false;
    animateCamera(cameraBoxForAspect(fan, aspect));
  }

  function applyHash() {
    const raw = decodeURIComponent((location.hash || "").replace(/^#/, "")).trim();
    currentHash = raw;
    if (!raw) {
      showOverview();
      return;
    }
    const hit = byHash.get(raw);
    if (!hit) {
      showOverview();
      return;
    }
    showFan(hit.fan, hit.aspect);
  }

  function goHash(hash) {
    const next = hash ? "#" + hash : "";
    if (location.hash === next) {
      applyHash();
      return;
    }
    if (!hash) {
      history.pushState("", document.title, location.pathname + location.search);
      applyHash();
      return;
    }
    location.hash = hash;
  }

  svg.addEventListener("click", (event) => {
    if (overlayOpen) return;
    const group = event.target.closest("g.aspect");
    if (!group) {
      // Kein Rücksprung bei Klick ins Leere — nur Übersicht-Button / Escape.
      return;
    }
    const id = group.getAttribute("data-fan");
    const index = Number(group.getAttribute("data-index"));
    const fan = byId.get(id);
    const aspect = fan && fan.aspects[index];
    if (!fan || !aspect) return;
    event.stopPropagation();
    const zoomed = Boolean(currentHash);
    if (!zoomed) {
      goHash(aspect.hash);
      return;
    }
    const here = byHash.get(currentHash);
    if (here && here.aspect.slug === aspect.slug) {
      openOverlay(fan, aspect);
      return;
    }
    // Anderer Aspekt: hinzoomen; Overlay öffnet beim erneuten Klick.
    goHash(aspect.hash);
  });

  back.addEventListener("click", () => goHash(""));

  overlay.addEventListener("click", (event) => {
    if (event.target === overlay) closeOverlay();
  });
  overlay.querySelector(".close").addEventListener("click", closeOverlay);

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    if (overlayOpen) {
      closeOverlay();
      return;
    }
    if (currentHash) goHash("");
  });

  window.addEventListener("hashchange", applyHash);
  window.addEventListener("resize", () => {
    if (!currentHash) {
      setViewBox(overviewBox);
      return;
    }
    const hit = byHash.get(currentHash);
    if (hit) setViewBox(cameraBoxForAspect(hit.fan, hit.aspect));
  });

  setViewBox(overviewBox);
  applyHash();
})();
