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
