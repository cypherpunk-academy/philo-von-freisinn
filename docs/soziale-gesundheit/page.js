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
  let followCamera = true;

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
    // Breite = Halbkreis plus Überschrift, die oft links oder rechts darüber hinausragt.
    let left = f.x;
    let right = f.x + f.w;
    const heading = headingBBox(fan);
    if (heading && heading.width > 1) {
      left = Math.min(left, heading.x);
      right = Math.max(right, heading.x + heading.width);
    }
    const span = Math.max(right - left, 1);
    const label = Math.max(48, a.h * 0.45);
    const padX = Math.max(120, span * 0.12);
    const padY = Math.max(96, a.h * 0.42);
    let w = span + 2 * padX;
    let h = Math.max(a.h, 1) + label + 2 * padY;
    const cx = (left + right) / 2;
    const cy = a.y - label / 2 + a.h / 2;
    const { w: sw, h: sh } = stageSize();
    const stageAspect = sw / sh;
    if (w / h < stageAspect) w = h * stageAspect;
    else h = w / stageAspect;
    return [cx - w / 2, cy - h / 2, w, h];
  }

  function cameraBoxForRegion(box) {
    const padX = Math.max(80, box.w * 0.06);
    const padY = Math.max(80, box.h * 0.06);
    let w = Math.max(box.w, 1) + 2 * padX;
    let h = Math.max(box.h, 1) + 2 * padY;
    const cx = box.x + box.w / 2;
    const cy = box.y + box.h / 2;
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

  const BG_LIGHTEN = 0.34;
  let bgSample = null;
  let overlayAspect = null;
  let panelDrag = null;

  function panelBackground(color) {
    const raw = String(color || "").trim();
    const hex = raw.match(/^#([0-9a-f]{6})$/i);
    if (hex) {
      const n = parseInt(hex[1], 16);
      const r = (n >> 16) & 255;
      const g = (n >> 8) & 255;
      const b = n & 255;
      return `rgb(${r}, ${g}, ${b})`;
    }
    return raw || "rgb(244, 241, 234)";
  }

  function lightenChannel(value, mix) {
    return Math.round(value + (255 - value) * mix);
  }

  function loadBackground() {
    const image = svg.querySelector("image");
    if (!image) return;
    const href = image.getAttribute("href") || image.getAttributeNS("http://www.w3.org/1999/xlink", "href");
    if (!href) return;
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = img.naturalWidth;
      canvas.height = img.naturalHeight;
      const ctx = canvas.getContext("2d", { willReadFrequently: true });
      if (!ctx) return;
      ctx.drawImage(img, 0, 0);
      bgSample = {
        ctx,
        canvas,
        x: parseFloat(image.getAttribute("x")) || 0,
        y: parseFloat(image.getAttribute("y")) || 0,
        w: parseFloat(image.getAttribute("width")) || img.naturalWidth,
        h: parseFloat(image.getAttribute("height")) || img.naturalHeight,
      };
      if (overlayOpen && overlayAspect) applyPanelColor(overlayAspect);
    };
    img.src = href;
  }

  function backgroundAt(svgX, svgY) {
    if (!bgSample) return null;
    const { ctx, canvas, x, y, w, h } = bgSample;
    const px = ((svgX - x) / w) * (canvas.width - 1);
    const py = ((svgY - y) / h) * (canvas.height - 1);
    const rad = 10;
    const x0 = Math.max(0, Math.floor(px - rad));
    const y0 = Math.max(0, Math.floor(py - rad));
    const x1 = Math.min(canvas.width, Math.ceil(px + rad));
    const y1 = Math.min(canvas.height, Math.ceil(py + rad));
    const sw = Math.max(1, x1 - x0);
    const sh = Math.max(1, y1 - y0);
    let data;
    try {
      data = ctx.getImageData(x0, y0, sw, sh).data;
    } catch (_) {
      return null;
    }
    let r = 0;
    let g = 0;
    let b = 0;
    let n = 0;
    for (let i = 0; i < data.length; i += 4) {
      r += data[i];
      g += data[i + 1];
      b += data[i + 2];
      n += 1;
    }
    if (!n) return null;
    return `rgb(${lightenChannel(r / n, BG_LIGHTEN)}, ${lightenChannel(g / n, BG_LIGHTEN)}, ${lightenChannel(b / n, BG_LIGHTEN)})`;
  }

  function applyPanelColor(aspect, fan) {
    const box = aspect && aspect.bbox;
    const sampled = box ? backgroundAt(box.x + box.w / 2, box.y + box.h / 2) : null;
    panel.style.background = sampled || panelBackground(fan && fan.overlay);
  }

  function refreshPanelScroll() {
    const can = panel.scrollHeight > panel.clientHeight + 2
      || panel.scrollWidth > panel.clientWidth + 2;
    panel.classList.toggle("can-scroll", can);
  }

  function aspectGroup(fan, aspect) {
    if (!fan || !aspect) return null;
    return document.getElementById("aspect-" + fan.id + "-" + aspect.index)
      || svg.querySelector('g.aspect[data-fan="' + fan.id + '"][data-index="' + aspect.index + '"]');
  }

  function kurztextMetrics(fan, aspect) {
    const group = aspectGroup(fan, aspect);
    if (!group) return null;
    const texts = group.querySelectorAll("text");
    const bodyText = texts[1] || texts[0];
    if (!bodyText) return null;
    const spans = [...bodyText.querySelectorAll("tspan")];
    const bodySpan = spans.find((el) => (el.getAttribute("font-weight") || "") !== "bold")
      || spans[spans.length - 1]
      || bodyText;
    const svgSize = parseFloat(bodySpan.getAttribute("font-size") || bodyText.getAttribute("font-size"));
    const ctm = bodySpan.getScreenCTM && bodySpan.getScreenCTM();
    if (!ctm || !svgSize) return null;
    const fontPx = svgSize * Math.hypot(ctm.a, ctm.b);
    const hit = group.querySelector(".hit") || bodyText;
    const box = hit.getBoundingClientRect();
    if (!(fontPx > 0) || !(box.width > 1)) return null;
    return { fontPx, width: box.width };
  }

  function cssFontPx(el) {
    const previous = el.style.fontSize;
    el.style.fontSize = "";
    const size = parseFloat(getComputedStyle(el).fontSize);
    el.style.fontSize = previous;
    return size;
  }

  function applyOverlayMetrics(fan, aspect) {
    const metrics = kurztextMetrics(fan, aspect);
    if (!metrics) return;
    const kurzPx = metrics.fontPx;
    const bodyPx = Math.max(kurzPx, cssFontPx(bodyEl) || 0);
    const titlePx = Math.max(kurzPx * 1.5, cssFontPx(titleEl) || 0);
    const leadPx = Math.max(kurzPx * 1.5, cssFontPx(leadEl) || 0);
    const padX = Math.max(18, bodyPx * 1.15);
    const maxW = Math.max(160, window.innerWidth * 0.94);
    const width = Math.min(maxW, Math.max(metrics.width + 2 * padX, metrics.width));
    panel.style.width = width.toFixed(1) + "px";
    panel.style.minWidth = "0";
    panel.style.maxWidth = maxW.toFixed(1) + "px";
    panel.style.paddingLeft = padX.toFixed(1) + "px";
    panel.style.paddingRight = padX.toFixed(1) + "px";
    panel.style.paddingTop = Math.max(18, bodyPx * 1.05).toFixed(1) + "px";
    panel.style.paddingBottom = Math.max(18, bodyPx * 1.15).toFixed(1) + "px";
    titleEl.style.fontSize = titlePx.toFixed(2) + "px";
    leadEl.style.fontSize = leadPx.toFixed(2) + "px";
    bodyEl.style.fontSize = bodyPx.toFixed(2) + "px";
    if (refsSection) {
      const heading = refsSection.querySelector("h3");
      const headingPx = heading ? Math.max(kurzPx, cssFontPx(heading) || 0) : kurzPx;
      if (heading) heading.style.fontSize = headingPx.toFixed(2) + "px";
      refsSection.querySelectorAll("li").forEach((li) => {
        li.style.fontSize = Math.max(kurzPx, cssFontPx(li) || 0).toFixed(2) + "px";
      });
    }
  }

  function endPanelDrag(event) {
    if (!panelDrag) return;
    if (event && panelDrag.id !== event.pointerId) return;
    panelDrag = null;
    panel.classList.remove("is-dragging");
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
    overlayCloseTimer = setTimeout(finish, 420);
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
    overlayAspect = { fan, aspect };
    applyPanelColor(aspect, fan);
    applyOverlayMetrics(fan, aspect);
    panel.scrollTop = 0;
    panel.scrollLeft = 0;
    if (overlayCloseTimer) {
      clearTimeout(overlayCloseTimer);
      overlayCloseTimer = 0;
    }
    overlay.hidden = false;
    overlayOpen = true;
    overlay.classList.remove("is-open");
    const reveal = () => {
      if (!overlayOpen) return;
      if (overlayAspect) applyOverlayMetrics(overlayAspect.fan, overlayAspect.aspect);
      overlay.classList.add("is-open");
      refreshPanelScroll();
    };
    requestAnimationFrame(() => requestAnimationFrame(reveal));
    setTimeout(reveal, 40);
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

  const FOCUS_PAD = 70;
  const FOCUS_BLUR = 86;

  function normText(value) {
    return String(value || "").replace(/\s+/g, " ").trim().toLowerCase();
  }

  function ensureFocusDefs() {
    const svgNs = "http://www.w3.org/2000/svg";
    let defs = svg.querySelector("defs");
    if (!defs) {
      defs = document.createElementNS(svgNs, "defs");
      svg.insertBefore(defs, svg.firstChild);
    }
    let filter = svg.querySelector("#focus-cloud");
    if (!filter) {
      filter = document.createElementNS(svgNs, "filter");
      filter.setAttribute("id", "focus-cloud");
      filter.setAttribute("filterUnits", "userSpaceOnUse");
      filter.setAttribute("primitiveUnits", "userSpaceOnUse");
      filter.setAttribute("x", String(overviewBox[0]));
      filter.setAttribute("y", String(overviewBox[1]));
      filter.setAttribute("width", String(overviewBox[2]));
      filter.setAttribute("height", String(overviewBox[3]));
      const blur = document.createElementNS(svgNs, "feGaussianBlur");
      blur.setAttribute("stdDeviation", String(FOCUS_BLUR));
      filter.appendChild(blur);
      defs.appendChild(filter);
    }
    let mask = svg.querySelector("#focus-mask");
    if (!mask) {
      mask = document.createElementNS(svgNs, "mask");
      mask.setAttribute("id", "focus-mask");
      mask.setAttribute("maskUnits", "userSpaceOnUse");
      mask.setAttribute("maskContentUnits", "userSpaceOnUse");
      mask.setAttribute("mask-type", "luminance");
      defs.appendChild(mask);
    }
    return mask;
  }

  function headingBBox(fan) {
    const want = normText(fan && fan.label);
    if (!want) return null;
    const nodes = svg.querySelectorAll("text");
    for (const el of nodes) {
      const family = el.getAttribute("font-family") || "";
      if (family.indexOf("Special Elite") === -1) continue;
      if (normText(el.textContent) !== want) continue;
      try {
        const box = el.getBBox();
        if (box.width < 1 || box.height < 1) return null;
        return box;
      } catch (_) {
        return null;
      }
    }
    return null;
  }

  function appendSoftHole(parent, x, y, w, h) {
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("x", (x - FOCUS_PAD).toFixed(2));
    rect.setAttribute("y", (y - FOCUS_PAD).toFixed(2));
    rect.setAttribute("width", (w + 2 * FOCUS_PAD).toFixed(2));
    rect.setAttribute("height", (h + 2 * FOCUS_PAD).toFixed(2));
    rect.setAttribute("rx", "72");
    rect.setAttribute("fill", "#000");
    parent.appendChild(rect);
  }

  function setFocusHoles(boxes) {
    const mask = ensureFocusDefs();
    let dim = svg.querySelector("#focus-dim");
    const list = (boxes || []).filter((box) => box && box.w > 1 && box.h > 1);
    if (!list.length) {
      if (dim) dim.remove();
      mask.replaceChildren();
      document.body.classList.remove("is-zoomed");
      return;
    }
    document.body.classList.add("is-zoomed");
    const [ox, oy, ow, oh] = overviewBox;
    if (!dim) {
      dim = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      dim.setAttribute("id", "focus-dim");
      dim.setAttribute("pointer-events", "none");
      svg.appendChild(dim);
    }
    dim.setAttribute("x", String(ox));
    dim.setAttribute("y", String(oy));
    dim.setAttribute("width", String(ow));
    dim.setAttribute("height", String(oh));
    dim.setAttribute("fill", "rgba(48, 32, 20, 0.46)");
    dim.setAttribute("mask", "url(#focus-mask)");

    mask.replaceChildren();
    mask.setAttribute("x", String(ox));
    mask.setAttribute("y", String(oy));
    mask.setAttribute("width", String(ow));
    mask.setAttribute("height", String(oh));
    const veil = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    veil.setAttribute("x", String(ox));
    veil.setAttribute("y", String(oy));
    veil.setAttribute("width", String(ow));
    veil.setAttribute("height", String(oh));
    veil.setAttribute("fill", "#fff");
    mask.appendChild(veil);

    const holes = document.createElementNS("http://www.w3.org/2000/svg", "g");
    holes.setAttribute("filter", "url(#focus-cloud)");
    for (const box of list) appendSoftHole(holes, box.x, box.y, box.w, box.h);
    mask.appendChild(holes);
  }

  function updateFocusDim(fan) {
    if (!fan || !fan.bbox) {
      setFocusHoles(null);
      return;
    }
    const boxes = [];
    for (const aspect of fan.aspects || []) {
      if (aspect.bbox) boxes.push(aspect.bbox);
    }
    const heading = headingBBox(fan);
    if (heading) boxes.push({ x: heading.x, y: heading.y, w: heading.width, h: heading.height });
    setFocusHoles(boxes);
  }

  function elementBox(el) {
    if (!el) return null;
    let b;
    try {
      b = el.getBBox();
    } catch (_) {
      return null;
    }
    const m = el.getScreenCTM();
    const s = svg.getScreenCTM();
    if (!m || !s || b.width < 1 || b.height < 1) return null;
    const ctm = s.inverse().multiply(m);
    const pt = svg.createSVGPoint();
    const corners = [
      [b.x, b.y],
      [b.x + b.width, b.y],
      [b.x, b.y + b.height],
      [b.x + b.width, b.y + b.height],
    ];
    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    for (const [x, y] of corners) {
      pt.x = x;
      pt.y = y;
      const r = pt.matrixTransform(ctm);
      minX = Math.min(minX, r.x);
      minY = Math.min(minY, r.y);
      maxX = Math.max(maxX, r.x);
      maxY = Math.max(maxY, r.y);
    }
    if (!isFinite(minX)) return null;
    return { x: minX, y: minY, w: maxX - minX, h: maxY - minY };
  }

  function unionBox(a, b) {
    if (!a) return b;
    if (!b) return a;
    const x = Math.min(a.x, b.x);
    const y = Math.min(a.y, b.y);
    const right = Math.max(a.x + a.w, b.x + b.w);
    const bottom = Math.max(a.y + a.h, b.y + b.h);
    return { x, y, w: right - x, h: bottom - y };
  }

  function findQuote() {
    const texts = svg.querySelectorAll("text");
    for (const el of texts) {
      if (el.closest("#a2-content, g.aspect")) continue;
      if ((el.getAttribute("font-style") || "") !== "italic") continue;
      if (el.querySelectorAll("tspan").length >= 4) return el;
    }
    return null;
  }

  function landmarkSpots() {
    const spots = [];
    const krank = elementBox(document.getElementById("krankheit"));
    const gesund = elementBox(document.getElementById("gesundheit"));
    if (krank) spots.push({ hash: "dreieck/krankheit", box: krank });
    if (gesund) spots.push({ hash: "dreieck/gesundheit", box: gesund });
    const quote = findQuote();
    if (quote) {
      let box = elementBox(quote);
      const author = quote.nextElementSibling;
      if (author && author.localName === "text") box = unionBox(box, elementBox(author));
      if (box) spots.push({ hash: "zitat", box });
    }
    const covers = elementBox(document.getElementById("poster-covers"));
    if (covers && covers.w > 1 && covers.h > 1) {
      spots.push({ hash: "buecher", box: covers });
    }
    return spots;
  }

  function syncZoomSpots() {
    const spots = landmarkSpots();
    const svgNs = "http://www.w3.org/2000/svg";
    let layer = svg.querySelector("#zoom-spots");
    if (!layer) {
      layer = document.createElementNS(svgNs, "g");
      layer.setAttribute("id", "zoom-spots");
      svg.appendChild(layer);
    }
    layer.replaceChildren();
    for (const spot of spots) {
      const rect = document.createElementNS(svgNs, "rect");
      rect.setAttribute("class", "zoom-spot");
      rect.setAttribute("data-hash", spot.hash);
      rect.setAttribute("x", spot.box.x.toFixed(2));
      rect.setAttribute("y", spot.box.y.toFixed(2));
      rect.setAttribute("width", spot.box.w.toFixed(2));
      rect.setAttribute("height", spot.box.h.toFixed(2));
      rect.setAttribute("fill", "transparent");
      layer.appendChild(rect);
    }
    return spots;
  }

  function landmarkByHash(hash) {
    return syncZoomSpots().find((spot) => spot.hash === hash) || null;
  }

  function clientToSvg(event) {
    const pt = svg.createSVGPoint();
    pt.x = event.clientX;
    pt.y = event.clientY;
    const ctm = svg.getScreenCTM();
    if (!ctm) return null;
    return pt.matrixTransform(ctm.inverse());
  }

  function aspectAtPoint(pt) {
    if (!pt) return null;
    for (const fan of fans) {
      for (const aspect of fan.aspects) {
        const b = aspect.bbox;
        if (!b) continue;
        const top = Math.max(36, b.h * 0.18);
        if (pt.x >= b.x && pt.x <= b.x + b.w && pt.y >= b.y - top && pt.y <= b.y + b.h) {
          return { fan, aspect };
        }
      }
    }
    return null;
  }

  function showOverview() {
    closeOverlay();
    followCamera = true;
    back.hidden = true;
    updateFocusDim(null);
    animateCamera(overviewBox);
  }

  function showFan(fan, aspect) {
    closeOverlay();
    followCamera = true;
    back.hidden = false;
    updateFocusDim(fan);
    animateCamera(cameraBoxForAspect(fan, aspect));
  }

  function showLandmark(spot) {
    closeOverlay();
    followCamera = true;
    back.hidden = false;
    setFocusHoles([spot.box]);
    animateCamera(cameraBoxForRegion(spot.box));
  }

  function applyHash() {
    const raw = decodeURIComponent((location.hash || "").replace(/^#/, "")).trim();
    currentHash = raw;
    if (!raw) {
      showOverview();
      return;
    }
    const spot = landmarkByHash(raw);
    if (spot) {
      showLandmark(spot);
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
      followCamera = false;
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
    followCamera = false;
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

    const underSpot = aspectAtPoint(clientToSvg(event));
    if (underSpot) {
      event.stopPropagation();
      activateAspect(underSpot.fan, underSpot.aspect);
      return;
    }

    const spotEl = event.target.closest(".zoom-spot");
    if (spotEl) {
      const hash = spotEl.getAttribute("data-hash");
      event.stopPropagation();
      if (!zoomed) {
        goHash(hash);
        return;
      }
      if (currentHash === hash) return;
      goHash("");
      return;
    }

    if (zoomed) goHash("");
  });

  back.addEventListener("click", () => goHash(""));

  overlay.addEventListener("click", (event) => {
    if (panelDrag) return;
    if (event.target === overlay) closeOverlay();
  });
  overlay.querySelector(".close").addEventListener("click", closeOverlay);

  panel.addEventListener("pointerdown", (event) => {
    if (!overlayOpen) return;
    if (event.button != null && event.button !== 0) return;
    if (event.target.closest("a, .close")) return;
    panelDrag = {
      id: event.pointerId,
      x: event.clientX,
      y: event.clientY,
      top: panel.scrollTop,
      left: panel.scrollLeft,
      moved: false,
    };
  });

  panel.addEventListener("pointermove", (event) => {
    if (!panelDrag || panelDrag.id !== event.pointerId) return;
    const dx = event.clientX - panelDrag.x;
    const dy = event.clientY - panelDrag.y;
    if (!panelDrag.moved) {
      if (Math.hypot(dx, dy) < 5) return;
      panelDrag.moved = true;
      panel.classList.add("is-dragging");
      clearSelection();
      try { panel.setPointerCapture(event.pointerId); } catch (_) { /* ignore */ }
    }
    panel.scrollLeft = panelDrag.left - dx;
    panel.scrollTop = panelDrag.top - dy;
    event.preventDefault();
  });

  panel.addEventListener("pointerup", endPanelDrag);
  panel.addEventListener("pointercancel", endPanelDrag);

  panel.addEventListener("wheel", (event) => {
    if (!overlayOpen) return;
    const line = 40;
    const page = panel.clientHeight || 800;
    const scale = event.deltaMode === 1 ? line : event.deltaMode === 2 ? page : 1;
    const dx = (event.deltaX || (event.shiftKey ? event.deltaY : 0)) * scale;
    const dy = (event.shiftKey ? 0 : event.deltaY) * scale;
    if (!dx && !dy) return;
    panel.scrollLeft += dx;
    panel.scrollTop += dy;
    event.preventDefault();
    event.stopPropagation();
  }, { passive: false });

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
    if (hit) {
      setViewBox(cameraBoxForAspect(hit.fan, hit.aspect));
    } else {
      const spot = landmarkByHash(currentHash);
      if (spot) setViewBox(cameraBoxForRegion(spot.box));
    }
    if (overlayOpen) {
      if (overlayAspect) applyOverlayMetrics(overlayAspect.fan, overlayAspect.aspect);
      refreshPanelScroll();
    }
  });

  setViewBox(overviewBox);
  loadBackground();
  syncZoomSpots();
  applyHash();
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(() => {
      syncZoomSpots();
      if (!currentHash) return;
      const hit = byHash.get(currentHash);
      if (hit) {
        updateFocusDim(hit.fan);
        if (followCamera) {
          const box = cameraBoxForAspect(hit.fan, hit.aspect);
          if (cameraRaf) animateCamera(box);
          else setViewBox(box);
        }
      } else {
        const spot = landmarkByHash(currentHash);
        if (spot) setFocusHoles([spot.box]);
      }
    });
  }
})();
