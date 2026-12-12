(function () {
  var root = document.documentElement;
  var button = document.querySelector(".theme-toggle");
  var media = window.matchMedia("(prefers-color-scheme: dark)");
  var BAR_COLOURS = { light: "#fafaf8", dark: "#0e0e0e" };

  function stored() {
    try {
      var t = localStorage.getItem("theme");
      return t === "light" || t === "dark" ? t : null;
    } catch (e) {
      return null;
    }
  }

  function current() {
    return stored() || (media.matches ? "dark" : "light");
  }

  function apply(theme) {
    root.setAttribute("data-theme", theme);
    // Keep the mobile browser bar in step with a manually chosen theme.
    document.querySelectorAll('meta[name="theme-color"]').forEach(function (m) {
      m.setAttribute("content", BAR_COLOURS[theme]);
    });
    if (button) {
      var next = theme === "dark" ? "light" : "dark";
      button.setAttribute("aria-label", "Switch to " + next + " theme");
      button.setAttribute("title", "Switch to " + next + " theme");
    }
  }

  apply(root.getAttribute("data-theme") || current());

  if (button) {
    button.hidden = false;
    button.addEventListener("click", function () {
      var theme = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      try {
        localStorage.setItem("theme", theme);
      } catch (e) {}
      apply(theme);
    });
  }

  // Keep following the system setting until the visitor picks a theme.
  media.addEventListener("change", function () {
    if (!stored()) apply(current());
  });

  // Pages restored from the back/forward cache, or other open tabs, may hold an outdated theme.
  window.addEventListener("pageshow", function (e) {
    if (e.persisted) apply(current());
  });
  window.addEventListener("storage", function (e) {
    if (e.key === "theme") apply(current());
  });
})();
