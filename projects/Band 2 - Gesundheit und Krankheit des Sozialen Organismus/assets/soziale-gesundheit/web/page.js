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
  let overlayOpen = false;
  let currentHash = "";

  function setViewBox(box) {
    svg.setAttribute("viewBox", box.map((n) => Number(n).toFixed(2)).join(" "));
  }

  function fanBox(fan) {
    const b = fan.bbox;
    const padX = Math.max(48, b.w * 0.05);
    const padY = Math.max(b.h * 0.45, 360);
    return [b.x - padX, b.y - padY, b.w + 2 * padX, b.h + 2 * padY];
  }

  function closeOverlay() {
    overlayOpen = false;
    overlay.hidden = true;
  }

  function openOverlay(fan, aspect) {
    titleEl.textContent = aspect.schlagwort;
    leadEl.textContent = aspect.schlagsatz;
    bodyEl.textContent = aspect.text;
    panel.style.background = fan.overlay;
    overlay.hidden = false;
    overlayOpen = true;
  }

  function centerAspect(fan, aspect) {
    const box = fanBox(fan);
    const cy = aspect.bbox.y + aspect.bbox.h / 2;
    requestAnimationFrame(() => {
      const svgRect = svg.getBoundingClientRect();
      if (!svgRect.height) return;
      const yOnSvg = ((cy - box[1]) / box[3]) * svgRect.height;
      const y = window.scrollY + svgRect.top + yOnSvg - window.innerHeight / 2;
      window.scrollTo(0, Math.max(0, y));
    });
  }

  function showOverview() {
    closeOverlay();
    back.hidden = true;
    setViewBox(overviewBox);
    window.scrollTo(0, 0);
  }

  function showFan(fan, aspect) {
    closeOverlay();
    back.hidden = false;
    setViewBox(fanBox(fan));
    void svg.getBoundingClientRect();
    centerAspect(fan, aspect);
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
