// Builds email links from reversed parts so the plain address never appears in the HTML.
(function () {
  function reverse(s) {
    return (s || "").split("").reverse().join("");
  }

  document.querySelectorAll(".js-email").forEach(function (link) {
    var address = reverse(link.dataset.u) + "@" + reverse(link.dataset.d);
    link.href = "mailto:" + address;
    link.textContent = address;
    link.hidden = false;
  });
})();
