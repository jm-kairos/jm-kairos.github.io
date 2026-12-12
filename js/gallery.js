import PhotoSwipeLightbox from "./vendor/photoswipe/photoswipe-lightbox.esm.min.js";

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
  return [el.dataset.title, formatDate(el.dataset.date)].filter(Boolean).join(" · ");
}

const lightbox = new PhotoSwipeLightbox({
  gallery: "#gallery",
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

lightbox.init();
