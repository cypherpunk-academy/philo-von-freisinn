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
  const refsSection = overlay.querySelector(".refs");
  const refsList = refsSection ? refsSection.querySelector("ol") : null;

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
  const PAN_THRESHOLD = 6;
  let overlayOpen = false;
  let currentHash = "";
  let cameraRaf = 0;
  let overlayCloseTimer = 0;
  let pan = null;
  let didPan = false;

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
    const f = fan.bbox;
    const a = aspect.bbox || f;
    // Breite = ganzer Halbkreis; vertikal auf den gewählten Text zentriert.
    const label = Math.max(48, a.h * 0.45);
    const padX = Math.max(48, f.w * 0.05);
    const padY = Math.max(48, a.h * 0.22);
    let w = Math.max(f.w, 1) + 2 * padX;
    let h = Math.max(a.h, 1) + label + 2 * padY;
    const cx = f.x + f.w / 2;
    const cy = a.y - label / 2 + a.h / 2;
    const { w: sw, h: sh } = stageSize();
    const stageAspect = sw / sh;
    if (w / h < stageAspect) w = h * stageAspect;
    else h = w / stageAspect;
    return [cx - w / 2, cy - h / 2, w, h];
  }

  function clampViewBox(box) {
    const [ox, oy, ow, oh] = overviewBox;
    let [x, y, w, h] = box;
    const cx = Math.min(ox + ow, Math.max(ox, x + w / 2));
    const cy = Math.min(oy + oh, Math.max(oy, y + h / 2));
    return [cx - w / 2, cy - h / 2, w, h];
  }

  function screenDeltaToSvg(dx, dy) {
    const ctm = svg.getScreenCTM();
    if (!ctm || !ctm.a || !ctm.d) return { x: 0, y: 0 };
    return { x: dx / ctm.a, y: dy / ctm.d };
  }

  function panByScreen(dx, dy) {
    const vb = parseViewBox();
    const d = screenDeltaToSvg(dx, dy);
    setViewBox(clampViewBox([vb[0] - d.x, vb[1] - d.y, vb[2], vb[3]]));
  }

  function clearSelection() {
    const sel = window.getSelection && window.getSelection();
    if (sel && sel.removeAllRanges) sel.removeAllRanges();
  }

  function wheelDeltaPixels(event) {
    // deltaMode: 0=px, 1=lines, 2=pages
    const line = 40;
    const page = stage.clientHeight || 800;
    const sx = event.deltaMode === 1 ? line : event.deltaMode === 2 ? page : 1;
    return { x: event.deltaX * sx, y: event.deltaY * sx };
  }

  function stopCameraAnimation() {
    if (!cameraRaf) return;
    cancelAnimationFrame(cameraRaf);
    cameraRaf = 0;
  }

  function animateCamera(endBox, onDone) {
    const startBox = parseViewBox();
    stopCameraAnimation();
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

  function renderReferences(refs) {
    if (!refsSection || !refsList) return;
    refsList.textContent = "";
    const list = Array.isArray(refs) ? refs : [];
    if (!list.length) {
      refsSection.hidden = true;
      return;
    }
    list.forEach((ref, i) => {
      const li = document.createElement("li");
      const zitier = (ref && ref.zitierform) || "";
      const url = (ref && ref.return_url) || "";
      if (url && zitier) {
        const a = document.createElement("a");
        a.href = url;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.textContent = zitier;
        li.appendChild(a);
      } else {
        li.textContent = zitier || String(i + 1);
      }
      refsList.appendChild(li);
    });
    refsSection.hidden = false;
  }

  function openOverlay(fan, aspect) {
    titleEl.textContent = aspect.schlagwort || "";
    leadEl.textContent = aspect.schlagsatz || "";
    bodyEl.textContent = aspect.text || "";
    renderReferences(aspect.references);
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

  function clientToSvg(event) {
    const pt = svg.createSVGPoint();
    pt.x = event.clientX;
    pt.y = event.clientY;
    const ctm = svg.getScreenCTM();
    if (!ctm) return null;
    return pt.matrixTransform(ctm.inverse());
  }

  function pointInFan(pt, fan, pad) {
    if (!pt || !fan || !fan.bbox) return false;
    const b = fan.bbox;
    const p = pad == null ? 48 : pad;
    // Überschrift sitzt oft etwas über der bbox
    const topPad = Math.max(p, 160);
    return (
      pt.x >= b.x - p &&
      pt.x <= b.x + b.w + p &&
      pt.y >= b.y - topPad &&
      pt.y <= b.y + b.h + p
    );
  }

  function fanAtPoint(pt) {
    if (!pt) return null;
    let best = null;
    let bestDist = Infinity;
    for (const fan of fans) {
      if (!pointInFan(pt, fan)) continue;
      const b = fan.bbox;
      const cx = b.x + b.w / 2;
      const cy = b.y + b.h / 2;
      const d = (pt.x - cx) * (pt.x - cx) + (pt.y - cy) * (pt.y - cy);
      if (d < bestDist) {
        bestDist = d;
        best = fan;
      }
    }
    return best;
  }

  function nearestAspect(fan, pt) {
    if (!fan || !fan.aspects || !fan.aspects.length) return null;
    if (!pt) return fan.aspects[0];
    let best = fan.aspects[0];
    let bestDist = Infinity;
    for (const aspect of fan.aspects) {
      const b = aspect.bbox || fan.bbox;
      const label = Math.max(48, (b.h || 0) * 0.45);
      const cx = b.x + b.w / 2;
      const cy = b.y - label / 2 + b.h / 2;
      const d = (pt.x - cx) * (pt.x - cx) + (pt.y - cy) * (pt.y - cy);
      if (d < bestDist) {
        bestDist = d;
        best = aspect;
      }
    }
    return best;
  }

  function activateAspect(fan, aspect) {
    if (!fan || !aspect) return;
    const zoomed = Boolean(currentHash);
    const here = zoomed ? byHash.get(currentHash) : null;
    if (!zoomed) {
      goHash(aspect.hash);
      return;
    }
    if (here && here.fan.id !== fan.id) {
      goHash("");
      return;
    }
    // Gleicher Text in Zoomstufe → Overlay (nicht erneut applyHash/closeOverlay)
    if (here && here.aspect.hash === aspect.hash) {
      openOverlay(fan, aspect);
      return;
    }
    goHash(aspect.hash);
  }

  function updateFocusDim(fan) {
    let dim = svg.querySelector("#focus-dim");
    if (!fan || !fan.bbox) {
      if (dim) dim.remove();
      document.body.classList.remove("is-zoomed");
      return;
    }
    document.body.classList.add("is-zoomed");
    const b = fan.bbox;
    const pad = 36;
    const x = b.x - pad;
    const y = b.y - pad;
    const w = b.w + 2 * pad;
    const h = b.h + 2 * pad;
    const [ox, oy, ow, oh] = overviewBox;
    const d =
      `M${ox},${oy}h${ow}v${oh}h${-ow}z ` +
      `M${x},${y}h${w}v${h}h${-w}z`;
    if (!dim) {
      dim = document.createElementNS("http://www.w3.org/2000/svg", "path");
      dim.setAttribute("id", "focus-dim");
      dim.setAttribute("fill-rule", "evenodd");
      dim.setAttribute("pointer-events", "none");
      svg.appendChild(dim);
    }
    dim.setAttribute("d", d);
    dim.setAttribute("fill", "rgba(18, 14, 10, 0.46)");
  }

  function showOverview() {
    closeOverlay();
    back.hidden = true;
    updateFocusDim(null);
    animateCamera(overviewBox);
  }

  function showFan(fan, aspect) {
    closeOverlay();
    back.hidden = false;
    updateFocusDim(fan);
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

  function endPan(event) {
    if (!pan) return;
    if (event && pan.pointerId === event.pointerId) {
      try {
        stage.releasePointerCapture(event.pointerId);
      } catch (_) { /* ignore */ }
    }
    pan = null;
    stage.classList.remove("is-panning");
    // didPan bleibt bis zum folgenden click, damit der Click unterdrückt wird
    if (didPan) {
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          didPan = false;
        });
      });
    }
  }

  stage.addEventListener("pointerdown", (event) => {
    if (overlayOpen) return;
    // Pan nur in der Zoomstufe, nicht in der Übersicht
    if (!currentHash) return;
    if (event.button != null && event.button !== 0) return;
    if (event.target.closest("#back, #overlay")) return;
    // Kein preventDefault hier — sonst kommt der click fürs Overlay nie an.
    pan = {
      pointerId: event.pointerId,
      x: event.clientX,
      y: event.clientY,
      originX: event.clientX,
      originY: event.clientY,
      vb: parseViewBox(),
    };
    didPan = false;
  });

  stage.addEventListener("pointermove", (event) => {
    if (!pan || pan.pointerId !== event.pointerId) return;
    const dx = event.clientX - pan.originX;
    const dy = event.clientY - pan.originY;
    if (!didPan && Math.hypot(dx, dy) < PAN_THRESHOLD) return;
    if (!didPan) {
      didPan = true;
      stopCameraAnimation();
      clearSelection();
      stage.classList.add("is-panning");
      try {
        stage.setPointerCapture(event.pointerId);
      } catch (_) { /* ignore */ }
    }
    event.preventDefault();
    const d = screenDeltaToSvg(dx, dy);
    setViewBox(clampViewBox([
      pan.vb[0] - d.x,
      pan.vb[1] - d.y,
      pan.vb[2],
      pan.vb[3],
    ]));
  });

  stage.addEventListener("pointerup", endPan);
  stage.addEventListener("pointercancel", endPan);

  document.addEventListener("selectstart", (event) => {
    if (overlayOpen && event.target.closest("#overlay")) return;
    if (!currentHash) return; // Übersicht: Browser-Default egal, kein Pan
    event.preventDefault();
  });

  function onWheel(event) {
    // Overlay: normales Scrollen der Langtexte
    if (overlayOpen) return;
    if (event.target.closest && event.target.closest("#overlay, #back")) return;
    // Übersicht: kein Pan/Zoom per Rad
    if (!currentHash) return;
    event.preventDefault();
    stopCameraAnimation();
    const d = wheelDeltaPixels(event);
    // Trackpads liefern oft nur deltaY; Shift+Rad = horizontal
    const dx = d.x || (event.shiftKey ? d.y : 0);
    const dy = event.shiftKey && d.x === 0 ? 0 : d.y;
    panByScreen(dx, dy);
  }

  stage.addEventListener("wheel", onWheel, { passive: false });
  window.addEventListener("wheel", onWheel, { passive: false, capture: true });

  svg.addEventListener("click", (event) => {
    if (overlayOpen) return;
    if (didPan) {
      event.preventDefault();
      event.stopPropagation();
      didPan = false;
      return;
    }
    const zoomed = Boolean(currentHash);
    const here = zoomed ? byHash.get(currentHash) : null;
    const pt = clientToSvg(event);
    const group = event.target.closest("g.aspect");

    if (group) {
      const id = group.getAttribute("data-fan");
      const index = Number(group.getAttribute("data-index"));
      const fan = byId.get(id);
      const aspect = fan && fan.aspects[index];
      if (!fan || !aspect) return;
      event.stopPropagation();
      activateAspect(fan, aspect);
      return;
    }

    // Überschrift / Zwischenräume: nächster Aspekt im getroffenen Halbkreis
    const fan = fanAtPoint(pt);
    if (fan) {
      event.stopPropagation();
      activateAspect(fan, nearestAspect(fan, pt));
      return;
    }

    // Klick außerhalb jedes Halbkreises → Übersicht
    if (zoomed && here) goHash("");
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
