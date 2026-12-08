(function () {
  const root = document.documentElement;
  const button = document.getElementById("theme-toggle");
  if (!button) return;
  function apply(theme) {
    root.dataset.theme = theme;
    const dark = theme === "dark";
    button.setAttribute("aria-pressed", String(dark));
    button.setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");
    button.querySelector(".theme-label").textContent = dark ? "Light mode" : "Dark mode";
    button.querySelector(".theme-symbol").textContent = dark ? "☼" : "◐";
  }
  apply(root.dataset.theme === "dark" ? "dark" : "light");
  button.addEventListener("click", function () {
    const next = root.dataset.theme === "dark" ? "light" : "dark";
    apply(next);
    try { localStorage.setItem("moreores-theme", next); } catch (e) {}
  });
})();
