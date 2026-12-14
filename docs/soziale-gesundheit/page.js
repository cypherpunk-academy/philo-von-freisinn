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

  const overviewBox = data.viewBox;
  const CAMERA_MS = 850;
  let overlayOpen = false;
  let currentHash = "";
  let cameraRaf = 0;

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

  function animateCamera(endBox, endScroll) {
    const startBox = parseViewBox();
    const startScroll = window.scrollY;
    if (cameraRaf) cancelAnimationFrame(cameraRaf);
    const duration = reduceMotion() ? 0 : CAMERA_MS;
    if (duration <= 0) {
      setViewBox(endBox);
      window.scrollTo(0, endScroll);
      return;
    }
    const t0 = performance.now();
    function tick(now) {
      const u = Math.min(1, (now - t0) / duration);
      const e = easeInOutCubic(u);
      setViewBox(lerpBox(startBox, endBox, e));
      window.scrollTo(0, lerp(startScroll, endScroll, e));
      if (u < 1) cameraRaf = requestAnimationFrame(tick);
      else cameraRaf = 0;
    }
    cameraRaf = requestAnimationFrame(tick);
  }

  function cameraBoxForAspect(fan, aspect) {
    // Fächerbreite behalten, Box aber auf das angeklickte Textfeld zentrieren
    // und an das Viewport-Seitenverhältnis anpassen — dann liegt es H+V mittig.
    const b = fan.bbox;
    const padX = Math.max(48, b.w * 0.08);
    const width = Math.max(b.w + 2 * padX, aspect.bbox.w * 2.2, 900);
    const cx = aspect.bbox.x + aspect.bbox.w / 2;
    const cy = aspect.bbox.y + aspect.bbox.h / 2;
    const viewportAspect = Math.max(
      0.55,
      window.innerHeight / Math.max(1, window.innerWidth));
    const height = width * viewportAspect;
    return [cx - width / 2, cy - height / 2, width, height];
  }

  let overlayCloseTimer = 0;

  function panelBackground(color) {
    const raw = String(color || "").trim();
    const hex = raw.match(/^#([0-9a-f]{6})$/i);
    if (hex) {
      const n = parseInt(hex[1], 16);
      const r = (n >> 16) & 255;
      const g = (n >> 8) & 255;
      const b = n & 255;
      return `rgba(${r}, ${g}, ${b}, 0.85)`;
    }
    return raw || "rgba(244, 241, 234, 0.85)";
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
    titleEl.textContent = aspect.schlagwort;
    leadEl.textContent = aspect.schlagsatz;
    bodyEl.textContent = aspect.text;
    panel.style.background = panelBackground(fan.overlay);
    if (overlayCloseTimer) {
      clearTimeout(overlayCloseTimer);
      overlayCloseTimer = 0;
    }
    overlay.hidden = false;
    overlayOpen = true;
    // Nächster Frame: Transition von geschlossenem Zustand starten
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
    animateCamera(overviewBox, 0);
  }

  function showFan(fan, aspect) {
    closeOverlay();
    back.hidden = false;
    const box = cameraBoxForAspect(fan, aspect);
    animateCamera(box, 0);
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
    if (group) {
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
      if (here && here.fan.id === fan.id) {
        openOverlay(fan, aspect);
        return;
      }
      goHash("");
      return;
    }
    if (currentHash) {
      goHash("");
    }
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
  applyHash();
})();
