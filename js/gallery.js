import PhotoSwipeLightbox from "./vendor/photoswipe/photoswipe-lightbox.esm.min.js";

// The lightbox styles are only needed once a photo is opened, so load them without blocking render.
const css = document.createElement("link");
css.rel = "stylesheet";
css.href = new URL("./vendor/photoswipe/photoswipe.css", import.meta.url).href;
document.head.appendChild(css);

const dateFormat = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
});

// "2026-11-03" -> "3 Nov 2026"; parsed as a local date to avoid timezone shifts.
function formatDate(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || "");
  if (!m) return iso || "";
  return dateFormat.format(new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])));
}

function captionFor(el) {
  if (!el) return "";
  const tags = (el.dataset.tags || "").split(/\s+/).filter(Boolean).map((t) => "#" + t).join(" ");
  return [el.dataset.title, formatDate(el.dataset.date), tags].filter(Boolean).join(" · ");
}

// Each grid (#gallery, #experiments) is its own lightbox gallery, so swiping never mixes them.
const lightbox = new PhotoSwipeLightbox({
  gallery: "#gallery, #experiments",
  children: "a",
  pswpModule: () => import("./vendor/photoswipe/photoswipe.esm.min.js"),
  bgOpacity: 0.96,
  showHideAnimationType: "zoom",
  wheelToZoom: true,
});

lightbox.on("uiRegister", () => {
  lightbox.pswp.ui.registerElement({
    name: "custom-caption",
    order: 9,
    isButton: false,
    appendTo: "root",
    html: "",
    onInit: (el, pswp) => {
      el.setAttribute("aria-live", "polite");
      pswp.on("change", () => {
        el.textContent = captionFor(pswp.currSlide.data.element);
      });
    },
  });
});

lightbox.on("afterInit", () => {
  const dialog = lightbox.pswp.element;
  dialog.setAttribute("aria-label", "Photo viewer");
  dialog.setAttribute("aria-modal", "true");
});

lightbox.init();

// ---- Slideshow view ---------------------------------------------------------------------------
// Alternative to the grid: one photo at a time, as large as the screen allows (full-resolution
// file), swipeable (CSS scroll-snap), with arrows, keyboard, autoplay and full screen. It is built
// from the grid's own links on first use, so the grid stays the single source of truth and no
// large image is downloaded unless the slideshow is opened.

const AUTOPLAY_MS = 5000;
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const ICONS = {
  prev: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>',
  next: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg>',
  play: '<svg viewBox="0 0 24 24" aria-hidden="true"><path class="solid" d="M8 5v14l11-7z"/></svg>',
  pause: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5v14M15 5v14"/></svg>',
  full: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>',
};

function storedView() {
  try {
    return localStorage.getItem("view");
  } catch (e) {
    return null;
  }
}

function initSlideshow() {
  const grid = document.getElementById("gallery");
  const toggle = document.querySelector(".view-toggle");
  if (!grid || !toggle) return;
  const items = [...grid.querySelectorAll("a")];
  if (items.length < 2) return;

  const buttons = [...toggle.querySelectorAll("button[data-view]")];
  let show = null;
  let track, caption, counter, playBtn, fullBtn;
  let index = 0;
  let target = null; // slide an arrow/autoplay scroll is heading to, until it arrives
  let playing = !reducedMotion;
  let timer = null;
  let scrollTimer = null;

  function iconButton(cls, label, icon) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = cls;
    b.setAttribute("aria-label", label);
    b.title = label;
    b.innerHTML = icon;
    return b;
  }

  function build() {
    show = document.createElement("section");
    show.className = "slideshow";
    show.setAttribute("aria-roledescription", "carousel");
    show.setAttribute("aria-label", "Slideshow");

    track = document.createElement("div");
    track.className = "slideshow__track";
    track.tabIndex = 0;
    items.forEach((a, i) => {
      const thumb = a.querySelector("img");
      const w = Number(a.dataset.pswpWidth);
      const h = Number(a.dataset.pswpHeight);
      const fig = document.createElement("figure");
      fig.className = "slide";
      fig.setAttribute("role", "group");
      fig.setAttribute("aria-roledescription", "slide");
      fig.setAttribute("aria-label", `${i + 1} of ${items.length}`);
      const img = document.createElement("img");
      img.width = w;
      img.height = h;
      img.alt = thumb.alt;
      img.decoding = "async";
      img.loading = i < 2 ? "eager" : "lazy";
      // Displayed size is at most the slide height (~85vh) times the aspect ratio, or the width.
      img.sizes = `min(100vw, ${((w / h) * 85).toFixed(1)}vh)`;
      img.srcset = `${thumb.getAttribute("srcset")}, ${a.getAttribute("href")} ${w}w`;
      img.src = a.getAttribute("href");
      fig.append(img);
      track.append(fig);
    });

    const prev = iconButton("slideshow__nav slideshow__prev", "Previous photo", ICONS.prev);
    const next = iconButton("slideshow__nav slideshow__next", "Next photo", ICONS.next);
    prev.addEventListener("click", () => go(index - 1));
    next.addEventListener("click", () => go(index + 1));

    const bar = document.createElement("div");
    bar.className = "slideshow__bar";
    playBtn = iconButton("icon-btn", "", "");
    playBtn.addEventListener("click", () => {
      playing = !playing;
      updatePlay();
      schedule();
    });
    caption = document.createElement("p");
    caption.className = "slideshow__caption";
    counter = document.createElement("span");
    counter.className = "slideshow__counter";
    bar.append(playBtn, caption, counter);
    if (document.fullscreenEnabled) {
      fullBtn = iconButton("icon-btn", "Full screen", ICONS.full);
      fullBtn.addEventListener("click", () => {
        if (document.fullscreenElement) document.exitFullscreen();
        else show.requestFullscreen().catch(() => {});
      });
      bar.append(fullBtn);
    }

    show.append(track, prev, next, bar);
    grid.after(show);

    // Swipes and trackpad scrolls end on a snapped slide; read which one once scrolling settles.
    // While an arrow/autoplay scroll is still animating, its in-between positions are ignored.
    track.addEventListener("scroll", () => {
      clearTimeout(scrollTimer);
      scrollTimer = setTimeout(() => {
        const i = Math.round(track.scrollLeft / track.clientWidth);
        if (target !== null) {
          if (i === target && Math.abs(track.scrollLeft - target * track.clientWidth) < 2) target = null;
          return;
        }
        if (i !== index) {
          index = i;
          update();
        }
      }, 100);
    });
    for (const ev of ["pointerdown", "touchstart", "wheel"]) {
      track.addEventListener(ev, () => (target = null), { passive: true });
    }
    track.addEventListener("keydown", (e) => {
      if (e.key === "ArrowLeft") go(index - 1);
      else if (e.key === "ArrowRight") go(index + 1);
      else return;
      e.preventDefault();
    });
    new ResizeObserver(() => track.scrollTo({ left: index * track.clientWidth, behavior: "auto" })).observe(track);
    document.addEventListener("fullscreenchange", () => {
      if (!fullBtn) return;
      const label = document.fullscreenElement ? "Exit full screen" : "Full screen";
      fullBtn.setAttribute("aria-label", label);
      fullBtn.title = label;
    });
    document.addEventListener("visibilitychange", schedule);
    updatePlay();
  }

  function go(i) {
    const n = items.length;
    const next = ((i % n) + n) % n;
    // Wrapping from the last photo to the first jumps instead of scrolling back through all of them.
    const wrap = Math.abs(next - index) > 1;
    index = next;
    scrollTarget(index, wrap || reducedMotion ? "auto" : "smooth");
    update();
  }

  function scrollTarget(i, behavior) {
    target = i;
    track.scrollTo({ left: i * track.clientWidth, behavior });
  }

  function update() {
    caption.textContent = captionFor(items[index]);
    counter.textContent = `${index + 1} / ${items.length}`;
    schedule();
  }

  function updatePlay() {
    const label = playing ? "Pause slideshow" : "Play slideshow";
    playBtn.setAttribute("aria-label", label);
    playBtn.title = label;
    playBtn.innerHTML = playing ? ICONS.pause : ICONS.play;
    // Announce photo changes to screen readers only when the visitor is navigating manually.
    track.setAttribute("aria-live", playing ? "off" : "polite");
  }

  function schedule() {
    clearTimeout(timer);
    if (playing && show && !show.hidden && !document.hidden) {
      timer = setTimeout(() => go(index + 1), AUTOPLAY_MS);
    }
  }

  function setView(view) {
    const slideshow = view === "slideshow";
    if (slideshow && !show) build();
    grid.hidden = slideshow;
    if (show) show.hidden = !slideshow;
    buttons.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === view)));
    try {
      localStorage.setItem("view", view);
    } catch (e) {}
    if (slideshow) {
      track.scrollTo({ left: index * track.clientWidth, behavior: "auto" });
      update();
    } else {
      clearTimeout(timer);
    }
  }

  buttons.forEach((b) => b.addEventListener("click", () => setView(b.dataset.view)));
  toggle.hidden = false;
  if (storedView() === "slideshow") setView("slideshow");
}

initSlideshow();
