// Agent Hub: progressive enhancement only. Every page works without this file.
(function () {
  "use strict";
  // Close the mobile menu on Escape or when tapping outside it.
  function closeMenu() {
    var open = document.querySelector("details.menu[open]");
    if (open) { open.removeAttribute("open"); }
    return open;
  }
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      var menu = closeMenu();
      if (menu) { var summary = menu.querySelector("summary"); if (summary) { summary.focus(); } }
    }
  });
  document.addEventListener("click", function (event) {
    if (!event.target.closest("details.menu")) { closeMenu(); }
    var copy = event.target.closest("[data-copy]");
    if (copy) {
      var source = document.getElementById(copy.getAttribute("data-copy"));
      if (source && navigator.clipboard) {
        navigator.clipboard.writeText(source.textContent.trim()).then(function () {
          var label = copy.querySelector("[data-copy-label]");
          var status = document.getElementById("copy-status");
          if (label) { label.textContent = "Copied"; setTimeout(function () { label.textContent = "Copy"; }, 1600); }
          if (status) { status.textContent = "Copied to clipboard"; }
        });
      }
      return;
    }
    var opener = event.target.closest("[data-dialog-open]");
    if (opener) {
      var dialog = document.getElementById(opener.getAttribute("data-dialog-open"));
      if (dialog && dialog.showModal) { event.preventDefault(); dialog.showModal(); }
      return;
    }
    var closer = event.target.closest("[data-dialog-close]");
    if (closer) {
      var parent = closer.closest("dialog");
      if (parent) { event.preventDefault(); parent.close(); }
    }
  });
})();
